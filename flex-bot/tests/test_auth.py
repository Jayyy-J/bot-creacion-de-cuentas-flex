import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from handlers.auth import start_command, recibir_codigo, timeout_callback, ESPERANDO_CODIGO
from telegram.ext import ConversationHandler

@pytest.mark.asyncio
async def test_start_command():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"key": "old_data"}

    # Run start_command
    res = await start_command(update, context)

    assert res == ESPERANDO_CODIGO
    assert context.user_data == {"intentos_fallidos": 0}
    update.message.reply_text.assert_called_once()

@pytest.mark.asyncio
async def test_recibir_codigo_success():
    update = AsyncMock()
    update.message.text = "1234"
    update.effective_user.id = 11111
    update.effective_user.username = "testuser"

    context = MagicMock()
    context.user_data = {"intentos_fallidos": 0}

    mock_user = {
        "id": 1,
        "nombre": "Admin User",
        "rol": "admin",
        "codigo": "1234",
    }

    # First query is SELECT (returns mock_user)
    # Second query is UPDATE conflicting telegram_id
    # Third query is UPDATE user telegram_id
    with patch("handlers.auth.execute_query", AsyncMock(side_effect=[mock_user, None, None])) as mock_exec:
        res = await recibir_codigo(update, context)
        assert res == ConversationHandler.END
        assert context.user_data["usuario"]["nombre"] == "Admin User"
        assert context.user_data["usuario"]["rol"] == "admin"
        assert context.user_data["intentos_fallidos"] == 0

@pytest.mark.asyncio
async def test_recibir_codigo_failure():
    update = AsyncMock()
    update.message.text = "9999"
    update.effective_user.id = 11111

    context = MagicMock()
    context.user_data = {"intentos_fallidos": 0}

    with patch("handlers.auth.execute_query", AsyncMock(return_value=None)):
        # Attempt 1
        res = await recibir_codigo(update, context)
        assert res == ESPERANDO_CODIGO
        assert context.user_data["intentos_fallidos"] == 1

        # Attempt 2
        res = await recibir_codigo(update, context)
        assert res == ESPERANDO_CODIGO
        assert context.user_data["intentos_fallidos"] == 2

        # Attempt 3 - Limit reached
        res = await recibir_codigo(update, context)
        assert res == ConversationHandler.END
        assert context.user_data == {} # cleared on failure end

@pytest.mark.asyncio
async def test_timeout_callback():
    update = AsyncMock()
    update.effective_chat.id = 12345
    context = MagicMock()
    context.user_data = {"usuario": "some_data"}
    context.bot.send_message = AsyncMock()

    res = await timeout_callback(update, context)
    assert res == ESPERANDO_CODIGO
    assert context.user_data == {}
    context.bot.send_message.assert_called_once()
