"""Настройки бота: читаются из переменных окружения или файла .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # подхватывает BOT_TOKEN и другие переменные из .env, если файл есть


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_path: Path
    # Сколько секунд офлайн-заработка засчитывается, когда игрок возвращается.
    offline_limit_seconds: float
    # Как часто прогресс игроков сбрасывается из памяти на диск.
    flush_interval: float
    # Минимальный интервал между редактированиями одного сообщения (защита от лимитов Telegram).
    edit_interval: float


def _default_database_path() -> Path:
    """Где хранить базу, если DATABASE_PATH не задан.

    Хостинги ботов (например, Bothost) задают переменную DATA_DIR — это единственный
    каталог, который переживает повторное развёртывание. Если её нет, база ложится
    в папку проекта.
    """
    data_dir = os.getenv("DATA_DIR", "").strip()
    return Path(data_dir) / "clicker.db" if data_dir else Path("clicker.db")


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "Не задан BOT_TOKEN. Получите токен у @BotFather и укажите его "
            "в переменной окружения BOT_TOKEN или в файле .env"
        )

    return Config(
        bot_token=token,
        database_path=Path(os.getenv("DATABASE_PATH", "").strip() or _default_database_path()),
        offline_limit_seconds=float(os.getenv("OFFLINE_LIMIT_SECONDS", 86400)),
        flush_interval=float(os.getenv("FLUSH_INTERVAL", 5)),
        edit_interval=float(os.getenv("EDIT_INTERVAL", 0.3)),
    )
