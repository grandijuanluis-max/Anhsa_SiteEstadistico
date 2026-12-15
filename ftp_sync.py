"""
Descarga COMPRAS_ESTADO.DBI desde FTP NeuralSoft (/Chatbot).
Wrapper para usar desde bot/main.py.
"""

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

logger = logging.getLogger("anhsa_bot.ftp")

try:
    from ftp_client import descargar_dbi, test_conexion, ultimo_detalle_descarga
except ImportError as e:
    logger.error("No se pudo importar ftp_client: %s", e)
    descargar_dbi = None
    test_conexion = None
    ultimo_detalle_descarga = None


def sincronizar_dbi_desde_ftp() -> tuple:
    """
    Descarga el DBI más reciente desde FTP.
    Retorna (ok: bool, mensaje: str).
    """
    if descargar_dbi is None:
        return False, "Módulo FTP no disponible."

    try:
        ok = descargar_dbi() == 0
        if ok:
            detalle = ultimo_detalle_descarga() if ultimo_detalle_descarga else ""
            return True, detalle or "DBI descargado desde FTP /Chatbot."
        return False, "No se pudo descargar el DBI desde FTP."
    except Exception as e:
        logger.exception("Error sincronizando FTP")
        return False, str(e)


def probar_ftp() -> tuple:
    if test_conexion is None:
        return False, "Módulo FTP no disponible."
    return test_conexion()
