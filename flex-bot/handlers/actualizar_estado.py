import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from db.connection import execute_query
from handlers.auth import check_user_session
from utils.validators import validate_email

logger = logging.getLogger(__name__)

# States
(
    ACT_BUSCAR_CORREO,
    ACT_ELEGIR_ESTADO,
    ACT_CAPTURAR_MOTIVO,
) = range(20, 23)

async def registrar_cambio_estado(cuenta_id: int, estado_nuevo: str, usuario_id: int, motivo: str = None, bot_context: ContextTypes.DEFAULT_TYPE = None):
    """
    Decoupled helper to update account status, record history, and notify admins.
    This can be invoked from manual admin action or from a future IMAP job.
    """
    # 1. Fetch current status
    acc = await execute_query("SELECT nombre_titular, correo, estado FROM cuentas WHERE id = %s", (cuenta_id,), fetch="one")
    if not acc:
        raise ValueError(f"Account ID {cuenta_id} not found.")

    estado_anterior = acc["estado"]

    # 2. Update status
    await execute_query(
        "UPDATE cuentas SET estado = %s WHERE id = %s",
        (estado_nuevo, cuenta_id)
    )

    # 3. Log in history
    await execute_query(
        "INSERT INTO historial_estados (cuenta_id, estado_anterior, estado_nuevo, usuario_id, motivo) "
        "VALUES (%s, %s, %s, %s, %s)",
        (cuenta_id, estado_anterior, estado_nuevo, usuario_id, motivo or "")
    )

    # 4. Notify active admins if RECHAZADA or ESPERANDO_DATOS_PAGO
    if estado_nuevo in ["RECHAZADA", "ESPERANDO_DATOS_PAGO"] and bot_context is not None:
        try:
            admins = await execute_query(
                "SELECT telegram_id FROM usuarios WHERE rol = 'admin' AND activo = TRUE AND telegram_id IS NOT NULL",
                fetch="all"
            )

            alert_msg = (
                f"🚨 *AVISO DE CAMBIO DE ESTADO*\n\n"
                f"La cuenta de *{acc['nombre_titular']}* ({acc['correo']}) "
                f"ha cambiado a *{estado_nuevo}*.\n\n"
                f"👤 *Modificado por ID:* {usuario_id}\n"
                f"📝 *Motivo:* {motivo or 'Sin motivo'}"
            )

            for admin in admins:
                try:
                    await bot_context.bot.send_message(
                        chat_id=admin["telegram_id"],
                        text=alert_msg,
                        parse_mode="Markdown"
                    )
                except Exception as ex:
                    logger.warning(f"Could not notify admin {admin['telegram_id']}: {ex}")
        except Exception as e:
            logger.error(f"Failed to fetch admins or dispatch alerts: {e}")

async def start_actualizar_estado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for updating account status."""
    if not await check_user_session(update, context):
        return ConversationHandler.END

    user = context.user_data["usuario"]
    if user["rol"] != "admin":
        await update.callback_query.answer("❌ No tienes permisos para realizar esta acción.", show_alert=True)
        return ConversationHandler.END

    await update.callback_query.answer()
    context.user_data["actualizar_estado"] = {}

    await update.callback_query.message.reply_text(
        "🔄 *Actualizar estado manual*\n\n"
        "Por favor, introduce el *Correo electrónico* de la cuenta que deseas modificar:"
    )
    return ACT_BUSCAR_CORREO

async def recibir_correo_busqueda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Finds account by email and displays status selection."""
    correo = update.message.text.strip().lower()

    if not validate_email(correo):
        await update.message.reply_text("❌ Formato de correo inválido. Inténtalo de nuevo (o /cancelar):")
        return ACT_BUSCAR_CORREO

    try:
        acc = await execute_query("SELECT * FROM cuentas WHERE correo = %s", (correo,), fetch="one")
    except Exception as e:
        logger.error(f"Error fetching account for status update: {e}")
        await update.message.reply_text("Error consultando base de datos. Inténtalo de nuevo:")
        return ACT_BUSCAR_CORREO

    if not acc:
        await update.message.reply_text("❌ No se encontró ninguna cuenta con ese correo. Inténtalo de nuevo:")
        return ACT_BUSCAR_CORREO

    context.user_data["actualizar_estado"]["cuenta"] = acc

    # Render account details and display states buttons
    text = (
        f"📋 *Cuenta encontrada*\n"
        f"👤 *Titular:* {acc['nombre_titular']}\n"
        f"📧 *Correo:* {acc['correo']}\n"
        f"📌 *Estado actual:* {acc['estado']}\n\n"
        "Selecciona el *Nuevo estado* para la cuenta:"
    )

    from handlers.consultar_estado import ESTADOS_POSIBLES
    keyboard = []
    for i in range(0, len(ESTADOS_POSIBLES), 2):
        row = [
            InlineKeyboardButton(ESTADOS_POSIBLES[i], callback_data=f"act_estado:{ESTADOS_POSIBLES[i]}"),
        ]
        if i + 1 < len(ESTADOS_POSIBLES):
            row.append(InlineKeyboardButton(ESTADOS_POSIBLES[i+1], callback_data=f"act_estado:{ESTADOS_POSIBLES[i+1]}"))
        keyboard.append(row)

    await update.message.reply_text(
        text=text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ACT_ELEGIR_ESTADO

async def recibir_estado_seleccionado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Saves the selected status and prompts for an optional motif."""
    query_cb = update.callback_query
    await query_cb.answer()

    # Extract status
    try:
        nuevo_estado = query_cb.data.split(":")[1]
    except Exception as e:
        logger.error(f"Error parsing chosen status: {e}")
        await query_cb.message.reply_text("Error de navegación.")
        return ConversationHandler.END

    context.user_data["actualizar_estado"]["nuevo_estado"] = nuevo_estado

    await query_cb.message.reply_text(
        f"Has seleccionado el estado: *{nuevo_estado}*.\n\n"
        "Por favor, escribe el *Motivo del cambio* (o envía /omitir si no deseas agregar notas):",
        parse_mode="Markdown"
    )
    return ACT_CAPTURAR_MOTIVO

async def recibir_motivo_y_finalizar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures motif, invokes Decoupled Helper to save changes and notifies admins."""
    motivo = update.message.text.strip()

    # Check if they skipped
    if motivo.lower() == "/omitir":
        motivo = "Sin motivo especificado"

    state_data = context.user_data["actualizar_estado"]
    cuenta = state_data["cuenta"]
    nuevo_estado = state_data["nuevo_estado"]
    user = context.user_data["usuario"]

    try:
        # Use our decoupled registrar helper!
        await registrar_cambio_estado(
            cuenta_id=cuenta["id"],
            estado_nuevo=nuevo_estado,
            usuario_id=user["id"],
            motivo=motivo,
            bot_context=context
        )

        await update.message.reply_text(
            f"✅ *Estado actualizado exitosamente!*\n"
            f"La cuenta ha pasado de *{cuenta['estado']}* a *{nuevo_estado}*.",
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Error executing registrar_cambio_estado helper: {e}")
        await update.message.reply_text("❌ Ocurrió un error guardando el cambio de estado.")

    # Clean up and return to menu
    context.user_data.pop("actualizar_estado", None)
    from handlers.menu import mostrar_menu
    await mostrar_menu(update, context)
    return ConversationHandler.END

async def cancelar_actualizacion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Aborts status update and returns to menu."""
    await update.message.reply_text("❌ Actualización de estado cancelada.")
    context.user_data.pop("actualizar_estado", None)

    from handlers.menu import mostrar_menu
    await mostrar_menu(update, context)
    return ConversationHandler.END

# Export ConversationHandler
actualizar_estado_conv_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_actualizar_estado, pattern="^menu_actualizar_estado$")],
    states={
        ACT_BUSCAR_CORREO: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_correo_busqueda),
            CommandHandler("cancelar", cancelar_actualizacion)
        ],
        ACT_ELEGIR_ESTADO: [
            CallbackQueryHandler(recibir_estado_seleccionado, pattern="^act_estado:"),
            CommandHandler("cancelar", cancelar_actualizacion)
        ],
        ACT_CAPTURAR_MOTIVO: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_motivo_y_finalizar),
            CommandHandler("omitir", recibir_motivo_y_finalizar),
            CommandHandler("cancelar", cancelar_actualizacion)
        ]
    },
    fallbacks=[CommandHandler("cancelar", cancelar_actualizacion)],
    allow_reentry=True
)
