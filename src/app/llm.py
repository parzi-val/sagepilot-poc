from typing import Optional
import json
import logging

from litellm import acompletion

from app.config import get_settings
from app.schemas import AgentDecision

settings = get_settings()
logger = logging.getLogger(__name__)


async def _completion(model: str, api_base: str, api_key: str, prompt: str, temperature: float) -> str:
    """Single OpenAI-compatible chat completion with a per-request timeout."""
    response = await acompletion(
        model=f"openai/{model}",
        messages=[{"role": "user", "content": prompt}],
        api_base=api_base,
        api_key=api_key,
        response_format={"type": "json_object"},
        temperature=temperature,
        timeout=settings.llm_request_timeout,
    )
    return response.choices[0].message.content


async def get_llm_response(prompt: str, llm_config: dict) -> str:
    """Get a response from the LLM, failing over to configured fallbacks.

    Tries the primary (omniroute) model first; if it errors or exceeds the
    per-request timeout, it falls back to each FALLBACK_LLM_MODELS entry (e.g.
    Groq) in order. The per-request timeout keeps the whole chain inside the
    activity's start_to_close budget.
    """
    temperature = llm_config.get("temperature", 0.7)
    primary_model = llm_config.get("model", settings.llm_model)

    # Ordered list of (label, model, base_url, api_key) to try.
    attempts = [("primary", primary_model, settings.llm_base_url, settings.llm_api_key)]
    if settings.fallback_llm_base_url and settings.fallback_llm_api_key:
        for m in settings.fallback_llm_model_list:
            attempts.append(("fallback", m, settings.fallback_llm_base_url, settings.fallback_llm_api_key))

    last_error: Optional[Exception] = None
    for label, model, api_base, api_key in attempts:
        try:
            return await _completion(model, api_base, api_key, prompt, temperature)
        except Exception as e:  # noqa: BLE001 - try the next provider on any failure
            last_error = e
            logger.warning(
                "LLM %s attempt failed (model=%s, base=%s): %s: %s",
                label, model, api_base, type(e).__name__, e,
            )

    raise RuntimeError(f"All LLM providers failed. Last error: {last_error}") from last_error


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
