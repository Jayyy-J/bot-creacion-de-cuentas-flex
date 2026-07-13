import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from handlers.consultar_estado import (
    mostrar_seleccion_estados,
    consultar_estado_paginado,
    reporte_por_estado,
)

@pytest.mark.asyncio
async def test_mostrar_seleccion_estados():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    await mostrar_seleccion_estados(update, context)
    update.callback_query.answer.assert_called_once()
    update.callback_query.message.edit_text.assert_called_once()

@pytest.mark.asyncio
async def test_consultar_estado_paginado():
    update = AsyncMock()
    update.callback_query.data = "cons_est:DISPONIBLE:0"

    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    # DB mock values
    total_res = {"total": 12}
    accounts_res = [
        {"nombre_titular": "Account 1", "correo": "acc1@gmail.com"},
        {"nombre_titular": "Account 2", "correo": "acc2@gmail.com"},
    ]

    with patch("handlers.consultar_estado.execute_query", AsyncMock(side_effect=[total_res, accounts_res])):
        await consultar_estado_paginado(update, context)
        update.callback_query.answer.assert_called_once()
        update.callback_query.message.edit_text.assert_called_once()

        # Verify the text contents has pagination page numbers and user names
        called_args, called_kwargs = update.callback_query.message.edit_text.call_args
        assert "Account 1" in called_kwargs["text"]
        assert "Account 2" in called_kwargs["text"]
        assert "Página 1 de 3" in called_kwargs["text"]

@pytest.mark.asyncio
async def test_reporte_por_estado():
    update = AsyncMock()
    context = MagicMock()
    context.user_data = {"usuario": {"id": 1, "nombre": "Admin User", "rol": "admin"}}

    db_results = [
        {"estado": "DISPONIBLE", "cantidad": 5},
        {"estado": "ACTIVA", "cantidad": 10},
    ]

    with patch("handlers.consultar_estado.execute_query", AsyncMock(return_value=db_results)):
        await reporte_por_estado(update, context)
        update.callback_query.answer.assert_called_once()
        update.callback_query.message.edit_text.assert_called_once()

        called_args, called_kwargs = update.callback_query.message.edit_text.call_args
        assert "*DISPONIBLE:* 5" in called_kwargs["text"]
        assert "*ACTIVA:* 10" in called_kwargs["text"]
        assert "*Total general de cuentas:* 15" in called_kwargs["text"]
