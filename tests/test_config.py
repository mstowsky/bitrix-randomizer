"""Tests for application configuration validation."""

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core.config import Settings


@pytest.fixture
def valid_settings() -> dict:
    """Return valid development configuration."""
    return {
        "encryption_key": Fernet.generate_key().decode("utf-8"),
        "database_url": "postgresql+psycopg://user:password@localhost:5432/test_db",
    }


@pytest.fixture
def valid_production_settings(valid_settings: dict) -> dict:
    """Return complete valid production configuration."""
    return {
        **valid_settings,
        "app_env": "production",
        "debug": False,
        "client_id": "test-client-id",
        "client_secret": "test-client-secret",
        "bitrix24_base_url": "https://example.bitrix24.ru",
        "bitrix24_event_handler_url": ("https://example.com/randomizer/events/bitrix24"),
        "bitrix24_robot_handler_url": ("https://example.com/randomizer/robots/bitrix24"),
        "database_url": ("postgresql+psycopg://user:password@localhost:5432/test_db"),
    }


def test_valid_development_configuration(valid_settings: dict) -> None:
    """Development configuration accepts debug mode and optional settings."""
    settings = Settings(
        _env_file=None,
        app_env="dev",
        debug=True,
        **valid_settings,
    )

    assert settings.app_env == "dev"
    assert settings.debug is True


def test_valid_development_alias(valid_settings: dict) -> None:
    """Development environment alias is accepted."""
    settings = Settings(
        _env_file=None,
        app_env="development",
        **valid_settings,
    )

    assert settings.app_env == "development"


def test_valid_test_environment(valid_settings: dict) -> None:
    """Test environment is accepted."""
    settings = Settings(
        _env_file=None,
        app_env="test",
        **valid_settings,
    )

    assert settings.app_env == "test"


def test_valid_production_configuration(
    valid_production_settings: dict,
) -> None:
    """Complete production configuration is accepted."""
    settings = Settings(
        _env_file=None,
        **valid_production_settings,
    )

    assert settings.app_env == "production"
    assert settings.debug is False
    assert settings.client_id == "test-client-id"


@pytest.mark.parametrize(
    "environment",
    [
        "staging",
        "prod",
        "production-like",
        "",
    ],
)
def test_invalid_environment_name(
    valid_settings: dict,
    environment: str,
) -> None:
    """Unsupported environment names are rejected."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env=environment,
            **valid_settings,
        )


def test_environment_is_normalized(
    valid_settings: dict,
) -> None:
    """Environment name is normalized to lowercase."""
    settings = Settings(
        _env_file=None,
        app_env="DEV",
        **valid_settings,
    )

    assert settings.app_env == "dev"


def test_missing_encryption_key() -> None:
    """Encryption key is required in every environment."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://user:password@localhost:5432/test_db",
        )


@pytest.mark.parametrize(
    "encryption_key",
    [
        "",
        "invalid-key",
        "short",
        "not-a-fernet-key-at-all",
    ],
)
def test_invalid_encryption_key(encryption_key: str) -> None:
    """Invalid Fernet keys are rejected."""
    with pytest.raises(ValidationError, match="ENCRYPTION_KEY must be a valid Fernet key"):
        Settings(
            _env_file=None,
            encryption_key=encryption_key,
            database_url="postgresql+psycopg://user:password@localhost:5432/test_db",
        )


def test_invalid_encryption_key_does_not_leak_secret() -> None:
    """Validation errors must not expose the supplied encryption key."""
    secret = "sensitive-invalid-encryption-key"

    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            encryption_key=secret,
            database_url="postgresql+psycopg://user:password@localhost:5432/test_db",
        )

    assert secret not in str(exc_info.value)


@pytest.mark.parametrize(
    "field_name",
    [
        "client_id",
        "client_secret",
        "bitrix24_base_url",
        "bitrix24_event_handler_url",
        "bitrix24_robot_handler_url",
        "database_url",
    ],
)
def test_missing_required_production_setting(
    valid_production_settings: dict,
    field_name: str,
) -> None:
    """Every required production setting must be provided."""
    settings_data = valid_production_settings.copy()
    settings_data[field_name] = ""

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            **settings_data,
        )


def test_debug_enabled_in_production_is_rejected(
    valid_production_settings: dict,
) -> None:
    """Debug mode must be disabled in production."""
    settings_data = valid_production_settings.copy()
    settings_data["debug"] = True

    with pytest.raises(ValidationError, match="DEBUG must be false"):
        Settings(
            _env_file=None,
            **settings_data,
        )


@pytest.mark.parametrize(
    "field_name",
    [
        "bitrix24_base_url",
        "bitrix24_event_handler_url",
        "bitrix24_robot_handler_url",
    ],
)
@pytest.mark.parametrize(
    "invalid_url",
    [
        "not-a-url",
        "ftp://example.com",
        "https://",
        "example.com/path",
    ],
)
def test_invalid_bitrix_url(
    valid_settings: dict,
    field_name: str,
    invalid_url: str,
) -> None:
    """Invalid Bitrix24 URLs are rejected when provided."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            **valid_settings,
            **{field_name: invalid_url},
        )


@pytest.mark.parametrize(
    "database_url",
    [
        "mysql://user:password@localhost/database",
        "sqlite:///database.db",
        "not-a-database-url",
    ],
)
@pytest.mark.parametrize(
    "environment",
    ["dev", "test", "production"],
)
def test_invalid_database_scheme(
    valid_settings: dict,
    database_url: str,
    environment: str,
) -> None:
    """Database URL must use PostgreSQL in every environment."""
    settings_data = valid_settings.copy()
    settings_data["database_url"] = database_url
    settings_data["app_env"] = environment

    if environment == "production":
        settings_data.update(
            {
                "client_id": "test-client-id",
                "client_secret": "test-client-secret",
                "bitrix24_base_url": "https://example.bitrix24.ru",
                "bitrix24_event_handler_url": ("https://example.com/randomizer/events/bitrix24"),
                "bitrix24_robot_handler_url": ("https://example.com/randomizer/robots/bitrix24"),
            }
        )

    with pytest.raises(ValidationError, match="DATABASE_URL must use PostgreSQL"):
        Settings(
            _env_file=None,
            **settings_data,
        )


def test_postgresql_database_scheme_is_accepted(
    valid_production_settings: dict,
) -> None:
    """Standard PostgreSQL URL is accepted."""
    settings_data = valid_production_settings.copy()
    settings_data["database_url"] = "postgresql://user:password@localhost:5432/test_db"

    settings = Settings(
        _env_file=None,
        **settings_data,
    )

    assert settings.database_url.startswith("postgresql://")


def test_development_allows_debug_and_empty_optional_settings(
    valid_settings: dict,
) -> None:
    """Development mode does not require production credentials."""
    settings = Settings(
        _env_file=None,
        app_env="dev",
        debug=True,
        **valid_settings,
    )

    assert settings.client_id == ""
    assert settings.client_secret == ""
    assert settings.bitrix24_base_url == ""
    assert settings.database_url == valid_settings["database_url"]


def test_production_validation_error_does_not_leak_secrets(
    valid_production_settings: dict,
) -> None:
    """Production validation errors must not expose secret values."""
    settings_data = valid_production_settings.copy()
    settings_data["client_secret"] = "production-secret-sentinel"
    settings_data["debug"] = True

    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            **settings_data,
        )

    error_message = str(exc_info.value)

    assert "production-secret-sentinel" not in error_message


def test_missing_database_url(valid_settings: dict) -> None:
    """Database URL is required in every environment."""
    settings_data = valid_settings.copy()
    settings_data.pop("database_url")

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            **settings_data,
        )


def test_empty_database_url(valid_settings: dict) -> None:
    """Empty database URL is rejected in every environment."""
    settings_data = valid_settings.copy()
    settings_data["database_url"] = ""

    with pytest.raises(ValidationError, match="DATABASE_URL is required"):
        Settings(
            _env_file=None,
            **settings_data,
        )


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql://",
        "postgresql:///test_db",
        "postgresql://:5432/test_db",
        "postgresql://[::1/test_db",
    ],
)
def test_invalid_postgresql_database_url(
    valid_settings: dict,
    database_url: str,
) -> None:
    """PostgreSQL URL must contain a valid database host."""
    settings_data = valid_settings.copy()
    settings_data["database_url"] = database_url

    with pytest.raises(
        ValidationError,
        match="DATABASE_URL must be a valid PostgreSQL URL",
    ):
        Settings(
            _env_file=None,
            **settings_data,
        )
