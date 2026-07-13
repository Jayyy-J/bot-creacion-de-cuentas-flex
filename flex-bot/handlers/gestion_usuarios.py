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

logger = logging.getLogger(__name__)

# States for Adding User
(
    ADD_USER_NOMBRE,
    ADD_USER_ROL,
    ADD_USER_CODIGO,
) = range(30, 33)

async def mostrar_gestion_usuarios(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays user management main menu with lists of users."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    if query_cb:
        await query_cb.answer()

    user = context.user_data["usuario"]
    if user["rol"] != "admin":
        msg = "❌ No tienes permisos para esta sección."
        if query_cb:
            await query_cb.message.reply_text(msg)
        else:
            await update.message.reply_text(msg)
        return

    try:
        users = await execute_query("SELECT nombre, rol, codigo, activo FROM usuarios ORDER BY id DESC", fetch="all")
    except Exception as e:
        logger.error(f"Error fetching users list: {e}")
        msg = "Error de base de datos."
        if query_cb:
            await query_cb.message.reply_text(msg)
        else:
            await update.message.reply_text(msg)
        return

    text = "👤 *Gestión de Usuarios CRM*\n\n*Usuarios actuales en el sistema:*\n"
    for idx, usr in enumerate(users, start=1):
        status_emoji = "🟢 Activo" if usr["activo"] else "🔴 Inactivo"
        text += f"{idx}. *{usr['nombre']}* - Código: `{usr['codigo']}` | Rol: {usr['rol'].capitalize()} ({status_emoji})\n"

    keyboard = [
        [
            InlineKeyboardButton("➕ Agregar Usuario", callback_data="usr_agregar"),
            InlineKeyboardButton("❌ Desactivar Usuario", callback_data="usr_desactivar_lista")
        ],
        [InlineKeyboardButton("🏠 Volver al Menú", callback_data="volver_menu")]
    ]

    markup = InlineKeyboardMarkup(keyboard)
    if query_cb:
        try:
            await query_cb.message.edit_text(
                text=text,
                parse_mode="Markdown",
                reply_markup=markup
            )
            return
        except Exception:
            pass

    # Send a new message if not a callback or edit failed
    if update.effective_message:
        await update.effective_message.reply_text(
            text=text,
            parse_mode="Markdown",
            reply_markup=markup
        )

async def start_agregar_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Begins add user conversation flow."""
    if not await check_user_session(update, context):
        return ConversationHandler.END

    query_cb = update.callback_query
    await query_cb.answer()

    user = context.user_data["usuario"]
    if user["rol"] != "admin":
        await query_cb.message.reply_text("❌ Sin permisos.")
        return ConversationHandler.END

    context.user_data["add_user"] = {}

    await query_cb.message.reply_text(
        "➕ *Agregar nuevo usuario*\n\nPor favor, escribe el *Nombre completo* del nuevo usuario:"
    )
    return ADD_USER_NOMBRE

async def recibir_nombre_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures name and requests role selection."""
    nombre = update.message.text.strip()
    if not nombre:
        await update.message.reply_text("El nombre no puede estar vacío. Inténtalo de nuevo:")
        return ADD_USER_NOMBRE

    context.user_data["add_user"]["nombre"] = nombre

    keyboard = [
        [
            InlineKeyboardButton("Empleado", callback_data="add_rol:empleado"),
            InlineKeyboardButton("Administrador", callback_data="add_rol:admin")
        ]
    ]
    await update.message.reply_text(
        f"Nombre: *{nombre}*\n\nSelecciona el *Rol* para el nuevo usuario:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ADD_USER_ROL

async def recibir_rol_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures role selection and prompts for a unique 4-digit code."""
    query_cb = update.callback_query
    await query_cb.answer()

    rol = query_cb.data.split(":")[1]
    context.user_data["add_user"]["rol"] = rol

    await query_cb.message.reply_text(
        f"Rol seleccionado: *{rol.capitalize()}*\n\n"
        "Por favor, escribe un *Código único de 4 dígitos* para que el usuario pueda iniciar sesión:",
        parse_mode="Markdown"
    )
    return ADD_USER_CODIGO

async def recibir_codigo_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Validates uniqueness, registers user in DB, and returns to user management menu."""
    codigo = update.message.text.strip()

    if len(codigo) != 4 or not codigo.isdigit():
        await update.message.reply_text("❌ El código debe tener exactamente 4 dígitos numéricos. Inténtalo de nuevo (o /cancelar):")
        return ADD_USER_CODIGO

    try:
        # Check uniqueness in DB
        exists = await execute_query("SELECT 1 FROM usuarios WHERE codigo = %s", (codigo,), fetch="one")
        if exists:
            await update.message.reply_text("❌ Este código ya está en uso por otro usuario. Por favor, introduce un código de 4 dígitos diferente:")
            return ADD_USER_CODIGO

        data = context.user_data["add_user"]
        # Save user to DB
        await execute_query(
            "INSERT INTO usuarios (nombre, codigo, rol, activo) VALUES (%s, %s, %s, TRUE)",
            (data["nombre"], codigo, data["rol"])
        )

        await update.message.reply_text(
            f"✅ *Usuario registrado con éxito!*\n\n"
            f"👤 *Nombre:* {data['nombre']}\n"
            f"🔑 *Código:* `{codigo}`\n"
            f"📌 *Rol:* {data['rol'].capitalize()}",
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Error inserting new user in database: {e}")
        await update.message.reply_text("❌ Ocurrió un error al registrar el usuario en la base de datos.")

    context.user_data.pop("add_user", None)

    # Show user list again
    await mostrar_gestion_usuarios(update, context)
    return ConversationHandler.END

async def cancelar_agregar_usuario(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels registration and displays management dashboard."""
    await update.message.reply_text("❌ Registro de usuario cancelado.")
    context.user_data.pop("add_user", None)

    # Go back to menu
    from handlers.menu import mostrar_menu
    await mostrar_menu(update, context)
    return ConversationHandler.END

async def mostrar_lista_desactivar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lists active users that can be deactivated."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    await query_cb.answer()

    user = context.user_data["usuario"]
    try:
        # Avoid deactivating oneself
        users = await execute_query("SELECT id, nombre, rol FROM usuarios WHERE activo = TRUE AND id != %s", (user["id"],), fetch="all")
    except Exception as e:
        logger.error(f"Error fetching active users: {e}")
        await query_cb.message.reply_text("Error de base de datos.")
        return

    text = "❌ *Desactivar Usuario*\n\nSelecciona el usuario que deseas desactivar (esto revocará su acceso inmediatamente):"

    keyboard = []
    for usr in users:
        keyboard.append([
            InlineKeyboardButton(f"Desactivar: {usr['nombre']} ({usr['rol'].capitalize()})", callback_data=f"usr_desact:{usr['id']}")
        ])

    keyboard.append([InlineKeyboardButton("⬅️ Volver a Gestión", callback_data="menu_gestionar_usuarios")])

    await query_cb.message.edit_text(
        text=text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def confirmar_desactivacion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deactivates user by setting active=FALSE and clearing telegram_id."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    await query_cb.answer()

    try:
        user_id = int(query_cb.data.split(":")[1])
        # Update user
        await execute_query("UPDATE usuarios SET activo = FALSE, telegram_id = NULL WHERE id = %s", (user_id,))
        await query_cb.message.reply_text("✅ Usuario desactivado con éxito.")
    except Exception as e:
        logger.error(f"Error deactivating user: {e}")
        await query_cb.message.reply_text("❌ Error desactivando usuario.")

    # Go back to management screen
    query_cb.data = "menu_gestionar_usuarios"
    await mostrar_gestion_usuarios(update, context)

# Export ConversationHandler
gestionar_usuarios_conv_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_agregar_usuario, pattern="^usr_agregar$")],
    states={
        ADD_USER_NOMBRE: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_nombre_usuario),
            CommandHandler("cancelar", cancelar_agregar_usuario)
        ],
        ADD_USER_ROL: [
            CallbackQueryHandler(recibir_rol_usuario, pattern="^add_rol:"),
            CommandHandler("cancelar", cancelar_agregar_usuario)
        ],
        ADD_USER_CODIGO: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_codigo_usuario),
            CommandHandler("cancelar", cancelar_agregar_usuario)
        ]
    },
    fallbacks=[CommandHandler("cancelar", cancelar_agregar_usuario)],
    allow_reentry=True
)

gestionar_usuarios_handlers = [
    CallbackQueryHandler(mostrar_gestion_usuarios, pattern="^menu_gestionar_usuarios$"),
    CallbackQueryHandler(mostrar_lista_desactivar, pattern="^usr_desactivar_lista$"),
    CallbackQueryHandler(confirmar_desactivacion, pattern="^usr_desact:"),
    gestionar_usuarios_conv_handler
]
