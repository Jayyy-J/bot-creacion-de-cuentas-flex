import logging
import sys
from telegram.ext import ApplicationBuilder, CallbackQueryHandler
from config import TELEGRAM_BOT_TOKEN
from db.connection import init_pool, close_pool

# Handlers
from handlers.auth import auth_conv_handler
from handlers.menu import menu_handlers, volver_menu_callback
from handlers.crear_cuenta import crear_cuenta_conv_handler
from handlers.consultar_estado import consultar_estado_handlers
from handlers.actualizar_estado import actualizar_estado_conv_handler
from handlers.gestion_usuarios import gestionar_usuarios_handlers

# Configure logger
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

async def post_init(application) -> None:
    """Initializes async connections on startup."""
    logger.info("Initializing database pool...")
    await init_pool()
    logger.info("Database pool initialized successfully.")

async def post_stop(application) -> None:
    """Closes connections on shutdown."""
    logger.info("Closing database pool...")
    await close_pool()
    logger.info("Database pool closed successfully.")

def main() -> None:
    """Configures and runs the Telegram Bot."""
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN is not configured. Please set it in your environment variables.")
        sys.exit(1)

    # Build PTB Application
    application = (
        ApplicationBuilder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_stop(post_stop)
        .build()
    )

    # 1. Register main Auth conversation handler (handles /start command)
    application.add_handler(auth_conv_handler)

    # 2. Register Crear Cuenta conversation handler
    application.add_handler(crear_cuenta_conv_handler)

    # 3. Register Actualizar Estado conversation handler
    application.add_handler(actualizar_estado_conv_handler)

    # 4. Register Gestionar Usuarios handlers (contains addition conversation handler too)
    for h in gestionar_usuarios_handlers:
        application.add_handler(h)

    # 5. Register Consultar Estado and Report handlers
    for h in consultar_estado_handlers:
        application.add_handler(h)

    # 6. Register Menu commands and general navigation callbacks
    for h in menu_handlers:
        application.add_handler(h)

    # 7. Register catch-all for 'volver_menu' query callback
    application.add_handler(CallbackQueryHandler(volver_menu_callback, pattern="^volver_menu$"))

    logger.info("Starting Telegram Bot (polling mode)...")
    application.run_polling()

if __name__ == "__main__":
    main()
