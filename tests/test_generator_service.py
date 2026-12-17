"""Tests for the generator service."""

from unittest.mock import patch

from app.services.generator_service import GeneratorService


def test_generate_number() -> None:
    result = GeneratorService.generate_number(
        min_value=1,
        max_value=100,
    )

    assert isinstance(result, int)
    assert 1 <= result <= 100


def test_generate_number_with_negative_range() -> None:
    result = GeneratorService.generate_number(
        min_value=-100,
        max_value=-1,
    )

    assert -100 <= result <= -1


def test_generate_text() -> None:
    result = GeneratorService.generate_text(
        length=20,
        use_russian=True,
        use_english=True,
        use_digits=True,
        use_special_chars=True,
        use_uppercase=True,
        use_lowercase=True,
    )

    assert isinstance(result, str)
    assert len(result) == 20


def test_generate_text_with_digits_only() -> None:
    result = GeneratorService.generate_text(
        length=20,
        use_russian=False,
        use_english=False,
        use_digits=True,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert result.isdigit()


def test_generate_text_defaults_all_groups() -> None:
    result = GeneratorService.generate_text(
        length=100,
        use_russian=False,
        use_english=False,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert len(result) == 100


def test_generate_text_special_characters_only() -> None:
    result = GeneratorService.generate_text(
        length=100,
        use_russian=False,
        use_english=False,
        use_digits=False,
        use_special_chars=True,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert len(result) == 100
    assert set(result).issubset(set("!@#$%^&*()-_=+[]{};:,.?/"))


def test_generate_text_uppercase_only() -> None:
    result = GeneratorService.generate_text(
        length=100,
        use_russian=True,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
    )

    assert len(result) == 100
    assert result == result.upper()


def test_generate_text_lowercase_only() -> None:
    result = GeneratorService.generate_text(
        length=100,
        use_russian=True,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=True,
    )

    assert len(result) == 100
    assert result == result.lower()


def test_generate_text_with_spaces_enabled() -> None:
    """The service passes allow_spaces to the text generator."""
    with patch(
        "app.services.generator_service.generate_random_text",
        return_value="ABC DEF",
    ) as mock_generator:
        result = GeneratorService.generate_text(
            length=7,
            use_russian=False,
            use_english=True,
            use_digits=False,
            use_special_chars=False,
            use_uppercase=True,
            use_lowercase=False,
            allow_spaces=True,
        )

    assert result == "ABC DEF"

    mock_generator.assert_called_once_with(
        length=7,
        use_russian=False,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
        allow_spaces=True,
    )
