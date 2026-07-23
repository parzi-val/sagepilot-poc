from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import Supervisor, Run, Event, Activity
from app.schemas import (
    RunCreate, RunResponse, RunDetailResponse,
    EventCreate, EventResponse
)
from app.temporal_client import (
    start_workflow,
    send_event_signal,
    send_instructions_signal,
    send_interrupt_signal,
    send_resume_signal,
    send_terminate_signal,
)

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.post("", response_model=RunResponse)
async def create_run(
    data: RunCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new run and start the Temporal workflow."""
    # Get supervisor
    supervisor = await db.get(Supervisor, data.supervisor_id)
    if not supervisor:
        raise HTTPException(status_code=404, detail="Supervisor not found")

    # Create run record
    run = Run(
        supervisor_id=data.supervisor_id,
        order_id=data.order_id,
        order_context=data.order_context,
        status="pending"
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # Start Temporal workflow
    try:
        workflow_id = await start_workflow(
            run_id=str(run.id),
            supervisor=supervisor,
            order_id=data.order_id,
            order_context=data.order_context,
        )
        run.status = "active"
        run.workflow_id = workflow_id
        await db.commit()
        await db.refresh(run)
    except Exception as e:
        run.status = "error"
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to start workflow: {str(e)}")

    return run


@router.get("", response_model=List[RunResponse])
async def list_runs(
    status: str = None,
    db: AsyncSession = Depends(get_db)
):
    """List all runs, optionally filtered by status."""
    query = select(Run).order_by(Run.created_at.desc())
    if status:
        query = query.where(Run.status == status)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{run_id}", response_model=RunDetailResponse)
async def get_run(
    run_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get run details with timeline and activities."""
    query = (
        select(Run)
        .where(Run.id == run_id)
        .options(
            selectinload(Run.events),
            selectinload(Run.activities)
        )
    )
    result = await db.execute(query)
    run = result.scalar_one_or_none()

    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    return run


@router.post("/{run_id}/events", response_model=EventResponse)
async def inject_event(
    run_id: UUID,
    data: EventCreate,
    db: AsyncSession = Depends(get_db)
):
    """Inject an event into a running workflow."""
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status not in ["pending", "active"]:
        raise HTTPException(status_code=400, detail="Run is not active")

    # Create event record
    event = Event(
        run_id=run_id,
        event_type=data.event_type,
        payload=data.payload,
        source=data.source.value
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)

    # Send signal to Temporal workflow
    try:
        await send_event_signal(
            run_id=str(run_id),
            event={
                "event_type": data.event_type,
                "payload": data.payload,
                "source": data.source.value,
            }
        )
    except Exception as e:
        # Log but don't fail - event is persisted
        print(f"Failed to send signal: {e}")

    return event


@router.post("/{run_id}/instructions")
async def add_instructions(
    run_id: UUID,
    instructions: str,
    db: AsyncSession = Depends(get_db)
):
    """Add extra instructions to a running workflow."""
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status not in ["pending", "active"]:
        raise HTTPException(status_code=400, detail="Run is not active")

    run.extra_instructions = instructions
    await db.commit()

    # Send signal to Temporal workflow
    try:
        await send_instructions_signal(str(run_id), instructions)
    except Exception as e:
        print(f"Failed to send signal: {e}")

    return {"status": "instructions_added"}


@router.post("/{run_id}/interrupt")
async def interrupt_run(
    run_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Interrupt/pause a running workflow."""
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status != "active":
        raise HTTPException(status_code=400, detail="Run is not active")

    run.is_interrupted = True
    await db.commit()

    # Send signal to Temporal workflow
    try:
        await send_interrupt_signal(str(run_id))
    except Exception as e:
        print(f"Failed to send signal: {e}")

    return {"status": "interrupted"}


@router.post("/{run_id}/resume")
async def resume_run(
    run_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Resume an interrupted workflow."""
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if not run.is_interrupted:
        raise HTTPException(status_code=400, detail="Run is not interrupted")

    run.is_interrupted = False
    await db.commit()

    # Send signal to Temporal workflow
    try:
        await send_resume_signal(str(run_id))
    except Exception as e:
        print(f"Failed to send signal: {e}")

    return {"status": "resumed"}


@router.post("/{run_id}/terminate")
async def terminate_run(
    run_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Terminate a running workflow."""
    run = await db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    if run.status not in ["pending", "active"]:
        raise HTTPException(status_code=400, detail="Run is not active")

    run.status = "terminated"
    await db.commit()

    # Send signal to Temporal workflow
    try:
        await send_terminate_signal(str(run_id))
    except Exception as e:
        print(f"Failed to send signal: {e}")

    return {"status": "terminated"}
