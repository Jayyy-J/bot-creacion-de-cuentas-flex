import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from handlers.actualizar_estado import (
    start_actualizar_estado,
    recibir_correo_busqueda,
    recibir_estado_seleccionado,
    recibir_motivo_y_finalizar,
    registrar_cambio_estado,
    ACT_BUSCAR_CORREO,
    ACT_ELEGIR_ESTADO,
    ACT_CAPTURAR_MOTIVO,
)
from telegram.ext import ConversationHandler

@pytest.mark.asyncio
async def test_start_actualizar_estado_admin():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    res = await start_actualizar_estado(update, context)
    assert res == ACT_BUSCAR_CORREO
    update.callback_query.answer.assert_called_once()

@pytest.mark.asyncio
async def test_start_actualizar_estado_employee_rejected():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 2, "nombre": "Emp User", "rol": "empleado"}}

    res = await start_actualizar_estado(update, context)
    assert res == ConversationHandler.END
    update.callback_query.answer.assert_called_with("❌ No tienes permisos para realizar esta acción.", show_alert=True)

@pytest.mark.asyncio
async def test_recibir_correo_busqueda():
    update = AsyncMock()
    update.message.text = "acc@example.com"
    context = MagicMock()
    context.user_data = {"actualizar_estado": {}}

    mock_acc = {
        "id": 10,
        "nombre_titular": "John Owner",
        "correo": "acc@example.com",
        "estado": "DISPONIBLE"
    }

    with patch("handlers.actualizar_estado.execute_query", AsyncMock(return_value=mock_acc)):
        res = await recibir_correo_busqueda(update, context)
        assert res == ACT_ELEGIR_ESTADO
        assert context.user_data["actualizar_estado"]["cuenta"] == mock_acc

@pytest.mark.asyncio
async def test_registrar_cambio_estado_and_notifications():
    bot_context = MagicMock()
    bot_context.bot.send_message = AsyncMock()

    acc_res = {"nombre_titular": "John", "correo": "john@gmail.com", "estado": "DISPONIBLE"}
    admin_list = [{"telegram_id": 999111}]

    # execute_query order of execution:
    # 1. Fetch current status
    # 2. Update status
    # 3. Log in history
    # 4. Fetch active admins
    with patch("handlers.actualizar_estado.execute_query", AsyncMock(side_effect=[acc_res, None, None, admin_list])) as mock_db:
        await registrar_cambio_estado(
            cuenta_id=5,
            estado_nuevo="RECHAZADA",
            usuario_id=1,
            motivo="Rejected ID photo",
            bot_context=bot_context
        )

        # Check that DB was queried for details and updated
        assert mock_db.call_count == 4
        # Check that admin was notified
        bot_context.bot.send_message.assert_called_once()
        called_args, called_kwargs = bot_context.bot.send_message.call_args
        assert called_kwargs["chat_id"] == 999111
        assert "RECHAZADA" in called_kwargs["text"]
        assert "Rejected ID photo" in called_kwargs["text"]
