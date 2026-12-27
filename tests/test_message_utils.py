"""Tests for bot.helper.telegram_helper.message_utils wrappers.

Catches signature-drift bugs like the one that produced:
    Message.edit_text() got an unexpected keyword argument 'rich_message'

The wrappers forward kwargs to Pyrogram (kurigram) methods. If a wrapper
passes a kwarg the real target does not accept, the call raises TypeError at
runtime. These tests mount the *real* Pyrogram signatures onto fake targets so
any such mismatch fails here instead of silently in production.
"""

import inspect
from types import SimpleNamespace

from pyrogram import Client
from pyrogram.types import Message, InputRichMessage

from bot.helper.telegram_helper import message_utils as mu


def _bound_sig(func):
    """Signature of a method as seen on an instance (drops leading ``self``)."""
    params = list(inspect.signature(func).parameters.values())
    if params and params[0].name == "self":
        params = params[1:]
    return inspect.Signature(params)


def _enforcing(reference):
    """Async callable that mimics `reference`'s arg-binding: a kwarg the real
    method would reject raises TypeError, just like a real call. Returns a
    sentinel on success so the caller's return value can be asserted."""
    sig = _bound_sig(reference)
    sentinel = object()

    async def _call(*args, **kwargs):
        sig.bind(*args, **kwargs)  # TypeError on unexpected/invalid kwargs
        return sentinel

    _call.sentinel = sentinel
    return _call


def _fake_message(**methods):
    """Minimal Message stand-in. `methods` maps attr name -> callable; a
    ``_client`` namespace is built from any ``client_*`` entries."""
    client_methods = {
        k[len("client_"):]: v for k, v in methods.items() if k.startswith("client_")
    }
    direct = {k: v for k, v in methods.items() if not k.startswith("client_")}
    return SimpleNamespace(
        chat=SimpleNamespace(id=12345),
        id=678,
        business_connection_id=None,
        _client=SimpleNamespace(**client_methods),
        **direct,
    )


# --- edit_message: the regression under test ---------------------------------

async def test_edit_message_rich_forwards_to_client():
    """rich_message must reach Client.edit_message_text (not the Message.edit
    shortcut, which lacks the param). This is the exact failing case."""
    target = _enforcing(Client.edit_message_text)
    msg = _fake_message(client_edit_message_text=target)
    result = await mu.edit_message(
        msg, None, None, block=False, rich_message=InputRichMessage(html="<b>x</b>")
    )
    assert result is target.sentinel


async def test_edit_message_plain_text_still_works():
    target = _enforcing(Client.edit_message_text)
    msg = _fake_message(client_edit_message_text=target)
    result = await mu.edit_message(msg, "hello", None)
    assert result is target.sentinel


async def test_edit_message_wraps_errors_as_string():
    """Non-Flood exceptions are logged and returned as str (callers branch on
    isinstance(result, str))."""
    async def boom(*a, **k):
        raise ValueError("Telegram says: [400 BAD]")

    msg = _fake_message(client_edit_message_text=boom)
    result = await mu.edit_message(msg, "x")
    assert isinstance(result, str) and "400" in result


# --- send wrappers: same signature-drift guard -------------------------------

async def test_send_message_matches_reply_signature():
    target = _enforcing(Message.reply)
    msg = _fake_message(reply=target)
    result = await mu.send_message(msg, "hello", None)
    assert result is target.sentinel


async def test_send_rich_message_matches_reply_rich_signature():
    target = _enforcing(Message.reply_rich)
    msg = _fake_message(reply_rich=target)
    result = await mu.send_rich_message(msg, InputRichMessage(html="<b>x</b>"), None)
    assert result is target.sentinel


async def test_send_file_matches_reply_document_signature():
    target = _enforcing(Message.reply_document)
    msg = _fake_message(reply_document=target)
    result = await mu.send_file(msg, "/tmp/f.txt", "cap")
    assert result is target.sentinel
