"""Tests for the generator service."""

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
        case="mixed",
    )

    assert isinstance(result, str)
    assert len(result) == 20


def test_generate_text_with_digits_only() -> None:
    result = GeneratorService.generate_text(
        length=20,
        use_russian=False,
        use_english=False,
        use_digits=True,
        case="lower",
    )

    assert result.isdigit()
