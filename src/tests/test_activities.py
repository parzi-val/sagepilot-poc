"""
Tests for Temporal activities.
"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

from app.activities.activities import (
    run_agent,
    execute_business_action,
    persist_event,
    update_run_state,
    complete_run,
    generate_summary,
)


class TestRunAgentActivity:
    """Test cases for run_agent activity."""

    @pytest.mark.asyncio
    async def test_run_agent_returns_decision(self):
        """Test that run_agent returns a valid AgentDecision."""
        mock_response = '''
        {
            "reasoning": "Order needs attention",
            "actions": [{"action_type": "message_fulfillment_team", "content": "Process order"}],
            "memory_update": "Customer is VIP",
            "sleep_until": null,
            "recommend_completion": false
        }
        '''

        with patch("app.activities.activities.get_llm_response", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_response

            result = await run_agent({
                "order_context": {"customer_id": "cust_123"},
                "base_instruction": "Supervise the order",
                "available_actions": ["message_fulfillment_team"],
                "current_event": {"event_type": "order_created", "payload": {}},
                "recent_events": [],
                "memory_summary": "",
                "llm_config": {},
            })

        assert result.reasoning == "Order needs attention"
        assert len(result.actions) == 1
        assert result.actions[0].action_type == "message_fulfillment_team"
        assert result.recommend_completion == False

    @pytest.mark.asyncio
    async def test_run_agent_with_completion_recommendation(self):
        """Test run_agent with completion recommendation."""
        mock_response = '''
        {
            "reasoning": "Order delivered successfully",
            "actions": [],
            "memory_update": "Order completed",
            "sleep_until": null,
            "recommend_completion": true
        }
        '''

        with patch("app.activities.activities.get_llm_response", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_response

            result = await run_agent({
                "order_context": {},
                "base_instruction": "",
                "available_actions": [],
                "current_event": {"event_type": "delivered", "payload": {}},
                "recent_events": [],
                "memory_summary": "",
                "llm_config": {},
            })

        assert result.recommend_completion == True


class TestExecuteBusinessAction:
    """Test cases for execute_business_action activity."""

    @pytest.mark.asyncio
    async def test_execute_business_action_persists(self):
        """Test that business action is persisted to database."""
        from app.schemas import AgentAction

        action = AgentAction(
            action_type="message_customer",
            content="Your order is being processed",
        )

        # Mock database session
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            await execute_business_action("test-run-id", action)

        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_execute_business_action_with_reasoning(self):
        """Test business action with reasoning field."""
        from app.schemas import AgentAction

        action = AgentAction(
            action_type="create_internal_note",
            content="Customer requested refund",
        )
        action.reasoning = "Payment failed twice"

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            await execute_business_action("test-run-id", action)

        # Verify activity was added
        call_args = mock_session.add.call_args
        activity_record = call_args[0][0]
        assert activity_record.activity_type == "create_internal_note"


class TestPersistEvent:
    """Test cases for persist_event activity."""

    @pytest.mark.asyncio
    async def test_persist_event_stores_in_db(self):
        """Test that event is persisted to database."""
        event_data = {
            "event_type": "payment_confirmed",
            "payload": {"amount": 99.99},
            "source": "external",
        }

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            await persist_event("test-run-id", event_data)

        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()


class TestUpdateRunState:
    """Test cases for update_run_state activity."""

    @pytest.mark.asyncio
    async def test_update_run_state_updates_fields(self):
        """Test that run state is updated correctly."""
        mock_run = MagicMock()
        mock_run.is_interrupted = False
        mock_run.memory_summary = ""

        mock_session = AsyncMock()
        mock_session.get = AsyncMock(return_value=mock_run)
        mock_session.commit = AsyncMock()

        state = {
            "is_interrupted": True,
            "memory_summary": "Updated memory",
            "sleep_until": "2026-07-22T10:00:00",
            "last_agent_run": "2026-07-22T09:00:00",
        }

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            await update_run_state("test-run-id", state)

        assert mock_run.is_interrupted == True
        assert mock_run.memory_summary == "Updated memory"
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_run_state_handles_none_run(self):
        """Test update_run_state when run doesn't exist."""
        mock_session = AsyncMock()
        mock_session.get = AsyncMock(return_value=None)

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            # Should not raise error
            await update_run_state("nonexistent-id", {"status": "test"})


class TestCompleteRun:
    """Test cases for complete_run activity."""

    @pytest.mark.asyncio
    async def test_complete_run_marks_completed(self):
        """Test that run is marked as completed."""
        mock_run = MagicMock()
        mock_run.status = "active"

        mock_session = AsyncMock()
        mock_session.get = AsyncMock(return_value=mock_run)
        mock_session.commit = AsyncMock()

        with patch("app.activities.activities.async_session") as mock_session_ctx:
            mock_session_ctx.return_value.__aenter__.return_value = mock_session

            await complete_run("test-run-id", "Order completed successfully")

        assert mock_run.status == "completed"
        assert mock_run.final_summary == "Order completed successfully"
        assert mock_run.completed_at is not None


class TestGenerateSummary:
    """Test cases for generate_summary activity."""

    @pytest.mark.asyncio
    async def test_generate_summary_calls_llm(self):
        """Test that generate_summary calls LLM with memory."""
        mock_summary = "Order was processed successfully with minor delays."

        with patch("app.activities.activities.get_llm_response", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_summary

            result = await generate_summary("test-run-id", "Customer was contacted, order delivered")

        assert result == mock_summary
        mock_llm.assert_called_once()

        # Verify prompt contains memory
        call_args = mock_llm.call_args
        assert "Customer was contacted, order delivered" in call_args[0][0]
