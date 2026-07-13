import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from handlers.auth import check_user_session, get_menu_keyboard

logger = logging.getLogger(__name__)

async def mostrar_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays the role-appropriate inline menu to the user."""
    # Verify session
    if not await check_user_session(update, context):
        return

    user = context.user_data["usuario"]
    rol = user["rol"]
    nombre = user["nombre"]

    text = (
        f"👤 *Usuario:* {nombre}\n"
        f"🔑 *Rol:* {rol.capitalize()}\n\n"
        "Selecciona una opción del menú:"
    )

    reply_markup = get_menu_keyboard(rol)

    if update.callback_query:
        await update.callback_query.answer()
        try:
            await update.callback_query.message.edit_text(
                text=text,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
        except Exception:
            # Fallback if message cannot be edited (e.g. identical content)
            await update.callback_query.message.reply_text(
                text=text,
                parse_mode="Markdown",
                reply_markup=reply_markup
            )
    else:
        await update.message.reply_text(
            text=text,
            parse_mode="Markdown",
            reply_markup=reply_markup
        )

async def volver_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback query handler to return to the main menu."""
    await mostrar_menu(update, context)

# Handlers definition
menu_handlers = [
    CommandHandler("menu", mostrar_menu),
    CallbackQueryHandler(volver_menu_callback, pattern="^volver_menu$")
]
