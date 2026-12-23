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
    """Return editable standard fields and all custom fields from one request."""
    service = MagicMock()

    service.list_deal_fields = AsyncMock(
        return_value=[
            # Стандартные поля.
            {
                "name": "title",
                "title": "Название",
                "type": "string",
                "editable": True,
                "multiple": False,
            },
            {
                "name": "id",
                "title": "ID",
                "type": "int",
                "editable": False,
                "multiple": False,
            },
            {
                "name": "assignedById",
                "title": "Ответственный",
                "type": "user",
                "editable": True,
                "multiple": False,
            },
            # Пользовательские поля.
            {
                "name": "UF_CRM_123456",
                "title": "Номер договора",
                "type": "string",
                "editable": True,
                "multiple": False,
            },
            {
                "name": "UF_CRM_654321",
                "title": "Количество",
                "type": "integer",
                "editable": True,
                "multiple": True,
            },
            {
                "name": "UF_CRM_123456_data",
                "title": "Номер договора",
                "type": "object",
                "editable": True,
                "multiple": False,
            },
            {
                "name": "UF_CRM_654321_data",
                "title": "Количество",
                "type": "object",
                "editable": True,
                "multiple": True,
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

    # Должны вернуться все редактируемые стандартные и пользовательские поля.
    assert len(fields) == 4

    # Парные служебные поля REST 3.0 не должны попадать в список.
    assert "UF_CRM_123456_data" not in by_name
    assert "UF_CRM_654321_data" not in by_name

    # Нередактируемое стандартное поле исключено.
    assert "id" not in by_name

    # Проверяем стандартное поле.
    assert by_name["title"] == {
        "name": "title",
        "label": "Название",
        "type": "string",
        "is_custom": False,
    }

    assert by_name["assignedById"] == {
        "name": "assignedById",
        "label": "Ответственный",
        "type": "user",
        "is_custom": False,
    }

    # Проверяем пользовательские поля.
    assert by_name["UF_CRM_123456"] == {
        "name": "UF_CRM_123456",
        "label": "Номер договора",
        "type": "string",
        "is_custom": True,
    }

    assert by_name["UF_CRM_654321"] == {
        "name": "UF_CRM_654321",
        "label": "Количество",
        "type": "integer",
        "is_custom": True,
    }

    # Проверяем, что для получения всех полей выполняется только один запрос.
    service.list_deal_fields.assert_awaited_once()


def test_list_deal_fields_returns_empty_list_when_no_fields(
    client,
    monkeypatch,
):
    """Return an empty list when the portal has no available deal fields."""
    service = MagicMock()
    service.list_deal_fields = AsyncMock(return_value=[])

    monkeypatch.setattr(
        "app.api.routes.robot_settings.Bitrix24RobotService",
        lambda db: service,
    )

    response = client.get("/api/robot-settings/deal-fields")

    assert response.status_code == 200
    assert response.json() == []

    service.list_deal_fields.assert_awaited_once()
