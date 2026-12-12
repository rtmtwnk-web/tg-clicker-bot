"""Игровая механика кликера: игрок, улучшения и начисление печенья."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from enum import Enum

CRIT_MULTIPLIER = 10  # во сколько раз больше печенья даёт критический клик
CRIT_CHANCE_PER_LEVEL = 0.05  # +5 % к шансу крита за уровень
MAX_CRIT_CHANCE = 0.5  # шанс крита не растёт выше 50 %


class BuyStatus(str, Enum):
    OK = "ok"
    NOT_ENOUGH = "not_enough"
    MAX_LEVEL = "max_level"


@dataclass(frozen=True)
class Upgrade:
    """Улучшение, которое игрок покупает за печенье."""

    id: str
    emoji: str
    name: str
    effect: str  # что даёт один уровень
    base_cost: int  # цена первого уровня
    growth: float  # во сколько раз дорожает каждый следующий уровень
    value_per_level: int = 1  # размер эффекта одного уровня
    max_level: int | None = None  # None — уровень не ограничен

    def cost(self, level: int) -> int:
        """Цена покупки следующего уровня, если текущий — ``level``."""
        return math.ceil(self.base_cost * self.growth ** level)


# Цены и эффекты улучшений. Хотите другой баланс — меняйте числа здесь.
UPGRADES: dict[str, Upgrade] = {
    "power": Upgrade(
        id="power", emoji="🍪", name="Сила клика",
        effect="+1 к каждому клику", base_cost=15, growth=1.5,
    ),
    "auto": Upgrade(
        id="auto", emoji="🤖", name="Автокликер",
        effect="+1 в секунду", base_cost=60, growth=1.6,
    ),
    "farm": Upgrade(
        id="farm", emoji="🏭", name="Пекарня",
        effect="+10 в секунду", base_cost=500, growth=1.7, value_per_level=10,
    ),
    "crit": Upgrade(
        id="crit", emoji="💥", name="Критический клик",
        effect="+5 % шанс получить ×10", base_cost=120, growth=1.8, max_level=10,
    ),
}


@dataclass
class Player:
    user_id: int
    username: str | None = None
    first_name: str = ""
    balance: float = 0  # печенье, которое можно потратить
    total_earned: float = 0  # всё печенье, заработанное за всё время
    total_clicks: int = 0
    levels: dict[str, int] = field(default_factory=lambda: dict.fromkeys(UPGRADES, 0))
    last_update: float = field(default_factory=time.time)  # момент последнего начисления дохода
    created_at: float = field(default_factory=time.time)

    @property
    def click_power(self) -> int:
        """Печенье за один обычный клик."""
        return 1 + self.levels["power"]

    @property
    def income_per_second(self) -> float:
        """Пассивный доход от автокликеров и пекарен."""
        return (
            self.levels["auto"] * UPGRADES["auto"].value_per_level
            + self.levels["farm"] * UPGRADES["farm"].value_per_level
        )

    @property
    def crit_chance(self) -> float:
        return min(MAX_CRIT_CHANCE, self.levels["crit"] * CRIT_CHANCE_PER_LEVEL)

    def display_name(self) -> str:
        return f"@{self.username}" if self.username else (self.first_name or "Игрок")

    def reset(self) -> None:
        """Обнуляет прогресс, оставляя профиль."""
        self.balance = 0
        self.total_earned = 0
        self.total_clicks = 0
        self.levels = dict.fromkeys(UPGRADES, 0)
        self.last_update = time.time()


@dataclass(frozen=True)
class ClickResult:
    amount: int  # сколько печенья принёс клик
    crit: bool  # был ли клик критическим


@dataclass(frozen=True)
class BuyResult:
    status: BuyStatus
    cost: int  # цена улучшения на момент покупки
    level: int  # уровень улучшения после покупки
    missing: float = 0  # сколько печенья не хватило


def collect_passive(player: Player, now: float, offline_limit_seconds: float) -> float:
    """Начисляет пассивный доход, накопившийся с прошлого обращения игрока.

    Доход считается «лениво»: фоновых задач нет, поэтому бот ничего не делает,
    пока игрок неактивен. Возвращает сумму начисленного печенья.
    """
    elapsed = max(0.0, now - player.last_update)
    elapsed = min(elapsed, offline_limit_seconds)
    earned = player.income_per_second * elapsed
    player.balance += earned
    player.total_earned += earned
    player.last_update = now
    return earned


def do_click(player: Player, now: float, offline_limit_seconds: float, rng: random.Random | None = None) -> ClickResult:
    """Обрабатывает клик игрока и возвращает его результат."""
    collect_passive(player, now, offline_limit_seconds)

    crit = (rng or random).random() < player.crit_chance
    amount = player.click_power * (CRIT_MULTIPLIER if crit else 1)

    player.balance += amount
    player.total_earned += amount
    player.total_clicks += 1
    return ClickResult(amount=amount, crit=crit)


def buy_upgrade(player: Player, upgrade_id: str, now: float, offline_limit_seconds: float) -> BuyResult:
    """Пробует купить следующее улучшение. Печенье списывается только при успехе."""
    collect_passive(player, now, offline_limit_seconds)
    upgrade = UPGRADES[upgrade_id]
    level = player.levels[upgrade_id]

    if upgrade.max_level is not None and level >= upgrade.max_level:
        return BuyResult(BuyStatus.MAX_LEVEL, cost=0, level=level)

    cost = upgrade.cost(level)
    if player.balance < cost:
        return BuyResult(BuyStatus.NOT_ENOUGH, cost=cost, level=level, missing=cost - player.balance)

    player.balance -= cost
    player.levels[upgrade_id] = level + 1
    return BuyResult(BuyStatus.OK, cost=cost, level=level + 1)


def fmt(value: float) -> str:
    """Красивый вывод чисел: 1234 → «1 234», 1_500_000 → «1.5M»."""
    n = int(value)
    if n < 1_000_000:
        return f"{n:,}".replace(",", "\u202f")
    for divisor, suffix in ((1_000_000_000, "B"), (1_000_000, "M")):
        if n >= divisor:
            short = n / divisor
            if short >= 100:
                return f"{short:.0f}{suffix}"
            return f"{short:.1f}".rstrip("0").rstrip(".") + suffix
    return str(n)
