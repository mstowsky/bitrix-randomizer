"""Tests for the typed robot registry."""

from app.robots.registry import (
    NUMBER_ROBOT,
    ROBOTS,
    TEXT_ROBOT,
    get_robot,
)
from app.schemas.generator import NumberConfig, TextConfig


def test_registry_contains_two_typed_robots():
    """The registry contains both supported robot definitions."""
    assert set(ROBOTS) == {
        "randomizer_number",
        "randomizer_text",
    }


def test_number_robot_definition():
    """The number robot has the expected metadata and handler."""
    assert NUMBER_ROBOT.code == "randomizer_number"
    assert NUMBER_ROBOT.name == "Сгенерировать число"
    assert NUMBER_ROBOT.settings_path == (
        "randomizer/robots/settings/randomizer_number#/robot-settings"
    )
    assert NUMBER_ROBOT.handler.result_type == "number"


def test_text_robot_definition():
    """The text robot has the expected metadata and handler."""
    assert TEXT_ROBOT.code == "randomizer_text"
    assert TEXT_ROBOT.name == "Сгенерировать текст"
    assert TEXT_ROBOT.settings_path == (
        "randomizer/robots/settings/randomizer_text#/robot-settings"
    )
    assert TEXT_ROBOT.handler.result_type == "text"


def test_get_robot_returns_definition_by_code():
    """A robot can be retrieved by its CODE."""
    assert get_robot("randomizer_number") is NUMBER_ROBOT
    assert get_robot("randomizer_text") is TEXT_ROBOT


def test_get_robot_returns_none_for_unknown_code():
    """An unknown CODE does not resolve to a robot."""
    assert get_robot("unknown_robot") is None


def test_number_handler_generates_integer():
    """The number handler returns an integer in the configured range."""
    config = NumberConfig(
        min_value=-100,
        max_value=100,
    )

    value = NUMBER_ROBOT.handler.generate(config)

    assert type(value) is int
    assert -100 <= value <= 100


def test_text_handler_generates_string():
    """The text handler returns a string of the configured length."""
    config = TextConfig(
        length=12,
        use_russian=False,
        use_english=True,
        use_digits=True,
        use_special_chars=False,
        use_uppercase=True,
        use_lowercase=True,
    )

    value = TEXT_ROBOT.handler.generate(config)

    assert isinstance(value, str)
    assert len(value) == 12
