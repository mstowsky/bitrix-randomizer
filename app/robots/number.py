"""Typed handler for the random number robot."""

from app.services.generator_service import GeneratorService


class NumberRobotHandler:
    """Generate a random integer for a CRM deal."""

    result_type = "number"
    target_field = "UF_CRM_1795431961"

    def generate(self) -> int:
        """Generate a random integer within the configured range."""
        return GeneratorService.generate_number(
            min_value=-100,
            max_value=100,
        )
