from typing import Optional
import json

from litellm import acompletion

from app.config import get_settings
from app.schemas import AgentDecision

settings = get_settings()


async def get_llm_response(prompt: str, llm_config: dict) -> str:
    """Get response from LLM via LiteLLM."""
    model = llm_config.get("model", settings.llm_model)

    response = await acompletion(
        model=f"openai/{model}",
        messages=[{"role": "user", "content": prompt}],
        api_base=settings.llm_base_url,
        api_key=settings.llm_api_key,
        response_format={"type": "json_object"},
        temperature=llm_config.get("temperature", 0.7),
    )

    return response.choices[0].message.content


def extract_json(text: str) -> str:
    """Extract a JSON object from an LLM response.

    Models often wrap JSON in Markdown code fences (```json ... ```) or add
    surrounding prose even when asked for pure JSON, so we strip fences and
    fall back to the outermost {...} span before parsing.
    """
    s = text.strip()

    # Strip a leading ```json / ``` fence and its trailing ```
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s[3:]
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
        s = s.strip()

    # Fall back to the outermost JSON object span
    if not s.startswith("{"):
        start = s.find("{")
        end = s.rfind("}")
        if start != -1 and end != -1 and end > start:
            s = s[start:end + 1]

    return s


def build_prompt(input: dict) -> str:
    """Build the agent prompt with sandwich technique."""
    order_context = input.get("order_context", {})
    base_instruction = input.get("base_instruction", "")
    extra_instructions = input.get("extra_instructions", "")
    memory_summary = input.get("memory_summary", "")
    current_event = input.get("current_event", {})
    recent_events = input.get("recent_events", [])
    available_actions = input.get("available_actions", [])

    recent_events_str = ""
    if recent_events:
        recent_events_str = "\n".join([
            f"- {e.get('event_type', 'unknown')}: {e.get('payload', {})}"
            for e in recent_events
        ])

    current_event_str = f"{current_event.get('event_type', 'unknown')}: {current_event.get('payload', {})}"

    actions_str = "\n".join([f"- {a}" for a in available_actions])

    prompt = f"""You are an order supervisor AI. You oversee orders from creation to completion.

You MUST respond with valid JSON matching this exact schema:
{{
  "reasoning": "string - your analysis",
  "actions": [{{"action_type": "string", "content": "string"}}],
  "memory_update": "string or null",
  "sleep_until": "ISO 8601 timestamp or null",
  "recommend_completion": "boolean"
}}

Respond ONLY with valid JSON. No other text.

---

ORDER CONTEXT:
{json.dumps(order_context, indent=2)}

EXTRA INSTRUCTIONS:
{extra_instructions or "None"}

CURRENT MEMORY:
{memory_summary or "No memory yet."}

RECENT EVENTS:
{recent_events_str or "None"}

CURRENT EVENT:
{current_event_str}

---

BASE INSTRUCTION:
{base_instruction}

AVAILABLE ACTIONS:
{actions_str}

Analyze the current event and decide:
1. Whether any action is needed now
2. Whether to update your memory
3. When to wake up next (if sleeping)
4. Whether to recommend workflow completion

---

Remember: Respond ONLY with valid JSON matching the schema above."""

    return prompt
