"""Все тексты, которые показывает бот. Разметка — HTML."""

from __future__ import annotations

from html import escape

from game import UPGRADES, Player, fmt


def main_text(player: Player, show_name: bool = False) -> str:
    """Главный экран: баланс и параметры клика."""
    lines = []
    if show_name:
        lines.append(f"🖱 Играет: <b>{escape(player.display_name())}</b>")
    lines.append(f"🍪 <b>{fmt(player.balance)}</b> печенья")
    income = f" · 🤖 +{fmt(player.income_per_second)}/сек" if player.income_per_second else ""
    lines.append(f"🖱 +{player.click_power} за клик{income}")
    if player.crit_chance:
        lines.append(f"💥 шанс крита ×10: {player.crit_chance:.0%}")
    return "\n".join(lines)


def welcome_text(player: Player, offline_earned: float, show_name: bool = False) -> str:
    lines = [f"Привет, <b>{escape(player.display_name())}</b>! 👋", ""]
    lines.append("Жми на кнопку и зарабатывай печенье 🍪")
    lines.append("Покупай улучшения — и печенье будет капать само.")
    lines += ["", main_text(player, show_name)]
    if offline_earned >= 1:
        lines += ["", f"💰 Пока тебя не было, автокликеры принесли <b>{fmt(offline_earned)}</b> 🍪"]
    return "\n".join(lines)


def shop_text(player: Player) -> str:
    lines = [f"🍪 Баланс: <b>{fmt(player.balance)}</b>", "", "Нажми на улучшение, чтобы купить его:"]
    for upgrade in UPGRADES.values():
        level = player.levels[upgrade.id]
        if upgrade.max_level is not None and level >= upgrade.max_level:
            price = "максимальный уровень"
        else:
            price = f"цена {fmt(upgrade.cost(level))} 🍪"
        lines.append(f"{upgrade.emoji} <b>{upgrade.name}</b> · ур. {level} · {price}")
        lines.append(f"    {upgrade.effect}")
    return "\n".join(lines)


def stats_text(player: Player) -> str:
    lines = [
        f"📊 Статистика — <b>{escape(player.display_name())}</b>",
        "",
        f"🍪 На балансе: {fmt(player.balance)}",
        f"💰 Всего заработано: {fmt(player.total_earned)}",
        f"🖱 Всего кликов: {fmt(player.total_clicks)}",
        f"⚡️ За клик: {player.click_power}",
        f"🤖 В секунду: {fmt(player.income_per_second)}",
        f"💥 Шанс крита: {player.crit_chance:.0%}",
        "",
        "Улучшения:",
    ]
    for upgrade in UPGRADES.values():
        lines.append(f"{upgrade.emoji} {upgrade.name} — ур. {player.levels[upgrade.id]}")
    return "\n".join(lines)


def top_text(players: list[Player], viewer: Player, limit: int = 10) -> str:
    """Таблица лидеров по всему заработанному печенью."""
    ranked = sorted(players, key=lambda p: p.total_earned, reverse=True)
    medals = ("🥇", "🥈", "🥉")

    lines = ["🏆 <b>Топ игроков</b> по заработанному печенью:", ""]
    for index, player in enumerate(ranked[:limit], start=1):
        place = medals[index - 1] if index <= len(medals) else f"{index}."
        lines.append(f"{place} {escape(player.display_name())} — {fmt(player.total_earned)} 🍪")

    viewer_place = next((i for i, p in enumerate(ranked, start=1) if p is viewer), None)
    if viewer_place is not None and viewer_place > limit:
        lines += ["", "⋮", f"{viewer_place}. {escape(viewer.display_name())} — {fmt(viewer.total_earned)} 🍪"]
    return "\n".join(lines)


HELP_TEXT = (
    "ℹ️ <b>Как играть</b>\n"
    "\n"
    "🍪 Жми <b>КЛИК!</b> — получай печенье.\n"
    "⬆️ Покупай улучшения: сила клика, автокликер, пекарня и крит.\n"
    "🤖 Автокликер и пекарня приносят печенье сами, даже когда ты офлайн "
    "(до 24 часов).\n"
    "💥 Критический клик даёт ×10 печенья.\n"
    "\n"
    "<b>Команды</b>\n"
    "/start — начать игру\n"
    "/stats — статистика\n"
    "/top — топ игроков\n"
    "/reset — сбросить прогресс"
)

RESET_TEXT = (
    "🗑 Сбросить весь прогресс?\n"
    "\n"
    "Печенье, клики и улучшения обнулятся. Это действие нельзя отменить."
)
