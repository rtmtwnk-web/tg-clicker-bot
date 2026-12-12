"""Тесты игровой механики: клики, криты, пассивный доход, покупки."""

import random

import pytest

from game import UPGRADES, BuyStatus, Player, buy_upgrade, collect_passive, do_click, fmt


def make_player(**kwargs) -> Player:
    return Player(user_id=1, username="tester", first_name="Тест", **kwargs)


class TestClick:
    def test_first_click_gives_one(self):
        player = make_player()
        result = do_click(player, now=100.0, offline_limit_seconds=86400)
        assert result.amount == 1
        assert result.crit is False
        assert player.balance == 1
        assert player.total_clicks == 1

    def test_power_adds_to_click(self):
        player = make_player(levels={**dict.fromkeys(UPGRADES, 0), "power": 4})
        result = do_click(player, now=100.0, offline_limit_seconds=86400)
        assert result.amount == 5

    def test_crit_multiplies_click(self):
        player = make_player(levels={**dict.fromkeys(UPGRADES, 0), "crit": 10, "power": 2})
        result = do_click(player, now=100.0, offline_limit_seconds=86400, rng=FixedRng(0.0))
        assert result.crit is True
        assert result.amount == 30

    def test_no_crit_with_zero_level(self):
        player = make_player()
        # Даже при «минимальном» броске без улучшения крита не будет
        result = do_click(player, now=100.0, offline_limit_seconds=86400, rng=FixedRng(0.0))
        assert result.crit is False


class FixedRng(random.Random):
    """Генератор, который всегда возвращает заданное значение."""

    def __init__(self, value: float) -> None:
        super().__init__()
        self._value = value

    def random(self) -> float:
        return self._value


class TestPassiveIncome:
    def test_income_accrues_between_clicks(self):
        player = make_player(levels={**dict.fromkeys(UPGRADES, 0), "auto": 2, "farm": 1}, last_update=100.0)
        earned = collect_passive(player, now=110.0, offline_limit_seconds=86400)
        assert earned == pytest.approx((2 + 10) * 10)
        assert player.income_per_second == 12
        assert player.last_update == 110.0

    def test_offline_income_is_capped(self):
        player = make_player(levels={**dict.fromkeys(UPGRADES, 0), "auto": 1}, last_update=0.0)
        earned = collect_passive(player, now=1_000_000, offline_limit_seconds=100)
        assert earned == 100

    def test_no_income_without_upgrades(self):
        player = make_player(last_update=0.0)
        assert collect_passive(player, now=1_000_000, offline_limit_seconds=86400) == 0
        assert player.balance == 0


class TestBuy:
    @pytest.mark.parametrize("upgrade_id", list(UPGRADES))
    def test_cost_grows(self, upgrade_id):
        upgrade = UPGRADES[upgrade_id]
        assert upgrade.cost(0) == upgrade.base_cost
        assert upgrade.cost(1) > upgrade.cost(0)

    def test_buy_success(self):
        player = make_player(balance=100, last_update=50.0)
        result = buy_upgrade(player, "power", now=60.0, offline_limit_seconds=86400)
        assert result.status is BuyStatus.OK
        assert result.level == 1
        assert player.balance == 100 - UPGRADES["power"].cost(0)
        assert player.levels["power"] == 1

    def test_buy_not_enough(self):
        player = make_player(balance=1, last_update=50.0)
        result = buy_upgrade(player, "auto", now=60.0, offline_limit_seconds=86400)
        assert result.status is BuyStatus.NOT_ENOUGH
        assert result.missing == UPGRADES["auto"].cost(0) - 1
        assert player.balance == 1
        assert player.levels["auto"] == 0

    def test_buy_max_level(self):
        player = make_player(balance=10**9, levels={**dict.fromkeys(UPGRADES, 0), "crit": 10})
        result = buy_upgrade(player, "crit", now=60.0, offline_limit_seconds=86400)
        assert result.status is BuyStatus.MAX_LEVEL
        assert player.balance == 10**9

    def test_crit_chance_is_capped(self):
        player = make_player(levels={**dict.fromkeys(UPGRADES, 0), "crit": 10})
        assert player.crit_chance == 0.5

    def test_reset_keeps_profile(self):
        player = make_player(balance=500, total_earned=900, total_clicks=42, levels={**dict.fromkeys(UPGRADES, 0), "auto": 3})
        player.reset()
        assert player.balance == 0 and player.total_earned == 0 and player.total_clicks == 0
        assert set(player.levels.values()) == {0}
        assert player.user_id == 1 and player.username == "tester"


class TestFmt:
    @pytest.mark.parametrize("value, expected", [
        (0, "0"), (999, "999"), (1234, "1\u202f234"), (999_999, "999\u202f999"),
        (1_000_000, "1M"), (1_500_000, "1.5M"), (2_340_000, "2.3M"), (120_000_000, "120M"), (1_000_000_000, "1B"),
    ])
    def test_fmt(self, value, expected):
        assert fmt(value) == expected
