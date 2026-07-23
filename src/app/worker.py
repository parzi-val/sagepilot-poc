import asyncio
from temporalio.client import Client
from temporalio.worker import Worker
from temporalio.contrib.pydantic import pydantic_data_converter

from app.config import get_settings
from app.workflow import OrderSupervisorWorkflow
from app.activities import (
    run_agent,
    execute_business_action,
    persist_event,
    update_run_state,
    complete_run,
    generate_summary,
)

settings = get_settings()


async def main():
    # Connect to Temporal
    # The pydantic data converter is required because the workflow and activities
    # exchange pydantic models (WorkflowInput, AgentDecision, AgentAction). The
    # default converter cannot serialize pydantic v2 models. Both the worker and
    # the client that starts/signals workflows must use the same converter.
    client = await Client.connect(
        f"{settings.temporal_host}",
        namespace=settings.temporal_namespace,
        data_converter=pydantic_data_converter,
    )

    # Run worker
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[OrderSupervisorWorkflow],
        activities=[
            run_agent,
            execute_business_action,
            persist_event,
            update_run_state,
            complete_run,
            generate_summary,
        ],
    )

    print(f"Starting Temporal worker on task queue: {settings.temporal_task_queue}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
