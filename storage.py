"""Хранилище игроков: SQLite на диске + быстрый кэш в памяти."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import aiosqlite

from game import UPGRADES, Player

_SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    user_id      INTEGER PRIMARY KEY,
    username     TEXT,
    first_name   TEXT NOT NULL,
    balance      REAL NOT NULL DEFAULT 0,
    total_earned REAL NOT NULL DEFAULT 0,
    total_clicks INTEGER NOT NULL DEFAULT 0,
    levels       TEXT NOT NULL DEFAULT '{}',
    last_update  REAL NOT NULL,
    created_at   REAL NOT NULL
);
"""

_SELECT_ALL = "SELECT user_id, username, first_name, balance, total_earned, total_clicks, levels, last_update, created_at FROM players"
_UPSERT = """
INSERT OR REPLACE INTO players
    (user_id, username, first_name, balance, total_earned, total_clicks, levels, last_update, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class Storage:
    """Держит всех игроков в памяти и периодически сбрасывает изменения в SQLite.

    Так клики обрабатываются мгновенно, а при перезапуске бота прогресс не теряется.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._db: aiosqlite.Connection | None = None
        self._players: dict[int, Player] = {}
        self._dirty: set[int] = set()
        self._lock = asyncio.Lock()

    async def open(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(str(self._path))
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.executescript(_SCHEMA)
        await self._db.commit()

        async with self._db.execute(_SELECT_ALL) as cursor:
            rows = await cursor.fetchall()
        for row in rows:
            player = _row_to_player(row)
            self._players[player.user_id] = player

    def get(self, user_id: int) -> Player | None:
        return self._players.get(user_id)

    def get_or_create(self, user_id: int, username: str | None, first_name: str) -> Player:
        """Возвращает игрока; если его ещё нет — заводит новый профиль."""
        player = self._players.get(user_id)
        if player is None:
            player = Player(user_id=user_id, username=username, first_name=first_name or "")
            self._players[user_id] = player
        elif player.username != username or player.first_name != (first_name or ""):
            # Пользователь сменил @username или имя — обновляем
            player.username = username
            player.first_name = first_name or ""
        self._dirty.add(user_id)
        return player

    def all(self) -> list[Player]:
        return list(self._players.values())

    def mark_dirty(self, player: Player) -> None:
        """Отмечает игрока, чьи изменения нужно сохранить на диске."""
        self._dirty.add(player.user_id)

    async def flush(self) -> None:
        """Записывает изменения всех «грязных» игроков в базу."""
        async with self._lock:
            if not self._dirty or self._db is None:
                return
            user_ids = list(self._dirty)
            self._dirty.clear()
            rows = [_player_to_row(self._players[user_id]) for user_id in user_ids if user_id in self._players]
            await self._db.executemany(_UPSERT, rows)
            await self._db.commit()

    async def close(self) -> None:
        await self.flush()
        if self._db is not None:
            await self._db.close()
            self._db = None


def _row_to_player(row: tuple) -> Player:
    user_id, username, first_name, balance, total_earned, total_clicks, levels, last_update, created_at = row
    stored_levels = json.loads(levels)
    return Player(
        user_id=user_id,
        username=username,
        first_name=first_name,
        balance=balance,
        total_earned=total_earned,
        total_clicks=total_clicks,
        levels={key: int(stored_levels.get(key, 0)) for key in UPGRADES},
        last_update=last_update,
        created_at=created_at,
    )


def _player_to_row(p: Player) -> tuple:
    return (
        p.user_id,
        p.username,
        p.first_name,
        p.balance,
        p.total_earned,
        p.total_clicks,
        json.dumps(p.levels),
        p.last_update,
        p.created_at,
    )
