"""FastAPI application entry point."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes.events import router as events_router
from app.api.routes.generators import router as generators_router
from app.api.routes.health import router as health_router
from app.api.routes.pages import router as pages_router
from app.api.routes.robot_settings import router as robot_settings_router
from app.api.routes.robots import router as robots_router
from app.core.config import settings
from app.core.constants import LOG_LEVEL
from app.core.logging_config import configure_httpx_logging

app = FastAPI(title=settings.app_name, debug=settings.debug)

# Настраиваем вывод логов приложения.
logging.basicConfig(level=LOG_LEVEL)

# Маскируем секреты в HTTPX INFO-логах.
configure_httpx_logging()

# Подключаем маршруты приложения.
app.include_router(health_router)
app.include_router(events_router)
app.include_router(generators_router)
app.include_router(pages_router)
app.include_router(robots_router)
app.include_router(robot_settings_router)

# Раздаём статические файлы интерфейса.
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
