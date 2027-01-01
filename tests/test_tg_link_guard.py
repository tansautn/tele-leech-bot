"""Telegram links are read only from chats in AUTHORIZED_CHATS."""

from bot.helper.telegram_helper.message_utils import is_tg_link_chat_allowed


def test_listed_chat_allowed():
    assert is_tg_link_chat_allowed(-1001234, {-1001234: []})


def test_unlisted_chat_denied():
    assert not is_tg_link_chat_allowed(-1009999, {-1001234: []})


def test_private_user_chat_denied_unless_listed():
    assert not is_tg_link_chat_allowed(55555, {-1001234: []})
    assert is_tg_link_chat_allowed(55555, {55555: []})
