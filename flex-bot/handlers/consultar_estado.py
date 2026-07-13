import logging
import math
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler
from db.connection import execute_query
from handlers.auth import check_user_session

logger = logging.getLogger(__name__)

# List of all available account states
ESTADOS_POSIBLES = [
    "DISPONIBLE",
    "ESPERANDO_VALIDACION",
    "VERIFICADA",
    "ESPERANDO_DATOS_PAGO",
    "ACTIVA",
    "RECHAZADA"
]

async def mostrar_seleccion_estados(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Displays the statuses selection menu."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    await query_cb.answer()

    text = "🔍 *Consultar estado de cuentas*\n\nSelecciona un estado para ver la lista de cuentas:"

    # 2 buttons per row
    keyboard = []
    for i in range(0, len(ESTADOS_POSIBLES), 2):
        row = [
            InlineKeyboardButton(ESTADOS_POSIBLES[i], callback_data=f"cons_est:{ESTADOS_POSIBLES[i]}:0"),
        ]
        if i + 1 < len(ESTADOS_POSIBLES):
            row.append(InlineKeyboardButton(ESTADOS_POSIBLES[i+1], callback_data=f"cons_est:{ESTADOS_POSIBLES[i+1]}:0"))
        keyboard.append(row)

    keyboard.append([InlineKeyboardButton("🏠 Volver al Menú", callback_data="volver_menu")])

    await query_cb.message.edit_text(
        text=text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def consultar_estado_paginado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lists accounts of a specific state using paginated inline buttons."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    await query_cb.answer()

    # Extract state and page from callback data: cons_est:<ESTADO>:<PAGE>
    try:
        parts = query_cb.data.split(":")
        estado = parts[1]
        page = int(parts[2])
    except Exception as e:
        logger.error(f"Error parsing status pagination: {e}")
        await query_cb.message.reply_text("Error de navegación.")
        return

    limit = 5
    offset = page * limit

    try:
        # Get total count
        count_res = await execute_query(
            "SELECT COUNT(*) as total FROM cuentas WHERE estado = %s",
            (estado,),
            fetch="one"
        )
        total = count_res["total"] if count_res else 0

        # Get current page records
        accounts = await execute_query(
            "SELECT nombre_titular, correo FROM cuentas WHERE estado = %s ORDER BY id DESC LIMIT %s OFFSET %s",
            (estado, limit, offset),
            fetch="all"
        )
    except Exception as e:
        logger.error(f"Error querying state accounts: {e}")
        await query_cb.message.reply_text("Error al consultar la base de datos.")
        return

    num_pages = math.ceil(total / limit)

    text = f"🔍 *Cuentas en estado: {estado}*\n"
    text += f"Total de cuentas: {total} (Página {page + 1} de {max(num_pages, 1)})\n\n"

    if accounts:
        for idx, acc in enumerate(accounts, start=offset + 1):
            text += f"{idx}. *{acc['nombre_titular']}*\n   📧 {acc['correo']}\n\n"
    else:
        text += "_No hay cuentas registradas en este estado._"

    # Build pagination keyboard
    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("◀️ Anterior", callback_data=f"cons_est:{estado}:{page - 1}"))
    if (page + 1) * limit < total:
        nav_row.append(InlineKeyboardButton("Siguiente ▶️", callback_data=f"cons_est:{estado}:{page + 1}"))

    keyboard = []
    if nav_row:
        keyboard.append(nav_row)

    keyboard.append([
        InlineKeyboardButton("⬅️ Volver a estados", callback_data="menu_consultar_estado"),
        InlineKeyboardButton("🏠 Menú Principal", callback_data="volver_menu")
    ])

    await query_cb.message.edit_text(
        text=text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def reporte_por_estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-only status summary report."""
    if not await check_user_session(update, context):
        return

    query_cb = update.callback_query
    await query_cb.answer()

    user = context.user_data["usuario"]
    if user["rol"] != "admin":
        await query_cb.message.reply_text("❌ No tienes permisos para ver este reporte.")
        return

    try:
        # Get count per state
        query = "SELECT estado, COUNT(*) as cantidad FROM cuentas GROUP BY estado"
        db_results = await execute_query(query, fetch="all")
    except Exception as e:
        logger.error(f"Error compiling status report: {e}")
        await query_cb.message.reply_text("Error de base de datos.")
        return

    # Build dictionary with default 0s
    report_dict = {est: 0 for est in ESTADOS_POSIBLES}
    total_cuentas = 0
    for row in db_results:
        state_val = row["estado"]
        qty = row["cantidad"]
        if state_val in report_dict:
            report_dict[state_val] = qty
        total_cuentas += qty

    # Render report
    emojis = {
        "DISPONIBLE": "🟢",
        "ESPERANDO_VALIDACION": "🟡",
        "VERIFICADA": "🔵",
        "ESPERANDO_DATOS_PAGO": "🟠",
        "ACTIVA": "🟢",
        "RECHAZADA": "🔴"
    }

    text = "📊 *Reporte de Cuentas por Estado*\n\n"
    for est in ESTADOS_POSIBLES:
        emoji = emojis.get(est, "⚪")
        text += f"{emoji} *{est}:* {report_dict[est]}\n"

    text += f"\n*Total general de cuentas:* {total_cuentas}"

    keyboard = [[InlineKeyboardButton("🏠 Volver al Menú", callback_data="volver_menu")]]

    await query_cb.message.edit_text(
        text=text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

consultar_estado_handlers = [
    CallbackQueryHandler(mostrar_seleccion_estados, pattern="^menu_consultar_estado$"),
    CallbackQueryHandler(consultar_estado_paginado, pattern="^cons_est:"),
    CallbackQueryHandler(reporte_por_estado, pattern="^menu_reporte_estado$")
]
