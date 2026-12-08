"""Service for managing saved generators."""

from copy import deepcopy
from uuid import UUID

from sqlalchemy.orm import Session

from app.database.models import Generator
from app.database.repositories.generator_repository import GeneratorRepository
from app.schemas.generator import (
    GeneratorCreate,
    GeneratorUpdate,
    NumberConfig,
    TextConfig,
)


class GeneratorManagementService:
    """Manage saved generators and their configurations."""

    COPY_SUFFIX = " (копия)"
    MAX_NAME_LENGTH = 255

    def __init__(self, db: Session) -> None:
        """Initialize the service with a database session."""
        self.db = db
        self.repository = GeneratorRepository(db)

    def list_generators(self, portal_id: UUID) -> list[Generator]:
        """Get all active generators belonging to a portal."""
        return self.repository.list_by_portal(portal_id)

    def get_generator(
        self,
        portal_id: UUID,
        generator_id: UUID,
    ) -> Generator | None:
        """Get a generator belonging to a specific portal."""
        return self.repository.get_by_id(portal_id, generator_id)

    def create_generator(
        self,
        portal_id: UUID,
        data: GeneratorCreate,
    ) -> Generator:
        """Create a new generator for a portal."""
        try:
            generator = Generator(
                portal_id=portal_id,
                name=data.name,
                type=data.type,
                config=data.config.model_dump(mode="json"),
            )

            self.repository.create(generator)
            self.db.commit()
            self.db.refresh(generator)

            return generator
        except Exception:
            self.db.rollback()
            raise

    def update_generator(
        self,
        portal_id: UUID,
        generator_id: UUID,
        data: GeneratorUpdate,
    ) -> Generator | None:
        """Update a generator belonging to a specific portal."""
        generator = self.repository.get_by_id(portal_id, generator_id)

        if generator is None:
            return None

        if data.config is not None:
            if generator.type == "number" and not isinstance(
                data.config,
                NumberConfig,
            ):
                raise ValueError("Number generators require NumberConfig.")

            if generator.type == "text" and not isinstance(
                data.config,
                TextConfig,
            ):
                raise ValueError("Text generators require TextConfig.")

        try:
            config = data.config.model_dump(mode="json") if data.config is not None else None

            updated_generator = self.repository.update(
                portal_id,
                generator_id,
                name=data.name,
                config=config,
            )

            if updated_generator is None:
                self.db.rollback()
                return None

            self.db.commit()
            self.db.refresh(updated_generator)

            return updated_generator
        except Exception:
            self.db.rollback()
            raise

    def copy_generator(
        self,
        portal_id: UUID,
        generator_id: UUID,
    ) -> Generator | None:
        """Create a copy of an existing generator."""
        source = self.repository.get_by_id(portal_id, generator_id)

        if source is None:
            return None

        suffix = self.COPY_SUFFIX
        available_name_length = self.MAX_NAME_LENGTH - len(suffix)
        copy_name = f"{source.name[:available_name_length]}{suffix}"

        try:
            copied_generator = Generator(
                portal_id=portal_id,
                name=copy_name,
                type=source.type,
                config=deepcopy(source.config),
            )

            self.repository.create(copied_generator)
            self.db.commit()
            self.db.refresh(copied_generator)

            return copied_generator
        except Exception:
            self.db.rollback()
            raise

    def delete_generator(
        self,
        portal_id: UUID,
        generator_id: UUID,
    ) -> bool:
        """Soft-delete a generator belonging to a specific portal."""
        try:
            deleted_generator = self.repository.soft_delete(
                portal_id,
                generator_id,
            )

            if deleted_generator is None:
                return False

            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise
