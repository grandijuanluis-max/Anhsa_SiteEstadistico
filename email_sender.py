"""
ANHSA — Envío de correos por SMTP (Gmail / SMTP corporativo / Brevo / etc.).
Compatible con Render (usa puertos 587 STARTTLS o 465 SSL; no usa puerto 25).

Variables de entorno (.env o Render -> Environment):
  - SMTP_HOST          (ej: smtp.gmail.com)
  - SMTP_PORT          (ej: 587 o 465; default 587)
  - SMTP_USER          (cuenta remitente)
  - SMTP_PASS          (contraseña o App Password; también acepta SMTP_PASSWORD)
  - SMTP_FROM_NAME     (default: ANHSA — Asistente de Compras)
  - COMMENTS_EMAIL_TO  (uno o varios mails separados por coma para comentarios)
  - ALERTS_EMAIL_TO    (opcional: mails para alertas de stock=0 sin OC)
"""

from __future__ import annotations

import html
import logging
import re
import smtplib
import ssl
from datetime import datetime
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Any, List, Tuple
from zoneinfo import ZoneInfo

from config import env_int, env_str, TIMEZONE

logger = logging.getLogger("anhsa_bot.email")


def parsear_destinatarios(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        parts: List[str] = []
        for item in raw:
            parts.extend(re.split(r"[,;\s]+", str(item or "")))
    else:
        parts = re.split(r"[,;\s]+", str(raw))

    valid: List[str] = []
    seen: set[str] = set()
    for p in parts:
        addr = p.strip()
        if addr and "@" in addr and "." in addr.split("@")[-1]:
            low = addr.lower()
            if low not in seen:
                seen.add(low)
                valid.append(addr)
    return valid


def get_smtp_config() -> dict:
    host = env_str("SMTP_HOST", "")
    port = env_int("SMTP_PORT", 587)
    user = env_str("SMTP_USER", "")
    password = env_str("SMTP_PASS", "") or env_str("SMTP_PASSWORD", "")
    from_name = env_str("SMTP_FROM_NAME", "ANHSA — Asistente de Compras")
    comments_to = parsear_destinatarios(env_str("COMMENTS_EMAIL_TO", ""))
    alerts_to = parsear_destinatarios(env_str("ALERTS_EMAIL_TO", ""))
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "from_name": from_name,
        "comments_to": comments_to,
        "alerts_to": alerts_to,
        "configured": bool(host and user and password),
    }


def _ahora_str() -> str:
    try:
        tz = ZoneInfo(TIMEZONE)
    except Exception:
        tz = ZoneInfo("America/Argentina/Buenos_Aires")
    return datetime.now(tz).strftime("%d/%m/%Y %H:%M")


def _enviar_smtp(
    to_emails: List[str],
    subject: str,
    text_body: str,
    html_body: str,
) -> Tuple[bool, str]:
    cfg = get_smtp_config()
    if not cfg["configured"]:
        msg = "SMTP no configurado (faltan SMTP_HOST, SMTP_USER o SMTP_PASS)."
        logger.info(msg)
        return False, msg

    destinatarios = parsear_destinatarios(to_emails)
    if not destinatarios:
        msg = "Sin destinatarios de correo válidos configurados."
        logger.info(msg)
        return False, msg

    mime = MIMEMultipart("alternative")
    mime["From"] = formataddr((str(Header(cfg["from_name"], "utf-8")), cfg["user"]))
    mime["To"] = ", ".join(destinatarios)
    mime["Subject"] = str(Header(subject, "utf-8"))
    mime.attach(MIMEText(text_body, "plain", "utf-8"))
    mime.attach(MIMEText(html_body, "html", "utf-8"))

    host = cfg["host"]
    port = cfg["port"]
    user = cfg["user"]
    password = cfg["password"]
    ctx = ssl.create_default_context()

    # Orden de intentos según el puerto elegido (con fallback SSL/STARTTLS)
    intentos = (
        [("SSL", port), ("STARTTLS", 587)]
        if port == 465
        else [("STARTTLS", port), ("SSL", 465)]
    )

    ultimo_error = ""
    for modo, puerto in intentos:
        try:
            if modo == "SSL":
                with smtplib.SMTP_SSL(host, puerto, timeout=20, context=ctx) as server:
                    server.login(user, password)
                    server.sendmail(user, destinatarios, mime.as_string())
            else:
                with smtplib.SMTP(host, puerto, timeout=20) as server:
                    server.ehlo()
                    server.starttls(context=ctx)
                    server.ehlo()
                    server.login(user, password)
                    server.sendmail(user, destinatarios, mime.as_string())
            logger.info("Email enviado OK (%s:%s) a %s — %s", host, puerto, destinatarios, subject)
            return True, f"Enviado a {', '.join(destinatarios)}"
        except Exception as e:
            ultimo_error = f"{modo}:{puerto} -> {e}"
            logger.warning("Intento SMTP fallido (%s): %s", modo, e)

    logger.error("No se pudo enviar el email '%s': %s", subject, ultimo_error)
    return False, ultimo_error


def _plantilla_html(titulo: str, badge: str, badge_color: str, filas: List[Tuple[str, str]], destacado: str = "") -> str:
    filas_html = "".join(
        f"""
        <tr>
          <td style="padding: 8px 12px; font-weight: 700; color: #475569; width: 150px; border-bottom: 1px solid #e2e8f0; vertical-align: top;">{html.escape(k)}</td>
          <td style="padding: 8px 12px; color: #0f172a; border-bottom: 1px solid #e2e8f0;">{html.escape(v or '—')}</td>
        </tr>
        """
        for k, v in filas
    )
    bloque_destacado = ""
    if destacado:
        dest_html = "<br>".join(html.escape(line) for line in destacado.splitlines())
        bloque_destacado = f"""
        <div style="margin-top: 16px; padding: 14px 16px; background: #f8fafc; border-left: 4px solid {badge_color}; border-radius: 6px; color: #0f172a; font-size: 14px; line-height: 1.55;">
          {dest_html}
        </div>
        """

    return f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; background: #f1f5f9; padding: 24px;">
      <div style="max-width: 620px; margin: 0 auto; background: #ffffff; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0;">
        <div style="background: #0f172a; padding: 18px 24px; border-bottom: 4px solid {badge_color};">
          <div style="display: inline-block; padding: 3px 10px; border-radius: 999px; background: {badge_color}; color: #ffffff; font-size: 11px; font-weight: 700; letter-spacing: 0.4px; text-transform: uppercase;">{html.escape(badge)}</div>
          <div style="font-size: 18px; font-weight: 800; color: #ffffff; margin-top: 8px;">{html.escape(titulo)}</div>
        </div>
        <div style="padding: 20px 24px;">
          <table style="width: 100%; border-collapse: collapse; font-size: 13.5px;">
            {filas_html}
          </table>
          {bloque_destacado}
        </div>
        <div style="background: #f8fafc; padding: 12px 24px; font-size: 11px; color: #64748b; border-top: 1px solid #e2e8f0;">
          Enviado automáticamente por Bot Telegram ANHSA · {_ahora_str()}
        </div>
      </div>
    </div>
    """


def enviar_email_comentario(
    comentario_id: int,
    vendedor_nombre: str,
    cod_prod: str,
    deta_prod: str,
    nom_prove: str,
    texto: str,
) -> Tuple[bool, str]:
    """Envía por mail un comentario dejado por un vendedor."""
    cfg = get_smtp_config()
    dest = cfg["comments_to"]
    if not dest:
        return False, "COMMENTS_EMAIL_TO vacío."

    prod_label = deta_prod or nom_prove or "Consulta general"
    subject = f"[ANHSA Bot] Comentario #{comentario_id} — {prod_label[:60]}"
    fecha = _ahora_str()

    text_body = (
        f"NUEVO COMENTARIO DE VENDEDOR (#{comentario_id})\n"
        f"Fecha: {fecha}\n"
        f"Vendedor: {vendedor_nombre}\n"
        f"Producto: {deta_prod or '—'}\n"
        f"Código: {cod_prod or '—'}\n"
        f"Proveedor: {nom_prove or '—'}\n\n"
        f"Comentario:\n{texto}\n"
    )
    html_body = _plantilla_html(
        titulo=f"Comentario de Vendedor #{comentario_id}",
        badge="Comentario",
        badge_color="#2563eb",
        filas=[
            ("Fecha", fecha),
            ("Vendedor", vendedor_nombre),
            ("Producto", deta_prod or "—"),
            ("Código", cod_prod or "—"),
            ("Proveedor", nom_prove or "—"),
        ],
        destacado=texto,
    )
    return _enviar_smtp(dest, subject, text_body, html_body)


def enviar_email_alerta(alerta: dict, motivo: str = "nueva", prioridad_anterior: str = "") -> Tuple[bool, str]:
    """Envía por mail una alerta de producto sin stock y sin OC (si ALERTS_EMAIL_TO está configurado)."""
    cfg = get_smtp_config()
    dest = cfg["alerts_to"]
    if not dest:
        return False, "ALERTS_EMAIL_TO vacío."

    prioridad = alerta.get("prioridad", "NORMAL")
    color = {"URGENTE": "#dc2626", "ALTA": "#ea580c", "NORMAL": "#d97706"}.get(prioridad, "#475569")
    prefijo = "ALERTA ESCALADA" if motivo == "escalada" else "NUEVA ALERTA SIN OC"
    subject = f"[ANHSA Bot] {prefijo} ({prioridad}) — {alerta.get('deta_prod', '')[:55]}"
    fecha = _ahora_str()
    vendedores = ", ".join(alerta.get("consultantes", []))

    filas = [
        ("Fecha", fecha),
        ("Prioridad", f"{prioridad}" + (f" (antes: {prioridad_anterior})" if prioridad_anterior else "")),
        ("Producto", alerta.get("deta_prod", "—")),
        ("Código", str(alerta.get("cod_prod", "—"))),
        ("Stock actual", f"{alerta.get('stock', 0):.0f} cajas"),
        ("Consultas", str(alerta.get("consultas_count", 1))),
        ("Vendedores", vendedores or "—"),
        ("ID Alerta", f"alerta_{alerta.get('id', '')}"),
    ]
    text_body = "\n".join(f"{k}: {v}" for k, v in filas) + "\n\nAcción requerida: emitir Orden de Compra."
    html_body = _plantilla_html(
        titulo=f"{prefijo} — {alerta.get('deta_prod', '')}",
        badge=f"Prioridad {prioridad}",
        badge_color=color,
        filas=filas,
        destacado="Acción requerida: emitir Orden de Compra. Una vez emitida, cerrá la alerta desde Telegram con /oc_emitida " + str(alerta.get("id", "")),
    )
    return _enviar_smtp(dest, subject, text_body, html_body)


def enviar_email_prueba(destinatario_override: str = "") -> Tuple[bool, str]:
    """Envía un mail de prueba para verificar SMTP desde Telegram (/test_mail)."""
    cfg = get_smtp_config()
    dest = parsear_destinatarios(destinatario_override) if destinatario_override else (cfg["comments_to"] or cfg["alerts_to"])
    if not dest:
        return False, "No hay destinatarios configurados (completá COMMENTS_EMAIL_TO en .env / Render)."

    subject = "[ANHSA Bot] Prueba de correo OK"
    text_body = f"Correo de prueba enviado correctamente desde ANHSA Bot el {_ahora_str()}."
    html_body = _plantilla_html(
        titulo="Prueba de envío de correo",
        badge="Test OK",
        badge_color="#16a34a",
        filas=[
            ("Servidor SMTP", f"{cfg['host']}:{cfg['port']}"),
            ("Remitente", cfg["user"]),
            ("Destino comentarios", ", ".join(cfg["comments_to"]) or "—"),
            ("Destino alertas", ", ".join(cfg["alerts_to"]) or "—"),
        ],
        destacado="Si recibiste este mail, el envío automático de comentarios de ANHSA Bot está funcionando correctamente.",
    )
    return _enviar_smtp(dest, subject, text_body, html_body)
