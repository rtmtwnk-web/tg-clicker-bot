"""Общие фикстуры для тестов: фейковая сессия Telegram и диспетчер с временным хранилищем."""

from __future__ import annotations

import asyncio
import datetime as dt
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiogram import Bot  # noqa: E402
from aiogram.client.default import DefaultBotProperties  # noqa: E402
from aiogram.enums import ChatType, ParseMode  # noqa: E402
from aiogram.methods import TelegramMethod  # noqa: E402
from aiogram.client.session.base import BaseSession  # noqa: E402
from aiogram.types import CallbackQuery, Chat, Message, Update, User  # noqa: E402

import bot as bot_module  # noqa: E402
from config import Config  # noqa: E402
from editor import MessageEditor  # noqa: E402
from storage import Storage  # noqa: E402

TEST_TOKEN = "123456:ABC-DEF1234ghIklmnoxTUVwMNOPQRS"


class FakeSession(BaseSession):
    """Подменяет сеть: записывает все запросы к Telegram вместо отправки."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def close(self) -> None:
        return None

    async def make_request(self, bot: Bot, method: TelegramMethod, timeout: int | None = None) -> Any:
        self.calls.append(method)
        if method.__returning__ is bool:
            return True
        if method.__returning__ is Message:
            return Message(message_id=1, date=dt.datetime.now(), chat=Chat(id=1, type=ChatType.PRIVATE))
        return None

    async def stream_content(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover — в тестах не нужен
        raise NotImplementedError


def make_config(tmp_path: Path) -> Config:
    return Config(
        bot_token=TEST_TOKEN,
        database_path=tmp_path / "test.db",
        offline_limit_seconds=86400,
        flush_interval=5,
        edit_interval=0,
    )


@pytest.fixture
async def env(tmp_path):
    """Бот, диспетчер и хранилище, готовые принимать обновления."""
    config = make_config(tmp_path)
    storage = Storage(config.database_path)
    await storage.open()

    bot = Bot(TEST_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await bot.session.close()
    bot.session = FakeSession()

    editor = MessageEditor(interval=config.edit_interval)
    dp = bot_module.create_dispatcher(bot, config, storage, editor)
    yield SimpleNamespace(bot=bot, session=bot.session, dp=dp, storage=storage, config=config, editor=editor)
    await storage.close()


def make_user(user_id: int = 1, first_name: str = "Тест", username: str | None = "tester") -> User:
    return User(id=user_id, is_bot=False, first_name=first_name, username=username)


def make_message(user: User, text: str, chat_type: ChatType = ChatType.PRIVATE) -> Message:
    chat_id = user.id if chat_type == ChatType.PRIVATE else -100
    return Message(message_id=1, date=dt.datetime.now(), chat=Chat(id=chat_id, type=chat_type), from_user=user, text=text)


def make_click(user: User, data: str, chat_type: ChatType = ChatType.PRIVATE) -> CallbackQuery:
    chat_id = user.id if chat_type == ChatType.PRIVATE else -100
    message = Message(
        message_id=10, date=dt.datetime.now(), chat=Chat(id=chat_id, type=chat_type), from_user=user, text="старый текст",
    )
    return CallbackQuery(id="1", from_user=user, chat_instance="test", data=data, message=message)


def make_update(message: Message | None = None, callback: CallbackQuery | None = None) -> Update:
    return Update(update_id=1, message=message, callback_query=callback)


async def feed(env, update: Update) -> None:
    """Прокручивает обновление через диспетчер и даёт фоновым задачам выполниться."""
    await env.dp.feed_update(env.bot, update)
    for _ in range(5):
        await asyncio.sleep(0)
