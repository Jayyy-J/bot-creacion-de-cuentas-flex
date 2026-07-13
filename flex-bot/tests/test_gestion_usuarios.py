import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from handlers.gestion_usuarios import (
    mostrar_gestion_usuarios,
    start_agregar_usuario,
    recibir_nombre_usuario,
    recibir_rol_usuario,
    recibir_codigo_usuario,
    mostrar_lista_desactivar,
    confirmar_desactivacion,
    ADD_USER_NOMBRE,
    ADD_USER_ROL,
    ADD_USER_CODIGO,
)
from telegram.ext import ConversationHandler

@pytest.mark.asyncio
async def test_mostrar_gestion_usuarios():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    mock_users = [
        {"nombre": "Admin User", "codigo": "1111", "rol": "admin", "activo": True},
        {"nombre": "Emp User", "codigo": "2222", "rol": "empleado", "activo": True}
    ]

    with patch("handlers.gestion_usuarios.execute_query", AsyncMock(return_value=mock_users)):
        await mostrar_gestion_usuarios(update, context)
        update.callback_query.answer.assert_called_once()
        update.callback_query.message.edit_text.assert_called_once()

        called_args, called_kwargs = update.callback_query.message.edit_text.call_args
        assert "Admin User" in called_kwargs["text"]
        assert "Emp User" in called_kwargs["text"]

@pytest.mark.asyncio
async def test_start_agregar_usuario():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    res = await start_agregar_usuario(update, context)
    assert res == ADD_USER_NOMBRE
    assert context.user_data["add_user"] == {}

@pytest.mark.asyncio
async def test_recibir_nombre_usuario():
    update = AsyncMock()
    update.message.text = "New Employee"
    context = MagicMock()
    context.user_data = {"add_user": {}}

    res = await recibir_nombre_usuario(update, context)
    assert res == ADD_USER_ROL
    assert context.user_data["add_user"]["nombre"] == "New Employee"

@pytest.mark.asyncio
async def test_recibir_rol_usuario():
    update = AsyncMock()
    update.callback_query.data = "add_rol:empleado"
    context = MagicMock()
    context.user_data = {"add_user": {"nombre": "New Employee"}}

    res = await recibir_rol_usuario(update, context)
    assert res == ADD_USER_CODIGO
    assert context.user_data["add_user"]["rol"] == "empleado"

@pytest.mark.asyncio
async def test_recibir_codigo_usuario():
    update = AsyncMock()
    update.message.text = "1234"
    context = MagicMock()
    context.user_data = {
        "usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"},
        "add_user": {"nombre": "New Employee", "rol": "empleado"}
    }

    mock_users_list = [] # returned when displaying user list again

    # 1. Check code exists (returns None)
    # 2. Insert user (returns None)
    # 3. Query all users (returns list)
    with patch("handlers.gestion_usuarios.execute_query", AsyncMock(side_effect=[None, None, mock_users_list])):
        res = await recibir_codigo_usuario(update, context)
        assert res == ConversationHandler.END
        assert "add_user" not in context.user_data

@pytest.mark.asyncio
async def test_mostrar_lista_desactivar():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    mock_active_users = [{"id": 2, "nombre": "Emp", "rol": "empleado"}]
    with patch("handlers.gestion_usuarios.execute_query", AsyncMock(return_value=mock_active_users)):
        await mostrar_lista_desactivar(update, context)
        update.callback_query.answer.assert_called_once()
        update.callback_query.message.edit_text.assert_called_once()

@pytest.mark.asyncio
async def test_confirmar_desactivacion():
    update = AsyncMock()
    update.callback_query.data = "usr_desact:10"
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    # 1. Update user to inactive (None)
    # 2. Fetch all users for display (empty list)
    with patch("handlers.gestion_usuarios.execute_query", AsyncMock(side_effect=[None, []])):
        await confirmar_desactivacion(update, context)
        assert update.callback_query.answer.call_count == 2
        # Verify it lists users after deactivating
        assert update.callback_query.data == "menu_gestionar_usuarios"
