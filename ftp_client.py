#!/usr/bin/env python3
"""
Cliente FTP corporativo ANHSA (NeuralSoft).
Descarga y subida de archivos al directorio remoto configurado en .env.
"""

import ftplib
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple, Union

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
FTP_DBI_NAME = _env("FTP_DBI_NAME", "COMPRAS_ESTADO")
_dbi = Path(_env("DBI_PATH", str(ROOT / "COMPRAS_ESTADO.DBI")))
DBI_PATH = _dbi if _dbi.is_absolute() else ROOT / _dbi

logger = logging.getLogger("anhsa_ftp")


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
    """Prueba login y lista el directorio remoto."""
    try:
        ftp = conectar()
        pwd = ftp.pwd()
        files = ftp.nlst()
        ftp.quit()
        compras = [f for f in files if "compras" in f.lower()]
        msg = (
            f"Conectado a {FTP_HOST}:{FTP_PORT} | dir={pwd} | "
            f"{len(files)} archivo(s)"
        )
        if compras:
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
    """Descarga COMPRAS_ESTADO.DBI (+ .FPT) desde FTP."""
    logger.info("Conectando a %s:%s...", FTP_HOST, FTP_PORT)
    try:
        ftp = conectar()
        base_local = DBI_PATH.parent / FTP_DBI_NAME
        remotos = {f.lower(): f for f in ftp.nlst()}
        descargados = 0

        for ext in (".DBI", ".FPT"):
            remoto_key = f"{FTP_DBI_NAME}{ext}".lower()
            if remoto_key not in remotos:
                logger.warning("No está en FTP: %s", remoto_key)
                continue
            remoto = remotos[remoto_key]
            destino = base_local.with_suffix(ext)
            if _descargar_archivo(ftp, remoto, destino):
                descargados += 1

        ftp.quit()

        if descargados == 0:
            logger.error("No se descargó ningún archivo. Verificá ruta y nombres.")
            return 1

        dbi_descargado = None
        for ext in (".DBI", ".dbi"):
            candidato = base_local.with_suffix(ext)
            if candidato.exists():
                dbi_descargado = candidato
                break

        if dbi_descargado and dbi_descargado.resolve() != DBI_PATH.resolve():
            DBI_PATH.parent.mkdir(parents=True, exist_ok=True)
            DBI_PATH.write_bytes(dbi_descargado.read_bytes())
            logger.info("Copiado a DBI_PATH: %s", DBI_PATH)

        logger.info(
            "Descarga OK — %s (%d archivo(s))",
            datetime.now().strftime("%d/%m/%Y %H:%M"),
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
