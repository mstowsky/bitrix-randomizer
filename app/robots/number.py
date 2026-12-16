"""Typed handler for the random number robot."""

from app.schemas.generator import NumberConfig
from app.services.generator_service import GeneratorService


class NumberRobotHandler:
    """Generate a random integer for a CRM deal."""

    result_type = "number"

    def generate(self, config: NumberConfig) -> int:
        """Generate a random integer using the saved configuration."""
        return GeneratorService.generate_number(
            min_value=config.min_value,
            max_value=config.max_value,
        )
