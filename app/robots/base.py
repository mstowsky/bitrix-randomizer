"""Base definitions for typed CRM robots."""

from dataclasses import dataclass
from typing import Protocol

from app.schemas.generator import NumberConfig, TextConfig


class RobotHandler(Protocol):
    """Interface implemented by a typed robot handler."""

    result_type: str

    def generate(self, config: NumberConfig | TextConfig) -> int | str:
        """Generate a value using the saved generator configuration."""


@dataclass(frozen=True)
class RobotDefinition:
    """Metadata and handler for a registered application robot."""

    code: str
    name: str
    description: str
    settings_path: str
    handler: RobotHandler
