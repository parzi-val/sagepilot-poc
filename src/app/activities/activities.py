from datetime import datetime, timezone
from typing import Optional

from temporalio import activity
from sqlalchemy import select

from app.database import async_session
from app.models import Run, Event, Activity as ActivityModel
from app.schemas import AgentDecision, AgentAction, Event as EventSchema
from app.config import get_settings
from app.llm import get_llm_response, build_prompt, extract_json

settings = get_settings()


@activity.defn
async def run_agent(input: dict) -> AgentDecision:
    """Run agent inference. Pure function - no side effects."""
    activity.logger.info(f"[run_agent] Starting agent execution")
    activity.logger.info(f"[run_agent] Input keys: {list(input.keys())}")

    try:
        prompt = build_prompt(input)
        activity.logger.info(f"[run_agent] Prompt built, length: {len(prompt)}")

        activity.logger.info(f"[run_agent] Calling LLM...")
        response = await get_llm_response(prompt, input.get("llm_config", {}))
        activity.logger.info(f"[run_agent] LLM response received, length: {len(response)}")
        activity.logger.info(f"[run_agent] Response preview: {response[:200]}...")

        decision = AgentDecision.model_validate_json(extract_json(response))
        activity.logger.info(f"[run_agent] Decision parsed successfully: {decision.reasoning[:100]}...")

        return decision
    except Exception as e:
        activity.logger.error(f"[run_agent] FAILED: {type(e).__name__}: {e}")
        import traceback
        activity.logger.error(f"[run_agent] Traceback: {traceback.format_exc()}")
        raise


@activity.defn
async def execute_business_action(run_id: str, action: AgentAction) -> None:
    """Execute a business action and persist to DB."""
    async with async_session() as db:
        activity_record = ActivityModel(
            run_id=run_id,
            activity_type=action.action_type,
            content={"message": action.content},
            reasoning=action.reasoning if hasattr(action, "reasoning") else None,
        )
        db.add(activity_record)
        await db.commit()


@activity.defn
async def persist_event(run_id: str, event: dict) -> None:
    """Persist an event to the database."""
    async with async_session() as db:
        evt = Event(
            run_id=run_id,
            event_type=event["event_type"],
            source=event.get("source", "external"),
            payload=event.get("payload", {}),
        )
        db.add(evt)
        await db.commit()


@activity.defn
async def update_run_state(run_id: str, state: dict) -> None:
    """Update workflow metadata on run (batch update at checkpoints)."""
    async with async_session() as db:
        run = await db.get(Run, run_id)
        if run:
            for key, value in state.items():
                if key == "sleep_until" and value:
                    value = datetime.fromisoformat(value)
                if key == "last_agent_run" and value:
                    value = datetime.fromisoformat(value)
                setattr(run, key, value)
            await db.commit()


@activity.defn
async def complete_run(run_id: str, final_summary: str) -> None:
    """Mark run as completed with final summary."""
    async with async_session() as db:
        run = await db.get(Run, run_id)
        if run:
            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            run.final_summary = final_summary
            await db.commit()


@activity.defn
async def generate_summary(run_id: str, memory_summary: str) -> str:
    """Generate final summary at workflow completion."""
    prompt = f"""Based on this order supervision memory, generate a final summary with:
- Key actions taken
- Important learnings
- Recommendations for future orders

Memory:
{memory_summary}

Respond with a concise summary."""

    response = await get_llm_response(prompt, {})
    return response
