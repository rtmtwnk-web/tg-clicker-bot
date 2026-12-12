"""Обработчики команд и нажатий на кнопки."""

from __future__ import annotations

import time

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

import keyboards as kb
import texts
from config import Config
from editor import MessageEditor
from game import UPGRADES, BuyStatus, Player, buy_upgrade, collect_passive, do_click, fmt
from storage import Storage


def _player(storage: Storage, config: Config, user) -> Player:
    """Берёт профиль игрока и начисляет ему пассивный доход с прошлого обращения."""
    player = storage.get_or_create(user.id, user.username, user.first_name)
    collect_passive(player, time.time(), config.offline_limit_seconds)
    storage.mark_dirty(player)
    return player


def _is_group(message: Message | None) -> bool:
    return message is not None and message.chat.type != "private"


def _edit(callback: CallbackQuery, bot: Bot, editor: MessageEditor, text: str, keyboard) -> None:
    """Обновляет сообщение с кнопками, если оно ещё доступно."""
    if callback.message is None:
        return
    editor.update(bot, callback.message.chat.id, callback.message.message_id, text, keyboard)


# --- Команды -----------------------------------------------------------------


async def cmd_start(message: Message, storage: Storage, config: Config) -> None:
    if message.from_user is None:
        return
    player = storage.get_or_create(message.from_user.id, message.from_user.username, message.from_user.first_name)
    earned = collect_passive(player, time.time(), config.offline_limit_seconds)
    storage.mark_dirty(player)

    text = texts.welcome_text(player, earned, show_name=_is_group(message))
    await message.answer(text, reply_markup=kb.main_menu())


async def cmd_stats(message: Message, storage: Storage, config: Config) -> None:
    if message.from_user is None:
        return
    player = _player(storage, config, message.from_user)
    await message.answer(texts.stats_text(player), reply_markup=kb.back_menu())


async def cmd_top(message: Message, storage: Storage, config: Config) -> None:
    if message.from_user is None:
        return
    player = _player(storage, config, message.from_user)
    await message.answer(texts.top_text(storage.all(), player), reply_markup=kb.back_menu())


async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP_TEXT, reply_markup=kb.back_menu())


async def cmd_reset(message: Message) -> None:
    await message.answer(texts.RESET_TEXT, reply_markup=kb.reset_confirm())


# --- Кнопки ------------------------------------------------------------------


async def on_click(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    player = _player(storage, config, callback.from_user)
    result = do_click(player, time.time(), config.offline_limit_seconds)

    if result.crit:
        toast = f"💥 КРИТ! +{result.amount} 🍪"
    else:
        toast = f"+{result.amount} 🍪"
    await callback.answer(toast)

    _edit(callback, bot, editor, texts.main_text(player, show_name=_is_group(callback.message)), kb.main_menu())


async def on_menu_main(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    player = _player(storage, config, callback.from_user)
    _edit(callback, bot, editor, texts.main_text(player, show_name=_is_group(callback.message)), kb.main_menu())
    await callback.answer()


async def on_menu_shop(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    player = _player(storage, config, callback.from_user)
    _edit(callback, bot, editor, texts.shop_text(player), kb.shop_menu(player))
    await callback.answer()


async def on_menu_stats(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    player = _player(storage, config, callback.from_user)
    _edit(callback, bot, editor, texts.stats_text(player), kb.back_menu())
    await callback.answer()


async def on_menu_top(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    player = _player(storage, config, callback.from_user)
    _edit(callback, bot, editor, texts.top_text(storage.all(), player), kb.back_menu())
    await callback.answer()


async def on_buy(callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor) -> None:
    upgrade_id = callback.data.split(":", 1)[1]
    if upgrade_id not in UPGRADES:
        await callback.answer()
        return

    player = _player(storage, config, callback.from_user)
    upgrade = UPGRADES[upgrade_id]
    result = buy_upgrade(player, upgrade_id, time.time(), config.offline_limit_seconds)

    if result.status is BuyStatus.OK:
        toast = f"✅ {upgrade.name} — уровень {result.level}!"
    elif result.status is BuyStatus.NOT_ENOUGH:
        toast = f"❌ Не хватает {fmt(result.missing)} 🍪"
    else:
        toast = "🔝 Уже максимальный уровень"
    await callback.answer(toast)

    _edit(callback, bot, editor, texts.shop_text(player), kb.shop_menu(player))


async def on_reset_yes(
    callback: CallbackQuery, bot: Bot, storage: Storage, config: Config, editor: MessageEditor
) -> None:
    player = _player(storage, config, callback.from_user)
    player.reset()
    storage.mark_dirty(player)
    await callback.answer("🗑 Прогресс сброшен")
    _edit(callback, bot, editor, texts.main_text(player, show_name=_is_group(callback.message)), kb.main_menu())


def create_router() -> Router:
    """Собирает роутер со всеми обработчиками (новый экземпляр при каждом вызове)."""
    router = Router(name="game")

    router.message(CommandStart())(cmd_start)
    router.message(Command("stats"))(cmd_stats)
    router.message(Command("top"))(cmd_top)
    router.message(Command("help"))(cmd_help)
    router.message(Command("reset"))(cmd_reset)

    router.callback_query(F.data == "click")(on_click)
    router.callback_query(F.data == "menu:main")(on_menu_main)
    router.callback_query(F.data == "menu:shop")(on_menu_shop)
    router.callback_query(F.data == "menu:stats")(on_menu_stats)
    router.callback_query(F.data == "menu:top")(on_menu_top)
    router.callback_query(F.data.startswith("buy:"))(on_buy)
    router.callback_query(F.data == "reset:yes")(on_reset_yes)
    return router
