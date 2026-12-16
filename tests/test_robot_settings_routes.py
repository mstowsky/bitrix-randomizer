"""Tests for CRM robot settings API endpoints."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_portal
from app.database.database import get_db
from app.main import app


@pytest.fixture
def client():
    """Create a test client without a real database connection."""
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_portal] = lambda: MagicMock()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_list_deal_fields_returns_editable_standard_and_all_custom_fields(
    client,
    monkeypatch,
):
    """Return editable standard fields and all custom fields."""
    service = MagicMock()

    service.list_deal_fields = AsyncMock(
        return_value=[
            {
                "name": "title",
                "title": "Название",
                "type": "string",
                "editable": True,
            },
            {
                "name": "id",
                "title": "ID",
                "type": "int",
                "editable": False,
            },
            {
                "name": "assignedById",
                "title": "Ответственный",
                "type": "user",
                "editable": True,
            },
        ],
    )

    service.list_deal_custom_fields = AsyncMock(
        return_value=[
            {
                "id": 101,
                "name": "UF_CRM_123456",
                "userTypeId": "string",
                "editFormLabel": "Номер договора",
            },
            {
                "id": 102,
                "name": "UF_CRM_654321",
                "userTypeId": "integer",
                "editFormLabel": "Количество",
            },
        ],
    )

    monkeypatch.setattr(
        "app.api.routes.robot_settings.Bitrix24RobotService",
        lambda db: service,
    )

    response = client.get("/api/robot-settings/deal-fields")

    assert response.status_code == 200

    fields = response.json()
    by_name = {field["name"]: field for field in fields}

    assert len(fields) == 4

    assert "id" not in by_name

    assert by_name["title"] == {
        "name": "title",
        "label": "Название",
        "type": "string",
        "is_custom": False,
    }

    assert by_name["assignedById"]["is_custom"] is False

    assert by_name["UF_CRM_123456"] == {
        "name": "UF_CRM_123456",
        "label": "Номер договора",
        "type": "string",
        "is_custom": True,
    }

    assert by_name["UF_CRM_654321"]["is_custom"] is True

    service.list_deal_fields.assert_awaited_once()
    service.list_deal_custom_fields.assert_awaited_once()


def test_list_deal_fields_returns_empty_list_when_no_fields(
    client,
    monkeypatch,
):
    """Return an empty list when the portal has no available deal fields."""
    service = MagicMock()
    service.list_deal_fields = AsyncMock(return_value=[])
    service.list_deal_custom_fields = AsyncMock(return_value=[])

    monkeypatch.setattr(
        "app.api.routes.robot_settings.Bitrix24RobotService",
        lambda db: service,
    )

    response = client.get("/api/robot-settings/deal-fields")

    assert response.status_code == 200
    assert response.json() == []
