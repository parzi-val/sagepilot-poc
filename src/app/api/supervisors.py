from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import Supervisor
from app.schemas import SupervisorCreate, SupervisorUpdate, SupervisorResponse

router = APIRouter(prefix="/api/supervisors", tags=["supervisors"])


@router.post("", response_model=SupervisorResponse)
async def create_supervisor(
    data: SupervisorCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new supervisor template."""
    supervisor = Supervisor(**data.model_dump())
    db.add(supervisor)
    await db.commit()
    await db.refresh(supervisor)
    return supervisor


@router.get("", response_model=List[SupervisorResponse])
async def list_supervisors(
    db: AsyncSession = Depends(get_db)
):
    """List all supervisor templates."""
    result = await db.execute(select(Supervisor).order_by(Supervisor.created_at.desc()))
    return result.scalars().all()


@router.get("/{supervisor_id}", response_model=SupervisorResponse)
async def get_supervisor(
    supervisor_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a supervisor template by ID."""
    supervisor = await db.get(Supervisor, supervisor_id)
    if not supervisor:
        raise HTTPException(status_code=404, detail="Supervisor not found")
    return supervisor


@router.put("/{supervisor_id}", response_model=SupervisorResponse)
async def update_supervisor(
    supervisor_id: UUID,
    data: SupervisorUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update a supervisor template."""
    supervisor = await db.get(Supervisor, supervisor_id)
    if not supervisor:
        raise HTTPException(status_code=404, detail="Supervisor not found")

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(supervisor, key, value)

    await db.commit()
    await db.refresh(supervisor)
    return supervisor


@router.delete("/{supervisor_id}")
async def delete_supervisor(
    supervisor_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Delete a supervisor template."""
    supervisor = await db.get(Supervisor, supervisor_id)
    if not supervisor:
        raise HTTPException(status_code=404, detail="Supervisor not found")

    await db.delete(supervisor)
    await db.commit()
    return {"status": "deleted"}
