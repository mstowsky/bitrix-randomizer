"""Tests for the generator repository."""

from unittest.mock import MagicMock
from uuid import uuid4

from sqlalchemy.dialects import postgresql

from app.database.models import Generator
from app.database.repositories.generator_repository import GeneratorRepository


def compile_query(statement: object) -> str:
    """Compile a SQLAlchemy statement using the PostgreSQL dialect."""
    return str(statement.compile(dialect=postgresql.dialect()))


def test_list_by_portal_filters_by_portal_and_deletion_status() -> None:
    """Only non-deleted generators belonging to the requested portal are selected."""
    db = MagicMock()
    repository = GeneratorRepository(db)
    portal_id = uuid4()

    db.scalars.return_value.all.return_value = []

    result = repository.list_by_portal(portal_id)

    assert result == []

    statement = db.scalars.call_args.args[0]
    sql = compile_query(statement)

    assert "generators.portal_id =" in sql
    assert "generators.is_deleted IS false" in sql


def test_get_by_id_filters_by_generator_and_portal() -> None:
    """A generator lookup must include both generator_id and portal_id."""
    db = MagicMock()
    repository = GeneratorRepository(db)

    portal_id = uuid4()
    generator_id = uuid4()

    repository.get_by_id(portal_id, generator_id)

    statement = db.scalar.call_args.args[0]
    sql = compile_query(statement)

    assert "generators.id =" in sql
    assert "generators.portal_id =" in sql
    assert "generators.is_deleted IS false" in sql


def test_get_by_id_returns_none_for_unknown_generator() -> None:
    """An unknown or inaccessible generator returns None."""
    db = MagicMock()
    db.scalar.return_value = None

    repository = GeneratorRepository(db)

    result = repository.get_by_id(uuid4(), uuid4())

    assert result is None


def test_create_adds_and_flushes_generator() -> None:
    """Creating a generator adds it to the session and flushes it."""
    db = MagicMock()
    repository = GeneratorRepository(db)

    generator = Generator(
        portal_id=uuid4(),
        name="Numbers",
        type="number",
        config={"min_value": 1, "max_value": 100},
    )

    result = repository.create(generator)

    assert result is generator
    db.add.assert_called_once_with(generator)
    db.flush.assert_called_once()


def test_update_does_not_modify_generator_from_another_portal() -> None:
    """Updating a generator from another portal does nothing."""
    db = MagicMock()
    db.scalar.return_value = None

    repository = GeneratorRepository(db)

    result = repository.update(
        uuid4(),
        uuid4(),
        name="Changed",
    )

    assert result is None
    db.flush.assert_not_called()


def test_soft_delete_does_not_delete_generator_from_another_portal() -> None:
    """A generator belonging to another portal cannot be soft-deleted."""
    db = MagicMock()
    db.scalar.return_value = None

    repository = GeneratorRepository(db)

    result = repository.soft_delete(uuid4(), uuid4())

    assert result is None
    db.delete.assert_not_called()
    db.flush.assert_not_called()


def test_soft_delete_marks_generator_as_deleted() -> None:
    """Soft deletion changes the flag without deleting the database row."""
    db = MagicMock()
    repository = GeneratorRepository(db)

    generator = Generator(
        portal_id=uuid4(),
        name="Numbers",
        type="number",
        config={"min_value": 1, "max_value": 100},
    )

    repository.get_by_id = MagicMock(return_value=generator)

    result = repository.soft_delete(generator.portal_id, uuid4())

    assert result is generator
    assert generator.is_deleted is True
    db.delete.assert_not_called()
    db.flush.assert_called_once()
