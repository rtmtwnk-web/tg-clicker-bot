"""Тесты чтения настроек: токен и расположение базы данных."""

from pathlib import Path

import pytest

from config import load_config
from conftest import TEST_TOKEN


def test_missing_token(monkeypatch, tmp_path):
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.chdir(tmp_path)  # чтобы файл .env из проекта не мешал
    with pytest.raises(RuntimeError, match="BOT_TOKEN"):
        load_config()


def test_token_is_trimmed(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOT_TOKEN", f"  {TEST_TOKEN} \n")
    assert load_config().bot_token == TEST_TOKEN


def test_database_defaults_to_project_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOT_TOKEN", TEST_TOKEN)
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    assert load_config().database_path == Path("clicker.db")


def test_database_follows_data_dir_of_hosting(monkeypatch, tmp_path):
    """Хостинг задаёт DATA_DIR — база должна лечь туда, иначе она пропадёт при деплое."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOT_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("DATA_DIR", "/app/data")
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    assert load_config().database_path == Path("/app/data/clicker.db")


def test_explicit_database_path_wins(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BOT_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("DATA_DIR", "/app/data")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "custom.db"))
    assert load_config().database_path == tmp_path / "custom.db"
