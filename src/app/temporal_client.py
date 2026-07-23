from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from app.config import get_settings
from app.schemas import WorkflowInput

settings = get_settings()

_client: Client | None = None


async def get_temporal_client() -> Client:
    """Get or create Temporal client."""
    global _client
    if _client is None:
        _client = await Client.connect(
            settings.temporal_host,
            namespace=settings.temporal_namespace,
            data_converter=pydantic_data_converter,
        )
    return _client


async def start_workflow(run_id: str, supervisor, order_id: str, order_context: dict) -> str:
    """Start a new OrderSupervisorWorkflow."""
    client = await get_temporal_client()

    input = WorkflowInput(
        run_id=run_id,
        supervisor_id=str(supervisor.id),
        order_id=order_id,
        order_context=order_context,
        base_instruction=supervisor.base_instruction,
        available_actions=supervisor.available_actions,
        terminal_events=supervisor.terminal_events,
        max_age_hours=supervisor.max_age_hours,
        llm_config=supervisor.llm_config,
        wake_strategy_config=supervisor.wake_strategy,
    )

    handle = await client.start_workflow(
        "OrderSupervisorWorkflow",
        input,
        id=f"order-supervisor-{run_id}",
        task_queue=settings.temporal_task_queue,
    )

    return handle.id


async def send_event_signal(run_id: str, event: dict):
    """Send an event signal to a running workflow."""
    client = await get_temporal_client()
    workflow_id = f"order-supervisor-{run_id}"

    handle = client.get_workflow_handle(workflow_id)
    await handle.signal("handle_event", event)


async def send_instructions_signal(run_id: str, instructions: str):
    """Send instructions signal to a running workflow."""
    client = await get_temporal_client()
    workflow_id = f"order-supervisor-{run_id}"

    handle = client.get_workflow_handle(workflow_id)
    await handle.signal("add_instructions", instructions)


async def send_interrupt_signal(run_id: str):
    """Send interrupt signal to a running workflow."""
    client = await get_temporal_client()
    workflow_id = f"order-supervisor-{run_id}"

    handle = client.get_workflow_handle(workflow_id)
    await handle.signal("interrupt")


async def send_resume_signal(run_id: str):
    """Send resume signal to a running workflow."""
    client = await get_temporal_client()
    workflow_id = f"order-supervisor-{run_id}"

    handle = client.get_workflow_handle(workflow_id)
    await handle.signal("resume")


async def send_terminate_signal(run_id: str):
    """Send terminate signal to a running workflow."""
    client = await get_temporal_client()
    workflow_id = f"order-supervisor-{run_id}"

    handle = client.get_workflow_handle(workflow_id)
    await handle.signal("terminate")
