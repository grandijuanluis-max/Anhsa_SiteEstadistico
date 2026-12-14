"""
Carga de configuración desde .env (raíz del proyecto).
Ignora comentarios en la misma línea y resuelve paths relativos al repo.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

logger = logging.getLogger("anhsa_bot.config")


def env_raw(key: str, default: str = "") -> str:
    """Lee una variable de entorno sin truncar '#' (para passwords o JSON)."""
    raw = os.getenv(key)
    if raw is None:
        return default
    return str(raw).strip()


def env_str(key: str, default: str = "") -> str:
    raw = os.getenv(key)
    if raw is None:
        raw = default
    s = str(raw).strip()
    # Si es JSON inline (empieza con '{'), no tocar comentarios '#'
    if s.startswith("{"):
        return s
    # Solo quitar comentarios inline precedidos por espacio (' #')
    if " #" in s:
        s = s.split(" #", 1)[0].strip()
    elif s.startswith("#"):
        s = ""
    return s.strip('"').strip("'")


def env_bool(key: str, default: bool = False) -> bool:
    v = env_str(key, "true" if default else "false").lower()
    return v in ("1", "true", "yes", "si", "sí")


def env_int(key: str, default: int) -> int:
    v = env_str(key, str(default))
    try:
        return int(v)
    except ValueError:
        logger.warning("Valor no numérico en %s: %r — uso %s", key, v, default)
        return default


def env_ids(key: str) -> list[int]:
    ids: list[int] = []
    for part in env_str(key).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError:
            logger.warning("ID inválido en %s: %r", key, part)
    return ids


def env_path(key: str, default: Path) -> Path:
    raw = env_str(key, str(default))
    if not raw:
        return default
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


TOKEN = env_str("TELEGRAM_BOT_TOKEN")
ADMIN_IDS = env_ids("ADMIN_TELEGRAM_IDS")
ADMIN_GRP = env_str("ADMIN_GROUP_ID")
ALLOWED_IDS = env_ids("ALLOWED_TELEGRAM_IDS")
DBI_PATH = env_path("DBI_PATH", ROOT / "COMPRAS_ESTADO.DBI")
AUTO_FTP = env_bool("AUTO_FTP_SYNC", True)
TIMEZONE = env_str("GOOGLE_CALENDAR_TIMEZONE", "America/Argentina/Buenos_Aires")
FTP_SYNC_HOUR = env_int("FTP_SYNC_HOUR", 6)
FTP_SYNC_EVERY_HOURS = env_int("FTP_SYNC_EVERY_HOURS", 4)


def usuario_autorizado(user_id: int) -> bool:
    """Admins siempre entran. Si hay allowlist, el resto debe estar en ella."""
    if user_id in ADMIN_IDS:
        return True
    if not ALLOWED_IDS:
        return True
    return user_id in ALLOWED_IDS
