"""
ANHSA — Lector y buscador del archivo COMPRAS_ESTADO.DBI
Lee el DBI, detecta pedidos pendientes y expone funciones de búsqueda.
"""

import dbf
import os
from datetime import date
from typing import Optional
from unicodedata import normalize

DBI_PATH = os.getenv("DBI_PATH", os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "ESTADO_COMPRAS.DBI"
))


def _normalizar(texto: str) -> str:
    """Minúsculas sin tildes para búsqueda tolerante a errores."""
    t = normalize("NFKD", texto.lower())
    return "".join(c for c in t if not (ord(c) > 127))


def _safe_str(v) -> str:
    return str(v).strip() if v else ""


def _safe_float(v) -> float:
    try:
        return float(v) if v else 0.0
    except Exception:
        return 0.0


def _safe_date(v) -> Optional[str]:
    if not v:
        return None
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    s = str(v).strip()
    return s if s and s != "None" else None


def _asegurar_memo(path: str):
    """Crea un archivo memo ficticio si no existe, para que dbf no falle."""
    base = os.path.splitext(path)[0]
    for ext in [".FPT", ".fpt", ".DBT", ".dbt"]:
        if os.path.exists(base + ext):
            return
    # Crear FPT mínimo
    with open(base + ".FPT", "wb") as f:
        f.write(b"\x00\x00\x00\x01\x00\x00\x00\x40" + b"\x00" * 504)


def cargar_compras(dbi_path: str = None) -> list[dict]:
    """
    Lee el DBI y devuelve lista de dicts con todos los ítems.
    Cada ítem incluye el campo calculado 'cantidad_pendiente'.
    """
    path = dbi_path or DBI_PATH
    _asegurar_memo(path)

    registros = []

    t = dbf.Table(path, codepage="cp1252")
    t.open()

    if t._meta.memo:
        orig = t._meta.memo.get_memo
        def safe_memo(b):
            try: return orig(b)
            except: return b""
        t._meta.memo.get_memo = safe_memo

    for rec in t:
        cant_ped   = _safe_float(rec.CANT_PED)
        cant_recib = _safe_float(rec.CANT_RECIB)
        cant_cance = _safe_float(rec.CANT_CANCE)
        pendiente  = cant_ped - cant_recib - cant_cance

        item = {
            "condicion_pago": _safe_str(rec.CONDICION),
            "rubro":          _safe_str(rec.RUBRO),
            "subrubro":       _safe_str(rec.SUBRUBRO),
            "n_pedido":       _safe_str(rec.N_PEDIDO),
            "cod_prod":       _safe_str(rec.COD_PROD),
            "deta_prod":      _safe_str(rec.DETA_PROD),
            "nom_prove":      _safe_str(rec.NOM_PROVE),
            "proveedor_cod":  _safe_str(rec.PROVEEDOR),
            "cant_ped":       cant_ped,
            "cant_recib":     cant_recib,
            "cant_cance":     cant_cance,
            "cantidad_pendiente": pendiente,     # ← campo calculado clave
            "fe_pedido":      _safe_date(rec.FE_PEDIDO),
            "fe_ent_ped":     _safe_date(rec.FE_ENT_PED),
            "fe_recep":       _safe_date(rec.FE_RECEP),
            "stock":          _safe_float(rec.STOCK),
            "precio_np":      _safe_float(rec.PRECIO_NP),
            "precio_rec":     _safe_float(rec.PRECIO_REC),
            "empresa":        _safe_str(rec.EMPRESA) or "0",
            "unidades":       _safe_float(rec.UNIDADES),
            # búsqueda normalizada (sin tildes, minúsculas)
            "_prod_norm":     _normalizar(_safe_str(rec.DETA_PROD)),
            "_prove_norm":    _normalizar(_safe_str(rec.NOM_PROVE)),
        }
        registros.append(item)

    t.close()
    return registros


# ─── Funciones de búsqueda ───────────────────────────────────────────────────

def buscar_por_producto(termino: str, registros: list[dict], solo_pendientes: bool = False) -> list[dict]:
    """
    Busca productos por nombre. Tolerante a errores de tipeo (normalizado).
    Si solo_pendientes=True, filtra solo los que tienen cantidad_pendiente > 0.
    """
    terminos = [_normalizar(t) for t in termino.split()]
    resultados = []

    for r in registros:
        prod_norm = r["_prod_norm"]
        if all(t in prod_norm for t in terminos):
            if solo_pendientes and r["cantidad_pendiente"] <= 0:
                continue
            resultados.append(r)

    return resultados


def buscar_por_proveedor(termino: str, registros: list[dict], solo_pendientes: bool = True) -> list[dict]:
    """
    Busca todos los ítems de un proveedor.
    Por defecto filtra solo los con cantidad_pendiente > 0.
    """
    term_norm = _normalizar(termino)
    resultados = []

    for r in registros:
        if term_norm in r["_prove_norm"]:
            if solo_pendientes and r["cantidad_pendiente"] <= 0:
                continue
            resultados.append(r)

    return resultados


def listar_proveedores_con_pendientes(registros: list[dict]) -> list[str]:
    """Devuelve lista de proveedores que tienen al menos un ítem pendiente."""
    provs = {}
    for r in registros:
        if r["cantidad_pendiente"] > 0:
            provs[r["proveedor_cod"]] = r["nom_prove"]
    return sorted(set(provs.values()))


def estado_producto(prod_nombre: str, registros: list[dict], cod_prod: str = "") -> dict:
    """
    Dado el código o nombre de un producto, devuelve su estado consolidado:
    stock, código, proveedor, si tiene OC pendiente, cantidad y fecha de entrega.
    """
    matches = []
    if cod_prod:
        cod_clean = str(cod_prod).strip()
        matches = [r for r in registros if r["cod_prod"] == cod_clean]

    if not matches and prod_nombre:
        norm_exact = _normalizar(prod_nombre)
        matches = [r for r in registros if r["_prod_norm"] == norm_exact]

    if not matches and prod_nombre:
        matches = buscar_por_producto(prod_nombre, registros)

    if not matches:
        return {"encontrado": False, "nombre_busqueda": prod_nombre}

    pendientes = [r for r in matches if r["cantidad_pendiente"] > 0]
    stock = matches[0]["stock"] if matches else 0.0
    prod_nombre_real = matches[0]["deta_prod"]
    cod_real = matches[0]["cod_prod"]
    nom_prove = (
        pendientes[0]["nom_prove"]
        if pendientes and pendientes[0].get("nom_prove")
        else next((r["nom_prove"] for r in matches if r.get("nom_prove")), "")
    )

    return {
        "encontrado":       True,
        "cod_prod":         cod_real,
        "deta_prod":        prod_nombre_real,
        "nom_prove":        nom_prove,
        "stock":            stock,
        "tiene_oc":         len(pendientes) > 0,
        "ocs_pendientes":   pendientes,
        "total_pendiente":  sum(r["cantidad_pendiente"] for r in pendientes),
    }