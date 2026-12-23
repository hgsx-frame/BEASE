"""Qué está haciendo cada amigo Bease: launcher, historia u online.

Los amigos no se ven entre sí sin un punto común: es el Worker de `presence-server/`.
Solo se envía el estado y el nombre de la sala, bajo un id derivado del secreto de la tarjeta.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.request

# Se rellena con la URL del Worker desplegado. Vacía = función apagada.
DEFAULT_URL = "https://bease-presence.bease-hgsx-2026.workers.dev"
STATUSES = ("launcher", "story", "online")
INTERVAL = 60.0
FRESH_SECS = 180.0

_lock = threading.Lock()
_busy = False
_last_try = 0.0
_last_state: tuple[str, str] | None = None
_last_ok = 0.0
_seen: dict[str, dict] = {}
_asked: set[str] = set()

# El Worker solo guarda "s" y 64 caracteres de "r": dentro van el port, la sala y la invitacion
# separados por \x1f, asi no hace falta volver a desplegarlo.
_SEP = "\x1f"


def _units(text: str) -> int:
    return len(text.encode("utf-16-le", "replace")) // 2


def _cut(text: str, limit: int) -> str:
    while _units(text) > limit:
        text = text[:-1]
    return text


def pack(port: str, room: str, invite: str = "", stats: str = "") -> str:
    port = _cut(str(port or "").replace(_SEP, " "), 18)
    tail = _SEP + invite if invite or stats else ""
    tail += _SEP + stats if stats else ""
    room = _cut(str(room or "").replace(_SEP, " "), 64 - _units(port) - 1 - _units(tail))
    return port + _SEP + room + tail


def unpack(value: str) -> tuple[str, str, str, str]:
    """(port, sala, invitacion, datos); sin separador es un Bease antiguo: solo sala."""
    parts = str(value or "").split(_SEP)
    if len(parts) == 1:
        return "", parts[0], "", ""
    parts += ["", ""]
    return parts[0], parts[1], parts[2], parts[3]


def url() -> str:
    u = (os.environ.get("BEASE_PRESENCE_URL") or DEFAULT_URL).strip().rstrip("/")
    return u if u.startswith("https://") or u.startswith("http://127.0.0.1:") else ""


def presence_id(secret: str) -> str:
    return hashlib.sha256(b"bease-presence\0" + secret.encode("ascii")).hexdigest()[:32]


def exchange(base: str, secret: str, status: str, room: str, friends: list[str]) -> dict[str, dict]:
    """Publica mi estado y devuelve {id: {"s", "r"}} de los amigos conectados."""
    ids = [presence_id(s) for s in friends[:100]]
    body = json.dumps({"id": presence_id(secret), "s": status, "r": room[:64], "ids": ids}).encode("utf-8")
    req = urllib.request.Request(base + "/sync", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "Bease"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        obj = json.loads(resp.read(65536).decode("utf-8"))
    out: dict[str, dict] = {}
    found = obj.get("friends") if isinstance(obj, dict) else None
    for key, val in (found if isinstance(found, dict) else {}).items():
        if key in ids and isinstance(val, dict) and val.get("s") in STATUSES:
            # un sustituto UTF-16 suelto de otro cliente rompería la respuesta de la interfaz
            room_name = str(val.get("r") or "")[:64].encode("utf-8", "replace").decode("utf-8")
            port, room_name, invite, stats = unpack(room_name)
            out[key] = {"s": val["s"], "r": room_name, "p": port, "i": invite, "n": stats}
    return out


def due(status: str, room: str) -> bool:
    """¿Toca enviar? Evita leer disco en cada vuelta del bucle."""
    if not url():
        return False
    with _lock:
        return not _busy and time.time() - _last_try >= (5.0 if (status, room) != _last_state else INTERVAL)


def tick(secret: str, status: str, room: str, friend_secrets) -> None:
    """Llamada desde el bucle online; sale enseguida y hace la red en otro hilo."""
    global _busy, _last_try, _last_state
    if not due(status, room):
        return
    base = url()
    with _lock:
        _busy, _last_try, _last_state = True, time.time(), (status, room)

    def run() -> None:
        global _busy, _last_ok, _seen, _asked
        try:
            friends = friend_secrets()
            found = exchange(base, secret, status, room, friends)
            with _lock:
                _seen, _asked, _last_ok = found, {presence_id(s) for s in friends[:100]}, time.time()
        except Exception:  # noqa: BLE001  (sin red se muestra como antes)
            pass
        finally:
            with _lock:
                _busy = False

    threading.Thread(target=run, name="bease-presence", daemon=True).start()


def lookup(friend_secret: str) -> dict | None:
    """{"s", "r"}; "offline" si el servidor contestó y no está; None si no se sabe."""
    with _lock:
        if not url() or time.time() - _last_ok > FRESH_SECS:
            return None
        key = presence_id(friend_secret)
        if key not in _asked:  # recién añadido: aún no se ha preguntado por él
            return None
        return dict(_seen.get(key) or {"s": "offline", "r": "", "p": "", "i": "", "n": ""})
