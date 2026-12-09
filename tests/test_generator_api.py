"""Tests for generator management API endpoints."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_portal
from app.api.routes.generators import router
from app.database.database import get_db
from app.database.models import Generator


@pytest.fixture
def portal():
    """Provide a registered portal."""
    return SimpleNamespace(id=uuid4())


@pytest.fixture
def api_client(portal, monkeypatch):
    """Create an isolated API application with mocked dependencies."""
    test_app = FastAPI()
    test_app.include_router(router)

    test_app.dependency_overrides[get_current_portal] = lambda: portal
    test_app.dependency_overrides[get_db] = lambda: None

    service = MagicMock()

    monkeypatch.setattr(
        "app.api.routes.generators.GeneratorManagementService",
        lambda db: service,
    )

    with TestClient(test_app) as client:
        yield client, service

    test_app.dependency_overrides.clear()


@pytest.fixture
def number_generator(portal):
    """Provide a number generator belonging to the current portal."""
    now = datetime.now(UTC)

    return Generator(
        id=uuid4(),
        portal_id=portal.id,
        name="Numbers",
        type="number",
        config={"min_value": 1, "max_value": 100},
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )


def test_list_generators(api_client, portal, number_generator):
    """The API returns generators belonging to the current portal."""
    client, service = api_client
    service.list_generators.return_value = [number_generator]

    response = client.get("/api/generators")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(number_generator.id)
    assert response.json()[0]["name"] == "Numbers"

    service.list_generators.assert_called_once_with(portal.id)


def test_list_generators_returns_empty_list(api_client, portal):
    """The API returns an empty list when the portal has no generators."""
    client, service = api_client
    service.list_generators.return_value = []

    response = client.get("/api/generators")

    assert response.status_code == 200
    assert response.json() == []

    service.list_generators.assert_called_once_with(portal.id)


def test_get_generator(api_client, portal, number_generator):
    """The API returns a generator belonging to the current portal."""
    client, service = api_client
    service.get_generator.return_value = number_generator

    response = client.get(f"/api/generators/{number_generator.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(number_generator.id)
    assert response.json()["name"] == "Numbers"

    service.get_generator.assert_called_once_with(
        portal_id=portal.id,
        generator_id=number_generator.id,
    )


def test_get_generator_returns_404_for_unknown_generator(api_client):
    """The API returns 404 when a generator does not exist."""
    client, service = api_client
    service.get_generator.return_value = None

    response = client.get(f"/api/generators/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Generator not found."


def test_get_generator_returns_404_for_another_portal(api_client):
    """A generator belonging to another portal is not exposed."""
    client, service = api_client
    service.get_generator.return_value = None

    response = client.get(f"/api/generators/{uuid4()}")

    assert response.status_code == 404


def test_get_generator_rejects_invalid_uuid(api_client):
    """The API rejects an invalid generator identifier."""
    client, service = api_client

    response = client.get("/api/generators/not-a-uuid")

    assert response.status_code == 422
    service.get_generator.assert_not_called()


def test_preview_number_generator(api_client):
    """The API returns a generated number within the configured range."""
    client, service = api_client

    response = client.post(
        "/api/generators/preview",
        json={
            "type": "number",
            "config": {
                "min_value": -100,
                "max_value": 100,
            },
        },
    )

    assert response.status_code == 200

    result = response.json()["result"]

    assert isinstance(result, int)
    assert -100 <= result <= 100
    service.create_generator.assert_not_called()


def test_preview_text_generator(api_client):
    """The API returns a generated text value of the configured length."""
    client, service = api_client

    response = client.post(
        "/api/generators/preview",
        json={
            "type": "text",
            "config": {
                "length": 20,
                "use_russian": False,
                "use_english": True,
                "use_digits": True,
                "use_special_chars": False,
                "use_uppercase": True,
                "use_lowercase": True,
            },
        },
    )

    assert response.status_code == 200

    result = response.json()["result"]

    assert isinstance(result, str)
    assert len(result) == 20
    service.create_generator.assert_not_called()


def test_preview_rejects_mismatched_config(api_client):
    """The API rejects a configuration that does not match the type."""
    client, service = api_client

    response = client.post(
        "/api/generators/preview",
        json={
            "type": "number",
            "config": {
                "length": 20,
                "use_russian": False,
                "use_english": True,
                "use_digits": True,
                "use_special_chars": False,
                "use_uppercase": True,
                "use_lowercase": True,
            },
        },
    )

    assert response.status_code == 422
    service.create_generator.assert_not_called()


def test_preview_rejects_invalid_number_range(api_client):
    """The API rejects a number configuration with an invalid range."""
    client, service = api_client

    response = client.post(
        "/api/generators/preview",
        json={
            "type": "number",
            "config": {
                "min_value": 100,
                "max_value": 1,
            },
        },
    )

    assert response.status_code == 422
    service.create_generator.assert_not_called()


def test_preview_rejects_invalid_text_length(api_client):
    """The API rejects a text configuration with an invalid length."""
    client, service = api_client

    response = client.post(
        "/api/generators/preview",
        json={
            "type": "text",
            "config": {
                "length": 0,
                "use_russian": False,
                "use_english": True,
                "use_digits": True,
                "use_special_chars": False,
                "use_uppercase": True,
                "use_lowercase": True,
            },
        },
    )

    assert response.status_code == 422
    service.create_generator.assert_not_called()


def test_create_generator(api_client, portal):
    """The API creates a generator for the current portal."""
    client, service = api_client
    generator = MagicMock()
    generator.id = uuid4()
    generator.name = "Numbers"
    generator.type = "number"
    generator.config = {"min_value": 1, "max_value": 100}
    generator.is_deleted = False
    generator.created_at = datetime.now(UTC)
    generator.updated_at = generator.created_at
    service.create_generator.return_value = generator

    response = client.post(
        "/api/generators",
        json={
            "name": "Numbers",
            "type": "number",
            "config": {"min_value": 1, "max_value": 100},
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == str(generator.id)
    service.create_generator.assert_called_once()
    assert service.create_generator.call_args.kwargs["portal_id"] == portal.id


def test_update_generator(api_client, portal, number_generator):
    """The API updates a generator belonging to the current portal."""
    client, service = api_client
    service.update_generator.return_value = number_generator

    response = client.patch(
        f"/api/generators/{number_generator.id}",
        json={"name": "Updated numbers"},
    )

    assert response.status_code == 200
    service.update_generator.assert_called_once_with(
        portal_id=portal.id,
        generator_id=number_generator.id,
        data=service.update_generator.call_args.kwargs["data"],
    )


def test_update_generator_returns_404(api_client):
    """The API returns 404 when the generator cannot be found."""
    client, service = api_client
    service.update_generator.return_value = None

    response = client.patch(
        f"/api/generators/{uuid4()}",
        json={"name": "Updated numbers"},
    )

    assert response.status_code == 404


def test_copy_generator(api_client, portal, number_generator):
    """The API copies a generator belonging to the current portal."""
    client, service = api_client
    service.copy_generator.return_value = number_generator

    response = client.post(f"/api/generators/{number_generator.id}/copy")

    assert response.status_code == 201
    service.copy_generator.assert_called_once_with(
        portal_id=portal.id,
        generator_id=number_generator.id,
    )


def test_copy_generator_returns_404(api_client):
    """The API returns 404 when the generator cannot be found."""
    client, service = api_client
    service.copy_generator.return_value = None

    response = client.post(f"/api/generators/{uuid4()}/copy")

    assert response.status_code == 404


def test_delete_generator(api_client, portal):
    """The API deletes a generator belonging to the current portal."""
    client, service = api_client
    service.delete_generator.return_value = True
    generator_id = uuid4()

    response = client.delete(f"/api/generators/{generator_id}")

    assert response.status_code == 204
    service.delete_generator.assert_called_once_with(
        portal_id=portal.id,
        generator_id=generator_id,
    )


def test_delete_generator_returns_404(api_client):
    """The API returns 404 when the generator cannot be found."""
    client, service = api_client
    service.delete_generator.return_value = False

    response = client.delete(f"/api/generators/{uuid4()}")

    assert response.status_code == 404
