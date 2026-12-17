"""Pydantic schemas for generator management."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SchemaBase(BaseModel):
    """Base schema configuration."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class NumberConfig(SchemaBase):
    """Configuration for a number generator."""

    min_value: int = Field(strict=True)
    max_value: int = Field(strict=True)

    @model_validator(mode="after")
    def validate_range(self) -> NumberConfig:
        """Ensure minimum value does not exceed maximum value."""
        if self.min_value > self.max_value:
            raise ValueError("min_value must be less than or equal to max_value")

        return self


class TextConfig(SchemaBase):
    """Configuration for a text generator."""

    length: int = Field(strict=True, ge=1, le=2048)

    use_russian: bool = Field(strict=True)
    use_english: bool = Field(strict=True)
    use_digits: bool = Field(strict=True)
    use_special_chars: bool = Field(strict=True)
    use_uppercase: bool = Field(strict=True)
    use_lowercase: bool = Field(strict=True)
    allow_spaces: bool = Field(default=False, strict=True)


class GeneratorCreate(SchemaBase):
    """Schema for creating a generator."""

    name: str = Field(min_length=1, max_length=255)
    type: Literal["number", "text"]
    config: NumberConfig | TextConfig

    @model_validator(mode="after")
    def validate_config_type(self) -> GeneratorCreate:
        """Ensure configuration matches the generator type."""
        if self.type == "number" and not isinstance(self.config, NumberConfig):
            raise ValueError("Number generators require NumberConfig")

        if self.type == "text" and not isinstance(self.config, TextConfig):
            raise ValueError("Text generators require TextConfig")

        return self


class GeneratorUpdate(SchemaBase):
    """Schema for updating a generator."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    config: NumberConfig | TextConfig | None = None

    @model_validator(mode="after")
    def validate_update(self) -> GeneratorUpdate:
        """Ensure at least one field is provided."""
        if self.name is None and self.config is None:
            raise ValueError("At least one field must be provided for update")

        return self


class GeneratorResponse(SchemaBase):
    """Schema returned by generator API endpoints."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    name: str
    type: Literal["number", "text"]
    config: NumberConfig | TextConfig
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def validate_config_type(self) -> GeneratorResponse:
        """Ensure response configuration matches the generator type."""
        if self.type == "number" and not isinstance(self.config, NumberConfig):
            raise ValueError("Number generators require NumberConfig")

        if self.type == "text" and not isinstance(self.config, TextConfig):
            raise ValueError("Text generators require TextConfig")

        return self


class GeneratorPreviewRequest(SchemaBase):
    """Schema for previewing a generated value."""

    type: Literal["number", "text"]
    config: NumberConfig | TextConfig

    @model_validator(mode="after")
    def validate_config_type(self) -> GeneratorPreviewRequest:
        """Ensure configuration matches the generator type."""
        if self.type == "number" and not isinstance(self.config, NumberConfig):
            raise ValueError("Number generators require NumberConfig")

        if self.type == "text" and not isinstance(self.config, TextConfig):
            raise ValueError("Text generators require TextConfig")

        return self


class GeneratorPreviewResponse(SchemaBase):
    """Schema returned by the generator preview endpoint."""

    result: int | str
