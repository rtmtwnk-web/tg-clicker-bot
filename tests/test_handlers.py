"""Сквозные тесты обработчиков: обновления прогоняются через диспетчер с фейковой сессией."""

from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage

from game import UPGRADES
from conftest import ChatType, feed, make_click, make_message, make_update, make_user


def last_method(session, method_type):
    calls = [c for c in session.calls if isinstance(c, method_type)]
    assert calls, f"Не было вызовов {method_type.__name__}"
    return calls[-1]


async def test_start_creates_player_and_sends_menu(env):
    user = make_user()
    await feed(env, make_update(message=make_message(user, "/start")))

    sent = last_method(env.session, SendMessage)
    assert "Привет, <b>@tester</b>" in sent.text
    assert sent.reply_markup.inline_keyboard[0][0].callback_data == "click"
    assert env.storage.get(1) is not None


async def test_click_updates_balance(env):
    user = make_user()
    await feed(env, make_update(callback=make_click(user, "click")))

    toast = last_method(env.session, AnswerCallbackQuery)
    assert toast.text == "+1 🍪"
    edited = last_method(env.session, EditMessageText)
    assert "🍪 <b>1</b> печенья" in edited.text
    assert env.storage.get(1).balance == 1


async def test_click_in_group_shows_player_name(env):
    user = make_user(first_name="Алиса", username=None)
    await feed(env, make_update(callback=make_click(user, "click", chat_type=ChatType.GROUP)))
    edited = last_method(env.session, EditMessageText)
    assert "🖱 Играет: <b>Алиса</b>" in edited.text


async def test_shop_buy_and_back(env):
    user = make_user()
    player = env.storage.get_or_create(user.id, user.username, user.first_name)
    player.balance = 1000
    await feed(env, make_update(callback=make_click(user, "menu:shop")))

    edited = last_method(env.session, EditMessageText)
    assert "Баланс: <b>1\u202f000</b>" in edited.text
    assert edited.reply_markup.inline_keyboard[0][0].callback_data == "buy:power"

    await feed(env, make_update(callback=make_click(user, "buy:power")))
    assert last_method(env.session, AnswerCallbackQuery).text == "✅ Сила клика — уровень 1!"
    assert player.levels["power"] == 1
    assert player.balance == 1000 - UPGRADES["power"].cost(0)

    await feed(env, make_update(callback=make_click(user, "buy:power")))
    assert player.levels["power"] == 2
    assert player.balance == 1000 - UPGRADES["power"].cost(0) - UPGRADES["power"].cost(1)
    assert "ур. 2 · цена 34 🍪" in last_method(env.session, EditMessageText).text


async def test_buy_not_enough(env):
    user = make_user()
    await feed(env, make_update(callback=make_click(user, "buy:farm")))
    assert last_method(env.session, AnswerCallbackQuery).text == "❌ Не хватает 500 🍪"
    assert env.storage.get(1).levels["farm"] == 0


async def test_stats_top_help_and_reset(env):
    user = make_user()
    await feed(env, make_update(message=make_message(user, "/stats")))
    assert "Всего кликов: 0" in last_method(env.session, SendMessage).text

    await feed(env, make_update(message=make_message(user, "/top")))
    assert "🏆 <b>Топ игроков</b>" in last_method(env.session, SendMessage).text

    await feed(env, make_update(message=make_message(user, "/help")))
    assert "Как играть" in last_method(env.session, SendMessage).text

    player = env.storage.get(1)
    player.balance = 99
    await feed(env, make_update(callback=make_click(user, "reset:yes")))
    assert player.balance == 0
    assert last_method(env.session, AnswerCallbackQuery).text == "🗑 Прогресс сброшен"


async def test_names_are_escaped(env):
    user = make_user(first_name="<b>Хакер</b>", username=None)
    await feed(env, make_update(message=make_message(user, "/start")))
    assert "&lt;b&gt;Хакер&lt;/b&gt;" in last_method(env.session, SendMessage).text


async def test_unknown_buy_callback_is_ignored(env):
    user = make_user()
    await feed(env, make_update(callback=make_click(user, "buy:unknown")))
    assert last_method(env.session, AnswerCallbackQuery).text is None
    assert not [c for c in env.session.calls if isinstance(c, EditMessageText)]
