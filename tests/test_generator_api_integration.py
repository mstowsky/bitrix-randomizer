"""Integration tests for generator API database isolation."""

from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_portal
from app.api.routes.generators import router
from app.database.base import Base
from app.database.database import get_db
from app.database.models import Generator, Portal


@compiles(JSONB, "sqlite")
def compile_jsonb_for_sqlite(type_, compiler, **kwargs):
    """Compile PostgreSQL JSONB columns as SQLite JSON in isolated tests."""
    return "JSON"


@pytest.fixture
def integration_api() -> Iterator[tuple[TestClient, sessionmaker, Portal, Portal, object]]:
    """Run the real generator API against an isolated in-memory database."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    portal_a = Portal(domain="portal-a.example.com", member_id="portal-a")
    portal_b = Portal(domain="portal-b.example.com", member_id="portal-b")

    with session_factory() as db:
        db.add_all([portal_a, portal_b])
        db.flush()

        generator_a = Generator(
            portal_id=portal_a.id,
            name="Portal A generator",
            type="number",
            config={"min_value": 1, "max_value": 100},
        )
        generator_b = Generator(
            portal_id=portal_b.id,
            name="Portal B generator",
            type="number",
            config={"min_value": 10, "max_value": 200},
        )
        db.add_all([generator_a, generator_b])
        db.commit()
        db.refresh(portal_a)
        db.refresh(portal_b)
        db.refresh(generator_a)
        db.refresh(generator_b)

    current_portal = {"value": portal_a}

    def override_current_portal() -> Portal:
        return current_portal["value"]

    def override_get_db():
        with session_factory() as db:
            yield db

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_portal] = override_current_portal
    app.dependency_overrides[get_db] = override_get_db

    def use_portal(portal: Portal) -> None:
        current_portal["value"] = portal

    with TestClient(app) as client:
        yield client, session_factory, portal_a, portal_b, use_portal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def read_generator(
    session_factory: sessionmaker,
    portal_id: UUID,
    generator_id: UUID,
) -> Generator | None:
    """Read a generator in a fresh database session."""
    with session_factory() as db:
        return db.scalar(
            select(Generator).where(
                Generator.id == generator_id,
                Generator.portal_id == portal_id,
            ),
        )


def get_seeded_generators(session_factory) -> tuple[Generator, Generator]:
    """Return the two generators created by the integration fixture."""
    with session_factory() as db:
        generators = db.scalars(
            select(Generator).order_by(Generator.name),
        ).all()

        portal_a_generator = next(
            generator for generator in generators if generator.name == "Portal A generator"
        )
        portal_b_generator = next(
            generator for generator in generators if generator.name == "Portal B generator"
        )

        return portal_a_generator, portal_b_generator


def test_api_isolates_generators_between_portals(integration_api) -> None:
    """A portal cannot read, change, copy, or delete another portal's generator."""
    client, session_factory, portal_a, portal_b, use_portal = integration_api
    generator_a, generator_b = get_seeded_generators(session_factory)

    response = client.get("/api/generators")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(generator_a.id)]

    response = client.get(f"/api/generators/{generator_b.id}")
    assert response.status_code == 404

    response = client.patch(
        f"/api/generators/{generator_b.id}",
        json={"name": "Compromised"},
    )
    assert response.status_code == 404

    response = client.post(f"/api/generators/{generator_b.id}/copy")
    assert response.status_code == 404

    response = client.delete(f"/api/generators/{generator_b.id}")
    assert response.status_code == 404

    unchanged_generator_b = read_generator(
        session_factory,
        portal_b.id,
        generator_b.id,
    )
    assert unchanged_generator_b is not None
    assert unchanged_generator_b.name == "Portal B generator"
    assert unchanged_generator_b.is_deleted is False

    with session_factory() as db:
        assert len(db.scalars(select(Generator)).all()) == 2

    use_portal(portal_b)
    response = client.get("/api/generators")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(generator_b.id)]

    response = client.get(f"/api/generators/{generator_b.id}")
    assert response.status_code == 200

    use_portal(portal_a)
    response = client.delete(f"/api/generators/{generator_a.id}")

    assert response.status_code == 204

    deleted_generator_a = read_generator(
        session_factory,
        portal_a.id,
        generator_a.id,
    )
    assert deleted_generator_a is not None
    assert deleted_generator_a.is_deleted is True

    response = client.get(f"/api/generators/{generator_a.id}")
    assert response.status_code == 404


def test_preview_does_not_create_or_modify_database_records(integration_api) -> None:
    """Number and text previews leave persisted generator records unchanged."""
    client, session_factory, _, _, _ = integration_api

    with session_factory() as db:
        before = [
            (item.id, item.portal_id, item.name, item.type, item.config, item.is_deleted)
            for item in db.scalars(select(Generator).order_by(Generator.name)).all()
        ]

    number_response = client.post(
        "/api/generators/preview",
        json={
            "type": "number",
            "config": {"min_value": -100, "max_value": 100},
        },
    )
    assert number_response.status_code == 200
    assert isinstance(number_response.json()["result"], int)

    text_response = client.post(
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
    assert text_response.status_code == 200
    assert isinstance(text_response.json()["result"], str)
    assert len(text_response.json()["result"]) == 20

    with session_factory() as db:
        after = [
            (item.id, item.portal_id, item.name, item.type, item.config, item.is_deleted)
            for item in db.scalars(select(Generator).order_by(Generator.name)).all()
        ]

    assert after == before


def test_generator_name_must_be_unique_within_portal(integration_api) -> None:
    """An active generator name cannot be reused within the same portal."""
    client, _, _, _, _ = integration_api

    response = client.post(
        "/api/generators",
        json={
            "name": "Portal A generator",
            "type": "number",
            "config": {"min_value": 1, "max_value": 100},
        },
    )

    assert response.status_code == 409


def test_generator_name_uniqueness_is_case_insensitive(integration_api) -> None:
    """Generator names differing only by case are considered duplicates."""
    client, _, _, _, _ = integration_api

    response = client.post(
        "/api/generators",
        json={
            "name": "PORTAL A GENERATOR",
            "type": "number",
            "config": {"min_value": 1, "max_value": 100},
        },
    )

    assert response.status_code == 409


def test_same_generator_name_is_allowed_in_different_portals(integration_api) -> None:
    """Different portals may use the same generator name."""
    client, _, _, portal_b, use_portal = integration_api

    use_portal(portal_b)

    response = client.post(
        "/api/generators",
        json={
            "name": "Portal A generator",
            "type": "number",
            "config": {"min_value": 1, "max_value": 100},
        },
    )

    assert response.status_code == 201


def test_deleted_generator_name_can_be_reused(integration_api) -> None:
    """A soft-deleted generator does not reserve its name."""
    client, session_factory, portal_a, _, _ = integration_api
    generator_a, _ = get_seeded_generators(session_factory)

    delete_response = client.delete(
        f"/api/generators/{generator_a.id}",
    )

    assert delete_response.status_code == 204

    create_response = client.post(
        "/api/generators",
        json={
            "name": "Portal A generator",
            "type": "number",
            "config": {"min_value": 1, "max_value": 100},
        },
    )

    assert create_response.status_code == 201
    assert create_response.json()["name"] == "Portal A generator"
    assert create_response.json()["id"] != str(generator_a.id)
