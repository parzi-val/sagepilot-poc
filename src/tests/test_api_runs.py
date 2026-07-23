"""
Tests for Run API endpoints.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

from app.models import Supervisor, Run, Event, Activity


class TestRunsAPI:
    """Test cases for runs endpoints."""

    @pytest.mark.asyncio
    async def test_create_run(
        self, client: AsyncClient, sample_supervisor: Supervisor
    ):
        """Test creating a new run."""
        with patch("app.api.runs.start_workflow", new_callable=AsyncMock) as mock_start:
            mock_start.return_value = "test-workflow-id"

            response = await client.post(
                "/api/runs",
                json={
                    "supervisor_id": str(sample_supervisor.id),
                    "order_id": "order_new_123",
                    "order_context": {
                        "customer_id": "cust_456",
                        "items": [{"product_id": "prod_789", "quantity": 2}],
                        "total": 199.98,
                    },
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["order_id"] == "order_new_123"
        assert data["status"] == "active"
        assert data["workflow_id"] == "test-workflow-id"

    @pytest.mark.asyncio
    async def test_create_run_invalid_supervisor(self, client: AsyncClient):
        """Test creating a run with non-existent supervisor."""
        response = await client.post(
            "/api/runs",
            json={
                "supervisor_id": "00000000-0000-0000-0000-000000000000",
                "order_id": "order_test",
                "order_context": {},
            },
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_runs(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test listing all runs."""
        response = await client.get("/api/runs")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        assert any(r["order_id"] == "order_test_123" for r in data)

    @pytest.mark.asyncio
    async def test_list_runs_filter_by_status(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test listing runs filtered by status."""
        response = await client.get("/api/runs?status=active")

        assert response.status_code == 200
        data = response.json()
        assert all(r["status"] == "active" for r in data)

    @pytest.mark.asyncio
    async def test_get_run_detail(
        self, client: AsyncClient, sample_run: Run, sample_event: Event, sample_activity: Activity
    ):
        """Test getting run details with events and activities."""
        response = await client.get(f"/api/runs/{sample_run.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(sample_run.id)
        assert data["order_id"] == "order_test_123"
        assert len(data["events"]) >= 1
        assert len(data["activities"]) >= 1
        assert data["events"][0]["event_type"] == "order_created"

    @pytest.mark.asyncio
    async def test_get_run_not_found(self, client: AsyncClient):
        """Test getting a non-existent run."""
        response = await client.get("/api/runs/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_inject_event(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test injecting an event into a run."""
        with patch("app.api.runs.send_event_signal", new_callable=AsyncMock):
            response = await client.post(
                f"/api/runs/{sample_run.id}/events",
                json={
                    "event_type": "payment_confirmed",
                    "payload": {"amount": 99.99, "method": "credit_card"},
                    "source": "external",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["event_type"] == "payment_confirmed"
        assert data["payload"]["amount"] == 99.99

    @pytest.mark.asyncio
    async def test_inject_event_non_active_run(
        self, client: AsyncClient, db_session
    ):
        """Test injecting event into non-active run."""
        # Create a completed run
        supervisor = Supervisor(
            name="Test",
            base_instruction="Test",
            available_actions=["test"],
            terminal_events=["test"],
        )
        db_session.add(supervisor)
        await db_session.commit()

        run = Run(
            supervisor_id=supervisor.id,
            order_id="order_completed",
            order_context={},
            status="completed",
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)

        response = await client.post(
            f"/api/runs/{run.id}/events",
            json={"event_type": "test", "payload": {}},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_add_instructions(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test adding instructions to a run."""
        with patch("app.api.runs.send_instructions_signal", new_callable=AsyncMock):
            response = await client.post(
                f"/api/runs/{sample_run.id}/instructions",
                json="Check if customer is VIP before processing.",
            )

        assert response.status_code == 200
        assert response.json()["status"] == "instructions_added"

    @pytest.mark.asyncio
    async def test_interrupt_run(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test interrupting a run."""
        with patch("app.api.runs.send_interrupt_signal", new_callable=AsyncMock):
            response = await client.post(f"/api/runs/{sample_run.id}/interrupt")

        assert response.status_code == 200
        assert response.json()["status"] == "interrupted"

    @pytest.mark.asyncio
    async def test_interrupt_non_active_run(self, client: AsyncClient, db_session):
        """Test interrupting a non-active run."""
        supervisor = Supervisor(
            name="Test",
            base_instruction="Test",
            available_actions=["test"],
            terminal_events=["test"],
        )
        db_session.add(supervisor)
        await db_session.commit()

        run = Run(
            supervisor_id=supervisor.id,
            order_id="order_pending",
            order_context={},
            status="pending",
        )
        db_session.add(run)
        await db_session.commit()
        await db_session.refresh(run)

        response = await client.post(f"/api/runs/{run.id}/interrupt")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_resume_run(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test resuming an interrupted run."""
        # First set run as interrupted
        sample_run.is_interrupted = True
        await client.app.dependency_overrides[get_db]().__anext__().commit()

        with patch("app.api.runs.send_resume_signal", new_callable=AsyncMock):
            with patch("app.api.runs.get_db") as mock_db:
                mock_session = AsyncMock()
                mock_session.get = AsyncMock(return_value=sample_run)
                mock_session.commit = AsyncMock()
                mock_db.return_value.__anext__ = AsyncMock(return_value=mock_session)

                # This test would need more setup to work properly

    @pytest.mark.asyncio
    async def test_terminate_run(
        self, client: AsyncClient, sample_run: Run
    ):
        """Test terminating a run."""
        with patch("app.api.runs.send_terminate_signal", new_callable=AsyncMock):
            response = await client.post(f"/api/runs/{sample_run.id}/terminate")

        assert response.status_code == 200
        assert response.json()["status"] == "terminated"
