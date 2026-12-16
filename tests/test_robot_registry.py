"""Tests for the typed robot registry."""

from app.robots.registry import (
    NUMBER_ROBOT,
    ROBOTS,
    TEXT_ROBOT,
    get_robot,
)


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
    assert NUMBER_ROBOT.handler.target_field == "UF_CRM_1795431961"


def test_text_robot_definition():
    """The text robot has the expected metadata and handler."""
    assert TEXT_ROBOT.code == "randomizer_text"
    assert TEXT_ROBOT.name == "Сгенерировать текст"
    assert TEXT_ROBOT.settings_path == (
        "randomizer/robots/settings/randomizer_text#/robot-settings"
    )
    assert TEXT_ROBOT.handler.result_type == "text"
    assert TEXT_ROBOT.handler.target_field == "UF_CRM_1795431973"


def test_get_robot_returns_definition_by_code():
    """A robot can be retrieved by its CODE."""
    assert get_robot("randomizer_number") is NUMBER_ROBOT
    assert get_robot("randomizer_text") is TEXT_ROBOT


def test_get_robot_returns_none_for_unknown_code():
    """An unknown CODE does not resolve to a robot."""
    assert get_robot("unknown_robot") is None


def test_number_handler_generates_integer():
    """The number handler returns an integer in the configured range."""
    value = NUMBER_ROBOT.handler.generate()

    assert isinstance(value, int)
    assert -100 <= value <= 100


def test_text_handler_generates_string():
    """The text handler returns a string of the configured length."""
    value = TEXT_ROBOT.handler.generate()

    assert isinstance(value, str)
    assert len(value) == 12
