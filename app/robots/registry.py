"""Registry of typed Bitrix24 CRM robots."""

from app.robots.base import RobotDefinition
from app.robots.number import NumberRobotHandler
from app.robots.text import TextRobotHandler

NUMBER_ROBOT = RobotDefinition(
    code="randomizer_number",
    name="Сгенерировать число",
    description="Генерация случайного числа",
    settings_path="randomizer/robots/settings/randomizer_number#/robot-settings",
    handler=NumberRobotHandler(),
)

TEXT_ROBOT = RobotDefinition(
    code="randomizer_text",
    name="Сгенерировать текст",
    description="Генерация случайного текста",
    settings_path="randomizer/robots/settings/randomizer_text#/robot-settings",
    handler=TextRobotHandler(),
)

ROBOTS: dict[str, RobotDefinition] = {
    NUMBER_ROBOT.code: NUMBER_ROBOT,
    TEXT_ROBOT.code: TEXT_ROBOT,
}


def get_robot(code: str) -> RobotDefinition | None:
    """Return a robot definition by its unique code."""
    return ROBOTS.get(code)
