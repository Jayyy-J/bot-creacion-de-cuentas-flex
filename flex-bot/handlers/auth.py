import logging
from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    filters,
)
from db.connection import execute_query
from config import SESSION_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)

# Conversation states
ESPERANDO_CODIGO = 1

def get_menu_keyboard(rol: str):
    """Generates the InlineKeyboardMarkup menu based on the user's role."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    keyboard = []
    if rol == "empleado":
        keyboard = [
            [InlineKeyboardButton("🆕 Crear cuenta", callback_data="menu_crear_cuenta")],
            [InlineKeyboardButton("🔍 Consultar estado de cuentas", callback_data="menu_consultar_estado")]
        ]
    elif rol == "admin":
        keyboard = [
            [InlineKeyboardButton("🆕 Crear cuenta", callback_data="menu_crear_cuenta")],
            [InlineKeyboardButton("🔍 Consultar estado de cuentas", callback_data="menu_consultar_estado")],
            [InlineKeyboardButton("🔄 Actualizar estado manual", callback_data="menu_actualizar_estado")],
            [InlineKeyboardButton("👤 Gestionar usuarios", callback_data="menu_gestionar_usuarios")],
            [InlineKeyboardButton("📊 Reporte por estado", callback_data="menu_reporte_estado")]
        ]
    return InlineKeyboardMarkup(keyboard)

def remove_inactivity_job(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Removes existing inactivity timer job for user."""
    if not context.job_queue:
        return
    jobs = context.job_queue.get_jobs_by_name(f"inactivity_{chat_id}")
    for job in jobs:
        job.schedule_removal()

async def notify_inactivity_timeout(context: ContextTypes.DEFAULT_TYPE):
    """Callback for the job scheduler when inactivity timeout is reached."""
    job = context.job
    chat_id = job.chat_id

    # Reset/clear session for this user
    user_data = context.application.user_data.get(chat_id)
    if user_data:
        user_data.clear()

    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text="Sesión cerrada por inactividad. Por favor, introduce tu código de 4 dígitos para iniciar sesión:"
        )
    except Exception as e:
        logger.warning(f"Could not notify timeout to user {chat_id}: {e}")

def reset_inactivity_timeout(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Schedules or resets the inactivity timer on user interaction."""
    if not context.job_queue:
        return
    remove_inactivity_job(chat_id, context)
    context.job_queue.run_once(
        notify_inactivity_timeout,
        when=SESSION_TIMEOUT_SECONDS,
        chat_id=chat_id,
        name=f"inactivity_{chat_id}"
    )

async def check_user_session(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Helper to check if user has an active authenticated session in context.user_data."""
    if not context.user_data or "usuario" not in context.user_data:
        msg = "No tienes una sesión activa. Por favor, inicia sesión con /start"
        if update.callback_query:
            await update.callback_query.answer(msg, show_alert=True)
            await update.callback_query.message.reply_text(msg)
        elif update.effective_message:
            await update.effective_message.reply_text(msg)
        return False

    # Reset inactivity timeout on successful interaction
    if update.effective_user:
        reset_inactivity_timeout(update.effective_user.id, context)
    return True

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for /start command."""
    # Reset session on /start
    context.user_data.clear()
    context.user_data["intentos_fallidos"] = 0
    if update.effective_user:
        remove_inactivity_job(update.effective_user.id, context)

    await update.message.reply_text(
        "¡Bienvenido al CRM de Amazon Flex!\n\n"
        "Por favor, introduce tu código de acceso de 4 dígitos:"
    )
    return ESPERANDO_CODIGO

async def recibir_codigo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles 4-digit code input."""
    codigo = update.message.text.strip()
    telegram_id = update.effective_user.id
    username_telegram = update.effective_user.username or ""

    # Simple length and digit validation
    if len(codigo) != 4 or not codigo.isdigit():
        await update.message.reply_text("El código debe tener exactamente 4 dígitos. Inténtalo de nuevo:")
        return ESPERANDO_CODIGO

    # Query database for matching active user
    query = "SELECT * FROM usuarios WHERE codigo = %s AND activo = TRUE"
    try:
        user = await execute_query(query, (codigo,), fetch="one")
    except Exception as e:
        logger.error(f"Error checking code in DB: {e}")
        await update.message.reply_text("Error de conexión a la base de datos. Inténtalo más tarde.")
        return ConversationHandler.END

    if user:
        # Save / update telegram information
        try:
            # Clear conflicting telegram_id to maintain UNIQUE constraint
            await execute_query("UPDATE usuarios SET telegram_id = NULL WHERE telegram_id = %s", (telegram_id,))
            await execute_query(
                "UPDATE usuarios SET telegram_id = %s, username_telegram = %s, intentos_fallidos = 0 WHERE id = %s",
                (telegram_id, username_telegram, user["id"])
            )
        except Exception as e:
            logger.error(f"Error updating user telegram details: {e}")

        # Store in session memory
        user_session = {
            "id": user["id"],
            "nombre": user["nombre"],
            "rol": user["rol"],
            "telegram_id": telegram_id,
            "username_telegram": username_telegram,
        }
        context.user_data["usuario"] = user_session
        context.user_data["intentos_fallidos"] = 0
        reset_inactivity_timeout(telegram_id, context)

        reply_markup = get_menu_keyboard(user["rol"])
        await update.message.reply_text(
            f"¡Hola {user['nombre']}! Has iniciado sesión correctamente como *{user['rol']}*.",
            parse_mode="Markdown",
            reply_markup=reply_markup
        )
        return ConversationHandler.END
    else:
        # Increment failed attempts
        intentos = context.user_data.get("intentos_fallidos", 0) + 1
        context.user_data["intentos_fallidos"] = intentos

        if intentos >= 3:
            await update.message.reply_text(
                "Has superado el límite de 3 intentos fallidos. Conversación finalizada.\n"
                "Por favor, contacta a un administrador para obtener asistencia."
            )
            context.user_data.clear()
            return ConversationHandler.END
        else:
            await update.message.reply_text(
                f"Código incorrecto o usuario inactivo. Inténtalo de nuevo (Intento {intentos}/3):\n"
                "O contacta a un administrador si crees que es un error."
            )
            return ESPERANDO_CODIGO

async def timeout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles conversation/session inactivity timeout."""
    context.user_data.clear()
    if update.effective_chat:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Sesión cerrada por inactividad. Por favor, introduce tu código de 4 dígitos para iniciar sesión:"
        )
    return ESPERANDO_CODIGO

# Authentication Conversation Handler definition
auth_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("start", start_command)],
    states={
        ESPERANDO_CODIGO: [MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_codigo)],
        ConversationHandler.TIMEOUT: [MessageHandler(filters.ALL, timeout_callback)]
    },
    fallbacks=[CommandHandler("start", start_command)],
    conversation_timeout=SESSION_TIMEOUT_SECONDS,
    allow_reentry=True
)
