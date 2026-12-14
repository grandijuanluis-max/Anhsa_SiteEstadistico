"""
ANHSA — Almacenamiento local de comentarios y alertas (JSON)
Se usa en Fase 1. En Fase 2 migra a Supabase.
"""

import json
import os
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _path_env(key: str, default: Path) -> Path:
    raw = os.getenv(key, str(default))
    raw = str(raw).split("#", 1)[0].strip().strip('"').strip("'")
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


COMMENTS_FILE = str(_path_env("COMMENTS_FILE", ROOT / "data" / "comentarios.json"))
ALERTS_FILE = str(_path_env("ALERTS_FILE", ROOT / "data" / "alertas.json"))
USERS_FILE = str(_path_env("USERS_FILE", ROOT / "data" / "usuarios.json"))


def _leer(path: str) -> list:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except Exception:
            return []


def _guardar(path: str, data: list):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def guardar_comentario(
    vendedor_id: int,
    vendedor_nombre: str,
    cod_prod: str,
    deta_prod: str,
    nom_prove: str,
    texto: str,
) -> dict:
    """Guarda un comentario de un vendedor y lo devuelve."""
    comentarios = _leer(COMMENTS_FILE)
    nuevo = {
        "id":             len(comentarios) + 1,
        "vendedor_id":    vendedor_id,
        "vendedor_nombre": vendedor_nombre,
        "cod_prod":       cod_prod,
        "deta_prod":      deta_prod,
        "nom_prove":      nom_prove,
        "texto":          texto,
        "atendido":       False,
        "created_at":     datetime.now().isoformat(),
    }
    comentarios.append(nuevo)
    _guardar(COMMENTS_FILE, comentarios)
    return nuevo


def listar_comentarios(atendidos: bool = False) -> list:
    """Devuelve comentarios pendientes (o todos si atendidos=True)."""
    todos = _leer(COMMENTS_FILE)
    if atendidos:
        return todos
    return [c for c in todos if not c.get("atendido")]


def marcar_comentario_atendido(comentario_id: int) -> bool:
    comentarios = _leer(COMMENTS_FILE)
    for c in comentarios:
        if c["id"] == comentario_id:
            c["atendido"] = True
            _guardar(COMMENTS_FILE, comentarios)
            return True
    return False


def registrar_alerta_sin_oc(
    vendedor_id: int,
    vendedor_nombre: str,
    cod_prod: str,
    deta_prod: str,
    stock: float,
) -> dict:
    """
    Registra una alerta cuando un vendedor consulta un producto
    sin stock y sin OC pendiente. Acumula consultas del mismo producto.

    Retorna dict con la alerta y si hay que notificar a administración.
    """
    alertas = _leer(ALERTS_FILE)

    existente = next(
        (a for a in alertas if a["cod_prod"] == cod_prod and not a.get("oc_emitida")),
        None,
    )

    if existente:
        prioridad_anterior = existente.get("prioridad", "NORMAL")
        existente["consultas_count"] += 1
        consultantes = existente.get("consultantes", [])
        if vendedor_nombre not in consultantes:
            consultantes.append(vendedor_nombre)
        existente["consultantes"] = consultantes

        if existente["consultas_count"] >= 3:
            existente["prioridad"] = "URGENTE"
        elif existente["consultas_count"] >= 2:
            existente["prioridad"] = "ALTA"

        existente["updated_at"] = datetime.now().isoformat()
        _guardar(ALERTS_FILE, alertas)

        notificar = prioridad_anterior != existente["prioridad"]
        return {
            "alerta": existente,
            "notificar": notificar,
            "motivo": "escalada" if notificar else "existente",
            "prioridad_anterior": prioridad_anterior,
        }

    nueva = {
        "id":              len(alertas) + 1,
        "cod_prod":        cod_prod,
        "deta_prod":       deta_prod,
        "stock":           stock,
        "consultas_count": 1,
        "consultantes":    [vendedor_nombre],
        "prioridad":       "NORMAL",
        "atendido":        False,
        "oc_emitida":      False,
        "created_at":      datetime.now().isoformat(),
        "updated_at":      datetime.now().isoformat(),
    }
    alertas.append(nueva)
    _guardar(ALERTS_FILE, alertas)
    return {"alerta": nueva, "notificar": True, "motivo": "nueva"}


def listar_alertas(solo_pendientes: bool = True) -> list:
    alertas = _leer(ALERTS_FILE)
    if solo_pendientes:
        return [a for a in alertas if not a.get("oc_emitida")]
    return alertas


def marcar_oc_emitida(alerta_id: int) -> bool:
    alertas = _leer(ALERTS_FILE)
    for a in alertas:
        if a["id"] == alerta_id:
            a["oc_emitida"] = True
            a["atendido"]   = True
            a["updated_at"] = datetime.now().isoformat()
            _guardar(ALERTS_FILE, alertas)
            return True
    return False


# ── Control de acceso de vendedores (aprobación en 1 clic) ───────────────────

def obtener_usuario(user_id: int):
    usuarios = _leer(USERS_FILE)
    for u in usuarios:
        if int(u.get("user_id", 0)) == int(user_id):
            return u
    return None


def es_usuario_aprobado(user_id: int) -> bool:
    u = obtener_usuario(user_id)
    return bool(u and u.get("estado") == "aprobado")


def registrar_solicitud_acceso(user_id: int, nombre: str, username: str = "") -> tuple:
    """
    Registra o actualiza una solicitud de acceso de un vendedor.
    Retorna (registro, notificar_aprobador: bool).
    Si ya estaba pendiente, no vuelve a spamear al jefe de vendedores.
    """
    usuarios = _leer(USERS_FILE)
    ahora = datetime.now().isoformat()
    uid = int(user_id)

    for u in usuarios:
        if int(u.get("user_id", 0)) == uid:
            u["nombre"] = nombre or u.get("nombre", "")
            u["username"] = username or u.get("username", "")
            u["updated_at"] = ahora
            estado_actual = u.get("estado", "pendiente")
            if estado_actual == "aprobado":
                _guardar(USERS_FILE, usuarios)
                return u, False
            if estado_actual == "pendiente":
                _guardar(USERS_FILE, usuarios)
                return u, False
            # Si estaba revocado o rechazado, pasa a pendiente y vuelve a avisar
            u["estado"] = "pendiente"
            _guardar(USERS_FILE, usuarios)
            return u, True

    nuevo = {
        "user_id": uid,
        "nombre": nombre or str(uid),
        "username": username or "",
        "estado": "pendiente",
        "decidido_por": "",
        "created_at": ahora,
        "updated_at": ahora,
    }
    usuarios.append(nuevo)
    _guardar(USERS_FILE, usuarios)
    return nuevo, True


def _cambiar_estado_usuario(user_id: int, nuevo_estado: str, decidido_por: str = ""):
    usuarios = _leer(USERS_FILE)
    ahora = datetime.now().isoformat()
    uid = int(user_id)
    for u in usuarios:
        if int(u.get("user_id", 0)) == uid:
            u["estado"] = nuevo_estado
            u["decidido_por"] = decidido_por
            u["updated_at"] = ahora
            _guardar(USERS_FILE, usuarios)
            return u
    # Si no existía en el archivo (ej. aprobado por ID directo), crearlo
    nuevo = {
        "user_id": uid,
        "nombre": str(uid),
        "username": "",
        "estado": nuevo_estado,
        "decidido_por": decidido_por,
        "created_at": ahora,
        "updated_at": ahora,
    }
    usuarios.append(nuevo)
    _guardar(USERS_FILE, usuarios)
    return nuevo


def aprobar_usuario(user_id: int, aprobado_por: str = ""):
    return _cambiar_estado_usuario(user_id, "aprobado", aprobado_por)


def rechazar_usuario(user_id: int, rechazado_por: str = ""):
    return _cambiar_estado_usuario(user_id, "rechazado", rechazado_por)


def revocar_usuario(user_id: int, revocado_por: str = ""):
    return _cambiar_estado_usuario(user_id, "revocado", revocado_por)


def listar_usuarios(estado: str = "") -> list:
    usuarios = _leer(USERS_FILE)
    if estado:
        return [u for u in usuarios if u.get("estado") == estado]
    return usuarios
