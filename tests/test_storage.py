"""Тесты хранилища: создание игроков, сохранение и загрузка после перезапуска."""

import pytest

from game import collect_passive
from storage import Storage


async def test_get_or_create_and_persist(tmp_path):
    path = tmp_path / "db.sqlite"
    storage = Storage(path)
    await storage.open()

    player = storage.get_or_create(1, "alice", "Алиса")
    assert player.balance == 0 and player.user_id == 1
    assert storage.get(1) is player
    assert storage.get(999) is None

    player.balance = 42.5
    player.total_clicks = 7
    player.levels["power"] = 2
    storage.mark_dirty(player)
    await storage.flush()
    await storage.close()

    storage2 = Storage(path)
    await storage2.open()
    loaded = storage2.get(1)
    assert loaded is not None
    assert loaded.balance == 42.5
    assert loaded.total_clicks == 7
    assert loaded.levels["power"] == 2
    assert loaded.username == "alice"
    assert loaded.first_name == "Алиса"
    await storage2.close()


async def test_creates_missing_directory(tmp_path):
    """Хостинг передаёт путь внутри своего каталога данных — папку нужно создать."""
    path = tmp_path / "data" / "clicker.db"
    storage = Storage(path)
    await storage.open()
    assert path.exists()
    await storage.close()


async def test_profile_updates_username(tmp_path):
    storage = Storage(tmp_path / "db.sqlite")
    await storage.open()
    storage.get_or_create(1, "old", "Старое")
    player = storage.get_or_create(1, "new", "Новое")
    assert player.username == "new" and player.first_name == "Новое"
    await storage.close()


async def test_offline_income_after_restart(tmp_path):
    path = tmp_path / "db.sqlite"
    storage = Storage(path)
    await storage.open()
    player = storage.get_or_create(1, "bob", "Боб")
    player.levels["auto"] = 1
    player.last_update = 1000.0
    storage.mark_dirty(player)
    await storage.close()

    storage2 = Storage(path)
    await storage2.open()
    loaded = storage2.get(1)
    collect_passive(loaded, now=1010.0, offline_limit_seconds=86400)
    assert loaded.balance == pytest.approx(10)
    await storage2.close()
