"""Tests for the random text generator."""

import pytest

from app.generators.text import generate_text

SPECIAL_CHARACTERS = "!@#$%^&*()-_=+[]{};:,.?/"


def test_generate_text_with_requested_length() -> None:
    result = generate_text(
        20,
        use_russian=True,
        use_english=True,
        use_digits=True,
        use_special_chars=True,
        use_uppercase=True,
        use_lowercase=True,
    )

    assert len(result) == 20


def test_generate_text_with_digits_only() -> None:
    result = generate_text(
        100,
        use_russian=False,
        use_english=False,
        use_digits=True,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert result.isdigit()


def test_generate_text_with_russian_lowercase() -> None:
    result = generate_text(
        100,
        use_russian=True,
        use_english=False,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=True,
    )

    assert all(char in "абвгдеёжзийклмнопрстуфхцчшщъыьэюя" for char in result)


def test_generate_text_with_english_uppercase() -> None:
    result = generate_text(
        100,
        use_russian=False,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
    )

    assert result.isalpha()
    assert result.isascii()
    assert result.isupper()


def test_generate_text_defaults_all_groups() -> None:
    result = generate_text(
        100,
        use_russian=False,
        use_english=False,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert len(result) == 100


def test_generate_text_special_characters_only() -> None:
    result = generate_text(
        100,
        use_russian=False,
        use_english=False,
        use_digits=False,
        use_special_chars=True,
        use_uppercase=False,
        use_lowercase=False,
    )

    assert set(result).issubset(set(SPECIAL_CHARACTERS))


def test_generate_text_with_invalid_length_type() -> None:
    with pytest.raises(TypeError):
        generate_text(
            10.5,
            use_russian=True,
            use_english=False,
            use_digits=False,
            use_special_chars=False,
            use_uppercase=True,
            use_lowercase=False,
        )


def test_generate_text_with_boolean_length() -> None:
    with pytest.raises(TypeError):
        generate_text(
            True,
            use_russian=True,
            use_english=False,
            use_digits=False,
            use_special_chars=False,
            use_uppercase=True,
            use_lowercase=False,
        )


@pytest.mark.parametrize("length", [0, -1])
def test_generate_text_with_invalid_length(length: int) -> None:
    with pytest.raises(ValueError):
        generate_text(
            length,
            use_russian=True,
            use_english=False,
            use_digits=False,
            use_special_chars=False,
            use_uppercase=True,
            use_lowercase=False,
        )


def test_generate_text_with_spaces_enabled(monkeypatch) -> None:
    """Spaces are included in the alphabet when allow_spaces is enabled."""
    captured = {}

    def mock_choices(population, *, k):
        captured["alphabet"] = population
        return [population[0]] * k

    monkeypatch.setattr(
        "app.generators.text.random.choices",
        mock_choices,
    )

    result = generate_text(
        20,
        use_russian=False,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
        allow_spaces=True,
    )

    assert len(result) == 20
    assert " " in captured["alphabet"]


def test_generate_text_with_spaces_disabled(monkeypatch) -> None:
    """Spaces are excluded from the alphabet when allow_spaces is disabled."""
    captured = {}

    def mock_choices(population, *, k):
        captured["alphabet"] = population
        return [population[0]] * k

    monkeypatch.setattr(
        "app.generators.text.random.choices",
        mock_choices,
    )

    result = generate_text(
        20,
        use_russian=False,
        use_english=True,
        use_digits=False,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=False,
        allow_spaces=False,
    )

    assert len(result) == 20
    assert " " not in captured["alphabet"]
