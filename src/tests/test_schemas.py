"""
Tests for Pydantic schemas.
"""
import pytest
from datetime import datetime
from pydantic import ValidationError

from app.schemas.schemas import (
    Event,
    EventSource,
    EventCreate,
    AgentAction,
    AgentDecision,
    WorkflowInput,
    WorkflowOutput,
    SupervisorCreate,
    RunCreate,
)


class TestEventSchema:
    """Test cases for Event schema."""

    def test_event_creation(self):
        """Test creating an Event."""
        event = Event(
            event_type="order_created",
            payload={"customer_id": "cust_123"},
            source=EventSource.EXTERNAL,
        )

        assert event.event_type == "order_created"
        assert event.payload == {"customer_id": "cust_123"}
        assert event.source == EventSource.EXTERNAL

    def test_event_default_source(self):
        """Test that default source is EXTERNAL."""
        event = Event(event_type="test", payload={})
        assert event.source == EventSource.EXTERNAL

    def test_event_with_timestamp(self):
        """Test event with timestamp."""
        now = datetime.utcnow()
        event = Event(
            event_type="test",
            payload={},
            timestamp=now,
        )
        assert event.timestamp == now


class TestEventSourceEnum:
    """Test cases for EventSource enum."""

    def test_event_source_values(self):
        """Test that all expected sources exist."""
        assert EventSource.EXTERNAL.value == "external"
        assert EventSource.TIMER.value == "timer"
        assert EventSource.SYSTEM.value == "system"
        assert EventSource.INSTRUCTION.value == "instruction"


class TestAgentAction:
    """Test cases for AgentAction schema."""

    def test_agent_action_creation(self):
        """Test creating an AgentAction."""
        action = AgentAction(
            action_type="message_customer",
            content="Your order is being processed",
        )

        assert action.action_type == "message_customer"
        assert action.content == "Your order is being processed"

    def test_agent_action_missing_fields(self):
        """Test that missing required fields raise error."""
        with pytest.raises(ValidationError):
            AgentAction(action_type="test")  # missing content


class TestAgentDecision:
    """Test cases for AgentDecision schema."""

    def test_agent_decision_minimal(self):
        """Test creating AgentDecision with minimal fields."""
        decision = AgentDecision(reasoning="Test reasoning")

        assert decision.reasoning == "Test reasoning"
        assert decision.actions == []
        assert decision.memory_update is None
        assert decision.sleep_until is None
        assert decision.recommend_completion == False

    def test_agent_decision_full(self):
        """Test creating AgentDecision with all fields."""
        decision = AgentDecision(
            reasoning="Order needs attention",
            actions=[
                AgentAction(action_type="message_customer", content="Test"),
            ],
            memory_update="Customer contacted",
            sleep_until=datetime(2026, 7, 22, 12, 0, 0),
            recommend_completion=True,
        )

        assert decision.reasoning == "Order needs attention"
        assert len(decision.actions) == 1
        assert decision.memory_update == "Customer contacted"
        assert decision.recommend_completion == True

    def test_agent_decision_from_json(self):
        """Test parsing AgentDecision from JSON."""
        json_str = '''
        {
            "reasoning": "Test",
            "actions": [{"action_type": "test", "content": "message"}],
            "memory_update": null,
            "sleep_until": null,
            "recommend_completion": false
        }
        '''

        decision = AgentDecision.model_validate_json(json_str)
        assert decision.reasoning == "Test"
        assert len(decision.actions) == 1


class TestWorkflowInput:
    """Test cases for WorkflowInput schema."""

    def test_workflow_input_creation(self):
        """Test creating WorkflowInput."""
        input = WorkflowInput(
            run_id="run-123",
            supervisor_id="sup-456",
            order_id="order-789",
            order_context={"customer_id": "cust_123"},
            base_instruction="Supervise the order",
            available_actions=["message_customer"],
            terminal_events=["delivered"],
            max_age_hours=72,
            llm_config={},
            wake_strategy_config={},
        )

        assert input.run_id == "run-123"
        assert input.order_id == "order-789"
        assert input.max_age_hours == 72


class TestWorkflowOutput:
    """Test cases for WorkflowOutput schema."""

    def test_workflow_output_creation(self):
        """Test creating WorkflowOutput."""
        now = datetime.utcnow()
        output = WorkflowOutput(
            final_summary="Order completed successfully",
            completed_at=now,
        )

        assert output.final_summary == "Order completed successfully"
        assert output.completed_at == now


class TestSupervisorCreate:
    """Test cases for SupervisorCreate schema."""

    def test_supervisor_create_minimal(self):
        """Test creating Supervisor with minimal fields."""
        supervisor = SupervisorCreate(
            name="Test Supervisor",
            base_instruction="Test instruction",
            available_actions=["test_action"],
            terminal_events=["delivered"],
        )

        assert supervisor.name == "Test Supervisor"
        assert supervisor.max_age_hours == 72  # default
        assert supervisor.wake_strategy == {}
        assert supervisor.model_config == {}

    def test_supervisor_create_full(self):
        """Test creating Supervisor with all fields."""
        supervisor = SupervisorCreate(
            name="Full Supervisor",
            base_instruction="Full instruction",
            available_actions=["action1", "action2"],
            terminal_events=["event1", "event2"],
            wake_strategy={"type": "rule_based"},
            llm_config={"model": "gpt-4o"},
            max_age_hours=48,
        )

        assert supervisor.name == "Full Supervisor"
        assert supervisor.max_age_hours == 48
        assert supervisor.wake_strategy == {"type": "rule_based"}


class TestRunCreate:
    """Test cases for RunCreate schema."""

    def test_run_create(self):
        """Test creating RunCreate."""
        from uuid import uuid4

        sup_id = uuid4()
        run = RunCreate(
            supervisor_id=sup_id,
            order_id="order-123",
            order_context={"customer_id": "cust_456"},
        )

        assert run.supervisor_id == sup_id
        assert run.order_id == "order-123"
        assert run.order_context == {"customer_id": "cust_456"}
