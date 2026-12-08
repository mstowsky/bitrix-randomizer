"""Repository for generator database operations."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Generator


class GeneratorRepository:
    """Provide database operations for generators."""

    def __init__(self, db: Session) -> None:
        """Initialize the repository with a database session."""
        self.db = db

    def list_by_portal(self, portal_id: UUID) -> list[Generator]:
        """Get all non-deleted generators belonging to a portal."""
        statement = (
            select(Generator)
            .where(
                Generator.portal_id == portal_id,
                Generator.is_deleted.is_(False),
            )
            .order_by(Generator.created_at.desc())
        )

        return list(self.db.scalars(statement).all())

    def get_by_id(self, portal_id: UUID, generator_id: UUID) -> Generator | None:
        """Get a non-deleted generator belonging to a specific portal."""
        statement = select(Generator).where(
            Generator.id == generator_id,
            Generator.portal_id == portal_id,
            Generator.is_deleted.is_(False),
        )

        return self.db.scalar(statement)

    def create(self, generator: Generator) -> Generator:
        """Add a new generator to the database."""
        self.db.add(generator)
        self.db.flush()
        return generator

    def update(
        self,
        portal_id: UUID,
        generator_id: UUID,
        *,
        name: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> Generator | None:
        """Update a generator belonging to a specific portal."""
        if name is None and config is None:
            raise ValueError("At least one field must be provided for update.")

        generator = self.get_by_id(portal_id, generator_id)

        if generator is None:
            return None

        if name is not None:
            generator.name = name

        if config is not None:
            generator.config = config

        self.db.flush()
        return generator

    def soft_delete(self, portal_id: UUID, generator_id: UUID) -> Generator | None:
        """Mark a generator as deleted without removing its database record."""
        generator = self.get_by_id(portal_id, generator_id)

        if generator is None:
            return None

        generator.is_deleted = True
        self.db.flush()
        return generator
