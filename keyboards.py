"""Инлайн-клавиатуры бота."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from game import UPGRADES, Player, fmt


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🖱 КЛИК!", callback_data="click")],
        [
            InlineKeyboardButton(text="⬆️ Улучшения", callback_data="menu:shop"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="menu:stats"),
        ],
        [InlineKeyboardButton(text="🏆 Топ игроков", callback_data="menu:top")],
    ])


def back_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩️ Назад", callback_data="menu:main")],
    ])


def shop_menu(player: Player) -> InlineKeyboardMarkup:
    rows = []
    for upgrade in UPGRADES.values():
        level = player.levels[upgrade.id]
        if upgrade.max_level is not None and level >= upgrade.max_level:
            label = f"{upgrade.emoji} {upgrade.name} — МАКС"
        else:
            label = f"{upgrade.emoji} {upgrade.name} · {fmt(upgrade.cost(level))} 🍪"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"buy:{upgrade.id}")])
    rows.append([InlineKeyboardButton(text="↩️ Назад", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reset_confirm() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, сбросить", callback_data="reset:yes")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="menu:main")],
    ])
