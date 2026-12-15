#!/usr/bin/env python3
"""
Cliente FTP corporativo ANHSA (NeuralSoft).
Descarga y subida de archivos al directorio remoto configurado en .env.
"""

import ftplib
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

def _env(key: str, default: str = "") -> str:
    raw = os.getenv(key, default)
    if raw is None:
        raw = default
    s = str(raw).strip()
    if " #" in s:
        s = s.split(" #", 1)[0].strip()
    elif s.startswith("#"):
        s = ""
    return s.strip('"').strip("'")


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

FTP_HOST = _env("FTP_HOST")
FTP_PORT = int(_env("FTP_PORT", "21") or "21")
FTP_USER = _env("FTP_USER")
FTP_PASSWORD = _env("FTP_PASSWORD")
FTP_REMOTE_DIR = _env("FTP_REMOTE_DIR", "/")
FTP_DBI_NAME = _env("FTP_DBI_NAME", "ESTADO_COMPRAS")
FTP_AUTO_LATEST = _env("FTP_AUTO_LATEST", "true").lower() in ("1", "true", "yes", "si", "sí")
TIMEZONE = _env("GOOGLE_CALENDAR_TIMEZONE", "America/Argentina/Buenos_Aires")
_dbi = Path(_env("DBI_PATH", str(ROOT / "ESTADO_COMPRAS.DBI")))
DBI_PATH = _dbi if _dbi.is_absolute() else ROOT / _dbi

logger = logging.getLogger("anhsa_ftp")
_ultimo_detalle: str = ""


def ultimo_detalle_descarga() -> str:
    """Devuelve resumen legible del último archivo descargado (nombre y fecha FTP)."""
    return _ultimo_detalle


def _formatear_fecha_local(dt_utc: Optional[datetime]) -> str:
    if not dt_utc:
        return "fecha N/D"
    try:
        tz = ZoneInfo(TIMEZONE)
        return dt_utc.astimezone(tz).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return dt_utc.strftime("%d/%m/%Y %H:%M UTC")


def _obtener_mdtm(ftp: ftplib.FTP, remoto: str) -> Optional[datetime]:
    """Consulta la fecha de modificación UTC de un archivo remoto mediante MDTM."""
    try:
        resp = ftp.sendcmd(f"MDTM {remoto}")
        parts = resp.strip().split()
        if len(parts) >= 2 and parts[0] == "213":
            ts = parts[1][:14]
            return datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except Exception as e:
        logger.debug("MDTM no disponible para %s: %s", remoto, e)
    return None


def _elegir_dbi_remoto(ftp: ftplib.FTP, files: List[str]) -> Tuple[Optional[str], Optional[datetime]]:
    """
    Elige qué archivo .DBI descargar del directorio remoto.
    Si FTP_AUTO_LATEST=true (por defecto), elige el .DBI de compras más reciente
    según su fecha de modificación (MDTM) en el FTP.
    """
    dbis = [f for f in files if f.lower().endswith(".dbi")]
    compras_dbis = [f for f in dbis if "compras" in f.lower()]
    candidatos = compras_dbis or dbis

    if not candidatos:
        return None, None

    remotos_lower: Dict[str, str] = {f.lower(): f for f in candidatos}
    configurado = remotos_lower.get(f"{FTP_DBI_NAME}.dbi".lower())

    if not FTP_AUTO_LATEST and configurado:
        return configurado, _obtener_mdtm(ftp, configurado)

    fechas: List[Tuple[datetime, int, str]] = []
    for nombre in candidatos:
        dt = _obtener_mdtm(ftp, nombre)
        if dt is not None:
            prioridad = 1 if (configurado and nombre == configurado) else 0
            fechas.append((dt, prioridad, nombre))

    if fechas:
        fechas.sort(key=lambda x: (x[0], x[1], x[2].lower()))
        dt_reciente, _, elegido = fechas[-1]
        if len(fechas) > 1:
            resumen = ", ".join(
                f"{n} ({_formatear_fecha_local(d)})" for d, _, n in reversed(fechas)
            )
            logger.info("DBI candidatos en FTP: %s → elegido: %s", resumen, elegido)
        return elegido, dt_reciente

    if configurado:
        return configurado, None
    return sorted(candidatos)[0], None


def conectar() -> ftplib.FTP:
    """Abre sesión FTP con los parámetros del .env."""
    if not all([FTP_HOST, FTP_USER, FTP_PASSWORD]):
        raise ValueError("Faltan FTP_HOST, FTP_USER o FTP_PASSWORD en .env")

    ftp = ftplib.FTP()
    ftp.connect(FTP_HOST, FTP_PORT, timeout=60)
    ftp.login(FTP_USER, FTP_PASSWORD)
    ftp.set_pasv(True)

    if FTP_REMOTE_DIR and FTP_REMOTE_DIR not in ("/", ""):
        ftp.cwd(FTP_REMOTE_DIR)

    return ftp


def listar_remoto(ftp: Optional[ftplib.FTP] = None) -> List[str]:
    """Lista archivos en el directorio remoto configurado."""
    own = ftp is None
    if own:
        ftp = conectar()
    try:
        return ftp.nlst()
    finally:
        if own:
            ftp.quit()


def test_conexion() -> Tuple[bool, str]:
    """Prueba login, lista el directorio remoto e informa el DBI más reciente."""
    try:
        ftp = conectar()
        pwd = ftp.pwd()
        files = ftp.nlst()
        elegido, dt_remoto = _elegir_dbi_remoto(ftp, files)
        ftp.quit()
        compras = [f for f in files if "compras" in f.lower()]
        msg = (
            f"Conectado a {FTP_HOST}:{FTP_PORT} | dir={pwd} | "
            f"{len(files)} archivo(s)"
        )
        if elegido:
            msg += f" | Más reciente: {elegido} ({_formatear_fecha_local(dt_remoto)})"
        elif compras:
            msg += f" | DBI: {', '.join(compras)}"
        return True, msg
    except Exception as e:
        return False, str(e)


def _descargar_archivo(ftp: ftplib.FTP, remoto: str, destino: Path) -> bool:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".tmp")
    try:
        with open(tmp, "wb") as f:
            ftp.retrbinary(f"RETR {remoto}", f.write)
        tmp.replace(destino)
        size_kb = destino.stat().st_size / 1024
        logger.info("Descargado: %s (%.1f KB)", destino.name, size_kb)
        return True
    except ftplib.error_perm as e:
        logger.warning("No se pudo descargar %s: %s", remoto, e)
        if tmp.exists():
            tmp.unlink()
        return False


def _subir_archivo(ftp: ftplib.FTP, local: Path, remoto: str) -> bool:
    if not local.exists():
        logger.warning("No existe archivo local: %s", local)
        return False
    try:
        with open(local, "rb") as f:
            ftp.storbinary(f"STOR {remoto}", f)
        size_kb = local.stat().st_size / 1024
        logger.info("Subido: %s → %s (%.1f KB)", local.name, remoto, size_kb)
        return True
    except ftplib.error_perm as e:
        logger.error("No se pudo subir %s: %s", remoto, e)
        return False


def descargar_dbi() -> int:
    """Descarga el archivo .DBI (+ .FPT) más reciente desde FTP."""
    global _ultimo_detalle
    logger.info("Conectando a %s:%s...", FTP_HOST, FTP_PORT)
    try:
        ftp = conectar()
        files = ftp.nlst()
        remotos = {f.lower(): f for f in files}
        elegido_dbi, dt_remoto = _elegir_dbi_remoto(ftp, files)

        if not elegido_dbi:
            ftp.quit()
            logger.error("No se encontró ningún archivo .DBI en %s.", FTP_REMOTE_DIR)
            return 1

        base_remoto = Path(elegido_dbi).stem
        descargados = 0

        for ext, destino in (
            (".DBI", DBI_PATH),
            (".FPT", DBI_PATH.with_suffix(".FPT")),
        ):
            remoto_key = f"{base_remoto}{ext}".lower()
            if remoto_key not in remotos:
                logger.warning("No está en FTP: %s", remoto_key)
                continue
            remoto = remotos[remoto_key]
            if _descargar_archivo(ftp, remoto, destino):
                descargados += 1

        ftp.quit()

        if descargados == 0 or not DBI_PATH.exists():
            logger.error("No se descargó ningún archivo. Verificá ruta y nombres.")
            return 1

        fecha_txt = _formatear_fecha_local(dt_remoto)
        _ultimo_detalle = f"{elegido_dbi} (FTP {fecha_txt})"
        logger.info(
            "Descarga OK — %s → %s (%d archivo(s))",
            _ultimo_detalle,
            DBI_PATH.name,
            descargados,
        )
        return 0
    except Exception as e:
        logger.error("Error FTP: %s", e)
        return 1


def subir_archivo(local_path: Union[str, Path], remoto: Optional[str] = None) -> int:
    """Sube un archivo local al directorio remoto configurado."""
    local = Path(local_path)
    remoto = remoto or local.name
    try:
        ftp = conectar()
        ok = _subir_archivo(ftp, local, remoto)
        ftp.quit()
        return 0 if ok else 1
    except Exception as e:
        logger.error("Error subiendo: %s", e)
        return 1
