"""Tests for the generator management service."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from app.database.models import Generator
from app.schemas.generator import (
    GeneratorCreate,
    GeneratorUpdate,
    NumberConfig,
    TextConfig,
)
from app.services.generator_management_service import GeneratorManagementService


@pytest.fixture
def db() -> MagicMock:
    """Provide a mocked database session."""
    return MagicMock()


@pytest.fixture
def repository() -> MagicMock:
    """Provide a mocked generator repository."""
    return MagicMock()


@pytest.fixture
def service(db: MagicMock, repository: MagicMock) -> GeneratorManagementService:
    """Provide a service with a mocked repository."""
    with patch(
        "app.services.generator_management_service.GeneratorRepository",
        return_value=repository,
    ):
        result = GeneratorManagementService(db)

    repository.name_exists.return_value = False

    return result


@pytest.fixture
def number_generator() -> Generator:
    """Provide a number generator."""
    return Generator(
        portal_id=uuid4(),
        name="Numbers",
        type="number",
        config={"min_value": 1, "max_value": 100},
    )


def test_list_generators(
    service: GeneratorManagementService,
    repository: MagicMock,
) -> None:
    """The service returns generators belonging to the requested portal."""
    portal_id = uuid4()
    expected = [MagicMock(), MagicMock()]
    repository.list_by_portal.return_value = expected

    result = service.list_generators(portal_id)

    assert result == expected
    repository.list_by_portal.assert_called_once_with(portal_id)


def test_get_generator(
    service: GeneratorManagementService,
    repository: MagicMock,
    number_generator: Generator,
) -> None:
    """The service retrieves a generator using both identifiers."""
    portal_id = uuid4()
    generator_id = uuid4()
    repository.get_by_id.return_value = number_generator

    result = service.get_generator(portal_id, generator_id)

    assert result is number_generator
    repository.get_by_id.assert_called_once_with(portal_id, generator_id)


def test_get_generator_returns_none_for_another_portal(
    service: GeneratorManagementService,
    repository: MagicMock,
) -> None:
    """A generator belonging to another portal is not returned."""
    repository.get_by_id.return_value = None

    result = service.get_generator(uuid4(), uuid4())

    assert result is None


def test_create_number_generator(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A number generator is created with the correct portal and configuration."""
    portal_id = uuid4()

    data = GeneratorCreate(
        name="Numbers",
        type="number",
        config=NumberConfig(min_value=1, max_value=100),
    )

    result = service.create_generator(portal_id, data)

    assert result.portal_id == portal_id
    assert result.name == "Numbers"
    assert result.type == "number"
    assert result.config == {"min_value": 1, "max_value": 100}

    repository.create.assert_called_once_with(result)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)


def test_create_text_generator(
    service: GeneratorManagementService,
    repository: MagicMock,
) -> None:
    """A text generator stores all configuration options."""
    portal_id = uuid4()

    config = TextConfig(
        length=20,
        use_russian=True,
        use_english=False,
        use_digits=True,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
    )

    data = GeneratorCreate(
        name="Text",
        type="text",
        config=config,
    )

    result = service.create_generator(portal_id, data)

    assert result.type == "text"
    assert result.config == config.model_dump(mode="json")
    repository.create.assert_called_once_with(result)


def test_create_generator_rolls_back_on_error(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A failed generator creation rolls back the transaction."""
    repository.create.side_effect = RuntimeError("Database error")

    data = GeneratorCreate(
        name="Numbers",
        type="number",
        config=NumberConfig(min_value=1, max_value=100),
    )

    with pytest.raises(RuntimeError, match="Database error"):
        service.create_generator(uuid4(), data)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_update_generator_name(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
    number_generator: Generator,
) -> None:
    """The service updates a generator name."""
    portal_id = number_generator.portal_id
    generator_id = uuid4()

    repository.get_by_id.return_value = number_generator
    repository.update.return_value = number_generator

    result = service.update_generator(
        portal_id,
        generator_id,
        GeneratorUpdate(name="Updated name"),
    )

    assert result is number_generator

    repository.update.assert_called_once_with(
        portal_id,
        generator_id,
        name="Updated name",
        config=None,
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(number_generator)


def test_update_generator_configuration(
    service: GeneratorManagementService,
    repository: MagicMock,
    number_generator: Generator,
) -> None:
    """The service updates a configuration of the correct type."""
    portal_id = number_generator.portal_id
    generator_id = uuid4()

    repository.get_by_id.return_value = number_generator
    repository.update.return_value = number_generator

    config = NumberConfig(min_value=-10, max_value=50)

    result = service.update_generator(
        portal_id,
        generator_id,
        GeneratorUpdate(config=config),
    )

    assert result is number_generator

    repository.update.assert_called_once_with(
        portal_id,
        generator_id,
        name=None,
        config={"min_value": -10, "max_value": 50},
    )


def test_update_rejects_configuration_of_another_type(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
    number_generator: Generator,
) -> None:
    """A number generator cannot receive a text configuration."""
    repository.get_by_id.return_value = number_generator

    text_config = TextConfig(
        length=10,
        use_russian=True,
        use_english=False,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
    )

    with pytest.raises(ValueError, match="NumberConfig"):
        service.update_generator(
            number_generator.portal_id,
            uuid4(),
            GeneratorUpdate(config=text_config),
        )

    repository.update.assert_not_called()
    db.commit.assert_not_called()


def test_update_returns_none_for_another_portal(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A generator from another portal cannot be updated."""
    repository.get_by_id.return_value = None

    result = service.update_generator(
        uuid4(),
        uuid4(),
        GeneratorUpdate(name="Changed"),
    )

    assert result is None
    repository.update.assert_not_called()
    db.commit.assert_not_called()


def test_copy_generator(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
    number_generator: Generator,
) -> None:
    """Copying creates a new generator with an independent configuration."""
    portal_id = number_generator.portal_id
    generator_id = uuid4()

    repository.get_by_id.return_value = number_generator

    result = service.copy_generator(portal_id, generator_id)

    assert result is not None
    assert result is not number_generator
    assert result.portal_id == portal_id
    assert result.name == "Numbers (копия)"
    assert result.type == number_generator.type
    assert result.config == number_generator.config
    assert result.config is not number_generator.config

    repository.create.assert_called_once_with(result)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)


@pytest.mark.parametrize(
    "source_name",
    [
        "Numbers (копия)",
        "Numbers (копия 2)",
        "Numbers (копия 3)",
    ],
)
def test_copy_generator_uses_original_name(
    service: GeneratorManagementService,
    repository: MagicMock,
    number_generator: Generator,
    source_name: str,
) -> None:
    """Copying an existing copy uses the original generator name."""
    number_generator.name = source_name
    repository.get_by_id.return_value = number_generator

    # The first candidate already exists; the second one is available.
    repository.name_exists.side_effect = [True, False]

    result = service.copy_generator(
        number_generator.portal_id,
        uuid4(),
    )

    assert result is not None
    assert result.name == "Numbers (копия 2)"


def test_copy_generator_respects_name_limit(
    service: GeneratorManagementService,
    repository: MagicMock,
) -> None:
    """The copied generator name does not exceed 255 characters."""
    generator = Generator(
        portal_id=uuid4(),
        name="A" * 255,
        type="number",
        config={"min_value": 1, "max_value": 100},
    )
    repository.get_by_id.return_value = generator

    result = service.copy_generator(generator.portal_id, uuid4())

    assert result is not None
    assert len(result.name) <= 255
    assert result.name.endswith(" (копия)")


def test_copy_returns_none_for_another_portal(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A generator from another portal cannot be copied."""
    repository.get_by_id.return_value = None

    result = service.copy_generator(uuid4(), uuid4())

    assert result is None
    repository.create.assert_not_called()
    db.commit.assert_not_called()


def test_delete_generator(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """Deleting a generator calls the repository soft-delete operation."""
    portal_id = uuid4()
    generator_id = uuid4()
    repository.soft_delete.return_value = MagicMock()

    result = service.delete_generator(portal_id, generator_id)

    assert result is True
    repository.soft_delete.assert_called_once_with(portal_id, generator_id)
    db.commit.assert_called_once()


def test_delete_returns_false_for_another_portal(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A generator from another portal cannot be deleted."""
    repository.soft_delete.return_value = None

    result = service.delete_generator(uuid4(), uuid4())

    assert result is False
    db.commit.assert_not_called()


def test_delete_rolls_back_on_error(
    service: GeneratorManagementService,
    repository: MagicMock,
    db: MagicMock,
) -> None:
    """A failed deletion rolls back the transaction."""
    repository.soft_delete.side_effect = RuntimeError("Database error")

    with pytest.raises(RuntimeError, match="Database error"):
        service.delete_generator(uuid4(), uuid4())

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
