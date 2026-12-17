"""Typed handler for the random text robot."""

from app.schemas.generator import TextConfig
from app.services.generator_service import GeneratorService


class TextRobotHandler:
    """Generate random text for a CRM deal."""

    result_type = "text"

    def generate(self, config: TextConfig) -> str:
        """Generate random text using the saved configuration."""
        return GeneratorService.generate_text(
            length=config.length,
            use_russian=config.use_russian,
            use_english=config.use_english,
            use_digits=config.use_digits,
            use_special_chars=config.use_special_chars,
            use_uppercase=config.use_uppercase,
            use_lowercase=config.use_lowercase,
            allow_spaces=config.allow_spaces,
        )
