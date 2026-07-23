from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from uuid import UUID
import enum


class EventSource(str, enum.Enum):
    EXTERNAL = "external"
    TIMER = "timer"
    SYSTEM = "system"
    INSTRUCTION = "instruction"


# === Event Model for Workflow ===

class Event(BaseModel):
    """Event model used in workflow signal handling."""
    event_type: str
    payload: dict = Field(default_factory=dict)
    source: EventSource = EventSource.EXTERNAL
    timestamp: Optional[datetime] = None


# === Event Schemas ===

class EventBase(BaseModel):
    event_type: str
    payload: dict = Field(default_factory=dict)
    source: EventSource = EventSource.EXTERNAL


class EventCreate(EventBase):
    pass


class EventResponse(EventBase):
    id: UUID
    run_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# === Activity Schemas ===

class ActivityBase(BaseModel):
    activity_type: str
    content: dict = Field(default_factory=dict)
    reasoning: Optional[str] = None


class ActivityCreate(ActivityBase):
    pass


class ActivityResponse(ActivityBase):
    id: UUID
    run_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# === Supervisor Schemas ===

class SupervisorBase(BaseModel):
    name: str
    base_instruction: str
    available_actions: list[str]
    terminal_events: list[str]
    wake_strategy: dict = Field(default_factory=dict)
    llm_config: dict = Field(default_factory=dict)
    max_age_hours: int = 72


class SupervisorCreate(SupervisorBase):
    pass


class SupervisorUpdate(BaseModel):
    name: Optional[str] = None
    base_instruction: Optional[str] = None
    available_actions: Optional[list[str]] = None
    terminal_events: Optional[list[str]] = None
    wake_strategy: Optional[dict] = None
    llm_config: Optional[dict] = None
    max_age_hours: Optional[int] = None


class SupervisorResponse(SupervisorBase):
    id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


# === Run Schemas ===

class RunBase(BaseModel):
    supervisor_id: UUID
    order_id: str
    order_context: dict


class RunCreate(RunBase):
    pass


class RunUpdate(BaseModel):
    extra_instructions: Optional[str] = None


class RunResponse(RunBase):
    id: UUID
    extra_instructions: Optional[str] = None
    status: str
    is_interrupted: bool
    sleep_until: Optional[datetime] = None
    last_agent_run: Optional[datetime] = None
    memory_summary: str
    workflow_id: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    final_summary: Optional[str] = None

    class Config:
        from_attributes = True


class RunDetailResponse(RunResponse):
    events: list[EventResponse] = []
    activities: list[ActivityResponse] = []


# === Agent Schemas ===

class AgentAction(BaseModel):
    action_type: str = Field(..., description="One of the 5 business actions")
    content: str = Field(..., description="Message or note content")


class AgentDecision(BaseModel):
    reasoning: str = Field(..., description="Analysis of the situation")
    actions: list[AgentAction] = Field(default_factory=list)
    memory_update: Optional[str] = Field(None, description="Updated memory summary")
    sleep_until: Optional[datetime] = Field(None, description="When to wake up next")
    recommend_completion: bool = Field(False, description="Recommend ending workflow")


# === Workflow Input/Output ===

class WorkflowInput(BaseModel):
    run_id: str
    supervisor_id: str
    order_id: str
    order_context: dict
    base_instruction: str
    available_actions: list[str]
    terminal_events: list[str]
    max_age_hours: int
    llm_config: dict
    wake_strategy_config: dict


class WorkflowOutput(BaseModel):
    final_summary: str
    completed_at: datetime
