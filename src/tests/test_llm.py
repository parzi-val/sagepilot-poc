"""
Tests for LLM integration.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.llm import get_llm_response, build_prompt


class TestGetLLMResponse:
    """Test cases for get_llm_response function."""

    @pytest.mark.asyncio
    async def test_get_llm_response_returns_content(self):
        """Test that LLM response content is returned."""
        mock_choice = MagicMock()
        mock_choice.message.content = '{"reasoning": "test", "actions": []}'

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        with patch("app.llm.acompletion", new_callable=AsyncMock) as mock_completion:
            mock_completion.return_value = mock_response

            result = await get_llm_response("Test prompt", {})

        assert result == '{"reasoning": "test", "actions": []}'
        mock_completion.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_llm_response_uses_llm_config(self):
        """Test that llm_config is passed to LLM."""
        mock_choice = MagicMock()
        mock_choice.message.content = '{"result": "ok"}'

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        with patch("app.llm.acompletion", new_callable=AsyncMock) as mock_completion:
            mock_completion.return_value = mock_response

            await get_llm_response("Test prompt", {"model": "gpt-4o", "temperature": 0.5})

        call_kwargs = mock_completion.call_args[1]
        assert "openai/gpt-4o" in str(call_kwargs.get("model", ""))

    @pytest.mark.asyncio
    async def test_get_llm_response_json_format(self):
        """Test that JSON response format is requested."""
        mock_choice = MagicMock()
        mock_choice.message.content = '{}'

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        with patch("app.llm.acompletion", new_callable=AsyncMock) as mock_completion:
            mock_completion.return_value = mock_response

            await get_llm_response("Test", {})

        call_kwargs = mock_completion.call_args[1]
        assert call_kwargs.get("response_format") == {"type": "json_object"}


class TestBuildPrompt:
    """Test cases for build_prompt function."""

    def test_build_prompt_includes_order_context(self):
        """Test that order context is included in prompt."""
        input_data = {
            "order_context": {"customer_id": "cust_123", "total": 99.99},
            "base_instruction": "Supervise the order",
            "available_actions": ["message_customer"],
            "current_event": {"event_type": "order_created", "payload": {}},
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "ORDER CONTEXT:" in prompt
        assert "customer_id" in prompt
        assert "cust_123" in prompt

    def test_build_prompt_includes_base_instruction(self):
        """Test that base instruction is included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "You are an order supervisor AI.",
            "available_actions": ["message_customer"],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "BASE INSTRUCTION:" in prompt
        assert "You are an order supervisor AI." in prompt

    def test_build_prompt_includes_available_actions(self):
        """Test that available actions are included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "available_actions": [
                "message_fulfillment_team",
                "message_payments_team",
                "message_customer",
            ],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "AVAILABLE ACTIONS:" in prompt
        assert "message_fulfillment_team" in prompt
        assert "message_payments_team" in prompt
        assert "message_customer" in prompt

    def test_build_prompt_includes_current_event(self):
        """Test that current event is included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "available_actions": [],
            "current_event": {
                "event_type": "payment_failed",
                "payload": {"reason": "insufficient_funds"},
            },
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "CURRENT EVENT:" in prompt
        assert "payment_failed" in prompt

    def test_build_prompt_includes_recent_events(self):
        """Test that recent events are included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "available_actions": [],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [
                {"event_type": "order_created", "payload": {}},
                {"event_type": "payment_confirmed", "payload": {"amount": 100}},
            ],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "RECENT EVENTS:" in prompt
        assert "order_created" in prompt
        assert "payment_confirmed" in prompt

    def test_build_prompt_includes_memory_summary(self):
        """Test that memory summary is included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "available_actions": [],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [],
            "memory_summary": "Customer is VIP. Previous order had issues.",
        }

        prompt = build_prompt(input_data)

        assert "CURRENT MEMORY:" in prompt
        assert "Customer is VIP" in prompt

    def test_build_prompt_includes_json_schema(self):
        """Test that JSON schema is included in prompt."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "available_actions": [],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert '"reasoning"' in prompt
        assert '"actions"' in prompt
        assert '"memory_update"' in prompt
        assert '"sleep_until"' in prompt
        assert '"recommend_completion"' in prompt

    def test_build_prompt_includes_extra_instructions(self):
        """Test that extra instructions are included when present."""
        input_data = {
            "order_context": {},
            "base_instruction": "Test",
            "extra_instructions": "Check if customer is VIP before processing.",
            "available_actions": [],
            "current_event": {"event_type": "test", "payload": {}},
            "recent_events": [],
            "memory_summary": "",
        }

        prompt = build_prompt(input_data)

        assert "EXTRA INSTRUCTIONS:" in prompt
        assert "Check if customer is VIP" in prompt
