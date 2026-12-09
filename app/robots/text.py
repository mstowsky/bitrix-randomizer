"""Typed handler for the random text robot."""

from app.services.generator_service import GeneratorService


class TextRobotHandler:
    """Generate random text for a CRM deal."""

    result_type = "text"
    target_field = "UF_CRM_1795431973"

    def generate(self) -> str:
        """Generate text using the current prototype configuration."""
        return GeneratorService.generate_text(
            length=12,
            use_russian=False,
            use_english=True,
            use_digits=True,
            use_special_chars=False,
            use_uppercase=True,
            use_lowercase=True,
        )
