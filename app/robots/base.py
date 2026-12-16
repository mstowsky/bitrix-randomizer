"""Base definitions for typed CRM robots."""

from dataclasses import dataclass
from typing import Protocol


class RobotHandler(Protocol):
    """Interface implemented by a typed robot handler."""

    result_type: str
    target_field: str

    def generate(self) -> int | str:
        """Generate a value of the handler's result type."""


@dataclass(frozen=True)
class RobotDefinition:
    """Metadata and handler for a registered application robot."""

    code: str
    name: str
    description: str
    settings_path: str
    handler: RobotHandler
