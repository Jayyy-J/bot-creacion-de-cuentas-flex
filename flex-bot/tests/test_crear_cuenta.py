import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from handlers.crear_cuenta import (
    start_crear_cuenta,
    recibir_nombre,
    recibir_correo,
    recibir_contrasena,
    recibir_foto_id,
    recibir_foto_persona,
    confirmar_creacion,
    CREAR_NOMBRE,
    CREAR_CORREO,
    CREAR_CONTRASENA,
    CREAR_FOTO_ID,
    CREAR_FOTO_PERSONA,
    CREAR_CONFIRMACION,
)
from telegram.ext import ConversationHandler

@pytest.mark.asyncio
async def test_start_crear_cuenta():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    res = await start_crear_cuenta(update, context)
    assert res == CREAR_NOMBRE
    assert "crear_cuenta" in context.user_data
    update.callback_query.answer.assert_called_once()

@pytest.mark.asyncio
async def test_recibir_nombre():
    update = AsyncMock()
    update.message.text = "John Doe"
    context = MagicMock()
    context.user_data = {"crear_cuenta": {}}

    res = await recibir_nombre(update, context)
    assert res == CREAR_CORREO
    assert context.user_data["crear_cuenta"]["nombre_titular"] == "John Doe"

@pytest.mark.asyncio
async def test_recibir_correo_success():
    update = AsyncMock()
    update.message.text = "john@example.com"
    context = MagicMock()
    context.user_data = {"crear_cuenta": {}}

    with patch("handlers.crear_cuenta.execute_query", AsyncMock(return_value=None)) as mock_db:
        res = await recibir_correo(update, context)
        assert res == CREAR_CONTRASENA
        assert context.user_data["crear_cuenta"]["correo"] == "john@example.com"

@pytest.mark.asyncio
async def test_recibir_correo_exists():
    update = AsyncMock()
    update.message.text = "john@example.com"
    context = MagicMock()
    context.user_data = {"crear_cuenta": {}}

    with patch("handlers.crear_cuenta.execute_query", AsyncMock(return_value={"1": 1})) as mock_db:
        res = await recibir_correo(update, context)
        assert res == CREAR_CORREO # remains in the state

@pytest.mark.asyncio
async def test_recibir_contrasena():
    update = AsyncMock()
    update.message.text = "mypass123"
    context = MagicMock()
    context.user_data = {"crear_cuenta": {}}

    with patch("handlers.crear_cuenta.encrypt_password", return_value=b"encrypted_bytes") as mock_crypt:
        res = await recibir_contrasena(update, context)
        assert res == CREAR_FOTO_ID
        assert context.user_data["crear_cuenta"]["contrasena_cifrada"] == b"encrypted_bytes"

@pytest.mark.asyncio
async def test_recibir_foto_id():
    update = AsyncMock()
    # Mocking photo list
    photo = AsyncMock()
    photo.file_id = "file123"
    update.message.photo = [photo]

    context = MagicMock()
    context.user_data = {"crear_cuenta": {}}

    # Mock get_file download_to_memory to write valid JPG header
    file_obj = AsyncMock()
    async def mock_download_to_memory(out):
        out.write(b"\xff\xd8\xff\xe0test")
    file_obj.download_to_memory = AsyncMock(side_effect=mock_download_to_memory)
    context.bot.get_file = AsyncMock(return_value=file_obj)

    res = await recibir_foto_id(update, context)
    assert res == CREAR_FOTO_PERSONA
    assert context.user_data["crear_cuenta"]["foto_id_bytes"] == b"\xff\xd8\xff\xe0test"
