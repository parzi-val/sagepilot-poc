from sqlalchemy import Column, String, Text, Boolean, Integer, ForeignKey, TIMESTAMP, Enum as SQLEnum, JSON
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum

from app.database import Base


class EventSource(enum.Enum):
    EXTERNAL = "external"
    TIMER = "timer"
    SYSTEM = "system"
    INSTRUCTION = "instruction"


class Supervisor(Base):
    __tablename__ = "supervisors"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    base_instruction = Column(Text, nullable=False)
    available_actions = Column(JSON, nullable=False)
    terminal_events = Column(JSON, nullable=False)
    wake_strategy = Column(JSON, default=dict)
    llm_config = Column(JSON, default=dict)
    max_age_hours = Column(Integer, default=72)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    runs = relationship("Run", back_populates="supervisor")


class Run(Base):
    __tablename__ = "runs"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id = Column(PG_UUID(as_uuid=True), ForeignKey("supervisors.id"), nullable=False)
    order_id = Column(Text, nullable=False)
    order_context = Column(JSON, nullable=False)
    extra_instructions = Column(Text, nullable=True)

    # Workflow metadata
    status = Column(Text, nullable=False, default="pending")
    is_interrupted = Column(Boolean, default=False)
    sleep_until = Column(TIMESTAMP(timezone=True), nullable=True)
    last_agent_run = Column(TIMESTAMP(timezone=True), nullable=True)

    # Memory
    memory_summary = Column(Text, default="")

    # Temporal metadata
    workflow_id = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    completed_at = Column(TIMESTAMP(timezone=True), nullable=True)
    final_summary = Column(Text, nullable=True)

    # Relationships
    supervisor = relationship("Supervisor", back_populates="runs")
    events = relationship("Event", back_populates="run", cascade="all, delete-orphan")
    activities = relationship("Activity", back_populates="run", cascade="all, delete-orphan")


class Event(Base):
    __tablename__ = "events"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(PG_UUID(as_uuid=True), ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    event_type = Column(Text, nullable=False)
    payload = Column(JSON, default=dict)
    source = Column(Text, default="external")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    run = relationship("Run", back_populates="events")


class Activity(Base):
    __tablename__ = "activities"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(PG_UUID(as_uuid=True), ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    activity_type = Column(Text, nullable=False)
    content = Column(JSON, default=dict)
    reasoning = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    run = relationship("Run", back_populates="activities")
