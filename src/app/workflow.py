from datetime import timedelta, datetime
from collections import deque
from typing import Optional
import uuid

from temporalio import workflow
from temporalio.common import RetryPolicy

from app.schemas import (
    WorkflowInput, WorkflowOutput, AgentDecision, AgentAction, Event, EventSource
)
from app.wake_strategy import build_wake_strategy, WakeStrategy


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

        # Wake policy + lifecycle deadline (initialized in run())
        self.wake_strategy: Optional[WakeStrategy] = None
        self.max_age_deadline: Optional[datetime] = None

        # Run metadata
        self.run_id: Optional[str] = None

    @workflow.run
    async def run(self, input: WorkflowInput) -> WorkflowOutput:
        self.run_id = input.run_id

        # Lightweight wake policy: decides whether an external event is important
        # enough to wake the agent (otherwise the workflow stays asleep).
        self.wake_strategy = build_wake_strategy(input.wake_strategy_config)

        # Workflow-owned completion rule: complete once the run exceeds its
        # configured maximum age.
        if input.max_age_hours and input.max_age_hours > 0:
            self.max_age_deadline = workflow.now() + timedelta(hours=input.max_age_hours)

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

            # Workflow-owned completion: max age reached
            if self.max_age_deadline and workflow.now() >= self.max_age_deadline:
                workflow.logger.info("[Workflow] Max workflow age reached; completing run")
                await workflow.execute_activity(
                    "execute_business_action",
                    args=[
                        self.run_id,
                        AgentAction(
                            action_type="create_internal_note",
                            content=(
                                f"Run reached its configured maximum age "
                                f"({input.max_age_hours}h) and was completed by the workflow."
                            ),
                        ),
                    ],
                    start_to_close_timeout=timedelta(seconds=30),
                )
                self.should_complete = True
                break

            # Skip processing if interrupted
            if self.is_interrupted:
                continue

            # Process all queued events sequentially
            while self.event_queue and not self.is_interrupted:
                event = self.event_queue.popleft()
                is_terminal = self.is_terminal_event(event, input.terminal_events)

                # Wake policy: a non-terminal external event that the policy deems
                # unimportant is recorded but does not wake the agent — the run
                # stays asleep until its next scheduled wake-up.
                if not is_terminal and not self.should_wake_agent(event):
                    workflow.logger.info(
                        f"[Workflow] Event '{event.event_type}' did not meet the wake policy; staying asleep"
                    )
                    await workflow.execute_activity(
                        "execute_business_action",
                        args=[
                            self.run_id,
                            AgentAction(
                                action_type="create_internal_note",
                                content=(
                                    f"Event '{event.event_type}' observed but classified as low-priority "
                                    f"by the wake policy; the agent was not woken."
                                ),
                            ),
                        ],
                        start_to_close_timeout=timedelta(seconds=30),
                    )
                    await self.persist_event_if_internal(event)
                    continue

                # Run agent decision. We run the agent even on a terminal event so
                # it can post a closing action (e.g. confirm delivery to the
                # customer) and update memory before the run completes and the
                # final summary is generated.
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
                    await self.persist_event_if_internal(event)
                    if is_terminal:
                        self.should_complete = True
                        break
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

                # Persist workflow-generated events only (external events are
                # already stored by the API when they are injected).
                await self.persist_event_if_internal(event)

                # A terminal event completes the run. Completion is workflow-owned
                # and happens after the agent has processed the event.
                if is_terminal:
                    self.should_complete = True
                    break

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
        """Wait for either a signal or a scheduled timer using Temporal primitives.

        A scheduled wake (`sleep_until`) is consumed once it fires or has already
        passed: we queue a single `timer_wake` and clear `sleep_until`. Clearing
        is essential — otherwise a `sleep_until` in the past (e.g. left stale when
        an agent call is skipped) makes this method return immediately with an
        empty queue on every iteration, spinning the workflow in a tight loop.
        """
        now = workflow.now()
        # Wake at the earliest of the agent's scheduled sleep and the max-age
        # deadline, so an otherwise-idle run still completes when it ages out.
        targets = [t for t in (self.sleep_until, self.max_age_deadline) if t is not None]
        wake_target = min(targets) if targets else None

        if wake_target is not None:
            remaining = (wake_target - now).total_seconds()
            timed_out = False
            if remaining > 0:
                # Sleep until the deadline, but wake early if a signal arrives.
                try:
                    await workflow.wait_condition(
                        lambda: self.has_pending_events,
                        timeout=timedelta(seconds=remaining),
                    )
                except Exception:
                    timed_out = True
            else:
                # Deadline already in the past.
                timed_out = True

            # If the timer fired for the max-age deadline, let the main loop
            # complete the run; otherwise fire the scheduled agent wake.
            if timed_out and not (self.max_age_deadline and workflow.now() >= self.max_age_deadline):
                self._queue_timer_wake()

            # The scheduled agent wake has been consumed; the agent sets the next
            # one. (The max-age deadline is fixed and intentionally not cleared.)
            self.sleep_until = None
        else:
            # No scheduled wake — block until a signal arrives.
            await workflow.wait_condition(
                lambda: self.has_pending_events
            )

        self.has_pending_events = False

    def _queue_timer_wake(self):
        self.event_queue.append(Event(
            event_type="timer_wake",
            source=EventSource.TIMER,
            payload={},
            timestamp=workflow.now(),
        ))
        self.has_pending_events = True

    def is_terminal_event(self, event: Event, terminal_events: list[str]) -> bool:
        return event.event_type in terminal_events

    def should_wake_agent(self, event: Event) -> bool:
        """Decide whether an event should wake the agent.

        Internal triggers (workflow start, timer wakes, added instructions) always
        wake the agent. External events are gated by the configured wake policy.
        """
        if event.source != EventSource.EXTERNAL:
            return True
        if self.wake_strategy is None:
            return True
        return self.wake_strategy.evaluate(event.event_type, event.payload)

    async def persist_event_if_internal(self, event: Event):
        """Persist workflow-generated events (workflow_started, timer_wake,
        instruction_added). External events are already written to the DB by the
        API when they are injected, so persisting them again here would create
        duplicate timeline entries."""
        if event.source == EventSource.EXTERNAL:
            return
        await workflow.execute_activity(
            "persist_event",
            args=[self.run_id, event.model_dump()],
            start_to_close_timeout=timedelta(seconds=10),
        )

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
