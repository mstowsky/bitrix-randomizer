"""Service for generating random values."""

from app.generators.number import generate_number as generate_random_number
from app.generators.text import generate_text as generate_random_text


class GeneratorService:
    """Provide a unified interface for random value generation."""

    @staticmethod
    def generate_number(min_value: int, max_value: int) -> int:
        """Generate a random integer within the inclusive range."""
        return generate_random_number(
            min_value=min_value,
            max_value=max_value,
        )

    @staticmethod
    def generate_text(
        length: int,
        *,
        use_russian: bool,
        use_english: bool,
        use_digits: bool,
        use_special_chars: bool,
        use_uppercase: bool,
        use_lowercase: bool,
        allow_spaces: bool = False,
    ) -> str:
        """Generate random text using the selected character groups and case."""
        return generate_random_text(
            length=length,
            use_russian=use_russian,
            use_english=use_english,
            use_digits=use_digits,
            use_special_chars=use_special_chars,
            use_uppercase=use_uppercase,
            use_lowercase=use_lowercase,
            allow_spaces=allow_spaces,
        )
