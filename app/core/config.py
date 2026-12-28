"""Application settings."""

from urllib.parse import urlparse

from cryptography.fernet import Fernet
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    app_name: str = "Bitrix Randomizer"
    app_env: str = "development"
    debug: bool = False

    client_id: str = ""
    client_secret: str = ""

    bitrix24_base_url: str = ""
    bitrix24_event_handler_url: str = ""
    bitrix24_robot_handler_url: str = ""

    encryption_key: str

    database_url: str

    @model_validator(mode="after")
    def validate_configuration(self) -> Settings:
        """Validate configuration according to the selected environment."""
        environment = self.app_env.strip().lower()

        if environment not in {"dev", "development", "test", "production"}:
            raise ValueError("APP_ENV must be dev, development, test or production.")

        self.app_env = environment

        try:
            Fernet(self.encryption_key.encode("utf-8"))
        except ValueError, TypeError:
            raise ValueError("ENCRYPTION_KEY must be a valid Fernet key.") from None

        url_fields = (
            "bitrix24_base_url",
            "bitrix24_event_handler_url",
            "bitrix24_robot_handler_url",
        )

        for field_name in url_fields:
            value = getattr(self, field_name).strip()

            if value:
                parsed = urlparse(value)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    raise ValueError(f"{field_name.upper()} must be a valid HTTP(S) URL.")

        database_url = self.database_url.strip()

        if not database_url:
            raise ValueError("DATABASE_URL is required.")

        try:
            parsed_database_url = urlparse(database_url)
            database_scheme = parsed_database_url.scheme
            database_host = parsed_database_url.hostname
        except ValueError:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL.") from None

        if database_scheme not in {"postgresql", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must use PostgreSQL.")

        if not database_host:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL.")

        if environment == "production":
            required_fields = (
                "client_id",
                "client_secret",
                "bitrix24_base_url",
                "bitrix24_event_handler_url",
                "bitrix24_robot_handler_url",
            )

            missing_fields = [
                field_name.upper()
                for field_name in required_fields
                if not getattr(self, field_name).strip()
            ]

            if missing_fields:
                raise ValueError(
                    "Missing required production settings: " + ", ".join(missing_fields)
                )

            if self.debug:
                raise ValueError("DEBUG must be false in production.")

        return self


settings = Settings()
