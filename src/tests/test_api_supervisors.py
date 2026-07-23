"""
Tests for Supervisor API endpoints.
"""
import pytest
from httpx import AsyncClient

from app.models import Supervisor


class TestSupervisorsAPI:
    """Test cases for supervisor endpoints."""

    @pytest.mark.asyncio
    async def test_create_supervisor(self, client: AsyncClient):
        """Test creating a new supervisor."""
        response = await client.post(
            "/api/supervisors",
            json={
                "name": "New Supervisor",
                "base_instruction": "You are a helpful supervisor.",
                "available_actions": ["message_customer", "create_internal_note"],
                "terminal_events": ["delivered"],
                "max_age_hours": 48,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "New Supervisor"
        assert data["base_instruction"] == "You are a helpful supervisor."
        assert "message_customer" in data["available_actions"]
        assert data["max_age_hours"] == 48
        assert "id" in data

    @pytest.mark.asyncio
    async def test_list_supervisors(
        self, client: AsyncClient, sample_supervisor: Supervisor
    ):
        """Test listing all supervisors."""
        response = await client.get("/api/supervisors")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1
        assert any(s["name"] == "Test Supervisor" for s in data)

    @pytest.mark.asyncio
    async def test_get_supervisor(
        self, client: AsyncClient, sample_supervisor: Supervisor
    ):
        """Test getting a specific supervisor."""
        response = await client.get(f"/api/supervisors/{sample_supervisor.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(sample_supervisor.id)
        assert data["name"] == "Test Supervisor"

    @pytest.mark.asyncio
    async def test_get_supervisor_not_found(self, client: AsyncClient):
        """Test getting a non-existent supervisor."""
        response = await client.get("/api/supervisors/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_supervisor(
        self, client: AsyncClient, sample_supervisor: Supervisor
    ):
        """Test updating a supervisor."""
        response = await client.put(
            f"/api/supervisors/{sample_supervisor.id}",
            json={
                "name": "Updated Supervisor",
                "max_age_hours": 100,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Supervisor"
        assert data["max_age_hours"] == 100

    @pytest.mark.asyncio
    async def test_update_supervisor_not_found(self, client: AsyncClient):
        """Test updating a non-existent supervisor."""
        response = await client.put(
            "/api/supervisors/00000000-0000-0000-0000-000000000000",
            json={"name": "Updated"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_supervisor(
        self, client: AsyncClient, sample_supervisor: Supervisor
    ):
        """Test deleting a supervisor."""
        response = await client.delete(f"/api/supervisors/{sample_supervisor.id}")

        assert response.status_code == 200

        # Verify it's deleted
        response = await client.get(f"/api/supervisors/{sample_supervisor.id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_supervisor_not_found(self, client: AsyncClient):
        """Test deleting a non-existent supervisor."""
        response = await client.delete("/api/supervisors/00000000-0000-0000-0000-000000000000")

        assert response.status_code == 404
