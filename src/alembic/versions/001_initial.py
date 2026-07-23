"""Initial migration

Revision ID: 001
Revises:
Create Date: 2026-07-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Supervisors table
    op.create_table(
        'supervisors',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.Text, nullable=False),
        sa.Column('base_instruction', sa.Text, nullable=False),
        sa.Column('available_actions', postgresql.JSONB, nullable=False),
        sa.Column('terminal_events', postgresql.JSONB, nullable=False),
        sa.Column('wake_strategy', postgresql.JSONB, server_default='{}'),
        sa.Column('llm_config', postgresql.JSONB, server_default='{}'),
        sa.Column('max_age_hours', sa.Integer, server_default='72'),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
    )

    # Runs table
    op.create_table(
        'runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('supervisor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('supervisors.id'), nullable=False),
        sa.Column('order_id', sa.Text, nullable=False),
        sa.Column('order_context', postgresql.JSONB, nullable=False),
        sa.Column('extra_instructions', sa.Text, nullable=True),
        sa.Column('status', sa.Text, nullable=False, server_default='pending'),
        sa.Column('is_interrupted', sa.Boolean, server_default='false'),
        sa.Column('sleep_until', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('last_agent_run', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('memory_summary', sa.Text, server_default=''),
        sa.Column('workflow_id', sa.Text, nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
        sa.Column('completed_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('final_summary', sa.Text, nullable=True),
    )

    # Events table
    op.create_table(
        'events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_type', sa.Text, nullable=False),
        sa.Column('payload', postgresql.JSONB, server_default='{}'),
        sa.Column('source', sa.Text, server_default='external'),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
    )

    # Activities table
    op.create_table(
        'activities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('runs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('activity_type', sa.Text, nullable=False),
        sa.Column('content', postgresql.JSONB, server_default='{}'),
        sa.Column('reasoning', sa.Text, nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
    )

    # Indexes
    op.create_index('idx_runs_supervisor', 'runs', ['supervisor_id'])
    op.create_index('idx_runs_status', 'runs', ['status'])
    op.create_index('idx_events_run', 'events', ['run_id'])
    op.create_index('idx_activities_run', 'activities', ['run_id'])


def downgrade() -> None:
    op.drop_index('idx_activities_run', 'activities')
    op.drop_index('idx_events_run', 'events')
    op.drop_index('idx_runs_status', 'runs')
    op.drop_index('idx_runs_supervisor', 'runs')
    op.drop_table('activities')
    op.drop_table('events')
    op.drop_table('runs')
    op.drop_table('supervisors')
