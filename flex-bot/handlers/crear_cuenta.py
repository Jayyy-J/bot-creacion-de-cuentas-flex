import os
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
from utils.crypto import encrypt_password
from utils.validators import validate_email, is_real_jpg
from config import FOTOS_PATH
from handlers.auth import check_user_session

logger = logging.getLogger(__name__)

# States
(
    CREAR_NOMBRE,
    CREAR_CORREO,
    CREAR_CONTRASENA,
    CREAR_FOTO_ID,
    CREAR_FOTO_PERSONA,
    CREAR_CONFIRMACION,
) = range(10, 16)

async def start_crear_cuenta(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for creating account, initiated via inline button."""
    # check session
    if not await check_user_session(update, context):
        return ConversationHandler.END

    await update.callback_query.answer()
    context.user_data["crear_cuenta"] = {}

    # Send text
    await update.callback_query.message.reply_text(
        "📝 *Crear nueva cuenta de Amazon Flex*\n\n"
        "Paso 1: Por favor, introduce el *Nombre del titular*:",
        parse_mode="Markdown"
    )
    return CREAR_NOMBRE

async def recibir_nombre(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures and stores the name of the account owner."""
    nombre = update.message.text.strip()
    if not nombre:
        await update.message.reply_text("El nombre no puede estar vacío. Por favor, introduce un nombre válido:")
        return CREAR_NOMBRE

    context.user_data["crear_cuenta"]["nombre_titular"] = nombre
    await update.message.reply_text(
        f"Nombre registrado: *{nombre}*\n\n"
        "Paso 2: Por favor, introduce el *Correo electrónico* de la cuenta:",
        parse_mode="Markdown"
    )
    return CREAR_CORREO

async def recibir_correo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures email, validates format and ensures DB uniqueness."""
    correo = update.message.text.strip().lower()

    if not validate_email(correo):
        await update.message.reply_text(
            "❌ El formato de correo no es válido. Inténtalo de nuevo:"
        )
        return CREAR_CORREO

    # Check uniqueness in DB
    try:
        exists = await execute_query("SELECT 1 FROM cuentas WHERE correo = %s", (correo,), fetch="one")
        if exists:
            await update.message.reply_text(
                "❌ Este correo ya está registrado en el sistema. Por favor, introduce un correo diferente:"
            )
            return CREAR_CORREO
    except Exception as e:
        logger.error(f"Error checking email uniqueness: {e}")
        await update.message.reply_text("Error consultando base de datos. Inténtalo de nuevo:")
        return CREAR_CORREO

    context.user_data["crear_cuenta"]["correo"] = correo
    await update.message.reply_text(
        f"Correo registrado: *{correo}*\n\n"
        "Paso 3: Por favor, introduce la *Contraseña* de la cuenta:",
        parse_mode="Markdown"
    )
    return CREAR_CONTRASENA

async def recibir_contrasena(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures password, encrypts it, and prompts for Photo ID."""
    contrasena = update.message.text.strip()
    if not contrasena:
        await update.message.reply_text("La contraseña no puede estar vacía. Inténtalo de nuevo:")
        return CREAR_CONTRASENA

    try:
        # Encrypt password
        crypted = encrypt_password(contrasena)
        context.user_data["crear_cuenta"]["contrasena_cifrada"] = crypted
    except Exception as e:
        logger.error(f"Failed to encrypt password: {e}")
        await update.message.reply_text("Error de cifrado interno. Inténtalo de nuevo:")
        return CREAR_CONTRASENA

    await update.message.reply_text(
        "Contraseña guardada de forma segura (cifrada).\n\n"
        "Paso 4: Por favor, envía la *Foto del documento de ID* (.jpg/.jpeg real por contenido):",
        parse_mode="Markdown"
    )
    return CREAR_FOTO_ID

async def _download_and_validate_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bytes | None:
    """Helper to download and check if photo/document contains valid JPG magic bytes."""
    file_id = None
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
    elif update.message.document:
        file_id = update.message.document.file_id

    if not file_id:
        return None

    try:
        import io
        file_obj = await context.bot.get_file(file_id)
        out = io.BytesIO()
        await file_obj.download_to_memory(out)
        file_bytes = out.getvalue()
        if is_real_jpg(file_bytes):
            return file_bytes
    except Exception as e:
        logger.error(f"Error downloading file: {e}")

    return None

async def recibir_foto_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures ID Photo, validates magic bytes, and prompts for Persona Photo."""
    file_bytes = await _download_and_validate_photo(update, context)
    if not file_bytes:
        await update.message.reply_text(
            "❌ Archivo inválido. Debe enviar una imagen .jpg/.jpeg REAL por su contenido. Inténtalo de nuevo:"
        )
        return CREAR_FOTO_ID

    context.user_data["crear_cuenta"]["foto_id_bytes"] = file_bytes
    await update.message.reply_text(
        "✅ Foto de ID recibida y validada con éxito.\n\n"
        "Paso 5: Por favor, envía la *Foto de la persona* (.jpg/.jpeg real por contenido):",
        parse_mode="Markdown"
    )
    return CREAR_FOTO_PERSONA

async def recibir_foto_persona(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Captures Persona Photo, validates magic bytes, and shows confirmation page."""
    file_bytes = await _download_and_validate_photo(update, context)
    if not file_bytes:
        await update.message.reply_text(
            "❌ Archivo inválido. Debe enviar una imagen .jpg/.jpeg REAL por su contenido. Inténtalo de nuevo:"
        )
        return CREAR_FOTO_PERSONA

    context.user_data["crear_cuenta"]["foto_persona_bytes"] = file_bytes

    # Render summary
    data = context.user_data["crear_cuenta"]
    summary = (
        "📋 *Resumen de la nueva cuenta*\n\n"
        f"👤 *Nombre del titular:* {data['nombre_titular']}\n"
        f"📧 *Correo:* {data['correo']}\n"
        "🔒 *Contraseña:* [Cifrada con éxito]\n"
        "📄 *Foto ID:* Validada (JPG/JPEG)\n"
        "🧔 *Foto Persona:* Validada (JPG/JPEG)\n\n"
        "¿Deseas confirmar el registro de esta cuenta?"
    )

    keyboard = [
        [
            InlineKeyboardButton("✅ Confirmar", callback_data="confirmar_crear_cuenta_si"),
            InlineKeyboardButton("❌ Cancelar", callback_data="confirmar_crear_cuenta_no")
        ]
    ]
    await update.message.reply_text(
        summary,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CREAR_CONFIRMACION

async def confirmar_creacion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Saves creation details to DB, stores photos to disk, and prints menu."""
    query_cb = update.callback_query
    await query_cb.answer()

    if query_cb.data == "confirmar_crear_cuenta_si":
        data = context.user_data["crear_cuenta"]
        user = context.user_data["usuario"]

        try:
            # 1. Insert into accounts with paths as dummy initially
            cuenta_id = await execute_query(
                "INSERT INTO cuentas (nombre_titular, correo, contrasena_cifrada, foto_id_path, foto_persona_path, estado, creado_por) "
                "VALUES (%s, %s, %s, %s, %s, 'DISPONIBLE', %s)",
                (data["nombre_titular"], data["correo"], data["contrasena_cifrada"], "", "", user["id"])
            )

            # 2. Write photos to disk
            os.makedirs(FOTOS_PATH, exist_ok=True)
            id_path = os.path.join(FOTOS_PATH, f"{cuenta_id}_id.jpg")
            persona_path = os.path.join(FOTOS_PATH, f"{cuenta_id}_persona.jpg")

            with open(id_path, "wb") as f:
                f.write(data["foto_id_bytes"])
            with open(persona_path, "wb") as f:
                f.write(data["foto_persona_bytes"])

            # 3. Update database paths
            await execute_query(
                "UPDATE cuentas SET foto_id_path = %s, foto_persona_path = %s WHERE id = %s",
                (id_path, persona_path, cuenta_id)
            )

            # 4. Insert log into status history
            await execute_query(
                "INSERT INTO historial_estados (cuenta_id, estado_anterior, estado_nuevo, usuario_id, motivo) "
                "VALUES (%s, NULL, 'DISPONIBLE', %s, 'Creación inicial de la cuenta')",
                (cuenta_id, user["id"])
            )

            await query_cb.message.reply_text(
                f"✅ *Cuenta registrada exitosamente!*\nID de cuenta: {cuenta_id}",
                parse_mode="Markdown"
            )

        except Exception as e:
            logger.error(f"Error during account registration: {e}")
            await query_cb.message.reply_text("❌ Ocurrió un error guardando la cuenta. Contacta a soporte.")

    else:
        await query_cb.message.reply_text("❌ Creación de cuenta cancelada.")

    # Clean up and show menu
    context.user_data.pop("crear_cuenta", None)
    from handlers.menu import mostrar_menu
    await mostrar_menu(update, context)
    return ConversationHandler.END

async def cancelar_creacion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels registration mid-flow and returns to menu."""
    await update.message.reply_text("❌ Registro de cuenta cancelado.")
    context.user_data.pop("crear_cuenta", None)

    from handlers.menu import mostrar_menu
    await mostrar_menu(update, context)
    return ConversationHandler.END

# Export the ConversationHandler
crear_cuenta_conv_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_crear_cuenta, pattern="^menu_crear_cuenta$")],
    states={
        CREAR_NOMBRE: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_nombre),
            CommandHandler("cancelar", cancelar_creacion)
        ],
        CREAR_CORREO: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_correo),
            CommandHandler("cancelar", cancelar_creacion)
        ],
        CREAR_CONTRASENA: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_contrasena),
            CommandHandler("cancelar", cancelar_creacion)
        ],
        CREAR_FOTO_ID: [
            MessageHandler((filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, recibir_foto_id),
            CommandHandler("cancelar", cancelar_creacion)
        ],
        CREAR_FOTO_PERSONA: [
            MessageHandler((filters.PHOTO | filters.Document.ALL) & ~filters.COMMAND, recibir_foto_persona),
            CommandHandler("cancelar", cancelar_creacion)
        ],
        CREAR_CONFIRMACION: [
            CallbackQueryHandler(confirmar_creacion, pattern="^confirmar_crear_cuenta_(si|no)$"),
            CommandHandler("cancelar", cancelar_creacion)
        ]
    },
    fallbacks=[CommandHandler("cancelar", cancelar_creacion)],
    allow_reentry=True
)
