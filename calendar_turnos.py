"""
ANHSA — Consulta de turnos de descarga en Google Calendar.
Calendario: TURNOS DE RECEPCIÓN (un evento = un proveedor).
"""

import json
import logging
import os
import re
from datetime import datetime, timedelta
from typing import Optional
from unicodedata import normalize

from dotenv import load_dotenv
from zoneinfo import ZoneInfo

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(ROOT_DIR, ".env"))

logger = logging.getLogger("anhsa_bot.calendar")


def _clean_env(key: str, default: str = "") -> str:
    raw = os.getenv(key)
    if raw is None:
        return default
    s = str(raw).strip()
    if s.startswith("{"):
        return s
    if " #" in s:
        s = s.split(" #", 1)[0].strip()
    return s.strip('"').strip("'")


CALENDAR_ID = _clean_env(
    "GOOGLE_CALENDAR_ID",
    "c_019e9d26edf3fe0bb0fcb518124fa24b6ee218b92ef354ab362485cc48643080@group.calendar.google.com",
)
_CREDS_RAW = (
    _clean_env("GOOGLE_CREDENTIALS_JSON", "")
    or _clean_env("GOOGLE_SERVICE_ACCOUNT_JSON_CONTENT", "")
    or _clean_env("GOOGLE_SERVICE_ACCOUNT_JSON", "")
)
CREDS_JSON_STR = _CREDS_RAW if _CREDS_RAW.startswith("{") else ""
CREDS_PATH = "" if CREDS_JSON_STR else (
    _CREDS_RAW or os.path.join(ROOT_DIR, "secrets", "google-calendar.json")
)
if CREDS_PATH and not os.path.isabs(CREDS_PATH):
    CREDS_PATH = os.path.join(ROOT_DIR, CREDS_PATH)
TIMEZONE = _clean_env("GOOGLE_CALENDAR_TIMEZONE", "America/Argentina/Buenos_Aires")
CACHE_TTL = int(_clean_env("GOOGLE_CALENDAR_CACHE_MIN", "15") or "15") * 60


def _creds_disponibles() -> bool:
    return bool(CREDS_JSON_STR) or bool(CREDS_PATH and os.path.exists(CREDS_PATH))


def _normalizar(texto: str) -> str:
    t = normalize("NFKD", (texto or "").lower())
    return "".join(c for c in t if not (ord(c) > 127))


_sin_turno_raw = os.getenv("PROVEEDORES_SIN_TURNO", "")
PROVEEDORES_SIN_TURNO = [
    _normalizar(x) for x in _sin_turno_raw.split(",") if x.strip()
] if _sin_turno_raw else []


def _palabras_significativas(texto: str) -> set:
    stop = {"sa", "srl", "saa", "de", "la", "el", "y", "cia", "cias", "soc", "ltda"}
    return {w for w in re.split(r"\W+", _normalizar(texto)) if len(w) > 2 and w not in stop}


def proveedor_sin_turno_habitual(nombre_proveedor: str) -> bool:
    p = _normalizar(nombre_proveedor)
    for s in PROVEEDORES_SIN_TURNO:
        if s in p or p in s:
            return True
    return False


def _match_proveedor(nombre_proveedor: str, titulo_evento: str) -> bool:
    """True si el título del evento corresponde al proveedor (ej. LLORENTE)."""
    p = _normalizar(nombre_proveedor)
    e = _normalizar(titulo_evento)
    if not e or not p:
        return False
    if e in p or p in e:
        return True
    epal = _palabras_significativas(titulo_evento)
    ppal = _palabras_significativas(nombre_proveedor)
    if epal & ppal:
        return True
    # Título corto tipo "LLORENTE" dentro del nombre del proveedor
    if len(e) >= 4 and e in p:
        return True
    return False


class TurnosCalendar:
    """Lee eventos del calendario TURNOS DE RECEPCIÓN con cache en memoria."""

    def __init__(self):
        self._eventos: list[dict] = []
        self._cache_ts: float = 0
        self._disponible: Optional[bool] = None

    def _tz(self):
        try:
            return ZoneInfo(TIMEZONE)
        except Exception:
            return ZoneInfo("America/Argentina/Buenos_Aires")

    def _get_service(self):
        if not _creds_disponibles():
            raise FileNotFoundError(
                f"No hay credencial Google Calendar (ni GOOGLE_CREDENTIALS_JSON ni archivo {CREDS_PATH})"
            )
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
        if CREDS_JSON_STR:
            info = json.loads(CREDS_JSON_STR)
            creds = service_account.Credentials.from_service_account_info(info, scopes=scopes)
        else:
            creds = service_account.Credentials.from_service_account_file(CREDS_PATH, scopes=scopes)
        return build("calendar", "v3", credentials=creds, cache_discovery=False), creds

    def _cargar_eventos(self, force: bool = False):
        import time

        now = time.time()
        if not force and self._eventos and (now - self._cache_ts) < CACHE_TTL:
            return

        try:
            service, creds = self._get_service()
            tz = self._tz()
            desde = datetime.now(tz) - timedelta(days=7)
            hasta = datetime.now(tz) + timedelta(days=90)

            result = service.events().list(
                calendarId=CALENDAR_ID,
                timeMin=desde.isoformat(),
                timeMax=hasta.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                timeZone=TIMEZONE,
                maxResults=500,
            ).execute()

            self._eventos = []
            for ev in result.get("items", []):
                start = ev.get("start", {})
                dt_str = start.get("dateTime") or start.get("date")
                if not dt_str:
                    continue
                if "T" in dt_str:
                    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=tz)
                    else:
                        dt = dt.astimezone(tz)
                    es_dia_completo = False
                else:
                    dt = datetime.strptime(dt_str, "%Y-%m-%d").replace(tzinfo=tz)
                    es_dia_completo = True

                self._eventos.append({
                    "titulo": (ev.get("summary") or "").strip(),
                    "inicio": dt,
                    "es_dia_completo": es_dia_completo,
                })

            self._cache_ts = now
            self._disponible = True
            logger.info(
                "Calendar: %d eventos cargados (%s)",
                len(self._eventos),
                creds.service_account_email,
            )
        except Exception as e:
            self._disponible = False
            logger.warning("No se pudo leer Google Calendar: %s", e)
            if not self._eventos:
                self._eventos = []

    def buscar_turno(self, nombre_proveedor: str) -> Optional[dict]:
        """Devuelve el próximo turno futuro para el proveedor, o None."""
        if not nombre_proveedor or not CALENDAR_ID:
            return None

        if proveedor_sin_turno_habitual(nombre_proveedor):
            return {"tipo": "sin_turno_habitual"}

        self._cargar_eventos()
        if not self._eventos:
            return None

        tz = self._tz()
        ahora = datetime.now(tz)
        candidatos = []

        for ev in self._eventos:
            if not _match_proveedor(nombre_proveedor, ev["titulo"]):
                continue
            if ev["inicio"] >= ahora - timedelta(hours=12):
                candidatos.append(ev)

        if not candidatos:
            return None

        # Preferir el turno futuro más próximo; si no hay, el más reciente
        futuros = [c for c in candidatos if c["inicio"] >= ahora]
        elegido = min(futuros, key=lambda x: x["inicio"]) if futuros else max(candidatos, key=lambda x: x["inicio"])
        return {"tipo": "turno", **elegido}

    def formatear_turno(self, nombre_proveedor: str) -> str:
        """Línea lista para mostrar en Telegram (HTML)."""
        if not nombre_proveedor:
            return "📅 Turno de descarga: <i>Sin datos de proveedor</i>"

        if not _creds_disponibles():
            return "📅 Turno de descarga: <i>Calendario no configurado</i>"

        try:
            turno = self.buscar_turno(nombre_proveedor)
        except Exception as e:
            logger.warning("Error consultando turno: %s", e)
            return "📅 Turno de descarga: <i>No disponible (error de calendario)</i>"

        if turno is None:
            return "📅 Turno de descarga: <i>Sin turno asignado</i>"

        if turno.get("tipo") == "sin_turno_habitual":
            return "📅 Turno de descarga: <i>Entrega sin turno (habitual de este proveedor)</i>"

        dt = turno["inicio"]
        fecha = dt.strftime("%d/%m/%Y")

        if turno.get("es_dia_completo"):
            return f"📅 Turno de descarga: <b>{fecha}</b>"

        hora = dt.strftime("%H:%M")
        return f"📅 Turno de descarga: <b>{fecha}</b> <i>(~{hora} hs)</i>"


# Singleton
_turnos: Optional[TurnosCalendar] = None


def linea_turno_proveedor(nombre_proveedor: str) -> str:
    global _turnos
    if _turnos is None:
        _turnos = TurnosCalendar()
    return _turnos.formatear_turno(nombre_proveedor)
