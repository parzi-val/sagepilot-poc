from datetime import timedelta, datetime
from collections import deque
from typing import Optional
import uuid

from temporalio import workflow
from temporalio.common import RetryPolicy

from app.schemas import (
    WorkflowInput, WorkflowOutput, AgentDecision, AgentAction, Event, EventSource
)


@workflow.defn
class OrderSupervisorWorkflow:
    def __init__(self):
        # Event queue (FIFO buffer for signals arriving during agent execution)
        self.event_queue: deque = deque()

        # Workflow state
        self.memory_summary: str = ""
        self.extra_instructions: str = ""
        self.sleep_until: Optional[datetime] = None
        self.should_complete: bool = False
        self.is_interrupted: bool = False

        # Completion recommendation from agent
        self.completion_recommended: bool = False
        self.completion_reason: Optional[str] = None

        # Wake state
        self.has_pending_events: bool = False

        # Run metadata
        self.run_id: Optional[str] = None

    @workflow.run
    async def run(self, input: WorkflowInput) -> WorkflowOutput:
        self.run_id = input.run_id

        # Initialize with a startup event to begin processing
        self.event_queue.append(Event(
            event_type="workflow_started",
            source=EventSource.SYSTEM,
            payload={"order_id": input.order_id},
            timestamp=workflow.now(),
        ))
        self.has_pending_events = True
        workflow.logger.info(f"[Workflow] Initialized with startup event for order: {input.order_id}")

        # Main loop
        while not self.should_complete:
            # Wait for signal or timer
            await self.wait_for_wake()

            # Skip processing if interrupted
            if self.is_interrupted:
                continue

            # Process all queued events sequentially
            while self.event_queue and not self.is_interrupted:
                event = self.event_queue.popleft()

                # Check if terminal event
                if self.is_terminal_event(event, input.terminal_events):
                    self.should_complete = True
                    break

                # Run agent decision
                workflow.logger.info(f"[Workflow] About to call run_agent for event: {event.event_type}")
                try:
                    decision = await workflow.execute_activity(
                        "run_agent",
                        args=[self.build_agent_input(input, event)],
                        start_to_close_timeout=timedelta(seconds=120),
                        retry_policy=RetryPolicy(maximum_attempts=3),
                        result_type=AgentDecision,
                    )
                    workflow.logger.info(f"[Workflow] Agent decision received: {decision.reasoning[:100]}...")
                except Exception as e:
                    # A transient agent/LLM failure must not brick the workflow.
                    # Record the failure, persist the event, and move on so the
                    # supervisor stays alive and re-evaluates on the next event.
                    workflow.logger.error(
                        f"[Workflow] run_agent failed for '{event.event_type}', skipping: {type(e).__name__}: {e}"
                    )
                    await workflow.execute_activity(
                        "execute_business_action",
                        args=[
                            self.run_id,
                            AgentAction(
                                action_type="create_internal_note",
                                content=(
                                    f"Agent inference failed for event '{event.event_type}' and was skipped "
                                    f"({type(e).__name__}). The order will be re-evaluated on the next event."
                                ),
                            ),
                        ],
                        start_to_close_timeout=timedelta(seconds=30),
                    )
                    await workflow.execute_activity(
                        "persist_event",
                        args=[self.run_id, event.model_dump()],
                        start_to_close_timeout=timedelta(seconds=10),
                    )
                    continue

                # Record completion recommendation if present
                if decision.recommend_completion:
                    self.completion_recommended = True
                    self.completion_reason = decision.reasoning
                    # Record as internal note
                    await workflow.execute_activity(
                        "execute_business_action",
                        args=[
                            self.run_id,
                            AgentAction(
                                action_type="create_internal_note",
                                content=f"Agent recommends completion: {decision.reasoning}"
                            )
                        ],
                        start_to_close_timeout=timedelta(seconds=30),
                    )

                # Execute actions
                for action in decision.actions:
                    await workflow.execute_activity(
                        "execute_business_action",
                        args=[self.run_id, action],
                        start_to_close_timeout=timedelta(seconds=30),
                    )

                # Update memory
                if decision.memory_update:
                    self.memory_summary = decision.memory_update

                # Set next sleep
                self.sleep_until = decision.sleep_until

                # Persist event to DB
                await workflow.execute_activity(
                    "persist_event",
                    args=[self.run_id, event.model_dump()],
                    start_to_close_timeout=timedelta(seconds=10),
                )

            # Batch persist workflow state at checkpoint
            await self.persist_workflow_state()

        # Generate final summary
        final_summary = await workflow.execute_activity(
            "generate_summary",
            args=[self.run_id, self.memory_summary],
            start_to_close_timeout=timedelta(seconds=60),
        )

        # Mark run as completed
        await workflow.execute_activity(
            "complete_run",
            args=[self.run_id, final_summary],
            start_to_close_timeout=timedelta(seconds=10),
        )

        return WorkflowOutput(
            final_summary=final_summary,
            completed_at=workflow.now(),
        )

    @workflow.signal
    async def handle_event(self, event: dict):
        """Lightweight signal handler - only queue the event."""
        evt = Event(**event)
        self.event_queue.append(evt)
        self.has_pending_events = True

    @workflow.signal
    async def add_instructions(self, instructions: str):
        """Lightweight signal handler - only update state."""
        self.extra_instructions = instructions
        # Queue as instruction event
        self.event_queue.append(Event(
            event_type="instruction_added",
            source=EventSource.INSTRUCTION,
            payload={"text": instructions},
            timestamp=workflow.now(),
        ))
        self.has_pending_events = True

    @workflow.signal
    async def interrupt(self):
        """Lightweight signal handler - only update state."""
        self.is_interrupted = True
        self.has_pending_events = True

    @workflow.signal
    async def resume(self):
        """Lightweight signal handler - only update state."""
        self.is_interrupted = False
        self.has_pending_events = True

    @workflow.signal
    async def terminate(self):
        """Lightweight signal handler - only update state."""
        self.should_complete = True
        self.has_pending_events = True

    async def wait_for_wake(self):
        """Wait for either a signal or timer using Temporal primitives."""
        if self.sleep_until:
            sleep_duration = self.sleep_until - workflow.now()
            if sleep_duration.total_seconds() > 0:
                # Wait for signal or timer expiry
                try:
                    await workflow.wait_condition(
                        lambda: self.has_pending_events,
                        timeout=sleep_duration,
                    )
                except Exception:
                    # Timer expired - queue timer wake event
                    self.event_queue.append(Event(
                        event_type="timer_wake",
                        source=EventSource.TIMER,
                        payload={},
                        timestamp=workflow.now(),
                    ))
                    self.has_pending_events = True
        else:
            # Wait indefinitely for signal
            await workflow.wait_condition(
                lambda: self.has_pending_events
            )

        self.has_pending_events = False

    def is_terminal_event(self, event: Event, terminal_events: list[str]) -> bool:
        return event.event_type in terminal_events

    def build_agent_input(self, input: WorkflowInput, current_event: Event) -> dict:
        """Build agent input with compact context."""
        # Get last N events from queue
        recent_events = list(self.event_queue)[-5:]

        return {
            "order_context": input.order_context,
            "base_instruction": input.base_instruction,
            "extra_instructions": self.extra_instructions or None,
            "memory_summary": self.memory_summary,
            "current_event": current_event.model_dump(),
            "recent_events": [e.model_dump() for e in recent_events],
            "available_actions": input.available_actions,
            "llm_config": input.llm_config,
        }

    async def persist_workflow_state(self):
        """Persist state at checkpoint, not every mutation."""
        await workflow.execute_activity(
            "update_run_state",
            args=[
                self.run_id,
                {
                    "is_interrupted": self.is_interrupted,
                    "sleep_until": self.sleep_until.isoformat() if self.sleep_until else None,
                    "last_agent_run": workflow.now().isoformat(),
                    "memory_summary": self.memory_summary,
                }
            ],
            start_to_close_timeout=timedelta(seconds=10),
        )
