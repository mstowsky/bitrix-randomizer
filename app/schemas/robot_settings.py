"""Pydantic schemas for CRM robot settings."""

from pydantic import BaseModel, ConfigDict


class DealFieldOption(BaseModel):
    """A deal field available for selection in robot settings."""

    model_config = ConfigDict(extra="forbid")

    name: str
    label: str
    type: str | None = None
    is_custom: bool
