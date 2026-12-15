"""
ANHSA — Bot de Telegram para consulta de estado de compras.
Corre 24/7 en Render (Background Worker o Web Service) o local con ./start_bot.sh
"""

import asyncio
import html
import logging
import os
import threading
from datetime import datetime, time as dt_time
from http.server import BaseHTTPRequestHandler, HTTPServer
from logging.handlers import RotatingFileHandler
from typing import Tuple
from zoneinfo import ZoneInfo

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    BotCommand,
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, ContextTypes,
)

from config import (
    ROOT, TOKEN, ADMIN_IDS, ADMIN_GRP, APPROVER_IDS, DBI_PATH, AUTO_FTP,
    ALLOWED_IDS, REQUIRE_APPROVAL, TIMEZONE, FTP_SYNC_HOUR, FTP_SYNC_EVERY_HOURS,
    usuario_autorizado, es_aprobador, destinatarios_aprobacion,
)
from compras_reader import (
    cargar_compras, buscar_por_producto, buscar_por_proveedor,
    listar_proveedores_con_pendientes, estado_producto,
)
from storage import (
    guardar_comentario, registrar_alerta_sin_oc,
    listar_alertas, listar_comentarios, marcar_oc_emitida,
    marcar_comentario_atendido,
    es_usuario_aprobado, obtener_usuario, registrar_solicitud_acceso,
    aprobar_usuario, rechazar_usuario, revocar_usuario, listar_usuarios,
)
from ftp_sync import sincronizar_dbi_desde_ftp
from calendar_turnos import linea_turno_proveedor, _creds_disponibles
from email_sender import (
    enviar_email_comentario,
    enviar_email_alerta,
    enviar_email_prueba,
    get_smtp_config,
)

# ── Logging (sin URLs de Telegram que incluyen el token) ─────────────────────
_log_dir = ROOT / "logs"
_log_dir.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[
        RotatingFileHandler(
            _log_dir / "bot.log",
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger("anhsa_bot")

# ── Estados del ConversationHandler ─────────────────────────────────────────
MENU_PRINCIPAL   = 0
BUSCAR_PRODUCTO  = 1
ELEGIR_PRODUCTO  = 2
BUSCAR_PROVEEDOR = 3
ELEGIR_PROVEEDOR = 4
ESCRIBIR_COMMENT = 5

# Cache del DBI (se recarga al arrancar, por cron interno y con /actualizar)
_cache_compras: list[dict] = []
_cache_ts: str = ""
_ultimo_ftp_estado: str = "Sin sincronizar aún"


def esc(val: object) -> str:
    """Escapa texto para parse_mode='HTML' de Telegram."""
    return html.escape(str(val if val is not None else ""), quote=False)


def _ahora_tz() -> datetime:
    try:
        tz = ZoneInfo(TIMEZONE)
    except Exception:
        tz = ZoneInfo("America/Argentina/Buenos_Aires")
    return datetime.now(tz)


def get_compras() -> list[dict]:
    """Devuelve el cache del DBI o lo carga si está vacío."""
    global _cache_compras, _cache_ts
    if not _cache_compras:
        if not os.path.exists(str(DBI_PATH)):
            logger.warning("DBI no encontrado todavía en %s", DBI_PATH)
            return []
        logger.info("Cargando DBI desde %s...", DBI_PATH)
        _cache_compras = cargar_compras(str(DBI_PATH))
        _cache_ts = _ahora_tz().strftime("%d/%m/%Y %H:%M")
        logger.info("DBI cargado: %d registros.", len(_cache_compras))
    return _cache_compras


def nombre_usuario(update: Update) -> str:
    u = update.effective_user
    return u.full_name or u.username or str(u.id)


def _tiene_acceso(user_id: int) -> bool:
    return usuario_autorizado(user_id) or es_usuario_aprobado(user_id)


async def _notificar_solicitud_acceso(ctx: ContextTypes.DEFAULT_TYPE, reg: dict):
    """Envía al Jefe de Vendedores (o Admins si no se cargó) los botones Aprobar / Rechazar."""
    destinos = destinatarios_aprobacion()
    if not destinos:
        logger.warning(
            "Solicitud de acceso de %s (%s) pero APPROVER_TELEGRAM_IDS y ADMIN_TELEGRAM_IDS están vacíos.",
            reg.get("nombre"), reg.get("user_id"),
        )
        return

    uid = reg["user_id"]
    uname = f"@{reg['username']}" if reg.get("username") else "sin @usuario"
    texto = (
        f"🔔 <b>SOLICITUD DE ACCESO — ANHSA BOT</b>\n"
        f"{'─' * 35}\n"
        f"👤 Nombre: <b>{esc(reg.get('nombre', str(uid)))}</b>\n"
        f"🔖 Usuario: {esc(uname)}\n"
        f"🆔 ID: <code>{uid}</code>\n\n"
        f"¿Autorizás a esta persona a consultar stock y OCs?"
    )
    teclado = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Aprobar",  callback_data=f"acceso_aprobar|{uid}"),
        InlineKeyboardButton("❌ Rechazar", callback_data=f"acceso_rechazar|{uid}"),
    ]])

    for target_id in destinos:
        try:
            await ctx.bot.send_message(
                chat_id=target_id,
                text=texto,
                reply_markup=teclado,
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("No se pudo enviar solicitud de acceso a %s: %s", target_id, e)


async def _denegar_si_corresponde(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> bool:
    """True si hay que cortar el handler (usuario no autorizado). Si REQUIRE_APPROVAL, solicita aprobación."""
    user = update.effective_user
    if user and _tiene_acceso(user.id):
        return False

    if REQUIRE_APPROVAL and user:
        nombre = user.full_name or user.username or str(user.id)
        reg, notificar = registrar_solicitud_acceso(user.id, nombre, user.username or "")
        if notificar:
            await _notificar_solicitud_acceso(ctx, reg)
            msg_html = (
                "⏳ <b>Solicitud de acceso enviada.</b>\n\n"
                "El Jefe de Vendedores recibió tu pedido. "
                "Apenas te apruebe, te aviso acá automáticamente."
            )
            msg_alert = "Solicitud enviada al Jefe de Vendedores. Te avisamos apenas te apruebe."
        else:
            msg_html = (
                "⏳ Tu solicitud de acceso sigue <b>pendiente de aprobación</b> del Jefe de Vendedores.\n"
                "Apenas la apruebe, te aviso acá automáticamente."
            )
            msg_alert = "Tu solicitud sigue pendiente de aprobación."

        if update.callback_query:
            await update.callback_query.answer(msg_alert, show_alert=True)
        elif update.effective_message:
            await update.effective_message.reply_text(msg_html, parse_mode="HTML")
        return True

    msg = "Este bot es de uso interno ANHSA. No tenés acceso."
    if update.callback_query:
        await update.callback_query.answer(msg, show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text(f"⛔ {msg}")
    return True


# ── Teclados ─────────────────────────────────────────────────────────────────
def teclado_menu_principal():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Buscar por Producto",   callback_data="menu_producto")],
        [InlineKeyboardButton("🏭 Buscar por Proveedor",  callback_data="menu_proveedor")],
        [InlineKeyboardButton("📋 Mis comentarios",       callback_data="menu_mis_comentarios")],
        [InlineKeyboardButton("🔄 Actualizar datos",      callback_data="actualizar")],
    ])


def teclado_volver():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏠 Volver al menú",  callback_data="menu_principal")],
        [InlineKeyboardButton("🔍 Nueva búsqueda",  callback_data="menu_producto")],
    ])


def teclado_comentario():
    """Usa callback corto y guarda el contexto real en ctx.user_data (evita límite 64B)."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 Dejar comentario / alerta de venta", callback_data="comentar|current")],
        [InlineKeyboardButton("🔍 Nueva búsqueda", callback_data="menu_producto")],
        [InlineKeyboardButton("🏠 Menú principal", callback_data="menu_principal")],
    ])


# ── Formateo de respuestas (HTML seguro) ─────────────────────────────────────
def formatear_resultado_producto(
    resultado: dict,
    nombre_busqueda: str,
    ctx: ContextTypes.DEFAULT_TYPE,
) -> tuple[str, InlineKeyboardMarkup]:
    """Formatea la respuesta del bot para una consulta de producto."""

    if not resultado["encontrado"]:
        texto = (
            f"❓ No encontré ningún producto con <b>\"{esc(nombre_busqueda)}\"</b>.\n\n"
            "Intentá con otra palabra clave. Ejemplos:\n"
            "• <code>bacardi</code> → muestra todos los Bacardí\n"
            "• <code>fernet</code> → todos los fernets\n"
            "• <code>chandon</code> → todos los Chandon"
        )
        return texto, teclado_volver()

    prod  = resultado["deta_prod"]
    cod   = resultado.get("cod_prod", "")
    prov  = resultado.get("nom_prove", "")
    stock = resultado["stock"]
    stock_txt = f"{'🟢' if stock > 0 else '🔴'} Stock actual: <b>{stock:.0f} cajas</b>"

    if resultado["tiene_oc"]:
        ocs   = resultado["ocs_pendientes"]
        total = resultado["total_pendiente"]

        if len(ocs) == 1:
            oc = ocs[0]
            texto = (
                f"📦 <b>{esc(prod)}</b>\n"
                f"{'─' * 35}\n"
                f"{stock_txt}\n\n"
                f"✅ <b>OC Nº {esc(oc['n_pedido'])}</b> emitida el {esc(oc['fe_pedido'] or 'N/D')}\n"
                f"   Proveedor: {esc(oc['nom_prove'])}\n"
                f"   Pedido:    <b>{oc['cant_ped']:.0f} cajas</b>\n"
                f"   Recibido:  {oc['cant_recib']:.0f} cajas\n"
                f"   Pendiente: <b>{oc['cantidad_pendiente']:.0f} cajas</b>\n"
                f"   Entrega prevista: <b>{esc(oc['fe_ent_ped'] or 'Sin fecha')}</b>\n"
                f"   Condición de pago: {esc(oc['condicion_pago'])} días\n"
                f"{'─' * 35}\n"
                f"{linea_turno_proveedor(oc['nom_prove'])}"
            )
        else:
            detalle = "\n".join(
                f"   • OC#{esc(o['n_pedido'])} | Pend: {o['cantidad_pendiente']:.0f} | Ent: {esc(o['fe_ent_ped'] or 'N/D')}"
                for o in ocs
            )
            texto = (
                f"📦 <b>{esc(prod)}</b>\n"
                f"{'─' * 35}\n"
                f"{stock_txt}\n\n"
                f"✅ <b>{len(ocs)} OCs activas</b> — Total pendiente: <b>{total:.0f} cajas</b>\n"
                f"{detalle}\n"
                f"{'─' * 35}\n"
                f"{linea_turno_proveedor(ocs[0]['nom_prove'])}"
            )
    else:
        if stock <= 0:
            texto = (
                f"📦 <b>{esc(prod)}</b>\n"
                f"{'─' * 35}\n"
                f"{stock_txt}\n\n"
                f"⚠️ <b>Sin OC pendiente</b> para este producto.\n"
                f"<i>Se notificó a Administración para emitir la compra.</i>"
            )
        else:
            texto = (
                f"📦 <b>{esc(prod)}</b>\n"
                f"{'─' * 35}\n"
                f"{stock_txt}\n\n"
                f"ℹ️ Sin pedidos pendientes de ingreso.\n"
                f"<i>Hay stock disponible; no se generó alerta.</i>"
            )
        if prov:
            texto += f"\n{'─' * 35}\n{linea_turno_proveedor(prov)}"

    ctx.user_data["ultimo_item_consulta"] = {
        "cod_prod": cod,
        "deta_prod": prod,
        "nom_prove": prov,
    }
    return texto, teclado_comentario()


def formatear_proveedor(items: list[dict], nombre_proveedor: str) -> str:
    if not items:
        return f"🏭 No hay pedidos pendientes de <b>{esc(nombre_proveedor)}</b>."

    nom_prove = items[0]["nom_prove"]
    con_stock_cero = sum(1 for i in items if i["stock"] <= 0)

    por_oc: dict[str, list] = {}
    for i in items:
        por_oc.setdefault(i["n_pedido"], []).append(i)

    texto = (
        f"🏭 <b>{esc(nom_prove)}</b>\n"
        f"{'─' * 35}\n"
        f"📋 {len(por_oc)} OC(s) activa(s) | "
        f"{'⚠️ ' + str(con_stock_cero) + ' sin stock' if con_stock_cero else '✅ Todo en stock'}\n\n"
    )

    for n_oc, lineas in sorted(por_oc.items()):
        fe_ent = lineas[0]["fe_ent_ped"] or "Sin fecha"
        texto += f"<b>OC Nº {esc(n_oc)}</b> — Entrega prevista: {esc(fe_ent)}\n"
        for l in lineas[:8]:
            stock_ico = "🔴" if l["stock"] <= 0 else "🟢"
            texto += (
                f"  {stock_ico} {esc(l['deta_prod'][:35])} "
                f"— pend: <b>{l['cantidad_pendiente']:.0f}</b>\n"
            )
        if len(lineas) > 8:
            texto += f"  ... y {len(lineas) - 8} ítems más\n"
        texto += "\n"

    texto += f"{'─' * 35}\n"
    texto += linea_turno_proveedor(nom_prove)
    return texto


# ── Handlers ─────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    if await _denegar_si_corresponde(update, ctx):
        return ConversationHandler.END
    nombre = nombre_usuario(update)
    get_compras()
    await update.message.reply_text(
        f"👋 Hola <b>{esc(nombre)}</b>! Bienvenido al asistente de compras ANHSA.\n\n"
        f"¿Qué querés consultar?",
        reply_markup=teclado_menu_principal(),
        parse_mode="HTML",
    )
    return MENU_PRINCIPAL


async def cmd_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    if await _denegar_si_corresponde(update, ctx):
        return ConversationHandler.END
    await update.message.reply_text(
        "¿Qué querés consultar?",
        reply_markup=teclado_menu_principal(),
        parse_mode="HTML",
    )
    return MENU_PRINCIPAL


def recargar_compras_desde_ftp() -> Tuple[bool, str]:
    """Descarga DBI del FTP y recarga la cache en memoria."""
    global _cache_compras, _cache_ts, _ultimo_ftp_estado
    ftp_ok, ftp_msg = sincronizar_dbi_desde_ftp()
    _cache_compras = []
    compras = get_compras()
    if ftp_ok:
        msg = f"FTP OK ({ftp_msg}) — {_cache_ts} — {len(compras):,} registros."
        _ultimo_ftp_estado = msg
        return True, msg
    if compras:
        msg = f"FTP falló ({ftp_msg}). Se usó DBI local — {_cache_ts} — {len(compras):,} registros."
    else:
        msg = f"FTP falló ({ftp_msg}) y no hay DBI local disponible todavía."
    _ultimo_ftp_estado = msg
    return False, msg


async def cmd_actualizar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Descarga DBI desde FTP y recarga cache. Solo Administración."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Solo Administración puede actualizar los datos.")
        return
    await update.message.reply_text("📥 Descargando datos desde FTP...")
    ok, msg = await asyncio.to_thread(recargar_compras_desde_ftp)
    icon = "✅" if ok else "⚠️"
    await update.message.reply_text(f"{icon} {esc(msg)}", parse_mode="HTML")


async def cmd_estado(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo admins: muestra estado de salud del bot (DBI, FTP, Calendar, Email)."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para ver esto.")
        return
    compras = get_compras()
    smtp = get_smtp_config()
    smtp_txt = (
        f"✅ {esc(smtp['host'])}:{smtp['port']} ({esc(smtp['user'])})"
        if smtp["configured"]
        else "⚠️ Sin configurar (faltan SMTP_HOST / SMTP_USER / SMTP_PASS)"
    )
    comm_dest = ", ".join(smtp["comments_to"]) if smtp["comments_to"] else "⚠️ Sin configurar (COMMENTS_EMAIL_TO)"
    alert_dest = ", ".join(smtp["alerts_to"]) if smtp["alerts_to"] else "Solo Telegram (ALERTS_EMAIL_TO vacío)"
    cal_txt = "✅ Credenciales cargadas" if _creds_disponibles() else "⚠️ Sin credenciales"
    aprobados = listar_usuarios("aprobado")
    pendientes = listar_usuarios("pendiente")
    if REQUIRE_APPROVAL:
        acceso_txt = (
            f"🔐 Aprobación 1-clic ACTIVA "
            f"(Jefes aprobadores: {len(APPROVER_IDS) or len(ADMIN_IDS)}, "
            f"aprobados: {len(aprobados)}, pendientes: {len(pendientes)})"
        )
    elif ALLOWED_IDS:
        acceso_txt = f"🔐 Lista fija ({len(ALLOWED_IDS)} vendedor/es)"
    else:
        acceso_txt = "⚠️ Abierto (sin aprobación ni lista blanca)"

    texto = (
        f"🩺 <b>Estado de ANHSA Bot</b>\n"
        f"{'─' * 35}\n"
        f"📦 DBI en memoria: <b>{len(compras):,}</b> registros\n"
        f"🕒 Última carga: <b>{esc(_cache_ts or 'N/D')}</b>\n"
        f"📡 Último FTP: {esc(_ultimo_ftp_estado)}\n"
        f"📅 Google Calendar: {cal_txt}\n"
        f"📧 SMTP: {smtp_txt}\n"
        f"   • Mails comentarios: {esc(comm_dest)}\n"
        f"   • Mails alertas: {esc(alert_dest)}\n"
        f"👥 Admins: {len(ADMIN_IDS)} | {acceso_txt}"
    )
    await update.message.reply_text(texto, parse_mode="HTML")


# ── Gestión de acceso de vendedores (Jefe de Vendedores / Admins) ────────────
async def cmd_pendientes(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Muestra solicitudes de acceso pendientes con botones Aprobar / Rechazar."""
    if not es_aprobador(update.effective_user.id):
        await update.message.reply_text("⛔ Solo el Jefe de Vendedores o Administración puede aprobar accesos.")
        return

    pendientes = listar_usuarios("pendiente")
    if not pendientes:
        await update.message.reply_text("✅ No hay solicitudes de acceso pendientes.")
        return

    await update.message.reply_text(
        f"🔔 Hay <b>{len(pendientes)}</b> solicitud(es) pendiente(s):",
        parse_mode="HTML",
    )
    for u in pendientes[:15]:
        uid = u["user_id"]
        uname = f"@{u['username']}" if u.get("username") else "sin @usuario"
        texto = (
            f"👤 <b>{esc(u.get('nombre', str(uid)))}</b> ({esc(uname)})\n"
            f"🆔 <code>{uid}</code>"
        )
        teclado = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Aprobar",  callback_data=f"acceso_aprobar|{uid}"),
            InlineKeyboardButton("❌ Rechazar", callback_data=f"acceso_rechazar|{uid}"),
        ]])
        await update.message.reply_text(texto, reply_markup=teclado, parse_mode="HTML")


async def cmd_vendedores(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Lista vendedores aprobados y permite revocar acceso en 1 clic."""
    if not es_aprobador(update.effective_user.id):
        await update.message.reply_text("⛔ Solo el Jefe de Vendedores o Administración puede ver esto.")
        return

    aprobados = listar_usuarios("aprobado")
    pendientes = listar_usuarios("pendiente")
    if not aprobados and not pendientes:
        await update.message.reply_text(
            "📋 Todavía no hay vendedores aprobados por solicitud.\n"
            "Cuando un vendedor toque /start en el bot, te va a llegar el pedido para aprobarlo en 1 clic."
        )
        return

    lineas = [f"👥 <b>Vendedores habilitados ({len(aprobados)})</b>", "─" * 35]
    botones = []
    for u in aprobados[:25]:
        uid = u["user_id"]
        nom = u.get("nombre", str(uid))
        uname = f" (@{u['username']})" if u.get("username") else ""
        lineas.append(f"✅ <b>{esc(nom)}</b>{esc(uname)} — <code>{uid}</code>")
        botones.append([InlineKeyboardButton(f"🚫 Revocar: {nom[:30]}", callback_data=f"acceso_revocar|{uid}")])

    if pendientes:
        lineas.append(f"\n⏳ <b>{len(pendientes)} pendiente(s)</b> — usá /pendientes para aprobar.")

    if aprobados:
        ids_csv = ",".join(str(u["user_id"]) for u in aprobados)
        lineas.append(f"\n<i>Respaldo para Render (ALLOWED_TELEGRAM_IDS):</i>\n<code>{ids_csv}</code>")

    await update.message.reply_text(
        "\n".join(lineas),
        reply_markup=InlineKeyboardMarkup(botones) if botones else None,
        parse_mode="HTML",
    )


async def callback_gestion_acceso(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Maneja los botones 1-clic: Aprobar / Rechazar / Revocar."""
    query = update.callback_query
    user = update.effective_user
    if not user or not es_aprobador(user.id):
        await query.answer("⛔ Solo el Jefe de Vendedores puede aprobar o revocar accesos.", show_alert=True)
        return

    await query.answer()
    accion, uid_str = query.data.split("|", 1)
    try:
        target_uid = int(uid_str)
    except ValueError:
        return

    jefe_nombre = user.full_name or user.username or str(user.id)
    prev = obtener_usuario(target_uid) or {"user_id": target_uid, "nombre": str(target_uid), "username": ""}
    nom = prev.get("nombre") or str(target_uid)
    uname = f" (@{prev['username']})" if prev.get("username") else ""

    if accion == "acceso_aprobar":
        aprobar_usuario(target_uid, aprobado_por=jefe_nombre)
        await query.edit_message_text(
            f"✅ <b>ACCESO APROBADO</b>\n"
            f"👤 {esc(nom)}{esc(uname)}\n"
            f"🆔 <code>{target_uid}</code>\n"
            f"✔️ Aprobado por: {esc(jefe_nombre)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🚫 Revocar acceso", callback_data=f"acceso_revocar|{target_uid}")
            ]]),
            parse_mode="HTML",
        )
        try:
            await ctx.bot.send_message(
                chat_id=target_uid,
                text=(
                    "✅ <b>¡Tu acceso fue aprobado!</b>\n\n"
                    "Ya podés consultar stock, órdenes de compra y turnos de descarga.\n"
                    "¿Qué querés consultar?"
                ),
                reply_markup=teclado_menu_principal(),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("No se pudo avisar al vendedor aprobado %s: %s", target_uid, e)

    elif accion == "acceso_rechazar":
        rechazar_usuario(target_uid, rechazado_por=jefe_nombre)
        await query.edit_message_text(
            f"❌ <b>SOLICITUD RECHAZADA</b>\n"
            f"👤 {esc(nom)}{esc(uname)}\n"
            f"🆔 <code>{target_uid}</code>\n"
            f"✖️ Rechazado por: {esc(jefe_nombre)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Aprobar igual", callback_data=f"acceso_aprobar|{target_uid}")
            ]]),
            parse_mode="HTML",
        )
        try:
            await ctx.bot.send_message(
                chat_id=target_uid,
                text="⛔ Tu solicitud de acceso al asistente ANHSA no fue aprobada. Si creés que es un error, hablá con el Jefe de Vendedores.",
            )
        except Exception as e:
            logger.warning("No se pudo avisar al vendedor rechazado %s: %s", target_uid, e)

    elif accion == "acceso_revocar":
        revocar_usuario(target_uid, revocado_por=jefe_nombre)
        await query.edit_message_text(
            f"🚫 <b>ACCESO REVOCADO</b>\n"
            f"👤 {esc(nom)}{esc(uname)}\n"
            f"🆔 <code>{target_uid}</code>\n"
            f"✖️ Revocado por: {esc(jefe_nombre)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Volver a aprobar", callback_data=f"acceso_aprobar|{target_uid}")
            ]]),
            parse_mode="HTML",
        )
        try:
            await ctx.bot.send_message(
                chat_id=target_uid,
                text="🚫 Tu acceso al asistente de compras ANHSA fue deshabilitado.",
            )
        except Exception as e:
            logger.warning("No se pudo avisar al vendedor revocado %s: %s", target_uid, e)


async def cmd_test_mail(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo admins: envía un correo de prueba para verificar SMTP."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para usar este comando.")
        return
    dest_override = ctx.args[0].strip() if ctx.args else ""
    await update.message.reply_text("📧 Enviando mail de prueba...")
    ok, msg = await asyncio.to_thread(enviar_email_prueba, dest_override)
    icon = "✅" if ok else "❌"
    await update.message.reply_text(f"{icon} {esc(msg)}", parse_mode="HTML")


async def cmd_alertas(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo para admins: muestra las alertas de OC faltante."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para ver esto.")
        return

    alertas = listar_alertas(solo_pendientes=True)
    if not alertas:
        await update.message.reply_text("✅ No hay alertas pendientes.")
        return

    texto = f"🚨 <b>{len(alertas)} alertas de OC faltante:</b>\n{'─' * 35}\n\n"
    for a in alertas[:20]:
        prioridad_ico = {"URGENTE": "🔴", "ALTA": "🟠", "NORMAL": "🟡"}.get(a["prioridad"], "⚪")
        texto += (
            f"{prioridad_ico} <b>{esc(a['deta_prod'])}</b>\n"
            f"   Stock: {a['stock']:.0f} | Consultas: {a['consultas_count']}\n"
            f"   Vendedores: {esc(', '.join(a.get('consultantes', [])))}\n"
            f"   ID: <code>alerta_{a['id']}</code> → cerrar: <code>/oc_emitida {a['id']}</code>\n\n"
        )
    await update.message.reply_text(texto, parse_mode="HTML")


async def cmd_oc_emitida(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo admins: marca una alerta como OC emitida."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para usar este comando.")
        return

    if not ctx.args:
        await update.message.reply_text(
            "Uso: <code>/oc_emitida &lt;id&gt;</code>\n"
            "Ejemplo: <code>/oc_emitida 2</code>\n\n"
            "Los IDs se ven en <code>/alertas</code>.",
            parse_mode="HTML",
        )
        return

    try:
        alerta_id = int(ctx.args[0])
    except ValueError:
        await update.message.reply_text("❌ El ID debe ser un número.")
        return

    if marcar_oc_emitida(alerta_id):
        await update.message.reply_text(f"✅ Alerta <code>{alerta_id}</code> marcada como OC emitida.", parse_mode="HTML")
    else:
        await update.message.reply_text(f"❌ No encontré la alerta <code>{alerta_id}</code>.", parse_mode="HTML")


async def cmd_atendido(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo admins: marca un comentario como atendido."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para usar este comando.")
        return

    if not ctx.args:
        await update.message.reply_text(
            "Uso: <code>/atendido &lt;id&gt;</code>\n"
            "Ejemplo: <code>/atendido 1</code>\n\n"
            "Los IDs se ven en <code>/comentarios</code>.",
            parse_mode="HTML",
        )
        return

    try:
        comentario_id = int(ctx.args[0])
    except ValueError:
        await update.message.reply_text("❌ El ID debe ser un número.")
        return

    if marcar_comentario_atendido(comentario_id):
        await update.message.reply_text(f"✅ Comentario <code>{comentario_id}</code> marcado como atendido.", parse_mode="HTML")
    else:
        await update.message.reply_text(f"❌ No encontré el comentario <code>{comentario_id}</code>.", parse_mode="HTML")


async def cmd_comentarios(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Solo para admins: muestra comentarios de vendedores."""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ No tenés permisos para ver esto.")
        return

    comentarios = listar_comentarios(atendidos=False)
    if not comentarios:
        await update.message.reply_text("✅ No hay comentarios pendientes.")
        return

    texto = f"💬 <b>{len(comentarios)} comentarios pendientes:</b>\n{'─' * 35}\n\n"
    for c in comentarios[:15]:
        texto += (
            f"👤 <b>{esc(c['vendedor_nombre'])}</b>\n"
            f"   📦 {esc(c['deta_prod'] or c.get('nom_prove') or '—')}\n"
            f"   💬 <i>{esc(c['texto'])}</i>\n"
            f"   🕐 {esc(c['created_at'][:16].replace('T', ' '))}\n"
            f"   ID: <code>comentario_{c['id']}</code> → cerrar: <code>/atendido {c['id']}</code>\n\n"
        )
    await update.message.reply_text(texto, parse_mode="HTML")


# ── Callback buttons ──────────────────────────────────────────────────────────
async def callback_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    if await _denegar_si_corresponde(update, ctx):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    data  = query.data
    user  = update.effective_user

    # ── Menú principal ──────────────────────────────────────────────────────
    if data == "menu_principal":
        ctx.user_data.pop("comentario_ctx", None)
        ctx.user_data["esperando"] = ""
        await query.edit_message_text(
            "¿Qué querés consultar?",
            reply_markup=teclado_menu_principal(),
            parse_mode="HTML",
        )
        return MENU_PRINCIPAL

    # ── Actualizar DBI ──────────────────────────────────────────────────────
    elif data == "actualizar":
        if user.id not in ADMIN_IDS:
            await query.edit_message_text(
                "⛔ Solo Administración puede actualizar los datos.",
                reply_markup=teclado_menu_principal(),
            )
            return MENU_PRINCIPAL
        await query.edit_message_text("📥 Descargando datos desde FTP...")
        ok, msg = await asyncio.to_thread(recargar_compras_desde_ftp)
        icon = "✅" if ok else "⚠️"
        await query.edit_message_text(
            f"{icon} {esc(msg)}\n\n¿Qué querés consultar?",
            reply_markup=teclado_menu_principal(),
            parse_mode="HTML",
        )
        return MENU_PRINCIPAL

    # ── Buscar producto ─────────────────────────────────────────────────────
    elif data == "menu_producto":
        await query.edit_message_text(
            "🔍 <b>Búsqueda por Producto</b>\n\n"
            "Escribí el nombre o parte del nombre del producto.\n"
            "<i>Ej: <code>bacardi</code>, <code>weinert</code>, <code>fernet branca</code></i>",
            parse_mode="HTML",
        )
        ctx.user_data["esperando"] = "producto"
        return BUSCAR_PRODUCTO

    # ── Buscar proveedor ────────────────────────────────────────────────────
    elif data == "menu_proveedor":
        proveedores = listar_proveedores_con_pendientes(get_compras())
        if not proveedores:
            await query.edit_message_text(
                "✅ No hay pedidos pendientes en este momento.",
                reply_markup=teclado_volver(),
            )
            return MENU_PRINCIPAL

        top_provs = proveedores[:20]
        ctx.user_data["proveedores_lista"] = top_provs
        botones = [
            [InlineKeyboardButton(f"🏭 {prov[:40]}", callback_data=f"proveedor|{i}")]
            for i, prov in enumerate(top_provs)
        ]
        botones.append([InlineKeyboardButton("✏️ Escribir proveedor", callback_data="proveedor_manual")])
        botones.append([InlineKeyboardButton("🏠 Menú", callback_data="menu_principal")])

        await query.edit_message_text(
            f"🏭 <b>Proveedores con pedidos pendientes</b>\n"
            f"({len(proveedores)} proveedores activos)\n\n"
            "Seleccioná uno:",
            reply_markup=InlineKeyboardMarkup(botones),
            parse_mode="HTML",
        )
        return MENU_PRINCIPAL

    # ── Selección de proveedor desde botón ─────────────────────────────────
    elif data.startswith("proveedor|"):
        ref = data.split("|", 1)[1]
        provs_cache = ctx.user_data.get("proveedores_lista", [])
        if ref.isdigit() and int(ref) < len(provs_cache):
            nombre_prov = provs_cache[int(ref)]
        else:
            nombre_prov = ref

        compras   = get_compras()
        items     = buscar_por_proveedor(nombre_prov, compras, solo_pendientes=True)
        texto     = formatear_proveedor(items, nombre_prov)
        cod       = items[0]["cod_prod"] if items else ""
        prov_full = items[0]["nom_prove"] if items else nombre_prov
        ctx.user_data["ultimo_item_consulta"] = {
            "cod_prod": cod,
            "deta_prod": "",
            "nom_prove": prov_full,
        }
        await query.edit_message_text(
            texto,
            reply_markup=teclado_comentario(),
            parse_mode="HTML",
        )
        return MENU_PRINCIPAL

    # ── Escribir proveedor manualmente ──────────────────────────────────────
    elif data == "proveedor_manual":
        await query.edit_message_text(
            "✏️ Escribí el nombre del proveedor:",
            parse_mode="HTML",
        )
        ctx.user_data["esperando"] = "proveedor"
        return BUSCAR_PROVEEDOR

    # ── Dejar comentario ────────────────────────────────────────────────────
    elif data.startswith("comentar|"):
        ultimo = ctx.user_data.get("ultimo_item_consulta") or {}
        cod_prod  = ultimo.get("cod_prod", "")
        deta_prod = ultimo.get("deta_prod", "")
        nom_prove = ultimo.get("nom_prove", "")
        ctx.user_data["comentario_ctx"] = {
            "cod_prod": cod_prod,
            "deta_prod": deta_prod,
            "nom_prove": nom_prove,
        }
        etiqueta = deta_prod or nom_prove or "consulta seleccionada"
        await query.edit_message_text(
            f"💬 <b>Dejar comentario sobre:</b>\n<i>{esc(etiqueta)}</i>\n\n"
            "Escribí tu mensaje (ej: <i>\"Tengo cliente potencial de 12 cajas\"</i>):",
            parse_mode="HTML",
        )
        return ESCRIBIR_COMMENT

    # ── Mis comentarios ─────────────────────────────────────────────────────
    elif data == "menu_mis_comentarios":
        todos = listar_comentarios(atendidos=True)
        mios  = [c for c in todos if c.get("vendedor_id") == user.id]
        if not mios:
            await query.edit_message_text(
                "📋 No tenés comentarios registrados aún.",
                reply_markup=teclado_volver(),
            )
        else:
            texto = f"📋 <b>Tus últimos comentarios:</b>\n{'─' * 35}\n\n"
            for c in mios[-10:][::-1]:
                estado = "✅ Atendido" if c.get("atendido") else "⏳ Pendiente"
                texto += (
                    f"{estado} — {esc(c['created_at'][:10])}\n"
                    f"📦 <i>{esc(c['deta_prod'] or c.get('nom_prove') or '—')}</i>\n"
                    f"💬 {esc(c['texto'])}\n\n"
                )
            await query.edit_message_text(
                texto, reply_markup=teclado_volver(), parse_mode="HTML"
            )
        return MENU_PRINCIPAL

    return MENU_PRINCIPAL


# ── Recepción de texto libre ──────────────────────────────────────────────────
async def texto_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    if await _denegar_si_corresponde(update, ctx):
        return ConversationHandler.END
    texto     = update.message.text.strip()
    esperando = ctx.user_data.get("esperando", "")
    compras   = get_compras()

    # ── Recibir comentario (chequear antes que búsqueda para evitar conflictos) ──
    if ctx.user_data.get("comentario_ctx"):
        cctx  = ctx.user_data.pop("comentario_ctx")
        ctx.user_data["esperando"] = ""
        user  = update.effective_user
        vendedor = user.full_name or user.username or str(user.id)
        nuevo = guardar_comentario(
            vendedor_id=user.id,
            vendedor_nombre=vendedor,
            cod_prod=cctx["cod_prod"],
            deta_prod=cctx["deta_prod"],
            nom_prove=cctx["nom_prove"],
            texto=texto,
        )
        # 1) Notificar por Telegram a admins
        await _notificar_admins(
            ctx,
            f"💬 <b>COMENTARIO DE VENDEDOR (#{nuevo['id']})</b>\n"
            f"👤 {esc(vendedor)}\n"
            f"📦 {esc(cctx['deta_prod'] or '—')}\n"
            f"🏭 {esc(cctx['nom_prove'] or '—')}\n"
            f"💬 <i>{esc(texto)}</i>\n\n"
            f"Marcar visto: <code>/atendido {nuevo['id']}</code>",
        )
        # 2) Enviar por mail (no bloqueante; si SMTP/destino no están listos aún, solo loguea)
        mail_ok, mail_msg = await asyncio.to_thread(
            enviar_email_comentario,
            comentario_id=nuevo["id"],
            vendedor_nombre=vendedor,
            cod_prod=cctx["cod_prod"],
            deta_prod=cctx["deta_prod"],
            nom_prove=cctx["nom_prove"],
            texto=texto,
        )
        if not mail_ok:
            logger.info("Email comentario #%s omitido/fallido: %s", nuevo["id"], mail_msg)

        await update.message.reply_text(
            "✅ <b>Comentario registrado.</b>\nAdministración fue notificada.",
            reply_markup=teclado_menu_principal(),
            parse_mode="HTML",
        )
        return MENU_PRINCIPAL

    # ── Búsqueda de producto ────────────────────────────────────────────────
    if esperando == "producto":
        ctx.user_data["esperando"] = ""
        if not compras:
            await update.message.reply_text(
                "⚠️ Todavía no hay datos cargados del FTP. Probá en unos minutos o pedí a Administración que ejecute /actualizar.",
                reply_markup=teclado_menu_principal(),
            )
            return MENU_PRINCIPAL

        resultados = buscar_por_producto(texto, compras)
        if not resultados:
            await update.message.reply_text(
                f"❓ No encontré productos con <b>\"{esc(texto)}\"</b>.\nIntentá con otra palabra.",
                reply_markup=teclado_volver(),
                parse_mode="HTML",
            )
            return MENU_PRINCIPAL

        # Deduplicar por cod_prod (fallback a deta_prod)
        vistos: list[tuple[str, str]] = []
        claves_vistas: set[str] = set()
        for r in resultados:
            clave = r["cod_prod"] or r["deta_prod"]
            if clave not in claves_vistas:
                claves_vistas.add(clave)
                vistos.append((r["cod_prod"], r["deta_prod"]))

        if len(vistos) == 1:
            cod_sel, prod_nom = vistos[0]
            resultado = estado_producto(prod_nom, compras, cod_prod=cod_sel)
            await _verificar_alerta(resultado, update.effective_user, ctx)
            msg, teclado = formatear_resultado_producto(resultado, texto, ctx)
            await update.message.reply_text(msg, reply_markup=teclado, parse_mode="HTML")
            return MENU_PRINCIPAL

        top_vistos = vistos[:12]
        ctx.user_data["productos_encontrados"] = top_vistos
        botones = [
            [InlineKeyboardButton(f"📦 {deta[:45]}", callback_data=f"elegir_prod|{i}")]
            for i, (_cod, deta) in enumerate(top_vistos)
        ]
        botones.append([InlineKeyboardButton("🏠 Menú", callback_data="menu_principal")])
        await update.message.reply_text(
            f"🔍 Encontré <b>{len(vistos)}</b> productos con \"{esc(texto)}\".\nSeleccioná uno:",
            reply_markup=InlineKeyboardMarkup(botones),
            parse_mode="HTML",
        )
        return ELEGIR_PRODUCTO

    # ── Búsqueda de proveedor ───────────────────────────────────────────────
    elif esperando == "proveedor":
        ctx.user_data["esperando"] = ""
        items = buscar_por_proveedor(texto, compras, solo_pendientes=True)
        msg   = formatear_proveedor(items, texto)
        ctx.user_data["ultimo_item_consulta"] = {
            "cod_prod": items[0]["cod_prod"] if items else "",
            "deta_prod": "",
            "nom_prove": items[0]["nom_prove"] if items else texto,
        }
        await update.message.reply_text(msg, reply_markup=teclado_comentario(), parse_mode="HTML")
        return MENU_PRINCIPAL

    # ── Mensaje genérico → búsqueda directa de producto ─────────────────────
    else:
        ctx.user_data["esperando"] = "producto"
        return await texto_handler(update, ctx)


async def callback_elegir_producto(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Usuario elige un producto de la lista de resultados."""
    if await _denegar_si_corresponde(update, ctx):
        return ConversationHandler.END
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("elegir_prod|"):
        ref = data.split("|", 1)[1]
        lista = ctx.user_data.get("productos_encontrados", [])
        if ref.isdigit() and int(ref) < len(lista):
            cod_sel, prod_nom = lista[int(ref)]
        else:
            cod_sel, prod_nom = "", ref

        compras   = get_compras()
        resultado = estado_producto(prod_nom, compras, cod_prod=cod_sel)
        await _verificar_alerta(resultado, update.effective_user, ctx)
        msg, teclado = formatear_resultado_producto(resultado, prod_nom, ctx)
        await query.edit_message_text(msg, reply_markup=teclado, parse_mode="HTML")

    return MENU_PRINCIPAL


async def _verificar_alerta(resultado: dict, user, ctx: ContextTypes.DEFAULT_TYPE):
    """Si el producto no tiene stock ni OC pendiente, registra y notifica la alerta."""
    if not (resultado.get("encontrado") and not resultado.get("tiene_oc")):
        return

    stock = resultado.get("stock", 0)
    if stock > 0:
        return

    cod_prod = resultado.get("cod_prod", "")
    if not cod_prod:
        logger.warning("Alerta sin cod_prod para: %s", resultado.get("deta_prod"))
        return

    nombre = user.full_name or user.username or str(user.id)
    registro = registrar_alerta_sin_oc(
        vendedor_id=user.id,
        vendedor_nombre=nombre,
        cod_prod=cod_prod,
        deta_prod=resultado.get("deta_prod", ""),
        stock=stock,
    )

    if not registro.get("notificar"):
        return

    alerta = registro["alerta"]
    prioridad_ico = {"URGENTE": "🔴", "ALTA": "🟠", "NORMAL": "🟡"}.get(
        alerta.get("prioridad", "NORMAL"), "⚪"
    )

    if registro["motivo"] == "escalada":
        titulo = (
            f"🚨 <b>ALERTA ESCALADA A {esc(alerta['prioridad'])}</b>\n"
            f"Prioridad anterior: {esc(registro.get('prioridad_anterior', 'N/D'))}\n"
        )
    else:
        titulo = "🚨 <b>NUEVA ALERTA — SIN OC</b>\n"

    mensaje = (
        f"{titulo}"
        f"{'─' * 35}\n"
        f"{prioridad_ico} <b>{esc(alerta['deta_prod'])}</b>\n"
        f"   Código: <code>{esc(alerta['cod_prod'])}</code>\n"
        f"   Stock: <b>{alerta['stock']:.0f} cajas</b>\n"
        f"   Consultas: {alerta['consultas_count']}\n"
        f"   Vendedores: {esc(', '.join(alerta.get('consultantes', [])))}\n"
        f"   ID: <code>alerta_{alerta['id']}</code>\n\n"
        f"<i>Acción requerida: emitir OC.</i>\n"
        f"Cerrar con <code>/oc_emitida {alerta['id']}</code>"
    )

    if not ADMIN_IDS and not ADMIN_GRP:
        logger.warning(
            "Alerta registrada (id=%s) pero ADMIN_TELEGRAM_IDS/ADMIN_GROUP_ID vacíos",
            alerta["id"],
        )

    await _notificar_admins(ctx, mensaje)

    # Enviar por mail también si ALERTS_EMAIL_TO está configurado
    mail_ok, mail_msg = await asyncio.to_thread(
        enviar_email_alerta,
        alerta=alerta,
        motivo=registro.get("motivo", "nueva"),
        prioridad_anterior=registro.get("prioridad_anterior", ""),
    )
    if not mail_ok:
        logger.info("Email alerta #%s omitido/fallido: %s", alerta["id"], mail_msg)


async def _notificar_admins(ctx: ContextTypes.DEFAULT_TYPE, mensaje: str):
    """Envía un mensaje HTML a todos los admins configurados."""
    targets = ADMIN_IDS.copy()
    if ADMIN_GRP:
        try:
            targets.append(int(ADMIN_GRP))
        except ValueError:
            targets.append(ADMIN_GRP)

    for admin_id in targets:
        try:
            await ctx.bot.send_message(
                chat_id=admin_id, text=mensaje, parse_mode="HTML"
            )
        except Exception as e:
            logger.warning("No se pudo notificar al admin %s: %s", admin_id, e)


async def error_handler(update: object, ctx: ContextTypes.DEFAULT_TYPE):
    logger.exception("Error no manejado: %s", ctx.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Hubo un error al procesar tu consulta. Probá de nuevo o /menu."
            )
        except Exception:
            pass


async def job_sync_ftp(ctx: ContextTypes.DEFAULT_TYPE):
    logger.info("Sync FTP programado...")
    ok, msg = await asyncio.to_thread(recargar_compras_desde_ftp)
    logger.info("%s %s", "OK" if ok else "FALLO", msg)


async def post_init(app):
    """Configura comandos y jobs de sync FTP."""
    await app.bot.set_my_commands([
        BotCommand("start",       "Iniciar el asistente"),
        BotCommand("menu",        "Volver al menú principal"),
        BotCommand("pendientes",  "Solicitudes de acceso pendientes (jefe)"),
        BotCommand("vendedores",  "Ver/revocar vendedores habilitados (jefe)"),
        BotCommand("actualizar",  "Recargar datos del DBI (admin)"),
        BotCommand("alertas",     "Ver alertas sin OC (admin)"),
        BotCommand("comentarios", "Ver comentarios pendientes (admin)"),
        BotCommand("oc_emitida",  "Marcar alerta como OC emitida (admin)"),
        BotCommand("atendido",    "Marcar comentario atendido (admin)"),
        BotCommand("estado",      "Ver estado de FTP, Calendar y Mail (admin)"),
        BotCommand("test_mail",   "Enviar correo de prueba (admin)"),
    ])

    jq = app.job_queue
    if jq is None:
        logger.warning(
            "JobQueue no disponible. Instalá: pip install 'python-telegram-bot[job-queue]'"
        )
        return

    try:
        tz = ZoneInfo(TIMEZONE)
    except Exception:
        tz = ZoneInfo("America/Argentina/Buenos_Aires")

    jq.run_daily(
        job_sync_ftp,
        time=dt_time(hour=FTP_SYNC_HOUR, minute=0, tzinfo=tz),
        name="ftp_daily",
    )
    if FTP_SYNC_EVERY_HOURS > 0:
        jq.run_repeating(
            job_sync_ftp,
            interval=FTP_SYNC_EVERY_HOURS * 3600,
            first=FTP_SYNC_EVERY_HOURS * 3600,
            name="ftp_repeat",
        )
    logger.info(
        "Jobs FTP: diario %02d:00 %s y cada %sh",
        FTP_SYNC_HOUR, TIMEZONE, FTP_SYNC_EVERY_HOURS,
    )


def _iniciar_healthcheck_si_hay_puerto():
    """
    Si Render corre este servicio como Web Service (inyecta PORT),
    levanta un mini endpoint /health en segundo plano para pasar el healthcheck.
    Si corre como Background Worker (sin PORT), no abre ningún puerto.
    """
    port_str = os.getenv("PORT", "").strip()
    if not port_str:
        return
    try:
        port = int(port_str)
    except ValueError:
        return

    class _HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"OK - ANHSA Bot running")

        def log_message(self, format, *args):
            return

    server = HTTPServer(("0.0.0.0", port), _HealthHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    logger.info("Healthcheck HTTP activo en puerto %d", port)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    if not TOKEN or TOKEN == "TU_TOKEN_AQUI":
        logger.error("❌ TELEGRAM_BOT_TOKEN no configurado en .env")
        return

    _iniciar_healthcheck_si_hay_puerto()

    logger.info("Iniciando ANHSA Bot...")
    if REQUIRE_APPROVAL:
        if not APPROVER_IDS and not ADMIN_IDS:
            logger.warning(
                "REQUIRE_APPROVAL=true pero APPROVER_TELEGRAM_IDS y ADMIN_TELEGRAM_IDS están vacíos."
            )
        else:
            logger.info(
                "Aprobación 1-clic activa. Aprobadores: %s",
                destinatarios_aprobacion(),
            )
    elif not ALLOWED_IDS:
        logger.warning(
            "ALLOWED_TELEGRAM_IDS vacío y REQUIRE_APPROVAL=false: cualquier usuario puede consultar."
        )
    if not ADMIN_IDS:
        logger.warning("ADMIN_TELEGRAM_IDS vacío: las alertas no se van a entregar.")

    if AUTO_FTP:
        logger.info("📥 Descargando DBI desde FTP /Chatbot...")
        ok, msg = recargar_compras_desde_ftp()
        logger.info("%s %s", "✅" if ok else "⚠️", msg)
    else:
        compras = get_compras()
        logger.info("✅ DBI local cargado: %d registros — %s", len(compras), _cache_ts)

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(post_init)
        .build()
    )

    conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", cmd_start),
            CommandHandler("menu",  cmd_menu),
            CallbackQueryHandler(callback_elegir_producto, pattern="^elegir_prod"),
            CallbackQueryHandler(callback_handler),
        ],
        states={
            MENU_PRINCIPAL: [
                CallbackQueryHandler(callback_elegir_producto, pattern="^elegir_prod"),
                CallbackQueryHandler(callback_handler),
            ],
            BUSCAR_PRODUCTO:  [MessageHandler(filters.TEXT & ~filters.COMMAND, texto_handler)],
            ELEGIR_PRODUCTO: [
                CallbackQueryHandler(callback_elegir_producto, pattern="^elegir_prod"),
                CallbackQueryHandler(callback_handler),
            ],
            BUSCAR_PROVEEDOR: [MessageHandler(filters.TEXT & ~filters.COMMAND, texto_handler)],
            ESCRIBIR_COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, texto_handler)],
        },
        fallbacks=[
            CommandHandler("start", cmd_start),
            CommandHandler("menu",  cmd_menu),
            MessageHandler(filters.TEXT & ~filters.COMMAND, texto_handler),
        ],
        allow_reentry=True,
    )

    # Botones 1-clic de aprobación/rechazo/revocación SIEMPRE activos fuera del ConversationHandler
    app.add_handler(CallbackQueryHandler(callback_gestion_acceso, pattern=r"^acceso_(aprobar|rechazar|revocar)\|"))
    app.add_handler(conv)
    app.add_handler(CommandHandler("pendientes",  cmd_pendientes))
    app.add_handler(CommandHandler("vendedores",  cmd_vendedores))
    app.add_handler(CommandHandler("actualizar",  cmd_actualizar))
    app.add_handler(CommandHandler("alertas",     cmd_alertas))
    app.add_handler(CommandHandler("comentarios", cmd_comentarios))
    app.add_handler(CommandHandler("oc_emitida",  cmd_oc_emitida))
    app.add_handler(CommandHandler("atendido",    cmd_atendido))
    app.add_handler(CommandHandler("estado",      cmd_estado))
    app.add_handler(CommandHandler("test_mail",   cmd_test_mail))
    app.add_error_handler(error_handler)

    logger.info("Bot corriendo. Ctrl+C para detener.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
