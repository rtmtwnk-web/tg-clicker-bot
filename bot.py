"""Точка входа: создаёт бота, хранилище и запускает polling."""

from __future__ import annotations

import asyncio
import logging
import time

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand
from aiogram.utils.token import TokenValidationError

from config import Config, load_config
from editor import MessageEditor
from game import collect_passive
from handlers import create_router
from storage import Storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("clicker")

COMMANDS = [
    BotCommand(command="start", description="🍪 Начать играть"),
    BotCommand(command="stats", description="📊 Моя статистика"),
    BotCommand(command="top", description="🏆 Топ игроков"),
    BotCommand(command="help", description="ℹ️ Как играть"),
    BotCommand(command="reset", description="🗑 Сбросить прогресс"),
]


async def flush_loop(storage: Storage, interval: float) -> None:
    """Периодически сохраняет прогресс игроков на диск."""
    while True:
        await asyncio.sleep(interval)
        try:
            await storage.flush()
        except Exception:  # noqa: BLE001 — фоновая задача не должна падать
            log.exception("Не удалось сохранить прогресс")


def create_dispatcher(bot: Bot, config: Config, storage: Storage, editor: MessageEditor) -> Dispatcher:
    dp = Dispatcher()
    dp["config"] = config
    dp["storage"] = storage
    dp["editor"] = editor
    dp.include_router(create_router())
    return dp


async def run() -> None:
    config = load_config()
    try:
        bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError:
        raise SystemExit("BOT_TOKEN выглядит неверно. Скопируйте токен у @BotFather ещё раз.") from None

    storage = Storage(config.database_path)
    await storage.open()
    log.info("База данных: %s", config.database_path.resolve())

    # Пока бот был выключен, автокликеры игроков продолжали «работать» — начисляем доход
    now = time.time()
    for player in storage.all():
        collect_passive(player, now, config.offline_limit_seconds)
    log.info("Игроков в базе: %d", len(storage.all()))

    editor = MessageEditor(interval=config.edit_interval)
    dp = create_dispatcher(bot, config, storage, editor)

    flush_task: asyncio.Task | None = None

    async def on_startup(*_args, **_kwargs) -> None:
        nonlocal flush_task
        await bot.set_my_commands(COMMANDS)
        flush_task = asyncio.create_task(flush_loop(storage, config.flush_interval))
        log.info("Бот запущен")

    async def on_shutdown(*_args, **_kwargs) -> None:
        if flush_task is not None:
            flush_task.cancel()
        await storage.close()
        log.info("Бот остановлен, прогресс сохранён")

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        await dp.start_polling(bot)
    finally:
        # Страховка на случай ошибки во время старта
        await storage.close()
        await bot.session.close()


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\nОстановка…")
    except (RuntimeError, TelegramAPIError) as error:
        raise SystemExit(f"\nОшибка запуска: {error}") from error


if __name__ == "__main__":
    main()
