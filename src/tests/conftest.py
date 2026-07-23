"""
Test configuration and fixtures.
"""
import asyncio
import os
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import Base, get_db
from app.main import create_app
from app.models import Supervisor, Run, Event, Activity


# Use SQLite in-memory database for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Set test environment
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["TEMPORAL_HOST"] = "localhost:7233"
os.environ["TEMPORAL_NAMESPACE"] = "default"
os.environ["TEMPORAL_TASK_QUEUE"] = "test-queue"
os.environ["LLM_BASE_URL"] = "http://localhost:8000/v1"
os.environ["LLM_API_KEY"] = "test-key"
os.environ["LLM_MODEL"] = "gpt-4"
os.environ["APP_ENV"] = "test"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def engine():
    """Create a test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create a test HTTP client."""
    app = create_app()

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def sample_supervisor(db_session: AsyncSession) -> Supervisor:
    """Create a sample supervisor for testing."""
    supervisor = Supervisor(
        name="Test Supervisor",
        base_instruction="You are a test supervisor.",
        available_actions=[
            "message_fulfillment_team",
            "message_payments_team",
            "create_internal_note",
        ],
        terminal_events=["delivered", "cancelled"],
        wake_strategy={},
        model_config={"model": "gpt-4"},
        max_age_hours=72,
    )
    db_session.add(supervisor)
    await db_session.commit()
    await db_session.refresh(supervisor)
    return supervisor


@pytest_asyncio.fixture
async def sample_run(db_session: AsyncSession, sample_supervisor: Supervisor) -> Run:
    """Create a sample run for testing."""
    run = Run(
        supervisor_id=sample_supervisor.id,
        order_id="order_test_123",
        order_context={
            "customer_id": "cust_123",
            "items": [{"product_id": "prod_456", "quantity": 1}],
            "total": 99.99,
        },
        status="active",
    )
    db_session.add(run)
    await db_session.commit()
    await db_session.refresh(run)
    return run


@pytest_asyncio.fixture
async def sample_event(db_session: AsyncSession, sample_run: Run) -> Event:
    """Create a sample event for testing."""
    event = Event(
        run_id=sample_run.id,
        event_type="order_created",
        payload={"source": "checkout"},
        source="external",
    )
    db_session.add(event)
    await db_session.commit()
    await db_session.refresh(event)
    return event


@pytest_asyncio.fixture
async def sample_activity(db_session: AsyncSession, sample_run: Run) -> Activity:
    """Create a sample activity for testing."""
    activity = Activity(
        run_id=sample_run.id,
        activity_type="message_fulfillment_team",
        content={"message": "Please process this order"},
        reasoning="New order needs fulfillment",
    )
    db_session.add(activity)
    await db_session.commit()
    await db_session.refresh(activity)
    return activity


# Mock temporal client
@pytest.fixture
def mock_temporal_client():
    """Mock Temporal client for testing."""
    with patch("app.temporal_client.get_temporal_client") as mock:
        client = AsyncMock()
        mock.return_value = client
        yield client


@pytest.fixture
def mock_workflow_handle():
    """Mock workflow handle for testing."""
    handle = AsyncMock()
    handle.id = "test-workflow-id"
    return handle
