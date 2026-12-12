"""Аккуратное редактирование сообщений: не чаще одного раза в интервал.

При быстром клике Telegram отвечает ошибкой 429 (Too Many Requests), если
редактировать текст на каждое нажатие. Здесь лишние правки «схлопываются»:
текст обновляется не чаще ``interval`` секунд, а последнее значение не теряется.
"""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter

log = logging.getLogger(__name__)


class MessageEditor:
    def __init__(self, interval: float = 0.3) -> None:
        self._interval = interval
        self._loop: asyncio.AbstractEventLoop | None = None
        self._next_time: dict[tuple[int, int], float] = {}
        self._timers: dict[tuple[int, int], asyncio.TimerHandle] = {}
        self._latest: dict[tuple[int, int], tuple[str, object]] = {}

    def update(self, bot: Bot, chat_id: int, message_id: int, text: str, reply_markup=None) -> None:
        """Планирует редактирование сообщения (сразу или чуть позже)."""
        if self._loop is None:
            self._loop = asyncio.get_running_loop()

        key = (chat_id, message_id)
        self._latest[key] = (text, reply_markup)

        wait = self._next_time.get(key, 0.0) - self._loop.time()
        if wait <= 0:
            self._fire(key, bot)
        elif key not in self._timers:
            self._timers[key] = self._loop.call_later(wait, self._fire, key, bot)

    def _fire(self, key: tuple[int, int], bot: Bot) -> None:
        self._timers.pop(key, None)
        assert self._loop is not None
        self._next_time[key] = self._loop.time() + self._interval

        pending = self._latest.pop(key, None)
        if pending is None:
            return
        text, reply_markup = pending
        asyncio.create_task(self._safe_edit(bot, key[0], key[1], text, reply_markup))

    async def _safe_edit(self, bot: Bot, chat_id: int, message_id: int, text: str, reply_markup) -> None:
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id, text=text, reply_markup=reply_markup,
            )
        except TelegramBadRequest as error:
            # «message is not modified» или сообщение удалено — ничего не делаем
            if "message is not modified" not in str(error).lower():
                log.debug("Не удалось отредактировать сообщение %s/%s: %s", chat_id, message_id, error)
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
            await self._safe_edit(bot, chat_id, message_id, text, reply_markup)
        except TelegramNetworkError as error:
            log.warning("Сеть при редактировании сообщения: %s", error)
