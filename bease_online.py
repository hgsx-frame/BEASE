# -*- coding: utf-8 -*-
"""Bease Online (backend): servidores Menyoo Online, login Discord, amigos/presencia y salas.

Todo stdlib. Las rutas HTTP las expone `bease_server.Handler` via `dispatch()`.
Los tokens de Discord solo se guardan en online_state.json, en la carpeta de datos de Bease.
"""
from __future__ import annotations

import atexit
import base64
import ctypes
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import sqlite3
import stat
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import bease_portmap
import bease_presence
import bease_toast

VERSION = "0.7"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200

DEFAULT_RELAYS = (
    ("US-West", "147.224.15.4:27019"),
    ("EU-Central", "130.61.47.123:27019"),
    ("SA-East", "152.67.61.235:27019"),
)
OFFICIAL_MASTER_RELAYS = ("147.224.15.4:27019", "130.61.47.123:27019", "152.67.61.235:27019")
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
REGION_NAMES = {0: "auto", 1: "us-east", 2: "eu-central", 3: "sa", 4: "ap-east", 255: "lan"}
FLAG_PUBLIC = 1 << 0
FLAG_PASSWORD = 1 << 6
FLAG_DEDICATED = 1 << 7
FLAG_LUA = 1 << 8

DEFAULT_OAUTH_PORT = 47821
DISCORD_SETUP_URL = "https://discord.com/developers/applications"
DISCORD_API_DEFAULT = "https://discord.com"
# Application ID publico de la app de Discord de Bease (no es un secreto)
DEFAULT_CLIENT_ID = "1583598777674113207"
# Solo identify: relationships.read requiere aprobacion de Discord (Social SDK).
# Los amigos por OAuth no estan disponibles con este scope; con RPC local se
# intentan igualmente y si el scope rpc no esta aprobado se marca no disponible.
DISCORD_SCOPES = "identify"
MAX_SERVER_LIST_FRESH = 25.0
PENDING_TTL = 15 * 60
OAUTH_READY_TTL = 15 * 60
RPC_POLL_SECS = 5.0
RPC_RECONNECT_SECS = 8.0
FRIENDS_SCOPE_BACKOFF = 60.0
PRESENCE_HEARTBEAT = 8.0
GAME_RUNNING_CACHE_SECS = 2.0
# Hueco reservado: cuanto espera el servidor dedicado antes de dar por perdido a un jugador
# desconectado (su player_uid conserva sitio/posicion/estado ese tiempo por si reconecta).
ROOM_PEER_TIMEOUT_SECS = 120

HOST_INSTRUCTIONS = {
    "title": "Crear sala desde Menyoo",
    "menu": "F7",
    "steps": [
        "Abre el juego con VODKA.",
        "Dentro del juego pulsa F7 para abrir Menyoo.",
        "Entra en Online -> Host Session y crea la sala.",
        "Copia el codigo de sala de 6 caracteres que te muestre el juego.",
        "Pegalo en Bease (Online -> Registrar codigo de sala) y copia la invitacion.",
    ],
    "register_endpoint": "/api/online/room/register",
}

HOST_INSTRUCTIONS_EN = {
    "title": "Create a room from Menyoo",
    "menu": "F7",
    "steps": [
        "Open the game with VODKA.",
        "In game, press F7 to open Menyoo.",
        "Go to Online -> Host Session and create the room.",
        "Copy the 6-character room code shown by the game.",
        "Paste it in Bease (Online -> Register room code) and copy the invite.",
    ],
    "register_endpoint": "/api/online/room/register",
}


_NOTICE = None
_FRIEND_OFFER_UNTIL = 0.0
FRIEND_OFFER_SECS = 600


def _ui_lang():
    try:
        home = os.environ.get("BEASE_HOME", "")
        path = (os.path.join(home, "datos", "prefs.json") if home else
                os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Bease", "prefs.json"))
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get("lang") in ("es", "en"):
            return data["lang"]
    except Exception:  # noqa: BLE001
        pass
    return "es"


def _t(es, en):
    return en if _ui_lang() == "en" else es


def _host_instructions():
    return HOST_INSTRUCTIONS_EN if _ui_lang() == "en" else HOST_INSTRUCTIONS


_LOCK = threading.RLock()
_BOOTED = False
_SETTINGS = {}
_SESSION = {"mode": "none", "user": None, "token": None, "friends": [], "friends_available": False,
            "friends_source": "none", "error": None}
_PLAYER_UID = ""
_CHARACTER_HASH = ""
_FRIENDS_ERROR = None
_FRIENDS_NEXT_POLL = 0.0
_FRIENDS_REFRESHING = False

_SERVERS = []
_SERVERS_UPDATED = None
_SERVERS_REFRESHING = False
_SERVERS_ERROR = None
_SERVERS_LOCK = threading.RLock()
_REFRESH_DONE = threading.Event()
_RELAYS = []  # [{"label","endpoint","online","ping_ms"}]

_ROOM = None          # public dict
_ROOM_INTERNAL = None  # password/pid/port/runtime/mode...
_ROOM_PROC = None
_ROOM_LOG_FH = None
_PENDING = None        # internal pending join (with expires_at)
_PENDING_SECRET = {}
_GAME_RUNNING_CACHE = [0.0, False]  # [ultimo_check_ts, valor] para no llamar a tasklist 3x/seg
_INCOMING = None
_LAST_ERROR = None
_INCOMING_TTL = 10 * 60

_OAUTH = None
_OAUTH_LOCK = threading.RLock()

_RPC = None
_RPC_LAST_ATTEMPT = 0.0
_LAST_GAME_CHECK = 0.0
_LAST_GAME_RUNNING = None
_LAST_GAME_RUNNING_AT = 0.0
_LAST_PRESENCE_SIG = None
_LAST_PRESENCE_SENT = 0.0
_PRESENCE_DIRTY = threading.Event()

_WORKER_STARTED = False
_WORKER_LOCK = threading.Lock()
_ATEXIT_REGISTERED = False
_SHUTDOWN_DONE = False


# --------------------------------------------------------------------------- srv / paths
def _srv():
    import bease_server
    return bease_server


def _ensure_boot():
    global _BOOTED, _ATEXIT_REGISTERED, _PLAYER_UID, _CHARACTER_HASH, _SETTINGS, _SESSION, _RELAYS
    if _BOOTED:
        return
    with _LOCK:
        if _BOOTED:
            return
        srv = _srv()
        data_dir = srv.DATA_DIR
        try:
            os.makedirs(data_dir, exist_ok=True)
        except OSError:
            pass
        _SETTINGS = _read_json_file(os.path.join(data_dir, "online_settings.json")) or {}
        if not _SETTINGS.get("client_id") or not isinstance(_SETTINGS["client_id"], str):
            _SETTINGS["client_id"] = DEFAULT_CLIENT_ID
        st = _read_json_file(os.path.join(data_dir, "online_state.json")) or {}
        uid = str(st.get("player_uid") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", uid):
            uid = secrets.token_hex(16)
            st["player_uid"] = uid
            try:
                _save_state_file(st)
            except OSError:
                pass
        _PLAYER_UID = uid
        _CHARACTER_HASH = str(st.get("character_model_hash") or "")
        sess = st.get("session")
        if isinstance(sess, dict) and isinstance(sess.get("user"), dict):
            user = _clean_user(sess["user"])
            tok = sess.get("token")
            mode = str(sess.get("mode") or "oauth")
            if user and mode == "rpc":
                _SESSION = {"mode": "rpc", "user": user, "token": None, "friends": [],
                            "friends_available": False, "friends_source": "none", "error": None}
            elif user and isinstance(tok, dict) and tok.get("access_token"):
                _SESSION = {"mode": "oauth", "user": user, "token": dict(tok), "friends": [],
                            "friends_available": False, "friends_source": "none", "error": None}
        _RELAYS = [{"label": lb, "endpoint": ep, "online": False, "ping_ms": None} for lb, ep in _relay_config()]
        _BOOTED = True
        if not _ATEXIT_REGISTERED:
            atexit.register(_atexit_shutdown)
            _ATEXIT_REGISTERED = True


def _read_json_file(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _atomic_write(path, data: bytes):
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f".{os.path.basename(path)}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def _restrict_file(path):
    try:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
    except OSError:
        pass


def _save_state_file(st):
    srv = _srv()
    path = os.path.join(srv.DATA_DIR, "online_state.json")
    _atomic_write(path, json.dumps(st, ensure_ascii=False, indent=2).encode("utf-8"))
    _restrict_file(path)
    return path


def _load_state_obj():
    srv = _srv()
    return _read_json_file(os.path.join(srv.DATA_DIR, "online_state.json")) or {}


def _save_settings():
    srv = _srv()
    path = os.path.join(srv.DATA_DIR, "online_settings.json")
    _atomic_write(path, json.dumps(_SETTINGS, ensure_ascii=False, indent=2).encode("utf-8"))
    return path


def _save_oauth_session(tok, user):
    st = _load_state_obj()
    st["player_uid"] = _PLAYER_UID
    if _CHARACTER_HASH:
        st["character_model_hash"] = _CHARACTER_HASH
    st["session"] = {"mode": "oauth", "token": tok, "user": user}
    _save_state_file(st)


def _save_rpc_session(user):
    """Sesion iniciada con el RPC local de Discord: se guarda sin token para
    poder restaurarla al reabrir Bease (Discord vuelve a conectar por RPC)."""
    st = _load_state_obj()
    st["player_uid"] = _PLAYER_UID
    if _CHARACTER_HASH:
        st["character_model_hash"] = _CHARACTER_HASH
    st["session"] = {"mode": "rpc", "user": _clean_user(user)}
    _save_state_file(st)


def _clear_oauth_session_file():
    st = _load_state_obj()
    st.pop("session", None)
    st["player_uid"] = _PLAYER_UID
    if _CHARACTER_HASH:
        st["character_model_hash"] = _CHARACTER_HASH
    _save_state_file(st)


def _client_id():
    with _LOCK:
        cid = str(_SETTINGS.get("client_id") or "").strip()
    return cid if re.fullmatch(r"[0-9]{17,20}", cid) else ""


def _api_base():
    return (os.environ.get("BEASE_DISCORD_API_BASE") or DISCORD_API_DEFAULT).strip().rstrip("/") or DISCORD_API_DEFAULT


def _oauth_base_port():
    try:
        p = int(os.environ.get("BEASE_OAUTH_PORT") or DEFAULT_OAUTH_PORT)
    except ValueError:
        p = DEFAULT_OAUTH_PORT
    return p if 1024 <= p <= 65535 else DEFAULT_OAUTH_PORT


def _default_redirect_uri():
    return f"http://127.0.0.1:{_oauth_base_port()}/callback"


def _rpc_enabled():
    return str(os.environ.get("BEASE_DISCORD_RPC", "1")).strip().lower() not in ("0", "false", "no", "off")


def _browser_enabled():
    return os.environ.get("BEASE_NO_BROWSER", "") != "1"


# --------------------------------------------------------------------------- small utils
def _truncate_utf8(s, max_bytes):
    b = str(s).encode("utf-8")
    if len(b) <= max_bytes:
        return str(s)
    cut = b[:max_bytes]
    while cut:
        try:
            return cut.decode("utf-8")
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ""


def _sanitize_display_name(name, limit=20):
    s = str(name or "")
    s = "".join(ch for ch in s if ch.isprintable() and ch not in "\r\n\t").strip()
    s = re.sub(r"\s+", " ", s)
    if not s:
        s = _t("Jugador", "Player")
    s = _truncate_utf8(s, limit)
    return s or _t("Jugador", "Player")


def _normalize_room_code(value):
    if not isinstance(value, str):
        return None
    raw = re.sub(r"[\s-]", "", value).upper()
    if len(raw) != 6:
        return None
    if any(ch not in ROOM_CODE_ALPHABET for ch in raw):
        return None
    return raw


def _format_room_code(raw6):
    if not raw6:
        return ""
    return raw6[:3] + "-" + raw6[3:]


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(text: str):
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,4096}", text):
        return None
    try:
        pad = "=" * ((4 - len(text) % 4) % 4)
        return base64.urlsafe_b64decode(text + pad)
    except Exception:  # noqa: BLE001
        return None


def _sha256_challenge(verifier):
    return _b64url_encode(hashlib.sha256(verifier.encode("ascii")).digest())


def _valid_hostport(value, allow_hostname=True):
    if not isinstance(value, str):
        return None
    v = value.strip()
    if not v or len(v) > 120 or any(c.isspace() for c in v):
        return None
    m = re.fullmatch(r"\[([0-9A-Fa-f:]+)\]:(\d{1,5})", v)
    if m:
        port = int(m.group(2))
        if not (1 <= port <= 65535):
            return None
        try:
            socket.inet_pton(socket.AF_INET6, m.group(1))
        except OSError:
            return None
        return f"[{m.group(1)}]:{port}"
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})", v)
    if m:
        octs = [int(x) for x in m.group(1).split(".")]
        port = int(m.group(2))
        if any(o > 255 for o in octs) or not (1 <= port <= 65535):
            return None
        return f"{'.'.join(str(o) for o in octs)}:{port}"
    if allow_hostname:
        m = re.fullmatch(r"([A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?):(\d{1,5})", v)
        if m and "." in m.group(1) and not m.group(1).startswith("-"):
            port = int(m.group(2))
            if 1 <= port <= 65535:
                return f"{m.group(1)}:{port}"
    return None


def _clean_user(raw):
    if not isinstance(raw, dict):
        return None
    uid = str(raw.get("id") or "").strip()
    if not re.fullmatch(r"[0-9]{5,25}", uid):
        return None
    username = str(raw.get("username") or "").strip()[:64]
    display = str(raw.get("display_name") or raw.get("global_name") or username).strip()[:64]
    avatar = str(raw.get("avatar") or "").strip()
    return {"id": uid, "username": username or _t("usuario", "user"),
            "display_name": display or username or _t("Usuario", "User"),
            "avatar_url": str(raw.get("avatar_url") or _avatar_url(uid, avatar, 128))}


def _avatar_url(uid, avatar, size=128):
    try:
        uid_s = str(int(str(uid)))
    except (TypeError, ValueError):
        uid_s = str(uid)
    if avatar:
        return f"https://cdn.discordapp.com/avatars/{uid_s}/{avatar}.png?size={int(size)}"
    try:
        idx = (int(uid_s) >> 22) % 6
    except (TypeError, ValueError):
        idx = 0
    return f"https://cdn.discordapp.com/embed/avatars/{idx}.png"


# --------------------------------------------------------------------------- MYRL wire codec
def _packet(kind, payload=b""):
    return b"MYRL" + bytes([1, kind]) + struct.pack("<H", len(payload)) + payload


def _parse_packet(data):
    if len(data) < 8 or len(data) > 1400 or data[:4] != b"MYRL" or data[4] != 1:
        return None
    kind = data[5]
    plen = struct.unpack_from("<H", data, 6)[0]
    if len(data) < 8 + plen:
        return None
    return kind, data[8:8 + plen]


def _region_name(rid):
    return REGION_NAMES.get(rid, "custom")


def _decode_master_entry(buf, off):
    if off + 27 > len(buf):
        return None
    server_id = struct.unpack_from("<Q", buf, off)[0]
    raw_code = buf[off + 8:off + 14]
    flags, players, max_players = struct.unpack_from("<HHH", buf, off + 14)
    region_id = buf[off + 20]
    lens = buf[off + 21:off + 27]
    nlen, hlen, dlen, tlen, alen, vlen = lens
    if nlen > 40 or hlen > 20 or dlen > 96 or tlen > 48 or alen > 48 or vlen > 16:
        return None
    pos = off + 27
    total = nlen + hlen + dlen + tlen + alen + vlen
    if pos + total > len(buf):
        return None
    chunks = []
    for ln in (nlen, hlen, dlen, tlen, alen, vlen):
        chunks.append(buf[pos:pos + ln].decode("utf-8", "replace").strip())
        pos += ln
    name, host_name, description, tags, addr, version = chunks
    if any(raw_code):
        try:
            txt = raw_code.decode("ascii")
        except UnicodeDecodeError:
            return None
        code = _normalize_room_code(txt)
        if not code:
            return None
        code_fmt = _format_room_code(code)
    else:
        code_fmt = ""
    entry = {
        "id": str(server_id),
        "name": name or "Server",
        "description": description,
        "address": addr,
        "room_code": code_fmt,
        "relay_addr": "",
        "region": _region_name(region_id),
        "players": int(players),
        "max_players": max(1, min(64, int(max_players) or 1)),
        "ping_ms": None,
        "version": version,
        "tags": [t.strip() for t in tags.split(",") if t.strip()],
        "is_public": bool(flags & FLAG_PUBLIC),
        "password_required": bool(flags & FLAG_PASSWORD),
        "is_dedicated": bool(flags & FLAG_DEDICATED),
        "has_lua": bool(flags & FLAG_LUA),
        "source_relay": "",
        "host_name": host_name,
    }
    return entry, pos


def _relay_config():
    raw = os.environ.get("BEASE_ONLINE_RELAYS")
    pairs = []
    if raw is not None:
        for part in raw.split(";"):
            part = part.strip()
            if not part:
                continue
            if "=" in part:
                label, ep = part.split("=", 1)
            else:
                label, ep = part, part
            ep = ep.strip()
            if _valid_hostport(ep) and ":" in ep:
                pairs.append((label.strip() or ep, ep))
    else:
        pairs = list(DEFAULT_RELAYS)
    return pairs


def _query_relay(endpoint, timeout=1.8):
    """Consulta RLY_LIST_MASTER_SERVERS (23) al relay; devuelve (online, ping_ms, entries, err)."""
    try:
        host, port_s = endpoint.rsplit(":", 1)
        port = int(port_s)
    except ValueError:
        return False, None, [], _t("endpoint invalido", "invalid endpoint")
    nonce = secrets.randbits(32)
    pkt = _packet(23, struct.pack("<I", nonce))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    t0 = time.monotonic()
    deadline = t0 + timeout
    chunks = {}
    chunk_total = None
    first_rtt = None
    err = _t("sin respuesta", "no response")
    try:
        s.sendto(pkt, (host, port))
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                break
            s.settimeout(min(0.35, rem))
            try:
                data, _addr = s.recvfrom(2048)
            except socket.timeout:
                if chunk_total is not None and len(chunks) >= chunk_total:
                    break
                continue
            parsed = _parse_packet(data)
            if not parsed:
                continue
            kind, pl = parsed
            if kind != 24 or len(pl) < 7:
                continue
            if struct.unpack_from("<I", pl, 0)[0] != nonce:
                continue
            idx, total, count = pl[4], pl[5], pl[6]
            if total == 0 or idx >= total or count > 64:
                continue
            off = 7
            got = []
            ok = True
            for _ in range(count):
                res = _decode_master_entry(pl, off)
                if not res:
                    ok = False
                    break
                entry, off = res
                got.append(entry)
            if not ok:
                continue
            if first_rtt is None:
                first_rtt = time.monotonic() - t0
            chunks[idx] = got
            chunk_total = total
            if len(chunks) >= chunk_total:
                break
    except OSError as exc:
        err = str(exc)
    finally:
        try:
            s.close()
        except OSError:
            pass
    if first_rtt is None:
        return False, None, [], err
    entries = []
    for i in range(chunk_total or 0):
        entries.extend(chunks.get(i, []))
    return True, round(first_rtt * 1000.0, 1), entries, None


def _merge_servers(relay_results):
    """relay_results: [(label, endpoint, online, ping_ms, entries)]"""
    merged = {}
    relays = []
    any_online = False
    for label, endpoint, online, ping_ms, entries in relay_results:
        relays.append({"label": label, "endpoint": endpoint, "online": bool(online), "ping_ms": ping_ms})
        if not online:
            continue
        any_online = True
        for entry in entries:
            key = entry.get("id") or (entry.get("address") or entry.get("name"))
            e = dict(entry)
            e["tags"] = list(e.get("tags") or [])
            e["source_relay"] = label
            e["relay_addr"] = endpoint
            e["ping_ms"] = ping_ms
            prev = merged.get(key)
            if prev is None or (ping_ms is not None and (prev.get("ping_ms") is None or ping_ms < prev["ping_ms"])):
                if prev is not None:
                    for fld in ("description", "tags", "address", "version", "host_name"):
                        if not e.get(fld) and prev.get(fld):
                            e[fld] = prev[fld]
                merged[key] = e
    servers = list(merged.values())
    servers.sort(key=lambda s: (not s.get("is_dedicated"), not s.get("is_public"), str(s.get("name") or "").lower()))
    return servers, relays, any_online


def _refresh_servers_worker():
    global _SERVERS, _SERVERS_UPDATED, _SERVERS_REFRESHING, _SERVERS_ERROR, _RELAYS
    try:
        pairs = _relay_config()
        results = [None] * len(pairs)

        def one(i, label, endpoint):
            ok, ping, entries, err = _query_relay(endpoint)
            results[i] = (label, endpoint, ok, ping, entries, err)

        threads = []
        for i, (label, endpoint) in enumerate(pairs):
            t = threading.Thread(target=one, args=(i, label, endpoint), daemon=True)
            t.start()
            threads.append(t)
        for t in threads:
            t.join(timeout=3.2)
        relay_results = []
        errs = []
        for i, (label, endpoint) in enumerate(pairs):
            r = results[i]
            if r is None:
                relay_results.append((label, endpoint, False, None, []))
                errs.append(f"{label}: timeout")
            else:
                relay_results.append((r[0], r[1], r[2], r[3], r[4]))
                if r[5]:
                    errs.append(f"{r[0]}: {r[5]}")
        servers, relays, any_online = _merge_servers(relay_results)
        with _SERVERS_LOCK:
            if any_online:
                _SERVERS = servers
                _SERVERS_UPDATED = time.time()
                _SERVERS_ERROR = None
            else:
                _SERVERS_ERROR = _t("No se pudo contactar con ningun relay de Menyoo Online.",
                                    "Could not contact any Menyoo Online relay.")
            _RELAYS = relays
    except Exception as exc:  # noqa: BLE001
        with _SERVERS_LOCK:
            _SERVERS_ERROR = _t(f"Error actualizando servidores: {exc}",
                                f"Error updating servers: {exc}")
    finally:
        with _SERVERS_LOCK:
            _SERVERS_REFRESHING = False
        _REFRESH_DONE.set()


def _start_refresh():
    global _SERVERS_REFRESHING
    with _SERVERS_LOCK:
        if _SERVERS_REFRESHING:
            return False
        _SERVERS_REFRESHING = True
        _REFRESH_DONE.clear()
    threading.Thread(target=_refresh_servers_worker, daemon=True, name="bease-online-servers").start()
    return True


def _maybe_auto_refresh():
    with _SERVERS_LOCK:
        stale = (not _SERVERS) or _SERVERS_UPDATED is None or (time.time() - _SERVERS_UPDATED > MAX_SERVER_LIST_FRESH)
        refreshing = _SERVERS_REFRESHING
    if stale and not refreshing:
        _start_refresh()


def _wait_refresh(timeout=3.3):
    if _REFRESH_DONE.wait(timeout):
        return True
    return False


# --------------------------------------------------------------------------- STUN / public ip
def _parse_wire_addr(buf, off):
    if off + 20 > len(buf):
        return None
    fam = buf[off]
    port = struct.unpack_from("<H", buf, off + 2)[0]
    octs = buf[off + 4:off + 20]
    if fam == 4:
        return f"{octs[0]}.{octs[1]}.{octs[2]}.{octs[3]}:{port}"
    if fam == 6:
        try:
            ip = socket.inet_ntop(socket.AF_INET6, octs)
        except OSError:
            return None
        return f"[{ip}]:{port}"
    return None


def _stun_public_addr(timeout=0.9):
    """Pregunta a los relays por nuestra IP publica observada (RLY_STUN_PROBE 17 -> 18)."""
    for _label, endpoint in _relay_config():
        try:
            host, port_s = endpoint.rsplit(":", 1)
            port = int(port_s)
            nonce = secrets.randbits(32)
            payload = struct.pack("<IQB3x", nonce, int(time.time() * 1000) & 0xFFFFFFFFFFFFFFFF, 0)
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.settimeout(timeout)
                s.sendto(_packet(17, payload), (host, port))
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    data, _addr = s.recvfrom(2048)
                    parsed = _parse_packet(data)
                    if not parsed:
                        continue
                    kind, pl = parsed
                    if kind != 18 or len(pl) < 40:
                        continue
                    if struct.unpack_from("<I", pl, 0)[0] != nonce:
                        continue
                    addr = _parse_wire_addr(pl, 20)
                    if addr:
                        return addr
            finally:
                s.close()
        except OSError:
            continue
    return None


def _local_outbound_ip():
    for _label, endpoint in _relay_config():
        host, port_s = endpoint.rsplit(":", 1)
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect((host, int(port_s)))
                return s.getsockname()[0]
            finally:
                s.close()
        except OSError:
            continue
    return "127.0.0.1"


def _wire_ip(addr):
    """De 'ip:port' o '[v6]:port' devuelve solo la ip."""
    if not addr:
        return None
    if addr.startswith("["):
        end = addr.find("]")
        return addr[1:end] if end > 0 else None
    if ":" in addr:
        return addr.rsplit(":", 1)[0]
    return None

# --------------------------------------------------------------------------- Discord local RPC
class _RPCError(Exception):
    pass


class DiscordRPC:
    """Cliente minimo del IPC local de Discord (\\\\.\\pipe\\discord-ipc-N)."""

    def __init__(self, client_id, on_event=None):
        self.client_id = str(client_id)
        self.on_event = on_event
        self.h = None
        self.buf = b""
        self._frames = []
        self.lock = threading.RLock()
        self.closed = False
        self.user = None
        self.ready = None
        self._stop_reader = False
        self._k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k = self._k32
        k.CreateFileW.restype = ctypes.c_void_p
        k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                  ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        k.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
                               ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        k.WriteFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
                                ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        k.PeekNamedPipe.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                    ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        k.CloseHandle.argtypes = [ctypes.c_void_p]

    def connect(self, timeout=2.0):
        INVALID = ctypes.c_void_p(-1).value
        h = None
        for i in range(10):
            path = "\\\\.\\pipe\\discord-ipc-" + str(i)
            cand = self._k32.CreateFileW(path, 0xC0000000, 0, None, 3, 0, None)
            if cand and cand != INVALID:
                h = cand
                break
        if not h:
            raise _RPCError("discord_not_running")
        self.h = h
        self._send_raw(0, {"v": 1, "client_id": self.client_id})
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self._next_frame(max(0.0, deadline - time.monotonic()))
            if frame is None:
                break
            op, payload = frame
            try:
                data = json.loads(payload.decode("utf-8")) if payload else {}
            except Exception:  # noqa: BLE001
                continue
            if op == 1 and data.get("evt") == "READY":
                self.ready = data
                d = data.get("data") or {}
                self.user = d.get("user") if isinstance(d.get("user"), dict) else None
                return True
            if op == 1 and data.get("evt") == "ERROR":
                err = data.get("data") or {}
                raise _RPCError(str(err.get("message") or err.get("code") or "rpc_handshake_error"))
        raise _RPCError("rpc_handshake_timeout")

    def close(self):
        self.closed = True
        self._stop_reader = True
        h = self.h
        self.h = None
        if h:
            try:
                self._k32.CloseHandle(h)
            except Exception:  # noqa: BLE001
                pass

    def _alive(self):
        return bool(self.h) and not self.closed

    def _write_all(self, data):
        if not self._alive():
            raise _RPCError("rpc_closed")
        total = 0
        n = len(data)
        while total < n:
            chunk = data[total:]
            buf = ctypes.create_string_buffer(chunk, len(chunk))
            written = ctypes.c_uint32(0)
            ok = self._k32.WriteFile(self.h, buf, len(chunk), ctypes.byref(written), None)
            if not ok or written.value <= 0:
                self.closed = True
                raise _RPCError("rpc_write_failed")
            total += written.value

    def _send_raw(self, op, obj):
        payload = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self._write_all(struct.pack("<II", op, len(payload)) + payload)

    def _peek(self):
        if not self._alive():
            raise _RPCError("rpc_closed")
        avail = ctypes.c_uint32(0)
        ok = self._k32.PeekNamedPipe(self.h, None, 0, None, ctypes.byref(avail), None)
        if not ok:
            self.closed = True
            raise _RPCError("rpc_peek_failed")
        return int(avail.value)

    def _parse_frames(self):
        while len(self.buf) >= 8:
            op, ln = struct.unpack_from("<II", self.buf, 0)
            if ln > 8 * 1024 * 1024:
                self.closed = True
                raise _RPCError("rpc_frame_too_big")
            if len(self.buf) < 8 + ln:
                break
            payload = self.buf[8:8 + ln]
            self.buf = self.buf[8 + ln:]
            self._frames.append((op, payload))

    def _read_once(self):
        if not self._alive():
            raise _RPCError("rpc_closed")
        avail = self._peek()
        if avail <= 0:
            return False
        n = min(avail, 65536)
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_uint32(0)
        ok = self._k32.ReadFile(self.h, buf, n, ctypes.byref(got), None)
        if not ok:
            self.closed = True
            raise _RPCError("rpc_read_failed")
        if got.value:
            self.buf += buf.raw[:got.value]
            self._parse_frames()
        return True

    def _next_frame(self, timeout):
        end = time.monotonic() + timeout
        while True:
            if self._frames:
                return self._frames.pop(0)
            if not self._alive():
                raise _RPCError("rpc_closed")
            try:
                if self._read_once():
                    continue
            except _RPCError:
                raise
            if time.monotonic() >= end:
                return None
            time.sleep(0.012)

    def _dispatch(self, data):
        evt = data.get("evt")
        if evt and evt != "READY" and evt != "ERROR" and self.on_event:
            try:
                self.on_event(str(evt), data.get("data"))
            except Exception:  # noqa: BLE001
                pass

    def command(self, cmd, args=None, timeout=4.0, evt=None):
        with self.lock:
            if not self._alive():
                raise _RPCError("rpc_closed")
            nonce = secrets.token_hex(8)
            msg = {"cmd": cmd, "args": args or {}, "nonce": nonce}
            if evt:
                msg["evt"] = evt
            self._send_raw(1, msg)
            deadline = time.monotonic() + timeout
            while True:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise _RPCError("rpc_timeout")
                frame = self._next_frame(rem)
                if frame is None:
                    continue
                op, payload = frame
                if op != 1:
                    continue
                try:
                    data = json.loads(payload.decode("utf-8"))
                except Exception:  # noqa: BLE001
                    continue
                if not isinstance(data, dict):
                    continue
                if data.get("nonce") == nonce:
                    if data.get("evt") == "ERROR":
                        err = data.get("data") or {}
                        raise _RPCError(str(err.get("message") or err.get("code") or "rpc_error"))
                    return data
                self._dispatch(data)

    def start_reader(self):
        self._stop_reader = False
        threading.Thread(target=self._reader_loop, daemon=True, name="bease-online-rpc").start()

    def _reader_loop(self):
        while not self._stop_reader and self._alive():
            try:
                with self.lock:
                    if not self._alive():
                        break
                    if self._read_once():
                        while self._frames:
                            op, payload = self._frames.pop(0)
                            if op == 1:
                                try:
                                    data = json.loads(payload.decode("utf-8"))
                                except Exception:  # noqa: BLE001
                                    continue
                                if isinstance(data, dict):
                                    self._dispatch(data)
                time.sleep(0.08)
            except Exception:  # noqa: BLE001
                self.closed = True
                break

    def get_relationships(self, timeout=4.0):
        resp = self.command("GET_RELATIONSHIPS", {}, timeout=timeout)
        data = resp.get("data")
        if data is None:
            return []
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            rels = data.get("relationships")
            return rels if isinstance(rels, list) else []
        return []

    def set_activity(self, activity):
        try:
            self.command("SET_ACTIVITY", {"pid": os.getpid(), "activity": activity}, timeout=3.0)
            return True
        except _RPCError:
            return False

    def send_join_invite(self, user_id):
        try:
            self.command("ACTIVITY_INVITE_USER",
                         {"user_id": str(user_id), "type": 1, "pid": os.getpid()},
                         timeout=3.0)
            return True
        except Exception:  # noqa: BLE001
            return False

    def subscribe(self, evt):
        try:
            self.command("SUBSCRIBE", timeout=2.0, evt=evt)
            return True
        except _RPCError:
            return False


def _on_rpc_event(evt, data):
    global _FRIENDS_NEXT_POLL, _INCOMING
    if evt == "RELATIONSHIP_UPDATE":
        _FRIENDS_NEXT_POLL = 0.0
        return
    if evt == "ACTIVITY_JOIN":
        secret = None
        if isinstance(data, dict):
            for key in ("secret", "join_secret"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    secret = val.strip()
                    break
        if not secret:
            return
        _queue_incoming(secret)


def _queue_incoming(secret):
    """Un "Unirse" puede venir de un desconocido: nada se hace hasta que el usuario acepte."""
    global _INCOMING
    if secret.startswith(FRIEND_CARD_PREFIX):
        parsed = _parse_friend_card(secret)
        if parsed is None:
            _notify(_t("Tarjeta de amigo no valida.", "Invalid friend card."), "bad")
            return
        kind, label = "friend", parsed["name"]
    else:
        inv = _try_decode_invite(secret)  # solo invitaciones de Bease, nunca "ip:puerto" suelto
        if inv is None:
            _notify(_t("La invitación recibida no es de Bease.", "The invite received is not from Bease."), "bad")
            return
        kind, label = "room", inv["server_name"] + " \u00b7 " + (inv["address"] or inv["room_code"])
    with _LOCK:
        _INCOMING = {"id": secrets.token_hex(6), "kind": kind, "label": label, "secret": secret,
                     "received_at": time.time(), "error": None, "accepted": False, "started": False}
    if kind == "friend":
        bease_toast.show(_t("Solicitud de amistad", "Friend request"),
                         _t(f"{label} quiere agregarte. Acéptalo en Bease.", f"{label} wants to add you. Accept it in Bease."))
    else:
        bease_toast.show(_t("Invitación a una sala", "Room invite"),
                         _t(f"{label}. Acéptala en Bease.", f"{label}. Accept it in Bease."))


def _incoming_answer(data):
    global _INCOMING
    with _LOCK:
        inc = _INCOMING
        if inc is None or inc["id"] != data.get("id"):
            return 404, {"ok": False, "error": "not_found",
                         "message": _t("La invitación ya no está disponible.", "The invite is no longer available.")}
        if not data.get("accept"):
            _INCOMING = None
            return 200, {"ok": True}
        if inc["kind"] == "friend":
            _INCOMING = None
        else:
            inc["accepted"] = True
    if inc["kind"] == "friend":
        _handle_friend_offer(inc["secret"])
    else:
        if inc["kind"] == "finvite" and _require_discord():
            _notify(_t("Conecta Discord para entrar en la sala de tu amigo.",
                       "Connect Discord to join your friend's room."), "bad")
        _process_incoming()
    return 200, {"ok": True}


def _notify(text, kind):
    """Aviso que la interfaz ensena una vez."""
    global _NOTICE
    with _LOCK:
        _NOTICE = {"id": secrets.token_hex(6), "text": str(text), "kind": kind}


def _handle_friend_offer(card):
    code, res = _friend_add({"card": card})
    if code == 200 and res.get("ok"):
        name = (res.get("friend") or {}).get("name") or _t("Jugador", "Player")
        _notify(_t(f"Amigo agregado desde Discord: {name}. Para que sea mutuo, que te añada también.",
                   f"Friend added from Discord: {name}. To make it mutual, they need to add you too."), "good")
    else:
        _notify(res.get("message") or _t("No se pudo agregar al amigo.", "Could not add the friend."), "bad")


def _process_incoming():
    """Une a la sala del Join recibido en cuanto haya sesion de Discord (solo una vez)."""
    with _LOCK:
        inc = _INCOMING
        if inc is None or not inc.get("accepted") or inc.get("started") or not _SESSION.get("user"):
            return
        inc["started"] = True
        secret = inc["secret"]
    threading.Thread(target=_handle_incoming_join, args=(secret,), daemon=True,
                     name="bease-online-incoming").start()


def _friend_offer(data):
    """Publica unos minutos la tarjeta de amigo como "Unirse" en Discord."""
    global _FRIEND_OFFER_UNTIL
    err = _require_discord()
    if err:
        return 403, err
    with _LOCK:
        busy = bool(_ROOM or _PENDING)
    if busy:
        return 409, {"ok": False, "error": "in_room",
                     "message": _t("Sal de la sala para que Discord pueda enviar tu tarjeta de amigo.",
                                   "Leave the room so Discord can send your friend card.")}
    if _rpc_ensure(force=True) is None:
        return 503, {"ok": False, "error": "discord_closed",
                     "message": _t("Abre la app de Discord en este PC y vuelve a probar.",
                                   "Open the Discord app on this PC and try again.")}
    with _LOCK:
        _FRIEND_OFFER_UNTIL = time.time() + FRIEND_OFFER_SECS
    _sync_presence(force=True)
    return 200, {"ok": True, "message": _t(
        "Listo durante 10 minutos: en el chat de Discord pulsa + y «Invitar a jugar a Bease». Quien pulse Unirse recibe tu código de amigo, así que envíalo solo en un chat privado.",
        "Ready for 10 minutes: in the Discord chat press + and “Invite to play Bease”. Whoever presses Join gets your friend code, so only send it in a private chat.")}


def _join_from_invite(secret):
    _, pub, room_code = (secret.split(":") + ["", ""])[:3]
    code, res = _friends_join({"pub": pub})
    if res.get("error") == "friend_not_playing" and room_code:  # sala registrada o de un tercero
        code, res = _join_request({"kind": "code", "code": room_code})
    return code, res


def _handle_incoming_join(secret):
    global _INCOMING
    try:
        if secret.startswith("finvite:"):
            code, res = _join_from_invite(secret)
        else:
            code, res = _join_request({"kind": "code", "code": secret})
    except Exception as exc:  # noqa: BLE001
        code, res = 500, {"ok": False, "error": "join_failed", "message": str(exc)}
    if res.get("error") == "friend_room_password_required":
        res = dict(res, message=res["message"] + _t(" Hazlo en su ficha, en Amigos.", " Do it on their card, in Friends."))
    with _LOCK:
        if _INCOMING is not None and _INCOMING.get("secret") == secret:
            if (code == 200 and res.get("ok")) or secret.startswith("finvite:"):
                _INCOMING = None
            else:
                _INCOMING["error"] = str(res.get("error") or res.get("message") or "join_failed")
    if code != 200:
        _notify(res.get("message") or _t("No se pudo unir a la sala.", "Could not join the room."), "bad")


def _rpc_connected_subs(conn):
    for evt in ("RELATIONSHIP_UPDATE", "ACTIVITY_JOIN", "ACTIVITY_JOIN_REQUEST"):
        conn.subscribe(evt)


def _rpc_ensure(force=False):
    """Devuelve la conexion RPC viva (o None). Reconecta con throttle."""
    global _RPC, _RPC_LAST_ATTEMPT
    if not _rpc_enabled():
        return None
    cid = _client_id()
    if not cid:
        return None
    with _LOCK:
        conn = _RPC
        if conn is not None and conn.client_id == cid and conn._alive():
            return conn
        now = time.time()
        if not force and now - _RPC_LAST_ATTEMPT < RPC_RECONNECT_SECS:
            return None
        _RPC_LAST_ATTEMPT = now
    try:
        conn = DiscordRPC(cid, on_event=_on_rpc_event)
        conn.connect(timeout=1.6)
        _rpc_connected_subs(conn)
        conn.start_reader()
    except Exception:  # noqa: BLE001
        try:
            conn.close()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            pass
        return None
    with _LOCK:
        old = _RPC
        _RPC = conn
    if old is not None and old is not conn:
        try:
            old.close()
        except Exception:  # noqa: BLE001
            pass
    return conn


def _rpc_close():
    global _RPC
    with _LOCK:
        conn = _RPC
        _RPC = None
    if conn is not None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


# --------------------------------------------------------------------------- friends parsing
def _parse_relationships(items, source):
    friends = []
    if not isinstance(items, list):
        return friends
    cid = _client_id()
    for rel in items:
        if not isinstance(rel, dict):
            continue
        try:
            rtype = int(rel.get("type", 0))
        except (TypeError, ValueError):
            rtype = 0
        if rtype != 1:
            continue
        user = rel.get("user") if isinstance(rel.get("user"), dict) else {}
        uid = str(user.get("id") or rel.get("id") or "").strip()
        if not re.fullmatch(r"[0-9]{5,25}", uid):
            continue
        username = str(user.get("username") or "").strip()
        display = str(user.get("global_name") or user.get("display_name") or username or _t("Amigo", "Friend")).strip()
        avatar = user.get("avatar")
        presence = rel.get("presence")
        if not isinstance(presence, dict):
            presence = user.get("presence") if isinstance(user.get("presence"), dict) else {}
        status = "online" if source == "oauth" else "offline"
        if isinstance(presence, dict) and presence.get("status"):
            status = str(presence.get("status"))
        activities = presence.get("activities") if isinstance(presence, dict) else None
        if not isinstance(activities, list):
            activities = user.get("activities") if isinstance(user.get("activities"), list) else []
        # Las relaciones por RPC traen una sola actividad en `activity`.
        if not activities and isinstance(presence.get("activity"), dict):
            activities = [presence["activity"]]
        playing = False
        kind = ""  # "room" | "solo" | "launcher"
        port = ""
        room_name = ""
        room_code = ""
        join_code = ""
        players = 0
        max_players = 0
        for act in activities:
            if not isinstance(act, dict):
                continue
            app_id = str(act.get("application_id") or act.get("applicationId") or "")
            name = str(act.get("name") or "")
            details = str(act.get("details") or "")
            assets = act.get("assets") if isinstance(act.get("assets"), dict) else {}
            party = act.get("party") if isinstance(act.get("party"), dict) else {}
            sec = act.get("secrets") if isinstance(act.get("secrets"), dict) else {}
            large_image = str(assets.get("large_image") or "").lower()
            large_text = str(assets.get("large_text") or "").lower()
            jc = str(sec.get("join") or "")
            is_bease = (
                (cid and app_id == cid)
                or "bease" in name.lower()
                or large_image == "bease"
                or large_text.startswith("bease")
                or "bease" in details.lower()
                or bool(jc)
            )
            if not is_bease:
                continue
            text = str(assets.get("large_text") or "")
            if text.startswith("Bease \u00b7 "):
                port = text[len("Bease \u00b7 "):][:40]
            party_id = str(party.get("id") or "")
            size = party.get("size") if isinstance(party.get("size"), list) else []
            has_party = bool(party_id or size)
            if party_id.startswith("bease-friend-"):  # oferta de amistad, no una sala
                kind = "launcher"
            elif has_party or jc:
                kind = "room"
                room_name = details or name or display
                try:
                    players = int(size[0]) if len(size) >= 1 else 1
                except (TypeError, ValueError):
                    players = 1
                try:
                    max_players = int(size[1]) if len(size) >= 2 else 8
                except (TypeError, ValueError):
                    max_players = 8
                join_code = jc
                room_code = party_id or jc
            elif "americasm" in details.lower() or "sixm" in details.lower():
                kind = "room"
                room_name = details
            elif details.lower().startswith(("el juego", "the game", "gta")):
                kind = "solo"
            else:
                kind = "launcher"
            playing = kind in ("room", "solo")
            if status == "offline" and kind != "launcher":
                status = "online"
            break
        card = {
            "id": uid,
            "username": username or _t("amigo", "friend"),
            "display_name": display or username or _t("Amigo", "Friend"),
            "avatar_url": _avatar_url(uid, avatar, 64),
            "status": status,
            "playing": bool(playing),
            "kind": kind,
            "port": port,
            "room_name": room_name,
            "room_code": room_code,
            "join_code": join_code,
            "players": players,
            "max_players": max_players,
            "can_join": bool(kind == "room" and (join_code or room_code)),
        }
        friends.append(card)
    return friends


def _discord_public():
    with _LOCK:
        sess = _SESSION
        user = dict(sess["user"]) if isinstance(sess.get("user"), dict) else None
        mode = sess.get("mode") if user else "none"
        if mode not in ("rpc", "oauth", "none"):
            mode = "none"
        err = sess.get("error")
        fa = bool(sess.get("friends_available"))
        fs = sess.get("friends_source") if fa else "none"
        cid = str(_SETTINGS.get("client_id") or "")
    return {
        "configured": bool(cid),
        "client_id": cid,
        "logged_in": bool(user),
        "user": user,
        "mode": mode,
        "friends_available": fa,
        "friends_source": fs or "none",
        "error": err,
        "redirect_uri": _default_redirect_uri(),
        "setup_url": DISCORD_SETUP_URL,
        "login_pending": _oauth_pending(),
    }


def _friends_public():
    with _LOCK:
        return [dict(f) for f in (_SESSION.get("friends") or [])]


# --------------------------------------------------------------------------- Discord REST helpers
def _http_json(url, method="GET", headers=None, data=None, timeout=10.0):
    """Devuelve (status, obj, err_text). No registra cabeceras ni cuerpos."""
    req = urllib.request.Request(url, method=method, data=data)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(2 * 1024 * 1024)
            try:
                obj = json.loads(raw.decode("utf-8")) if raw else None
            except Exception:  # noqa: BLE001
                obj = None
            return int(getattr(resp, "status", 200)), obj, None
    except urllib.error.HTTPError as exc:
        body = b""
        try:
            body = exc.read(4000)
        except Exception:  # noqa: BLE001
            pass
        msg = ""
        try:
            j = json.loads(body.decode("utf-8"))
            if isinstance(j, dict):
                msg = str(j.get("error_description") or j.get("message") or j.get("error") or "")
        except Exception:  # noqa: BLE001
            msg = body.decode("utf-8", "replace")[:160]
        return int(exc.code), None, msg or f"http_{exc.code}"
    except Exception as exc:  # noqa: BLE001
        return 0, None, str(exc)


def _fetch_user_rest(token):
    base = _api_base()
    st, obj, err = _http_json(base + "/api/users/@me", headers={
        "Authorization": "Bearer " + token, "Accept": "application/json", "User-Agent": "Bease/0.7"})
    if st != 200 or not isinstance(obj, dict):
        return None, err or f"http_{st}"
    uid = str(obj.get("id") or "")
    if not re.fullmatch(r"[0-9]{5,25}", uid):
        return None, "bad_user"
    user = {"id": uid, "username": str(obj.get("username") or _t("usuario", "user")),
            "display_name": str(obj.get("global_name") or obj.get("username") or _t("Usuario", "User")),
            "avatar": obj.get("avatar")}
    return _clean_user(user), None


def _refresh_oauth_token_if_needed():
    with _LOCK:
        sess = _SESSION
        tok = dict(sess.get("token") or {}) if sess.get("mode") == "oauth" else None
    if not tok or not tok.get("access_token"):
        return None
    exp = tok.get("expires_at")
    try:
        exp_f = float(exp) if exp is not None else 0.0
    except (TypeError, ValueError):
        exp_f = 0.0
    if exp_f and time.time() < exp_f - 60:
        return tok["access_token"]
    rt = tok.get("refresh_token")
    if not rt:
        return tok["access_token"]
    cid = _client_id()
    if not cid:
        return tok["access_token"]
    body = urllib.parse.urlencode({"client_id": cid, "grant_type": "refresh_token", "refresh_token": rt}).encode()
    st, obj, _err = _http_json(_api_base() + "/oauth2/token", method="POST", data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        "User-Agent": "Bease/0.7"})
    if st == 200 and isinstance(obj, dict) and obj.get("access_token"):
        newtok = {"access_token": obj["access_token"], "refresh_token": obj.get("refresh_token") or rt,
                  "token_type": obj.get("token_type") or "Bearer",
                  "expires_at": time.time() + float(obj.get("expires_in") or 604800),
                  "scope": obj.get("scope") or tok.get("scope") or ""}
        with _LOCK:
            if _SESSION.get("mode") == "oauth":
                _SESSION["token"] = newtok
                user = _SESSION.get("user")
                if user:
                    try:
                        _save_oauth_session(newtok, user)
                    except OSError:
                        pass
        return newtok["access_token"]
    return tok["access_token"]


def _fetch_relationships_rest(token):
    base = _api_base()
    st, obj, err = _http_json(base + "/api/users/@me/relationships", headers={
        "Authorization": "Bearer " + token, "Accept": "application/json", "User-Agent": "Bease/0.7"})
    if st == 200 and isinstance(obj, list):
        return obj, None, False
    if st in (401, 403):
        return None, "relationships_scope_required", False
    if st == 429:
        return None, "rate_limited", True
    return None, err or f"http_{st}", False


# --------------------------------------------------------------------------- OAuth local callback
class _OAuthHandler(BaseHTTPRequestHandler):
    server_version = "BeaseOAuth/1.0"

    def log_message(self, fmt, *args):  # silencio
        return

    def _html(self, code, title, text):
        body = (
            "<!doctype html><meta charset='utf-8'><title>" + title + "</title>"
            "<body style='font-family:Segoe UI,Arial,sans-serif;background:#0f1320;color:#eef;"
            "display:flex;align-items:center;justify-content:center;height:100vh;margin:0'>"
            "<div style='max-width:520px;padding:28px 34px;border-radius:16px;background:#1a2036;"
            "box-shadow:0 10px 40px #0008'><h2 style='margin:0 0 10px'>" + title + "</h2>"
            "<p style='margin:0;line-height:1.5'>" + text + "</p></div></body>"
        ).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def do_GET(self):  # noqa: N802
        global _SESSION, _FRIENDS_NEXT_POLL
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self._html(404, "Bease", _t("Ruta no encontrada.", "Route not found."))
            return
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        state = (qs.get("state") or [""])[0]
        code = (qs.get("code") or [""])[0]
        error = (qs.get("error") or [""])[0]
        desc = (qs.get("error_description") or [""])[0]
        with _OAUTH_LOCK:
            mgr = _OAUTH
        if not mgr:
            self._html(400, "Bease", _t("No hay ninguna conexion en curso.",
                                        "There is no connection in progress."))
            return
        if not isinstance(state, str) or not hmac.compare_digest(state, str(mgr.get("state") or "")):
            self._html(400, "Bease", _t(
                "Estado OAuth invalido. Vuelve a pulsar Conectar con Discord.",
                "Invalid OAuth state. Press Connect with Discord again."))
            return
        if error:
            _finish_oauth_error(mgr, "oauth_" + re.sub(r"[^a-z0-9_]", "", error.lower())[:40] or "oauth_denied")
            _teardown_oauth(mgr)
            self._html(400, "Bease", _t("Acceso denegado en Discord. Puedes cerrar esta pestana.",
                                        "Access denied on Discord. You can close this tab."))
            return
        if not code:
            self._html(400, "Bease", _t("Falta el codigo de autorizacion. Puedes cerrar esta pestana.",
                                        "The authorization code is missing. You can close this tab."))
            return
        with _OAUTH_LOCK:
            if mgr.get("stage") != "pending":
                self._html(409, "Bease", _t("Esta conexion ya se esta procesando.",
                                            "This connection is already being processed."))
                return
            mgr["stage"] = "exchanging"
        try:
            tok = _exchange_oauth_code(mgr, code)
            user, uerr = _fetch_user_rest(tok["access_token"])
            if not user:
                raise _RPCError("user_fetch_failed: " + str(uerr or ""))
            friends = []
            favail = False
            fsource = "none"
            ferr = "relationships_scope_required"
            fbackoff = True
            # Con DISCORD_SCOPES="identify" no se pide /users/@me/relationships: siempre 403.
            # Si en el futuro el token trae relationships.read, se reintenta por REST.
            if "relationships.read" in str(tok.get("scope") or "").split():
                items, rerr, rl = _fetch_relationships_rest(tok["access_token"])
                if items is not None:
                    friends = _parse_relationships(items, "oauth")
                    favail = True
                    fsource = "oauth"
                    ferr = None
                    fbackoff = False
                else:
                    ferr = rerr or "relationships_scope_required"
                    fbackoff = rl
            with _LOCK:
                _SESSION = {"mode": "oauth", "user": user, "token": tok, "friends": friends,
                            "friends_available": favail, "friends_source": fsource,
                            "error": ferr}
                _FRIENDS_NEXT_POLL = time.time() + (60.0 if fbackoff else RPC_POLL_SECS)
                try:
                    _save_oauth_session(tok, user)
                except OSError:
                    pass
                _PRESENCE_DIRTY.set()
        except Exception as exc:  # noqa: BLE001
            _finish_oauth_error(mgr, str(exc).split(":", 1)[0][:60] or "oauth_failed")
            _teardown_oauth(mgr)
            self._html(502, "Bease", _t(
                "No se pudo completar la conexion con Discord. Vuelve al launcher y prueba otra vez.",
                "Could not complete the Discord connection. Return to the launcher and try again."))
            return
        _teardown_oauth(mgr)
        self._html(200, _t("Bease conectado", "Bease connected"), _t(
            "Cuenta de Discord conectada. Ya puedes cerrar esta pestana y volver a Bease.",
            "Discord account connected. You can now close this tab and return to Bease."))


def _exchange_oauth_code(mgr, code):
    cid = _client_id()
    body = urllib.parse.urlencode({
        "client_id": cid, "code": code, "grant_type": "authorization_code",
        "redirect_uri": mgr["redirect_uri"], "code_verifier": mgr["verifier"],
    }).encode("utf-8")
    st, obj, err = _http_json(_api_base() + "/oauth2/token", method="POST", data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        "User-Agent": "Bease/0.7"}, timeout=12.0)
    if st != 200 or not isinstance(obj, dict) or not obj.get("access_token"):
        raise _RPCError("token_exchange_failed" + (":" + str(err)[:60] if err else ""))
    return {"access_token": str(obj["access_token"]),
            "refresh_token": str(obj.get("refresh_token") or ""),
            "token_type": str(obj.get("token_type") or "Bearer"),
            "scope": str(obj.get("scope") or ""),
            "expires_at": time.time() + float(obj.get("expires_in") or 604800)}


def _teardown_oauth(mgr):
    global _OAUTH
    if not mgr:
        return
    with _OAUTH_LOCK:
        if _OAUTH is mgr:
            _OAUTH = None
    srv = mgr.get("server")
    if srv is not None:
        try:
            srv.shutdown()
        except Exception:  # noqa: BLE001
            pass
        try:
            srv.server_close()
        except Exception:  # noqa: BLE001
            pass
    t = mgr.get("thread")
    if t is not None and t.is_alive():
        try:
            t.join(timeout=0.5)
        except Exception:  # noqa: BLE001
            pass


def _finish_oauth_error(mgr, code):
    with _LOCK:
        _SESSION["error"] = code or "oauth_failed"
        _SESSION["friends_available"] = False
        _SESSION["friends_source"] = "none"
    with _OAUTH_LOCK:
        if mgr is not None:
            mgr["error"] = code or "oauth_failed"


def _oauth_pending():
    with _OAUTH_LOCK:
        mgr = _OAUTH
        return bool(mgr and mgr.get("stage") in ("pending", "exchanging"))


def _start_oauth():
    global _OAUTH, _FRIENDS_NEXT_POLL
    cid = _client_id()
    if not cid:
        return None, "discord_client_id_required"
    existing = None
    with _OAUTH_LOCK:
        if _OAUTH is not None and _OAUTH.get("stage") == "pending":
            existing = dict(_OAUTH)
    if existing:
        return existing, None
    base_port = _oauth_base_port()
    ports = [base_port] + [p for p in range(base_port + 1, min(65535, base_port + 9))]
    srv = None
    last_err = "oauth_port_in_use"
    for p in ports:
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), _OAuthHandler)
            srv.daemon_threads = True
            break
        except OSError as exc:
            last_err = f"oauth_port_in_use: {exc}"
            srv = None
    if srv is None:
        return None, last_err or "oauth_port_in_use"
    port = srv.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"
    verifier = secrets.token_urlsafe(48)
    challenge = _sha256_challenge(verifier)
    state = secrets.token_urlsafe(24)
    params = {
        "response_type": "code", "client_id": cid, "redirect_uri": redirect_uri,
        "scope": DISCORD_SCOPES, "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "prompt": "consent",
    }
    auth_url = _api_base() + "/oauth2/authorize?" + urllib.parse.urlencode(params)
    mgr = {"state": state, "verifier": verifier, "redirect_uri": redirect_uri, "port": port,
           "server": srv, "thread": None, "auth_url": auth_url, "created_at": time.time(),
           "client_id": cid, "stage": "pending", "error": None}
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True,
                         name="bease-online-oauth")
    mgr["thread"] = t
    with _OAUTH_LOCK:
        old = _OAUTH
        _OAUTH = mgr
    t.start()
    if old:
        threading.Thread(target=_teardown_oauth, args=(old,), daemon=True).start()
    with _LOCK:
        _SESSION["error"] = None
        _FRIENDS_NEXT_POLL = time.time() + RPC_POLL_SECS
    if _browser_enabled():
        threading.Thread(target=_open_browser_safe, args=(auth_url,), daemon=True).start()
    return mgr, None


def _open_browser_safe(url):
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass

# --------------------------------------------------------------------------- Discord endpoints
def _discord_config(data):
    global _RPC
    cid = data.get("client_id")
    if not isinstance(cid, str):
        return 400, {"ok": False, "error": "invalid_client_id",
                     "message": _t("El Client ID de Discord debe ser una cadena de 17 a 20 digitos.",
                                   "The Discord Client ID must be a 17 to 20 digit string.")}
    cid = cid.strip()
    if not re.fullmatch(r"[0-9]{17,20}", cid):
        return 400, {"ok": False, "error": "invalid_client_id",
                     "message": _t("El Client ID de Discord debe tener entre 17 y 20 digitos.",
                                   "The Discord Client ID must be between 17 and 20 digits.")}
    with _LOCK:
        _SETTINGS["client_id"] = cid
        try:
            _save_settings()
        except OSError as exc:
            return 500, {"ok": False, "error": "settings_save_failed", "message": str(exc)}
        conn = _RPC
    if conn is not None and conn.client_id != cid:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
        with _LOCK:
            if _RPC is conn:
                _RPC = None
    return 200, {"ok": True, "discord": _discord_public()}


def _is_scope_error(exc):
    """True si el error RPC es de scope/autenticacion (no un fallo de transporte)."""
    txt = str(exc or "").lower()
    return "scope" in txt or "authenticated" in txt or "permission" in txt


def _discord_login(data):
    cid = _client_id()
    if not cid:
        return 400, {"ok": False, "error": "discord_client_id_required",
                     "message": _t("Configura primero el Client ID de tu app de Discord.",
                                   "First configure the Client ID of your Discord app.")}
    with _OAUTH_LOCK:
        pend = _OAUTH
        if pend is not None and pend.get("stage") == "pending":
            return 200, {"ok": True, "auth_url": pend["auth_url"], "mode": "oauth",
                         "redirect_uri": pend["redirect_uri"], "login_pending": True, "pending": True}
    if _rpc_enabled():
        conn = _rpc_ensure(force=True)
        if conn is not None:
            ru = conn.user if isinstance(conn.user, dict) else {}
            user = _clean_user({"id": ru.get("id"), "username": ru.get("username"),
                                "global_name": ru.get("global_name"), "avatar": ru.get("avatar")}) if ru else None
            if user:
                friends = []
                favail = False
                fsource = "none"
                ferr = "relationships_scope_required"
                rels = None
                relerr = None
                try:
                    rels = conn.get_relationships(timeout=2.5)
                except Exception as exc:  # noqa: BLE001
                    relerr = exc
                if rels is not None:
                    friends = _parse_relationships(rels, "rpc")
                    favail = True
                    fsource = "rpc"
                    ferr = None
                    ok_rpc = True
                elif _is_scope_error(relerr):
                    # Scope rpc no aprobado: la sesion RPC sigue viva, solo faltan amigos.
                    ok_rpc = True
                else:
                    # Fallo real de transporte: se mantiene el camino OAuth de siempre.
                    ok_rpc = False
                if ok_rpc:
                    with _LOCK:
                        _SESSION.clear()
                        _SESSION.update({"mode": "rpc", "user": user, "token": None, "friends": friends,
                                         "friends_available": favail, "friends_source": fsource,
                                         "error": ferr})
                        _FRIENDS_NEXT_POLL = time.time() + (RPC_POLL_SECS if favail else FRIENDS_SCOPE_BACKOFF)
                    try:
                        _save_rpc_session(user)
                    except OSError:
                        pass
                    _PRESENCE_DIRTY.set()
                    return 200, {"ok": True, "mode": "rpc", "auth_url": "", "user": user, "login_pending": False}
    mgr, err = _start_oauth()
    if mgr is None:
        return 500, {"ok": False, "error": err or "oauth_start_failed",
                     "message": _t("No se pudo iniciar el login OAuth de Discord.",
                                   "Could not start the Discord OAuth login.")}
    return 200, {"ok": True, "auth_url": mgr["auth_url"], "mode": "oauth",
                 "redirect_uri": mgr["redirect_uri"], "login_pending": True}


def _discord_logout(data):
    global _RPC, _INCOMING, _FRIENDS_NEXT_POLL, _LAST_PRESENCE_SIG, _LAST_PRESENCE_SENT
    with _OAUTH_LOCK:
        mgr = _OAUTH
    if mgr is not None:
        _teardown_oauth(mgr)
    with _LOCK:
        conn = _RPC
        _RPC = None
    if conn is not None:
        try:
            conn.set_activity(None)
        except Exception:  # noqa: BLE001
            pass
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    with _LOCK:
        _SESSION.clear()
        _SESSION.update({"mode": "none", "user": None, "token": None, "friends": [],
                         "friends_available": False, "friends_source": "none", "error": None})
        _FRIENDS_NEXT_POLL = 0.0
        _LAST_PRESENCE_SIG = None
        _LAST_PRESENCE_SENT = 0.0
        _PRESENCE_DIRTY.clear()
        _INCOMING = None
        globals()["_FRIEND_OFFER_UNTIL"] = 0.0
        try:
            _clear_oauth_session_file()
        except OSError:
            pass
    return 200, {"ok": True}


def _kick_friends_refresh(force=False):
    global _FRIENDS_REFRESHING
    with _LOCK:
        if _FRIENDS_REFRESHING or not isinstance(_SESSION.get("user"), dict):
            return False
        if not force and time.time() < _FRIENDS_NEXT_POLL:
            return False
        _FRIENDS_REFRESHING = True
    threading.Thread(target=_friends_refresh_worker, daemon=True, name="bease-online-friends").start()
    return True


def _friends_refresh_worker():
    global _FRIENDS_REFRESHING, _FRIENDS_NEXT_POLL
    try:
        with _LOCK:
            mode = _SESSION.get("mode")
            user = _SESSION.get("user")
        if not user:
            return
        if mode == "rpc":
            conn = _rpc_ensure()
            if conn is None:
                with _LOCK:
                    if _SESSION.get("mode") == "rpc":
                        _SESSION["error"] = _t("Discord no responde por RPC local.",
                                   "Discord does not respond over local RPC.")
                        _FRIENDS_NEXT_POLL = time.time() + max(8.0, RPC_RECONNECT_SECS)
                return
            try:
                rels = conn.get_relationships(timeout=3.5)
                relerr = None
            except Exception as exc:  # noqa: BLE001
                rels = None
                relerr = exc
            with _LOCK:
                if _SESSION.get("mode") != "rpc":
                    return
                if rels is not None:
                    _SESSION["friends"] = _parse_relationships(rels, "rpc")
                    _SESSION["friends_available"] = True
                    _SESSION["friends_source"] = "rpc"
                    _SESSION["error"] = None
                    _FRIENDS_NEXT_POLL = time.time() + RPC_POLL_SECS
                elif _is_scope_error(relerr):
                    # Sin scope rpc: no se cierra la conexion ni se martillea Discord.
                    _SESSION["friends"] = []
                    _SESSION["friends_available"] = False
                    _SESSION["friends_source"] = "none"
                    _SESSION["error"] = "relationships_scope_required"
                    _FRIENDS_NEXT_POLL = time.time() + FRIENDS_SCOPE_BACKOFF
                else:
                    _SESSION["friends_available"] = False
                    _SESSION["friends_source"] = "none"
                    _SESSION["error"] = _t("Discord no responde por RPC local.",
                                   "Discord does not respond over local RPC.")
                    _FRIENDS_NEXT_POLL = time.time() + max(8.0, RPC_RECONNECT_SECS)
        elif mode == "oauth":
            token = _refresh_oauth_token_if_needed()
            if not token:
                return
            with _LOCK:
                scopes = str((_SESSION.get("token") or {}).get("scope") or "").split()
            if "relationships.read" not in scopes:
                # Solo identify: no se pide REST (403 garantizado) ni se reintenta cada 5 s.
                with _LOCK:
                    if _SESSION.get("mode") != "oauth":
                        return
                    _SESSION["friends"] = []
                    _SESSION["friends_available"] = False
                    _SESSION["friends_source"] = "none"
                    _SESSION["error"] = "relationships_scope_required"
                    _FRIENDS_NEXT_POLL = time.time() + FRIENDS_SCOPE_BACKOFF
                return
            items, err, rl = _fetch_relationships_rest(token)
            with _LOCK:
                if _SESSION.get("mode") != "oauth":
                    return
                if items is not None:
                    _SESSION["friends"] = _parse_relationships(items, "oauth")
                    _SESSION["friends_available"] = True
                    _SESSION["friends_source"] = "oauth"
                    _SESSION["error"] = None
                    _FRIENDS_NEXT_POLL = time.time() + RPC_POLL_SECS
                else:
                    _SESSION["friends_available"] = False
                    _SESSION["friends_source"] = "none"
                    _SESSION["error"] = err or "relationships_scope_required"
                    _FRIENDS_NEXT_POLL = time.time() + (FRIENDS_SCOPE_BACKOFF if rl else 10.0)
    finally:
        with _LOCK:
            _FRIENDS_REFRESHING = False


# --------------------------------------------------------------------------- presence
def _build_activity(room_id, name, public, players, max_players, invite_code):
    try:
        maxp = int(max_players or 2)
    except (TypeError, ValueError):
        maxp = 2
    maxp = max(2, min(64, maxp))
    try:
        pl = int(players or 1)
    except (TypeError, ValueError):
        pl = 1
    pl = max(1, min(maxp, pl))
    if public:
        es_state = f"Sala p\u00fablica \u00b7 {pl}/{maxp} jugadores"
        en_state = f"Public room \u00b7 {pl}/{maxp} player{'s' if maxp != 1 else ''}"
    else:
        es_state = f"Sala privada \u00b7 {pl}/{maxp} jugadores"
        en_state = f"Private room \u00b7 {pl}/{maxp} player{'s' if maxp != 1 else ''}"
    act = {
        "details": _truncate_utf8("The game \u2014 " + str(name or "Online"), 128),
        "state": _truncate_utf8(_t(es_state, en_state), 128),
        "assets": {"large_image": "bease", "large_text": "Bease"},
        "party": {"id": str(room_id or "bease"), "size": [pl, maxp]},
        "instance": True,
    }
    if invite_code:
        secret, group = _activity_secret(str(invite_code))
        if secret:
            act["secrets"] = {"join": secret}
        if group:
            act["party"]["id"] = group
    return act


def _activity_secret(invite_code):
    """(secreto de Discord de 128 caracteres como mucho, id de grupo comun)."""
    inv = _try_decode_invite(invite_code) or {}
    code6 = inv.get("room_code") or _normalize_room_code(invite_code)
    group = "bease-" + code6 if code6 else ""
    if len(invite_code) <= 128:
        return invite_code, group
    try:
        obj = json.loads(_b64url_decode(invite_code).decode("utf-8"))
    except Exception:  # noqa: BLE001
        return "", group
    for drop in ("n", "c"):
        obj.pop(drop, None)
        short = _b64url_encode(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if len(short) <= 128:
            return short, group
    return "", group


def _game_running_cached():
    now = time.time()
    if now - _GAME_RUNNING_CACHE[0] > GAME_RUNNING_CACHE_SECS:
        try:
            _GAME_RUNNING_CACHE[1] = bool(_srv().game_running())
        except Exception:  # noqa: BLE001
            _GAME_RUNNING_CACHE[1] = False
        _GAME_RUNNING_CACHE[0] = now
    return _GAME_RUNNING_CACHE[1]


_PORT_CACHE = [0.0, ""]


def _port_name():
    """Nombre del port elegido en Launchers (VODKA 0.9, Tequila, Larp More Better...)."""
    now = time.time()
    if now - _PORT_CACHE[0] > 5.0:
        name = ""
        try:
            import bease_launchers
            srv = _srv()
            base = srv.base_dir()
            lid = bease_launchers._identify(base)
            entry = bease_launchers.CATALOG.get(lid or "")
            if lid == "vodka" and not any(os.path.isfile(os.path.join(base, m))
                                          for m in (bease_launchers.MARKER, ".bease-vodka.json")):
                name = "VODKA"  # un vodka.exe tuyo: no se sabe que version es
            elif entry:
                name = str(entry["name"])
                if entry.get("local"):  # el nombre de un launcher propio no sale del PC (amigos, Discord)
                    name = str(bease_launchers.CATALOG.get(entry.get("like"), {}).get("name") or "")
                if bease_launchers._outdated(base, entry):
                    name = "VODKA"  # aun sin actualizar: no decir una version que no es
            else:
                name = str(srv._launcher_details(None, srv.read_config()).get("name") or "")
                if name == "Launcher":
                    name = ""
        except Exception:  # noqa: BLE001
            name = ""
        _PORT_CACHE[0], _PORT_CACHE[1] = now, name
    return _PORT_CACHE[1]


def _other_online():
    """Online que no pasa por las salas de Menyoo de Bease: SixM o AmericasM ("" si ninguno)."""
    try:
        import bease_sixm
        join = bease_sixm._join_public()
        if join.get("active"):
            server = str(join.get("server_name") or "")
            return "SixM \u00b7 " + server if server else "SixM"
    except Exception:  # noqa: BLE001
        pass
    try:
        srv = _srv()
        if srv.LAUNCH_CHEATS == "americasm" and _game_running_cached():
            return "AmericasM"
    except Exception:  # noqa: BLE001
        pass
    return ""


def _with_port(act):
    port = _port_name()
    if act and port:
        act["state"] = _truncate_utf8(str(act.get("state") or "") + " \u00b7 " + port, 128)
        act["assets"] = dict(act.get("assets") or {}, large_text=_truncate_utf8("Bease \u00b7 " + port, 128))
    return act


def _solo_activity():
    return {
        "details": _t("The game \u2014 Historia", "The game \u2014 Story"),
        "state": _t("Jugando en solitario", "Playing solo"),
        "assets": {"large_image": "bease", "large_text": "Bease"},
        "instance": True,
    }


def _launcher_activity():
    return {
        "details": "Bease",
        "state": _t("En el launcher", "In the launcher"),
        "assets": {"large_image": "bease", "large_text": "Bease"},
        "instance": True,
    }


def _friend_offer_activity():
    ident = _friend_identity_load()
    name = _friend_display_name()
    card = _friend_card(ident, name)
    while len(card) > 128 and name:
        name = name[:-1]
        card = _friend_card(ident, name)
    return {
        "details": "Bease",
        "state": _t("Agregar como amigo", "Add as friend"),
        "assets": {"large_image": "bease", "large_text": "Bease"},
        "party": {"id": "bease-friend-" + ident["pub"], "size": [1, 16]},
        "instance": True,
        "secrets": {"join": card},
    }


def _room_players(room=None, internal=None):
    if internal and internal.get("db_path"):
        try:
            con = sqlite3.connect(internal["db_path"], timeout=0.4)
            try:
                row = con.execute("SELECT COUNT(*) FROM players WHERE last_seen >= ?",
                                  (int(time.time()) - ROOM_PEER_TIMEOUT_SECS,)).fetchone()
                n = int(row[0]) if row else 0
            finally:
                con.close()
            if n > 0:
                mx = int((room or {}).get("max_players") or 16)
                return max(1, min(mx, n))
        except Exception:  # noqa: BLE001
            pass
    return 1


def _room_public():
    with _LOCK:
        room = _ROOM
        internal = _ROOM_INTERNAL
    if not room:
        return None
    out = dict(room)
    if internal and internal.get("db_path"):
        out["players"] = _room_players(out, internal)
    else:
        out["players"] = int(out.get("players") or 1)
    with _LOCK:
        if _ROOM is room:
            _ROOM["players"] = out["players"]
    return out


def _presence_invite(invite_code):
    """La invitacion de una sala por relay con contrasena no se publica: en Discord va solo el codigo."""
    inv = _try_decode_invite(invite_code)
    if inv and inv["mode"] == "room_code" and inv["password"]:
        return inv["room_code"]
    return invite_code


def _current_presence_activity():
    with _LOCK:
        room = _ROOM
        internal = _ROOM_INTERNAL
        pend = _PENDING
    if room:
        players = _room_players(room, internal) if internal and internal.get("db_path") else 1
        return _with_port(_build_activity(room.get("id"), room.get("name"), bool(room.get("public")),
                                          players, room.get("max_players"), _presence_invite(room.get("invite_code") or "")))
    if pend:
        return _with_port(_build_activity(pend.get("id") or pend.get("mode"), pend.get("server_name") or "Online",
                                          bool(pend.get("public")), pend.get("players") or 1,
                                          pend.get("max_players") or 8, _presence_invite(pend.get("invite_code") or "")))
    if time.time() < _FRIEND_OFFER_UNTIL and _SESSION.get("user"):
        return _friend_offer_activity()
    other = _other_online()
    if other:
        return _with_port({"details": _truncate_utf8("The game \u2014 " + other, 128),
                           "state": _t("Jugando online", "Playing online"),
                           "assets": {"large_image": "bease", "large_text": "Bease"}, "instance": True})
    if _game_running_cached():
        return _with_port(_solo_activity())
    return _with_port(_launcher_activity())


def _sync_presence(force=False):
    global _LAST_PRESENCE_SIG, _LAST_PRESENCE_SENT
    act = _current_presence_activity()
    sig = json.dumps(act, sort_keys=True, ensure_ascii=False) if act else None
    now = time.time()
    with _LOCK:
        last_sig = _LAST_PRESENCE_SIG
        last_sent = _LAST_PRESENCE_SENT
    if sig is None:
        if last_sig is not None:
            with _LOCK:
                conn = _RPC
            if conn is not None and conn._alive():
                try:
                    conn.set_activity(None)
                except Exception:  # noqa: BLE001
                    pass
            with _LOCK:
                _LAST_PRESENCE_SIG = None
                _LAST_PRESENCE_SENT = 0.0
        return
    if not force and sig == last_sig and (now - last_sent) < PRESENCE_HEARTBEAT:
        return
    conn = _rpc_ensure()
    if conn is None:
        return
    if conn.set_activity(act):
        with _LOCK:
            _LAST_PRESENCE_SIG = sig
            _LAST_PRESENCE_SENT = time.time()


# --------------------------------------------------------------------------- bease friends
# Sistema propio de amigos (sin Discord): identidad local por instalacion con
# pub derivado del secret, tarjeta bease1.<base64url>, almacen local friends.json
# y anuncio de salas en el rele dentro de description (bc:<pub> bp:<d|o|c>).
FRIEND_CARD_PREFIX = "bease1."
FRIEND_PUB_LEN = 8
FRIEND_SECRET_LEN = 26
FRIENDS_MAX = 100
_FRIEND_PUB_RE = re.compile(r"^[A-Z2-9]{8}$")
_FRIEND_SECRET_RE = re.compile(r"^[A-Z2-9]{26,40}$")
_FRIEND_CARD_TOKEN_RE = re.compile(r"bease1\.[A-Za-z0-9_-]+")
_FRIENDS_LOCK = threading.RLock()
_DISCORD_AVATAR_HASH_RE = re.compile(
    r"^https://cdn\.discordapp\.com/avatars/[0-9]{5,25}/(a_)?[0-9a-f]{32}\.(png|jpg|jpeg|webp|gif)(\?size=\d{2,4})?$")
_DISCORD_AVATAR_EMBED_RE = re.compile(r"^https://cdn\.discordapp\.com/embed/avatars/[0-5]\.png$")


def _valid_discord_avatar_url(url):
    """Solo URLs reales del CDN de Discord: evita que una tarjeta de amigo apunte a cualquier sitio."""
    if not isinstance(url, str) or len(url) > 200:
        return False
    return bool(_DISCORD_AVATAR_HASH_RE.match(url) or _DISCORD_AVATAR_EMBED_RE.match(url))


def _friends_identity_path():
    return os.path.join(_srv().DATA_DIR, "friends_identity.json")


def _friends_store_path():
    return os.path.join(_srv().DATA_DIR, "friends.json")


def _friend_pub(secret):
    mac = hmac.new(str(secret).encode("ascii"), b"bease-friend-pub", hashlib.sha256).digest()
    return "".join(ROOM_CODE_ALPHABET[b % len(ROOM_CODE_ALPHABET)] for b in mac[:FRIEND_PUB_LEN])


def _friend_derive_password(secret, code6):
    raw = _normalize_room_code(code6)
    if raw is None:
        raw = str(code6 or "").strip().upper()
    mac = hmac.new(str(secret).encode("ascii"), ("bease-friend-pw|" + raw).encode("ascii"),
                   hashlib.sha256).digest()
    return "".join(ROOM_CODE_ALPHABET[b % len(ROOM_CODE_ALPHABET)] for b in mac[:12])


def _new_friend_secret():
    return "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(FRIEND_SECRET_LEN))


def _friend_identity_valid(obj):
    if not isinstance(obj, dict) or obj.get("v") != 1:
        return False
    sec = obj.get("secret")
    pub = obj.get("pub")
    if not isinstance(sec, str) or not _FRIEND_SECRET_RE.fullmatch(sec):
        return False
    if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
        return False
    return _friend_pub(sec) == pub


def _friend_identity_create():
    secret = _new_friend_secret()
    ident = {"v": 1, "secret": secret, "pub": _friend_pub(secret), "created_at": int(time.time())}
    with _FRIENDS_LOCK:
        path = _friends_identity_path()
        _atomic_write(path, json.dumps(ident, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        _restrict_file(path)
    return ident


def _friend_identity_load():
    with _FRIENDS_LOCK:
        path = _friends_identity_path()
        obj = _read_json_file(path)
        if _friend_identity_valid(obj):
            return obj
        if os.path.exists(path):
            # Corrupta o inconsistente: copia .corrupt y se regenera (el pub viejo caduca).
            try:
                shutil.copyfile(path, path + ".corrupt")
            except OSError:
                pass
        return _friend_identity_create()


def _friend_display_name():
    with _LOCK:
        user = dict(_SESSION.get("user") or {}) if isinstance(_SESSION.get("user"), dict) else {}
    raw = str(_own_nick() or user.get("display_name") or user.get("username") or "").strip()
    return _sanitize_display_name(raw or _t("Jugador", "Player"), 64)


def _profile_path():
    return os.path.join(_srv().DATA_DIR, "online_profile.json")


def _own_nick():
    obj = _read_json_file(_profile_path())
    nick = obj.get("nick") if isinstance(obj, dict) else ""
    return _sanitize_display_name(nick) if isinstance(nick, str) and nick.strip() else ""


def _set_own_nick(data):
    raw = data.get("nick")
    if not isinstance(raw, str):
        return 400, {"ok": False, "error": "invalid_nick", "message": _t("Apodo no valido.", "Invalid nickname.")}
    nick = _sanitize_display_name(raw) if raw.strip() else ""
    _atomic_write(_profile_path(), json.dumps({"nick": nick}, ensure_ascii=False).encode("utf-8"))
    _sync_menyoo_nick(nick or _friend_display_name())
    _PRESENCE_DIRTY.set()
    return 200, {"ok": True, "nick": nick, "message": _t(
        "Apodo guardado. En el juego se aplica al volver a abrirlo.",
        "Nickname saved. In game it applies the next time you open it.")}


def _sync_menyoo_nick(nick):
    """Pone [coop] player_name en menyooConfig.ini sin tocar el resto."""
    nick = _truncate_utf8(nick or "", 24).strip()
    if not nick:
        return
    try:
        stuff = _srv().menyoo_stuff_dir()
        if not os.path.isdir(stuff):
            return
        path = os.path.join(stuff, "menyooConfig.ini")
        try:
            with open(path, "rb") as fh:
                text = fh.read().decode("utf-8")
        except FileNotFoundError:
            text = ""
        nl = "\r\n" if "\r\n" in text else "\n"
        lines = text.split(nl) if text else []
        section, done, at = "", False, None
        for i, line in enumerate(lines):
            stripped = line.lstrip("\ufeff").strip()
            if stripped.startswith("["):
                section = stripped.strip("[]").lower()
                if section == "coop":
                    at = i + 1
            elif section == "coop" and stripped.split("=")[0].strip().lower() == "player_name":
                lines[i], done = f"player_name = {nick}", True
        if not done:
            if at is None:
                lines += ["[coop]", f"player_name = {nick}"]
            else:
                lines.insert(at, f"player_name = {nick}")
        _atomic_write(path, nl.join(lines).encode("utf-8"))
    except (OSError, UnicodeError):
        pass  # el apodo igualmente viaja en auto_join.json


def _friend_card(ident, name, avatar_url=""):
    payload = {"v": 1, "p": ident["pub"], "s": ident["secret"], "n": name}
    if avatar_url:
        payload["a"] = avatar_url
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return FRIEND_CARD_PREFIX + _b64url_encode(raw)


def _own_discord_avatar_url():
    with _LOCK:
        user = _SESSION.get("user") if isinstance(_SESSION.get("user"), dict) else None
    url = str(user.get("avatar_url") or "") if user else ""
    return url if _valid_discord_avatar_url(url) else ""


def _friend_me():
    ident = _friend_identity_load()
    name = _friend_display_name()
    avatar_url = _own_discord_avatar_url()
    return {"pub": ident["pub"], "card": _friend_card(ident, name, avatar_url), "name": name,
            "nick": _own_nick(), "avatar_url": avatar_url}


def _parse_friend_card(text):
    """Parsea una tarjeta de amigo (suelta o embebida en texto). None si no es valida."""
    if not isinstance(text, str) or len(text) > 1024:
        return None
    m = _FRIEND_CARD_TOKEN_RE.search(text)
    if not m:
        return None
    token = m.group(0)
    raw = _b64url_decode(token[len(FRIEND_CARD_PREFIX):])
    if not raw or len(raw) > 512:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(obj, dict) or obj.get("v") != 1:
        return None
    pub = obj.get("p")
    sec = obj.get("s")
    if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
        return None
    if not isinstance(sec, str) or not _FRIEND_SECRET_RE.fullmatch(sec):
        return None
    if _friend_pub(sec) != pub:
        return None
    nm_raw = obj.get("n")
    if nm_raw is None:
        name = _t("Jugador", "Player")
    elif isinstance(nm_raw, str):
        name = _sanitize_display_name(nm_raw, 64)
    else:
        return None
    av_raw = obj.get("a")
    avatar_url = av_raw if isinstance(av_raw, str) and _valid_discord_avatar_url(av_raw) else ""
    return {"pub": pub, "secret": sec, "name": name, "avatar_url": avatar_url}


def _friend_sanitize_alias(text):
    if not isinstance(text, str):
        return ""
    s = "".join(ch for ch in text if ch.isprintable() and ch not in "\r\n\t").strip()
    s = re.sub(r"\s+", " ", s)
    return _truncate_utf8(s, 64) if s else ""


def _friends_load():
    obj = _read_json_file(_friends_store_path())
    items = []
    seen = set()
    raw_items = obj.get("items") if isinstance(obj, dict) and isinstance(obj.get("items"), list) else []
    for it in raw_items:
        if not isinstance(it, dict):
            continue
        pub = it.get("pub")
        sec = it.get("secret")
        if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
            continue
        if not isinstance(sec, str) or not _FRIEND_SECRET_RE.fullmatch(sec):
            continue
        if _friend_pub(sec) != pub or pub in seen:
            continue
        name = it.get("name") if isinstance(it.get("name"), str) else _t("Jugador", "Player")
        name = _sanitize_display_name(name, 64)
        alias = _friend_sanitize_alias(it.get("alias"))
        av = it.get("avatar_url")
        avatar_url = av if isinstance(av, str) and _valid_discord_avatar_url(av) else ""
        try:
            added = int(it.get("added_at") or 0)
        except (TypeError, ValueError):
            added = 0
        seen.add(pub)
        items.append({"pub": pub, "secret": sec, "name": name, "alias": alias,
                      "avatar_url": avatar_url, "added_at": added})
        if len(items) >= FRIENDS_MAX:
            break
    return items


def _friends_save(items):
    path = _friends_store_path()
    clean = []
    for it in items[:FRIENDS_MAX]:
        clean.append({"pub": it["pub"], "secret": it["secret"], "name": it["name"],
                      "alias": it["alias"], "avatar_url": it.get("avatar_url") or "",
                      "added_at": int(it.get("added_at") or 0)})
    obj = {"v": 1, "items": clean}
    _atomic_write(path, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    _restrict_file(path)
    return path


def _friend_announce(entry):
    """Extrae (bc:<pub>, bp:<d|o|c>) de la description anunciada por una sala."""
    desc = entry.get("description") if isinstance(entry, dict) else ""
    if not isinstance(desc, str):
        return None, None
    bc = None
    bp = None
    for tok in desc.split():
        if bc is None and tok.startswith("bc:"):
            val = tok[3:]
            if _FRIEND_PUB_RE.fullmatch(val):
                bc = val
        elif bp is None and tok.startswith("bp:"):
            val = tok[3:]
            if val in ("d", "o", "c"):
                bp = val
    return bc, bp


def _find_friend_server(pub, servers):
    for e in servers:
        bc, bp = _friend_announce(e)
        if bc == pub:
            return e, bp
    return None, None


def _friend_room_view(entry, bp):
    try:
        players = int(entry.get("players") or 0)
    except (TypeError, ValueError):
        players = 0
    try:
        maxp = int(entry.get("max_players") or 0)
    except (TypeError, ValueError):
        maxp = 0
    if maxp < 1:
        maxp = 1
    modes = {"d": "derived", "o": "open", "c": "custom"}
    raw_code = _normalize_room_code(entry.get("room_code") or "")
    code_fmt = _format_room_code(raw_code) if raw_code else (entry.get("room_code") or "")
    return {
        "name": entry.get("name") or _t("Sala", "Room"),
        "players": players,
        "max_players": maxp,
        "public": bool(entry.get("is_public")),
        "password_mode": modes.get(bp, "custom"),
        "room_code": code_fmt,
        "address": entry.get("address") or "",
        "full": players >= maxp,
    }


def _friend_view_item(it, servers):
    name = it.get("alias") or it.get("name") or _t("Amigo", "Friend")
    out = {"pub": it["pub"], "name": name, "alias": it.get("alias") or "",
           "card_name": it.get("name") or _t("Amigo", "Friend"), "avatar_url": it.get("avatar_url") or "",
           "playing": False, "room": None, "can_join": False}
    entry, bp = _find_friend_server(it["pub"], servers)
    if entry is not None:
        out["port"] = str((bease_presence.lookup(it["secret"]) or {}).get("p") or "")
        room = _friend_room_view(entry, bp)
        room["public"] = bool(entry.get("is_public"))
        out["playing"] = True
        out["room"] = room
        out["can_join"] = not room["full"]
        out["status"] = "online"
        return out
    seen = bease_presence.lookup(it["secret"])
    if seen is None or seen["s"] == "offline":
        seen = _discord_status_of(it.get("avatar_url")) or seen
    if seen:
        out["status"] = seen["s"]
        out["status_room"] = seen["r"]
        out["port"] = str(seen.get("p") or "")
        out["stats"] = _parse_room_stats(seen.get("n"))
        out["playing"] = seen["s"] in ("story", "online")
    return out


def _discord_status_of(avatar_url):
    """Si el amigo Bease también es amigo de Discord (mismo id en el avatar), usa su actividad."""
    m = re.search(r"/avatars/([0-9]{5,25})/", str(avatar_url or ""))
    if not m:
        return None
    with _LOCK:
        f = next((f for f in (_SESSION.get("friends") or []) if f.get("id") == m.group(1)), None)
    s = {"room": "online", "solo": "story", "launcher": "launcher"}.get((f or {}).get("kind"))
    return {"s": s, "r": str(f.get("room_name") or "") if s == "online" else "",
            "p": str(f.get("port") or "")} if s else None


INVITE_SECS = 150.0  # lo que dura publicada una invitacion
_INVITE_OUT = {"code": "", "seq": secrets.randbelow(256), "targets": {}}  # targets: hash4 -> (caduca, n)
_INVITE_SEEN: dict = {}
_INVITE_CHECK = [0.0]


def _invite_tag(secret):
    return bease_presence.presence_id(secret)[:4]


def _session_code():
    """Codigo de la sala en la que estoy ("" si ninguna o si se entro por ip:puerto)."""
    return _normalize_room_code((_ROOM or {}).get("code") or (_PENDING or {}).get("room_code") or "") or ""


def _invite_field():
    """"codigo@" + hash4 y numero de cada invitado, mientras sigas en esa sala."""
    now = time.time()
    with _LOCK:
        alive = {k: v for k, v in _INVITE_OUT["targets"].items() if v[0] > now}
        if _session_code() != _INVITE_OUT["code"]:
            alive = {}
        _INVITE_OUT["targets"] = alive
        if not alive:
            return ""
        return _INVITE_OUT["code"] + "@" + "".join(k + "%02x" % v[1] for k, v in list(alive.items())[-3:])


def _friend_invite(data):
    """POST /api/online/friends/invite {pub}: invita a un amigo de Bease a mi sala de Menyoo."""
    pub = str((data or {}).get("pub") or "")
    with _FRIENDS_LOCK:
        friend = next((dict(i) for i in _friends_load() if i["pub"] == pub), None)
    if friend is None:
        return 404, {"ok": False, "error": "friend_not_found",
                     "message": _t("Ese amigo no está en tu lista.", "That friend is not in your list.")}
    with _LOCK:
        room, pend = _ROOM, _PENDING
    if not (room or pend):
        return 409, {"ok": False, "error": "no_room",
                     "message": _t("Primero crea una sala o únete a una en Multijugador.",
                                   "Create or join a room in Multiplayer first.")}
    if not bease_presence.url():
        return 503, {"ok": False, "error": "presence_off",
                     "message": _t("El servicio de amigos no está disponible.", "The friends service is not available.")}
    name = friend.get("alias") or friend.get("name") or pub
    with _LOCK:
        code = _session_code()
        if not code:
            return 409, {"ok": False, "error": "no_room_code",
                         "message": _t("Esta sesión no tiene código de sala y no se puede invitar.",
                                       "This session has no room code, so it can't be invited to.")}
        if code != _INVITE_OUT["code"]:
            _INVITE_OUT["code"], _INVITE_OUT["targets"] = code, {}
        _INVITE_OUT["seq"] = (_INVITE_OUT["seq"] + 1) % 256
        tag = _invite_tag(friend["secret"])
        _INVITE_OUT["targets"].pop(tag, None)  # al final: es la mas reciente
        _INVITE_OUT["targets"][tag] = (time.time() + INVITE_SECS, _INVITE_OUT["seq"])
    _PRESENCE_DIRTY.set()
    return 200, {"ok": True, "message": _t(f"Invitación enviada a {name}. Le llega en menos de un minuto.",
                                           f"Invite sent to {name}. It arrives within a minute.")}


def _check_friend_invites():
    """Mira si algun amigo me ha invitado; nada se hace hasta que acepto."""
    global _INCOMING
    now = time.time()
    if now - _INVITE_CHECK[0] < 3.0:
        return
    _INVITE_CHECK[0] = now
    with _FRIENDS_LOCK:
        friends = _friends_load()
        if not friends:
            return
        mine = _invite_tag(_friend_identity_load()["secret"])
    for friend in friends:
        seen = bease_presence.lookup(friend["secret"]) or {}
        match = re.fullmatch(r"([A-Z0-9]{6})@((?:[0-9a-f]{6}){1,3})", str(seen.get("i") or ""))
        seq = dict(re.findall("(....)(..)", match.group(2))).get(mine) if match else None
        if seq is None:
            continue
        key = (friend["pub"], match.group(1), seq)
        for old, when in list(_INVITE_SEEN.items()):
            if now - when > 600:
                del _INVITE_SEEN[old]
        if key in _INVITE_SEEN:
            continue
        name = friend.get("alias") or friend.get("name") or friend["pub"]
        label = name + (" \u00b7 " + seen["r"] if seen.get("r") else "")
        with _LOCK:
            cur = _INCOMING
            if cur is not None and not cur.get("accepted") and now - cur["received_at"] < 120:
                return
            _INCOMING = {"id": secrets.token_hex(6), "kind": "finvite", "label": label,
                         "secret": "finvite:%s:%s" % (friend["pub"], match.group(1)),
                         "received_at": now, "error": None, "accepted": False, "started": False}
        _INVITE_SEEN[key] = now
        bease_toast.show(_t("Invitación de un amigo", "Friend invite"),
                         _t(f"{name} te invita a su sala. Acéptala en Bease.",
                            f"{name} invites you to their room. Accept it in Bease."))
        return


def _room_stats(room, pend):
    """"3/8u" (publica) o "3/8v" (privada); 0 jugadores = no se sabe; "" = nada fiable."""
    try:
        if room:
            with _LOCK:
                counted = bool((_ROOM_INTERNAL or {}).get("db_path"))
            src, players = room, _room_public()["players"] if counted else 0
        else:
            # de invitado no se ve la sala: solo vale lo que venia en la lista publica
            src, players = pend or {}, 0
            if not src.get("public"):
                return ""
        return "%d/%d%s" % (min(players, 99), min(int(src.get("max_players") or 8), 99), "u" if src.get("public") else "v")
    except (TypeError, ValueError, KeyError):
        return ""


def _parse_room_stats(text):
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})([uv])", str(text or ""))
    return {"players": int(m[1]), "max": int(m[2]), "public": m[3] == "u"} if m else None


def _sync_friend_presence():
    if not bease_presence.url():
        return
    with _FRIENDS_LOCK:
        if not _friends_load():  # sin amigos no se envia nada: ni se crea la identidad de presencia
            return
    _check_friend_invites()
    with _LOCK:
        room, pend = _ROOM, _PENDING
    name, stats = "", ""
    if room or pend:
        status, name = "online", str((room or {}).get("name") or (pend or {}).get("server_name") or "")
        stats = _room_stats(room, pend)
    else:
        name = _other_online()
        status = "online" if name else ("story" if _game_running_cached() else "launcher")
    packed = bease_presence.pack(_port_name(), name, _invite_field(), stats)

    if not bease_presence.due(status, packed):
        return

    def secrets_of_friends():
        with _FRIENDS_LOCK:
            return [f["secret"] for f in _friends_load()]

    with _FRIENDS_LOCK:
        secret = _friend_identity_load()["secret"]
    bease_presence.tick(secret, status, packed, secrets_of_friends)


def _friends_view():
    _ensure_boot()
    with _FRIENDS_LOCK:
        items = _friends_load()
        me = _friend_me()
        with _SERVERS_LOCK:
            servers = [dict(s) for s in _SERVERS]
        views = [_friend_view_item(it, servers) for it in items]
    return {"me": me, "items": views, "count": len(views)}


def _friend_add(data):
    card = data.get("card")
    parsed = _parse_friend_card(card) if isinstance(card, str) else None
    if parsed is None:
        return 400, {"ok": False, "error": "invalid_friend_card",
                     "message": _t("Tarjeta de amigo no valida.", "Invalid friend card.")}
    with _FRIENDS_LOCK:
        ident = _friend_identity_load()
        if parsed["pub"] == ident["pub"]:
            return 400, {"ok": False, "error": "friend_is_self",
                         "message": _t("Esa tarjeta de amigo es la tuya.",
                                       "That friend card is yours.")}
        items = _friends_load()
        alias_in = data.get("alias")
        has_alias = isinstance(alias_in, str)
        alias_val = _friend_sanitize_alias(alias_in) if has_alias else ""
        existing = next((i for i in items if i["pub"] == parsed["pub"]), None)
        if existing is not None:
            existing["secret"] = parsed["secret"]
            existing["name"] = parsed["name"]
            existing["avatar_url"] = parsed["avatar_url"]
            if has_alias:
                existing["alias"] = alias_val
        else:
            if len(items) >= FRIENDS_MAX:
                return 400, {"ok": False, "error": "too_many_friends",
                             "message": _t(f"Has alcanzado el limite de {FRIENDS_MAX} amigos.",
                                           f"You have reached the limit of {FRIENDS_MAX} friends.")}
            items.append({"pub": parsed["pub"], "secret": parsed["secret"], "name": parsed["name"],
                          "alias": alias_val if has_alias else "", "avatar_url": parsed["avatar_url"],
                          "added_at": int(time.time())})
        _friends_save(items)
        view = _friends_view()
    friend = next((f for f in view["items"] if f["pub"] == parsed["pub"]), None)
    if existing is None:
        bease_toast.show(_t("Amigo agregado", "Friend added"),
                         _t(f"Has agregado a {alias_val or parsed['name']} a tus amigos.",
                            f"You added {alias_val or parsed['name']} to your friends."), "ok")
    return 200, {"ok": True, "friend": friend, "bease_friends": view}


def _friend_remove(data):
    pub = data.get("pub")
    if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
        return 400, {"ok": False, "error": "invalid_friend_id",
                     "message": _t("ID de amigo no v\u00e1lido.", "Invalid friend ID.")}
    with _FRIENDS_LOCK:
        items = _friends_load()
        kept = [i for i in items if i["pub"] != pub]
        removed = len(kept) != len(items)
        if removed:
            _friends_save(kept)
    return 200, {"ok": True, "removed": removed}


def _friend_rename(data):
    pub = data.get("pub")
    if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
        return 400, {"ok": False, "error": "invalid_friend_id",
                     "message": _t("ID de amigo no v\u00e1lido.", "Invalid friend ID.")}
    alias = _friend_sanitize_alias(data.get("alias") if isinstance(data.get("alias"), str) else "")
    with _FRIENDS_LOCK:
        items = _friends_load()
        item = next((i for i in items if i["pub"] == pub), None)
        if item is None:
            return 404, {"ok": False, "error": "friend_not_found",
                         "message": _t("Ese amigo no est\u00e1 en tu lista.",
                                       "That friend is not in your list.")}
        item["alias"] = alias
        _friends_save(items)
        view = _friends_view()
    friend = next((f for f in view["items"] if f["pub"] == pub), None)
    return 200, {"ok": True, "friend": friend}


def _friend_rotate(data):
    with _FRIENDS_LOCK:
        _friend_identity_create()
        me = _friend_me()
    globals()["_FRIEND_OFFER_UNTIL"] = 0.0
    return 200, {"ok": True, "me": me}


def _friends_join(data):
    err = _require_discord()
    if err:
        return 403, err
    gate = _menyoo_gate()
    if gate:
        return gate
    pub = data.get("pub")
    if not isinstance(pub, str) or not _FRIEND_PUB_RE.fullmatch(pub):
        return 400, {"ok": False, "error": "invalid_friend_id",
                     "message": _t("ID de amigo no v\u00e1lido.", "Invalid friend ID.")}
    with _FRIENDS_LOCK:
        friend = next((dict(i) for i in _friends_load() if i["pub"] == pub), None)
    if friend is None:
        return 404, {"ok": False, "error": "friend_not_found",
                     "message": _t("Ese amigo no est\u00e1 en tu lista.",
                                   "That friend is not in your list.")}
    visible = friend.get("alias") or friend.get("name") or _t("Amigo", "Friend")
    with _SERVERS_LOCK:
        servers = [dict(s) for s in _SERVERS]
        refreshing = _SERVERS_REFRESHING
    entry, bp = _find_friend_server(pub, servers)
    if entry is None:
        if not refreshing:
            _start_refresh()
        _wait_refresh(3.3)
        with _SERVERS_LOCK:
            servers = [dict(s) for s in _SERVERS]
        entry, bp = _find_friend_server(pub, servers)
    if entry is None:
        return 404, {"ok": False, "error": "friend_not_playing",
                     "message": _t(f"{visible} no est\u00e1 jugando en una sala de Bease ahora mismo.",
                                   f"{visible} is not playing in a Bease room right now.")}
    room = _friend_room_view(entry, bp)
    if room["full"]:
        return 409, {"ok": False, "error": "friend_room_full",
                     "message": _t(f"La sala de {visible} est\u00e1 llena.",
                                   f"{visible}'s room is full.")}
    raw = _normalize_room_code(entry.get("room_code") or "")
    addr = _valid_hostport(entry.get("address") or "") if entry.get("is_dedicated") else None
    if entry.get("is_dedicated") and addr:
        target = {"mode": "dedicated", "address": addr, "room_code": raw or "",
                  "relay_addr": "", "server_name": entry.get("name") or _t("Servidor", "Server"),
                  "password": "", "public": bool(entry.get("is_public")),
                  "players": int(entry.get("players") or 1),
                  "max_players": int(entry.get("max_players") or 8),
                  "invite_code": "", "cheats": _entry_cheats(entry), "target_kind": "friend", "id": pub}
    else:
        if not raw:
            return 502, {"ok": False, "error": "bad_server_entry",
                         "message": _t("La sala de ese amigo no tiene codigo de sala utilizable.",
                                       "That friend's room has no usable room code.")}
        target = {"mode": "room_code", "address": "", "room_code": raw,
                  "relay_addr": entry.get("relay_addr") or "", "server_name": entry.get("name") or _t("Servidor", "Server"),
                  "password": "", "public": bool(entry.get("is_public")),
                  "players": int(entry.get("players") or 1),
                  "max_players": int(entry.get("max_players") or 8),
                  "invite_code": "", "cheats": _entry_cheats(entry), "target_kind": "friend", "id": pub}
    if room["password_mode"] == "derived":
        if not raw:
            return 502, {"ok": False, "error": "friend_no_join_code",
                         "message": _t("La sala de ese amigo no tiene codigo para derivar la contrasena.",
                                       "That friend's room has no code to derive the password.")}
        target["password"] = _friend_derive_password(friend["secret"], raw)
    elif room["password_mode"] == "open":
        target["password"] = ""
    else:
        given = data.get("password") if isinstance(data.get("password"), str) else ""
        given = "".join(ch for ch in given if ch.isprintable()).strip()
        pw = _truncate_utf8(given, 24)
        if not pw:
            return 409, {"ok": False, "error": "friend_room_password_required",
                         "message": _t(f"{visible} protegi\u00f3 su sala con contrase\u00f1a. Escribe la contrase\u00f1a para unirte.",
                                       f"{visible} protected their room with a password. Enter the password to join.")}
        target["password"] = pw
    return _do_target_join(target)


# --------------------------------------------------------------------------- join / auto_join
def _require_discord():
    with _LOCK:
        logged = isinstance(_SESSION.get("user"), dict)
    if not logged:
        return {"ok": False, "error": "discord_required",
                "message": _t("Conecta tu cuenta de Discord para jugar online.",
                              "Connect your Discord account to play online.")}
    return None


def _menyoo_gate():
    srv = _srv()
    fn = getattr(srv, "menyoo_require", None)
    if fn is None:
        return None
    ok, msg = fn()
    if ok:
        return None
    st = srv.menyoo_status() if hasattr(srv, "menyoo_status") else {"installed": False, "required": True}
    return 409, {"ok": False, "error": "menyoo_required", "message": msg, "menyoo": st}


def _menyoo_state_safe():
    try:
        srv = _srv()
        fn = getattr(srv, "menyoo_status", None)
        if fn is None:
            return {"required": True, "installed": False}
        st = fn()
        return st if isinstance(st, dict) else {"required": True, "installed": False}
    except Exception:  # noqa: BLE001
        return {"required": True, "installed": False}


def _auto_join_path():
    srv = _srv()
    fn = getattr(srv, "menyoo_stuff_dir", None)
    if fn is not None:
        return os.path.join(fn(), "auto_join.json")
    return os.path.join(srv.gta_dir(), "menyooStuff", "auto_join.json")


def _write_auto_join(payload):
    path = _auto_join_path()
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    tmp = os.path.join(d, f".auto_join.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
    return path


def _build_auto_join(mode, server_name, address="", room_code="", password="", relay_addr=""):
    with _LOCK:
        user = dict(_SESSION.get("user") or {}) if isinstance(_SESSION.get("user"), dict) else {}
        uid = _PLAYER_UID
        ch = _CHARACTER_HASH
    nick = _own_nick()
    _sync_menyoo_nick(nick)
    display = _sanitize_display_name(nick or user.get("display_name") or user.get("username") or _t("Jugador", "Player"))
    return {
        "schema": 1,
        "mode": str(mode),
        "server_name": _truncate_utf8(str(server_name or ""), 64),
        "address": str(address or ""),
        "room_code": str(room_code or ""),
        "password": str(password or "")[:64],
        "display_name": display,
        "player_uid": uid,
        "character_model_hash": str(ch or ""),
        "relay_addr": str(relay_addr or ""),
        "created_unix": int(time.time()),
    }


def _public_auto_join(payload):
    return {k: v for k, v in payload.items() if k not in ("password", "player_uid")}


def _validate_gta():
    srv = _srv()
    try:
        gta = srv.gta_dir()
    except Exception as exc:  # noqa: BLE001
        return None, _t(f"No se pudo resolver la carpeta de GTA: {exc}",
                        f"Could not resolve the GTA folder: {exc}")
    if not os.path.isdir(gta):
        return None, _t(f"La carpeta de GTA no existe: {gta}",
                        f"The GTA folder does not exist: {gta}")
    if not os.path.isfile(os.path.join(gta, srv.GTA_EXE)):
        return None, _t(f"No se encontro {srv.GTA_EXE} en {gta}.",
                        f"Could not find {srv.GTA_EXE} in {gta}.")
    return gta, None


def current_cheats():
    """True/False segun la sala abierta o la entrada pendiente; None fuera de linea."""
    with _LOCK:
        if _ROOM:
            return bool(_ROOM.get("cheats"))
        if _PENDING:
            return bool(_PENDING.get("cheats"))
    return None


def _entry_cheats(entry):
    return "ch:1" in str(entry.get("description") or "").split()


def _listed_entry(code="", address=""):
    """La sala de la lista publica que anuncia ese codigo o esa ip:puerto; refresca la lista si hace falta."""
    def find():
        with _SERVERS_LOCK:
            servers, busy = list(_SERVERS), _SERVERS_REFRESHING
        for entry in servers:
            desc = str(entry.get("description") or "")
            if (code and (f"bease-code:{code} " in desc or _normalize_room_code(entry.get("room_code") or "") == code)) \
                    or (address and entry.get("address") == address):
                return entry, busy
        return None, busy

    entry, busy = find()
    if entry is None:
        if not busy:
            _start_refresh()
        _wait_refresh(3.3)
        entry, _busy = find()
    return entry


def _wanted_cheats(entry, cheats):
    """Manda lo que anuncie la sala (ch:1 / ch:0); si no lo dice, lo que pida quien entra."""
    words = str((entry or {}).get("description") or "").split()
    if "ch:1" in words or "ch:0" in words:
        return "ch:1" in words
    return cheats is True


def _start_autojoin(payload, public_target, meta):
    """Escribe auto_join.json atomico, lanza el juego si hace falta y guarda pending_join."""
    global _PENDING, _LAST_ERROR
    srv = _srv()
    _gta, gerr = _validate_gta()
    if gerr:
        with _LOCK:
            _LAST_ERROR = gerr
        return 409, {"ok": False, "error": "game_unavailable", "message": gerr}
    try:
        running = bool(srv.game_running())
    except Exception:  # noqa: BLE001
        running = False
    cheats = bool(meta.get("cheats"))
    if running and not meta.get("hosted") and srv.LAUNCH_CHEATS is not cheats:
        msg = _t("Cierra VODKA y vuelve a entrar: la sala cambia si hay cheats o no.",
                 "Close VODKA and join again: the room changes whether cheats are on.")
        with _LOCK:
            _LAST_ERROR = msg
        return 409, {"ok": False, "error": "restart_required", "message": msg}
    try:
        _write_auto_join(payload)
    except OSError as exc:
        msg = _t(f"No se pudo escribir auto_join.json: {exc}",
                 f"Could not write auto_join.json: {exc}")
        with _LOCK:
            _LAST_ERROR = msg
        return 500, {"ok": False, "error": "auto_join_write_failed", "message": msg}
    launching = False
    already = False
    if running:
        already = True
    else:
        ok, msg = srv.launch_game(srv.online_console(), cheats=cheats)
        if not ok:
            try:
                p = _auto_join_path()
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
            with _LOCK:
                _LAST_ERROR = msg
            return 409, {"ok": False, "error": "launch_failed", "message": msg}
        launching = True
    now = time.time()
    pending = {
        "target": dict(public_target),
        "server_name": meta.get("server_name") or payload.get("server_name") or "Online",
        "started_at": now,
        "expires_at": now + PENDING_TTL,
        "mode": payload["mode"],
        "address": payload.get("address") or "",
        "room_code": payload.get("room_code") or "",
        "relay_addr": payload.get("relay_addr") or "",
        "public": bool(meta.get("public")),
        "players": int(meta.get("players") or 1),
        "max_players": int(meta.get("max_players") or 8),
        "invite_code": str(meta.get("invite_code") or ""),
        "already_running": already,
        "launching": launching,
        "seen_running": already,
        "cheats": cheats,
        "id": str(meta.get("id") or meta.get("mode") or ""),
    }
    with _LOCK:
        _PENDING = pending
        _LAST_ERROR = None
    _PRESENCE_DIRTY.set()
    name = pending["server_name"]
    message = (_t(f"The game ya estaba abierto; uniendo a {name}...",
                  f"The game was already open; joining {name}...") if already
               else _t(f"Abriendo el juego y uniendo a {name}...",
                       f"Opening the game and joining {name}..."))
    return 200, {"ok": True, "target": dict(public_target), "auto_join": _public_auto_join(payload),
                 "launching": launching, "already_running": already, "message": message}


def _pending_public():
    with _LOCK:
        p = _PENDING
        if not p:
            return None
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in p.items() if not k.startswith("_")}


def _resolve_code(code_s, password, cheats=None):
    target, err = _resolve_exact(code_s, password, cheats)
    # «Copiar invitacion» copia una frase que acaba en el codigo: vale pegarla entera
    if target is None and err.get("error") == "invalid_code" and ": " in code_s:
        return _resolve_exact(code_s.rsplit(": ", 1)[1].strip(), password, cheats)
    return target, err


def _resolve_exact(code_s, password, cheats):
    inv = _try_decode_invite(code_s)
    if inv is not None:
        pwd = password if isinstance(password, str) and password else inv.get("password", "")
        t = {"mode": inv["mode"], "address": inv["address"], "room_code": inv.get("room_code") or "",
             "relay_addr": "", "server_name": inv.get("server_name") or _t("Sala Bease", "Bease room"),
             "password": (pwd or "")[:64], "public": bool(inv.get("public")),
             "players": 1, "max_players": int(inv.get("max_players") or 8),
             "cheats": bool(inv.get("cheats")),
             "invite_code": code_s, "target_kind": "invite", "id": inv.get("id") or "invite"}
        return t, None
    raw = _normalize_room_code(code_s)
    if raw:
        entry = _listed_entry(code=raw)
        pwd = (password if isinstance(password, str) else "")[:64]
        t = {"mode": "room_code", "address": "", "room_code": raw,
             "relay_addr": (entry or {}).get("relay_addr") or "",
             "server_name": _t("Sala " + _format_room_code(raw), "Room " + _format_room_code(raw)),
             "password": pwd, "public": False, "players": 1, "max_players": 8, "invite_code": "",
             "cheats": _wanted_cheats(entry, cheats), "target_kind": "code", "id": raw}
        addr = _valid_hostport(entry.get("address") or "") if entry and entry.get("is_dedicated") else None
        if addr:  # una sala alojada por Bease no esta en los relays: hay que ir a su servidor
            words = str(entry.get("description") or "").split()
            if not pwd and "bp:d" in words:
                return None, {"ok": False, "error": "room_needs_invite", "message": _t(
                    "Esa sala es privada: pide a tu amigo que te mande \u00abCopiar invitaci\u00f3n\u00bb y p\u00e9gala entera.",
                    "That room is private: ask your friend for \u00abCopy invite\u00bb and paste the whole thing.")}
            if not pwd and "bp:c" in words:
                return None, {"ok": False, "error": "room_password_required", "message": _t(
                    "Esa sala tiene contrase\u00f1a: escr\u00edbela o pide la invitaci\u00f3n completa.",
                    "That room has a password: type it or ask for the full invite.")}
            t.update(mode="dedicated", address=addr, relay_addr="",
                     server_name=entry.get("name") or t["server_name"])
        return t, None
    hp = _valid_hostport(code_s)
    if hp:
        t = {"mode": "direct_ip", "address": hp, "room_code": "", "relay_addr": "",
             "server_name": hp, "password": (password if isinstance(password, str) else "")[:64],
             "public": False, "players": 1, "max_players": 8, "invite_code": "",
             "cheats": _wanted_cheats(_listed_entry(address=hp), cheats),
             "target_kind": "code", "id": hp}
        return t, None
    return None, {"ok": False, "error": "invalid_code",
                  "message": _t("Codigo no valido: usa invitacion, codigo de sala de 6 caracteres o ip:puerto.",
                                "Invalid code: use an invite, a 6-character room code, or ip:port.")}


def _try_decode_invite(text):
    if not isinstance(text, str):
        return None
    s = text.strip()
    if len(s) < 16 or len(s) > 512 or not re.fullmatch(r"[A-Za-z0-9_-]+", s):
        return None
    raw = _b64url_decode(s)
    if not raw or len(raw) > 600:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(obj, dict) or obj.get("v") != 1:
        return None
    addr_raw = obj.get("a")
    pw_raw = obj.get("p") if isinstance(obj.get("p"), str) else ""
    name_raw = obj.get("n") if isinstance(obj.get("n"), str) else _t("Sala Bease", "Bease room")
    name_raw = "".join(ch for ch in name_raw if ch.isprintable()).strip() or _t("Sala Bease", "Bease room")
    if addr_raw is not None:
        addr = _valid_hostport(addr_raw if isinstance(addr_raw, str) else "")
        if not addr:
            return None
        c6 = _normalize_room_code(obj.get("c") if isinstance(obj.get("c"), str) else "")
        return {"mode": "dedicated", "address": addr, "password": _truncate_utf8(pw_raw, 24),
                "server_name": _truncate_utf8(name_raw, 64), "public": bool(obj.get("pub")),
                "cheats": obj.get("ch") == 1,
                "max_players": 8, "id": "invite", "room_code": c6 or ""}
    c6 = _normalize_room_code(obj.get("c") if isinstance(obj.get("c"), str) else "")
    if c6:
        return {"mode": "room_code", "address": "", "password": _truncate_utf8(pw_raw, 24),
                "server_name": _truncate_utf8(name_raw, 64), "public": False,
                "cheats": obj.get("ch") == 1,
                "max_players": 8, "id": c6, "room_code": c6}
    return None


def _do_target_join(target):
    payload = _build_auto_join(target["mode"], target["server_name"], target.get("address", ""),
                               target.get("room_code", ""), target.get("password", ""),
                               target.get("relay_addr", ""))
    public_target = {k: v for k, v in target.items()
                     if k not in ("password", "password_required") and not k.startswith("_")}
    public_target["kind"] = target.get("target_kind") or public_target.get("kind") or "target"
    public_target.pop("target_kind", None)
    meta = {
        "server_name": target["server_name"], "public": bool(target.get("public")),
        "players": int(target.get("players") or 1), "max_players": int(target.get("max_players") or 8),
        "invite_code": target.get("invite_code") or "", "id": target.get("id") or target["mode"],
        "cheats": bool(target.get("cheats")),
    }
    return _start_autojoin(payload, public_target, meta)


def _join_request(data):
    err = _require_discord()
    if err:
        return 403, err
    gate = _menyoo_gate()
    if gate:
        return gate
    global _LAST_ERROR
    kind = data.get("kind")
    if kind == "server":
        sid = str(data.get("id") if data.get("id") is not None else "").strip()
        if not re.fullmatch(r"[0-9]{1,20}", sid):
            return 400, {"ok": False, "error": "invalid_server_id",
                         "message": _t("ID de servidor no valido.", "Invalid server ID.")}
        with _SERVERS_LOCK:
            entry = next((s for s in _SERVERS if str(s.get("id")) == sid), None)
            refreshing = _SERVERS_REFRESHING
        if entry is None:
            if not refreshing:
                _start_refresh()
            _wait_refresh(3.3)
            with _SERVERS_LOCK:
                entry = next((s for s in _SERVERS if str(s.get("id")) == sid), None)
                empty = not _SERVERS
                serr = _SERVERS_ERROR
            if entry is None:
                if empty and serr:
                    with _LOCK:
                        _LAST_ERROR = serr
                    return 502, {"ok": False, "error": "relays_unreachable", "message": serr}
                return 404, {"ok": False, "error": "server_not_found",
                             "message": _t("Ese servidor ya no esta en la lista; pulsa refrescar.",
                                           "That server is no longer in the list; press refresh.")}
        password = data.get("password") if isinstance(data.get("password"), str) else ""
        if entry.get("is_dedicated"):
            addr = _valid_hostport(entry.get("address") or "")
            if not addr:
                return 502, {"ok": False, "error": "bad_server_address",
                             "message": _t("El servidor dedicado no tiene una direccion valida.",
                                           "The dedicated server does not have a valid address.")}
            target = {"mode": "dedicated", "address": addr, "room_code": entry.get("room_code") or "",
                      "relay_addr": "", "server_name": entry.get("name") or _t("Servidor", "Server"),
                      "password": password[:64], "public": bool(entry.get("is_public")),
                      "players": int(entry.get("players") or 1),
                      "max_players": int(entry.get("max_players") or 8),
                      "invite_code": "", "cheats": _wanted_cheats(entry, data.get("cheats")), "target_kind": "server",
                      "id": sid, "_entry_id": sid}
        else:
            raw = _normalize_room_code(entry.get("room_code") or "")
            if not raw:
                return 502, {"ok": False, "error": "bad_server_entry",
                             "message": _t("El servidor no tiene codigo de sala utilizable.",
                                           "The server has no usable room code.")}
            target = {"mode": "room_code", "address": "", "room_code": raw,
                      "relay_addr": entry.get("relay_addr") or "", "server_name": entry.get("name") or _t("Servidor", "Server"),
                      "password": password[:64], "public": bool(entry.get("is_public")),
                      "players": int(entry.get("players") or 1),
                      "max_players": int(entry.get("max_players") or 8),
                      "invite_code": "", "cheats": _wanted_cheats(entry, data.get("cheats")), "target_kind": "server",
                      "id": sid, "_entry_id": sid}
        return _do_target_join(target)
    if kind == "code":
        code_s = data.get("code")
        if not isinstance(code_s, str):
            return 400, {"ok": False, "error": "invalid_code",
                         "message": _t("Falta el codigo.", "The code is missing.")}
        code_s = code_s.strip()
        if not code_s or len(code_s) > 1024 or any(ord(c) < 32 for c in code_s):
            return 400, {"ok": False, "error": "invalid_code",
                         "message": _t("Codigo no valido.", "Invalid code.")}
        password = data.get("password") if isinstance(data.get("password"), str) else ""
        target, terr = _resolve_code(code_s, password, data.get("cheats"))
        if terr:
            return 400, terr
        return _do_target_join(target)
    if kind == "friend":
        uid = str(data.get("user_id") if data.get("user_id") is not None else "").strip()
        if not re.fullmatch(r"[0-9]{5,25}", uid):
            return 400, {"ok": False, "error": "invalid_user_id",
                         "message": _t("ID de amigo no v\u00e1lido.", "Invalid friend ID.")}
        friend = None
        with _LOCK:
            friend = next((dict(f) for f in (_SESSION.get("friends") or []) if str(f.get("id")) == uid), None)
        if friend is None:
            _kick_friends_refresh(force=True)
            deadline = time.time() + 1.6
            while time.time() < deadline:
                time.sleep(0.12)
                with _LOCK:
                    friend = next((dict(f) for f in (_SESSION.get("friends") or []) if str(f.get("id")) == uid), None)
                if friend is not None:
                    break
        if friend is None:
            return 404, {"ok": False, "error": "friend_not_found",
                         "message": _t("Ese amigo no esta en tu lista de Discord.",
                                       "That friend is not in your Discord list.")}
        if not friend.get("playing"):
            return 409, {"ok": False, "error": "friend_not_playing",
                         "message": _t("Ese amigo no esta jugando a Bease ahora mismo.",
                                       "That friend is not playing Bease right now.")}
        candidates = [str(friend.get("join_code") or "").strip(), str(friend.get("room_code") or "").strip()]
        target = None
        terr = None
        for cand in candidates:
            if not cand or len(cand) > 512:
                continue
            password = data.get("password") if isinstance(data.get("password"), str) else ""
            t, _e = _resolve_code(cand, password, data.get("cheats"))
            if t is not None:
                target = t
                break
        if target is None:
            return 404, {"ok": False, "error": "friend_no_join_code",
                         "message": _t("Ese amigo no comparte un codigo de sala valido.",
                                       "That friend is not sharing a valid room code.")}
        target["target_kind"] = "friend"
        target["id"] = uid
        return _do_target_join(target)
    return 400, {"ok": False, "error": "invalid_kind",
                 "message": _t("Tipo de union no valido.", "Invalid join type.")}


# --------------------------------------------------------------------------- rooms
def _find_free_udp_port(host, start, count=48):
    for port in range(start, start + count):
        if port > 65535:
            break
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.bind((host, port))
            return port
        except OSError:
            continue
        finally:
            try:
                s.close()
            except OSError:
                pass
    return None


def _toml_str(s):
    return json.dumps(str(s), ensure_ascii=False)


def _stop_room_server():
    global _ROOM_PROC, _ROOM_LOG_FH, _ROOM, _ROOM_INTERNAL
    with _LOCK:
        port = (_ROOM_INTERNAL or {}).get("port")
        proc = _ROOM_PROC
        _ROOM_PROC = None
        fh = _ROOM_LOG_FH
        _ROOM_LOG_FH = None
        _ROOM = None
        _ROOM_INTERNAL = None
    bease_portmap.close_port()
    if port:
        try:
            path = _auto_join_path()
            with open(path, "rb") as pending:
                stale = json.loads(pending.read(4096).decode("utf-8")).get("address") == f"127.0.0.1:{port}"
            if stale:
                os.remove(path)
        except Exception:  # noqa: BLE001
            pass
    if proc is not None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001
            pass
    if fh is not None:
        try:
            fh.close()
        except Exception:  # noqa: BLE001
            pass


def _dedicated_fail(msg, log_tail=""):
    global _LAST_ERROR
    with _LOCK:
        _LAST_ERROR = msg
    out = {"ok": False, "error": "dedicated_start_failed", "message": msg, "room": None,
           "host_instructions": _host_instructions()}
    if log_tail:
        out["log_tail"] = log_tail[-600:]
    return 503, out


def _is_lan_ip(ip):
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return True


def _room_reach(firewall, mapped, pub_ip, port):
    """Aviso para el host si es probable que los amigos no puedan entrar."""
    notes = []
    if firewall == "denied":
        notes.append(_t("Windows no dio permiso al firewall: cierra la sala, vuelve a crearla y acepta el aviso.",
                        "Windows did not allow the firewall rule: close the room, create it again and accept the prompt."))
    if _is_lan_ip(pub_ip):
        notes.append(_t("No se pudo averiguar tu IP publica: el codigo solo servira en tu red local.",
                        "Your public IP could not be found: the code will only work on your local network."))
    if mapped["upnp"] == "ok" and bease_portmap.behind_cgnat(mapped["external_ip"], pub_ip):
        notes.append(_t("Tu operadora comparte tu IP (CGNAT): es probable que nadie pueda entrar desde fuera. Pide una IP publica o que cree la sala otro.",
                        "Your provider shares your IP (CGNAT): outside players will probably be unable to join. Ask for a public IP or let someone else host."))
    elif mapped["upnp"] in ("unavailable", "refused"):
        notes.append(_t(f"El router no dejo abrir el puerto solo: activa UPnP en el router o abre el puerto UDP {port}.",
                        f"The router did not let Bease open the port: enable UPnP on the router or forward UDP port {port}."))
    relay_hint = mapped["upnp"] in ("unavailable", "refused") or _is_lan_ip(pub_ip) or (
        mapped["upnp"] == "ok" and bease_portmap.behind_cgnat(mapped["external_ip"], pub_ip))
    if relay_hint:
        notes.append(_t("Sin abrir puertos: en Online tienes como crear la sala por relay desde el juego.",
                        "Without opening ports: see Online for how to host through a relay from the game."))
    return {"firewall": firewall, "upnp": mapped["upnp"], "warning": " ".join(notes),
            "relay_hint": bool(relay_hint)}


def _log_reach(firewall, mapped, stun_ok, pub_ip, port):
    """Una linea en bease.log por sala creada, sin claves ni direcciones."""
    cgnat = mapped["upnp"] == "ok" and bease_portmap.behind_cgnat(mapped["external_ip"], pub_ip)
    line = "%s sala: puerto=%s firewall=%s upnp=%s stun=%s cgnat=%s %s\n" % (
        time.strftime("%Y-%m-%d %H:%M:%S"), port, firewall, mapped["upnp"], "ok" if stun_ok else "no",
        "si" if cgnat else "no", mapped.get("detail") or "")
    try:
        with open(os.path.join(_srv().DATA_DIR, "bease.log"), "a", encoding="utf-8") as fh:
            fh.write(line)
    except (OSError, AttributeError):
        pass


def _relay_room_path():
    return os.path.join(os.path.dirname(_auto_join_path()), "bease_room.json")


def _room_relay(data):
    """Pide al menu del juego una sala por relay (sin abrir puertos). El codigo lo devuelve el propio menu."""
    err = _require_discord()
    if err:
        return 403, err
    gate = _menyoo_gate()
    if gate:
        return gate
    srv = _srv()
    with _LOCK:
        if _ROOM or _PENDING:
            return 409, {"ok": False, "error": "already_in_room",
                         "message": _t("Sal primero de la sala en la que est\u00e1s.", "Leave your current room first.")}
    _gta, gerr = _validate_gta()
    if gerr:
        return 409, {"ok": False, "error": "game_unavailable", "message": gerr}
    cheats = data.get("cheats") is True
    running = bool(srv.game_running())
    if running and srv.LAUNCH_CHEATS is not cheats:
        return 409, {"ok": False, "error": "restart_required", "message": _t(
            "Cierra el juego y vuelve a crear la sala: cambia si hay cheats o no.",
            "Close the game and create the room again: it changes whether cheats are on.")}
    pw = data.get("password") if isinstance(data.get("password"), str) else ""
    payload = _build_auto_join("host_relay", "Relay", password=_truncate_utf8("".join(c for c in pw if c.isprintable()).strip(), 24))
    try:
        if os.path.isfile(_relay_room_path()):
            os.remove(_relay_room_path())
        _write_auto_join(payload)
    except OSError as exc:
        return 500, {"ok": False, "error": "auto_join_write_failed",
                     "message": _t(f"No se pudo escribir auto_join.json: {exc}", f"Could not write auto_join.json: {exc}")}
    if not running:
        ok, msg = srv.launch_game(srv.online_console(), cheats=cheats)
        if not ok:
            try:
                os.remove(_auto_join_path())
            except OSError:
                pass
            return 409, {"ok": False, "error": "launch_failed", "message": msg}
    return 200, {"ok": True, "launching": not running}


def _relay_state():
    """El codigo que ha escrito el menu, si ya lo hay."""
    try:
        with open(_relay_room_path(), "rb") as fh:
            data = json.loads(fh.read(4096).decode("utf-8"))
        code, error = str(data.get("code") or "")[:32], str(data.get("error") or "")[:160]
    except (OSError, ValueError, UnicodeError, AttributeError):
        return 200, {"ok": True, "ready": False}
    return 200, {"ok": True, "ready": True, "code": code, "error": error}


def _room_create(data):
    err = _require_discord()
    if err:
        return 403, err
    gate = _menyoo_gate()
    if gate:
        return gate
    global _ROOM, _ROOM_INTERNAL, _ROOM_PROC, _ROOM_LOG_FH, _LAST_ERROR, _PENDING
    srv = _srv()
    with _LOCK:
        user = dict(_SESSION.get("user") or {})
        uid = _PLAYER_UID
    display = str(_own_nick() or user.get("display_name") or user.get("username") or _t("Jugador", "Player"))
    nm = data.get("name")
    if not isinstance(nm, str):
        nm = ""
    nm = "".join(ch for ch in nm if ch.isprintable()).strip()
    if not nm:
        nm = display
    nm = re.sub(r"\s+", " ", nm)
    room_name = _truncate_utf8("Bease \u00b7 " + nm, 40)
    try:
        max_players = int(data.get("max_players", 8))
    except (TypeError, ValueError):
        return 400, {"ok": False, "error": "invalid_max_players",
                     "message": _t("max_players debe ser un numero.", "max_players must be a number.")}
    max_players = max(2, min(16, max_players))
    public = bool(data.get("public", False))
    pw_raw = data.get("password")
    if not isinstance(pw_raw, str):
        pw_raw = ""
    pw_raw = "".join(ch for ch in pw_raw if ch.isprintable()).strip()
    password = _truncate_utf8(pw_raw, 24)
    cheats = data.get("cheats") is True
    code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
    friend_ident = _friend_identity_load()
    friend_pub = friend_ident["pub"]
    if password:
        bp = "c"
    elif public:
        password = ""
        bp = "o"
    else:
        password = _friend_derive_password(friend_ident["secret"], code)
        bp = "d"

    host = (os.environ.get("BEASE_ONLINE_BIND_HOST") or "0.0.0.0").strip() or "0.0.0.0"
    try:
        start_port = int(os.environ.get("BEASE_ONLINE_PORT_START") or 27025)
    except ValueError:
        start_port = 27025
    exe = os.path.join(srv.APP_DIR, "online", "menyoo-server.exe")
    if not os.path.isfile(exe):
        return _dedicated_fail(_t(f"No se encontro {exe}.", f"Could not find {exe}."))

    _stop_room_server()
    port = _find_free_udp_port(host, start_port)
    if port is None:
        return _dedicated_fail(_t(f"No hay ningun puerto UDP libre desde {start_port}.",
                                  f"No free UDP port starting at {start_port}."))
    runtime = os.path.join(srv.DATA_DIR, "online_room")
    data_dir = os.path.join(runtime, "data")
    try:
        if os.path.isdir(runtime):
            shutil.rmtree(runtime)
        os.makedirs(data_dir, exist_ok=True)
        # reglas de Bease: sin recursos Lua (nada de /car, /tp ni /pay en el chat)
        os.makedirs(os.path.join(runtime, "resources"), exist_ok=True)
    except OSError as exc:
        return _dedicated_fail(_t(f"No se pudo preparar la carpeta runtime de la sala: {exc}",
                                  f"Could not prepare the room runtime folder: {exc}"))
    if "BEASE_MASTER_RELAYS" in os.environ:
        master_relays = [x.strip() for x in os.environ.get("BEASE_MASTER_RELAYS", "").split(",") if x.strip()]
    else:
        master_relays = list(OFFICIAL_MASTER_RELAYS)
    room_desc = _t(f"Sala {'publica' if public else 'privada'} de Bease",
                   f"{'Public' if public else 'Private'} Bease room")
    description = _truncate_utf8(
        f"bease-code:{code} bc:{friend_pub} bp:{bp} ch:{int(cheats)} \u00b7 " + room_desc, 96)
    tags = "bease,publica" if public else "bease,privada"
    toml_lines = [
        f"name = {_toml_str(room_name)}",
        f"description = {_toml_str(description)}",
        f"tags = {_toml_str(tags)}",
        f"host_name = {_toml_str(_truncate_utf8(_sanitize_display_name(display), 20))}",
        f"bind_addr = {_toml_str(f'{host}:{port}')}",
        'public_addr = ""',
        f"max_players = {int(max_players)}",
        f"password = {_toml_str(password)}",
        "public = true",
        "friendly_fire = false",
        f"fair_play_no_godmode = {'false' if cheats else 'true'}",  # sin cheats: lo impone el servidor
        "master_relays = [" + ", ".join(_toml_str(x) for x in master_relays) + "]",
        f"admins = [{_toml_str(uid)}]",
        'db_path = "data/menyoo_server.db"',
        'resources_dir = "resources"',
        "autosave_secs = 30",
        "heartbeat_secs = 12",
        f"peer_timeout_secs = {ROOM_PEER_TIMEOUT_SECS}",
        "",
    ]
    toml_path = os.path.join(runtime, "server.toml")
    log_path = os.path.join(runtime, "server.log")
    try:
        with open(toml_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(toml_lines))
        fh_log = open(log_path, "wb")
    except OSError as exc:
        return _dedicated_fail(_t(f"No se pudo escribir la config de la sala: {exc}",
                                  f"Could not write the room config: {exc}"))
    firewall = bease_portmap.ensure_firewall(exe)
    log_tail = ""
    try:
        proc = subprocess.Popen([exe, "--config", toml_path], cwd=runtime,
                                stdin=subprocess.DEVNULL, stdout=fh_log, stderr=subprocess.STDOUT,
                                creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP)
    except OSError as exc:
        try:
            fh_log.close()
        except OSError:
            pass
        return _dedicated_fail(_t(f"No se pudo lanzar menyoo-server.exe: {exc}",
                                  f"Could not launch menyoo-server.exe: {exc}"))
    started = False
    deadline = time.monotonic() + 4.5
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        try:
            with open(log_path, "rb") as fh:
                log_tail = fh.read(8192).decode("utf-8", "replace")
        except OSError:
            log_tail = ""
        if "listening on" in log_tail:
            started = True
            break
        time.sleep(0.12)
    if not started:
        try:
            with open(log_path, "rb") as fh:
                log_tail = fh.read(8192).decode("utf-8", "replace")
        except OSError:
            pass
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:  # noqa: BLE001
            pass
        try:
            fh_log.close()
        except OSError:
            pass
        tail = log_tail.strip().splitlines()[-4:] if log_tail.strip() else []
        return _dedicated_fail(_t(f"menyoo-server.exe no arranco en el puerto {port}.",
                                  f"menyoo-server.exe did not start on port {port}."), "\n".join(tail))

    stun_addr = _stun_public_addr()
    pub_ip = _wire_ip(stun_addr) or _local_outbound_ip()
    invite_addr = f"[{pub_ip}]:{port}" if ":" in pub_ip else f"{pub_ip}:{port}"
    with _LOCK:
        _ROOM_PROC = proc
        _ROOM_LOG_FH = fh_log
    mapped = bease_portmap.open_port(port)
    with _LOCK:
        cancelled = _ROOM_PROC is not proc
    if cancelled:
        bease_portmap.close_port()
        return _dedicated_fail(_t("La sala se cerro mientras se creaba.", "The room was closed while it was being created."))
    # sin IP publica por STUN, sirve la que da el router
    if _is_lan_ip(pub_ip) and mapped["external_ip"] and not _is_lan_ip(mapped["external_ip"]) \
            and not bease_portmap.behind_cgnat(mapped["external_ip"], ""):
        pub_ip = mapped["external_ip"]
        invite_addr = f"{pub_ip}:{port}"
    reach = _room_reach(firewall, mapped, pub_ip, port)
    _log_reach(firewall, mapped, bool(stun_addr), pub_ip, port)
    inv_obj = {"v": 1, "a": invite_addr, "p": password, "n": room_name, "c": code, "ch": int(cheats)}
    invite_code = _b64url_encode(json.dumps(inv_obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    now = int(time.time())
    room_id = "room_" + code + "_" + secrets.token_hex(3)
    room_obj = {"id": room_id, "name": room_name, "code": code, "invite_code": invite_code,
                "players": 1, "max_players": max_players, "public": public, "address": invite_addr,
                "is_host": True, "created_at": now, "pid": proc.pid, "reach": reach, "cheats": cheats}
    internal = {"mode": "dedicated", "password": password, "pid": proc.pid, "port": port,
                "runtime": runtime, "db_path": os.path.join(data_dir, "menyoo_server.db"),
                "invite_addr": invite_addr, "log_path": log_path}
    with _LOCK:
        _ROOM = room_obj
        _ROOM_INTERNAL = internal
    auto_payload = _build_auto_join("dedicated", room_name, f"127.0.0.1:{port}", code, password, "")
    public_target = {"kind": "room", "id": room_id, "name": room_name, "mode": "dedicated",
                     "address": f"127.0.0.1:{port}", "room_code": code, "relay_addr": "",
                     "public": public, "players": 1, "max_players": max_players,
                     "invite_code": invite_code}
    meta = {"server_name": room_name, "public": public, "players": 1, "max_players": max_players,
            "invite_code": invite_code, "id": room_id, "cheats": cheats}
    code_http, resp = _start_autojoin(auto_payload, public_target, meta)
    if code_http != 200:
        _stop_room_server()
        with _LOCK:
            _PENDING = None
        return code_http, resp
    _PRESENCE_DIRTY.set()
    return 200, {"ok": True, "room": _room_public(), "auto_join": resp["auto_join"],
                 "launching": resp["launching"], "already_running": resp["already_running"],
                 "message": resp.get("message", "")}


def _room_register(data):
    err = _require_discord()
    if err:
        return 403, err
    gate = _menyoo_gate()
    if gate:
        return gate
    global _ROOM, _ROOM_INTERNAL, _PENDING
    code = _normalize_room_code(data.get("code") if isinstance(data.get("code"), str) else "")
    if not code:
        return 400, {"ok": False, "error": "invalid_code",
                     "message": _t("Codigo de sala no valido (6 caracteres A-Z/2-9 sin 0,1,I,O).",
                                   "Invalid room code (6 characters A-Z/2-9 without 0,1,I,O).")}
    try:
        running = bool(_srv().game_running())
    except Exception:  # noqa: BLE001
        running = False
    if not running:  # la sesion vive en el juego: sin juego, el codigo ya no sirve
        return 409, {"ok": False, "error": "game_not_running",
                     "message": _t("Abre el juego, crea la sala y registra el codigo mientras sigue abierto.",
                                   "Open the game, host the room and register the code while it is still open.")}
    pw_raw = data.get("password")
    pw = _truncate_utf8("".join(ch for ch in pw_raw if ch.isprintable()).strip(), 24) if isinstance(pw_raw, str) else ""
    public = bool(data.get("public", False))
    try:
        max_players = int(data.get("max_players", 8))
    except (TypeError, ValueError):
        max_players = 8
    max_players = max(2, min(16, max_players))
    name = _truncate_utf8(_t("Sala " + _format_room_code(code), "Room " + _format_room_code(code)), 40)
    _stop_room_server()
    now = int(time.time())
    room_id = "reg_" + code + "_" + secrets.token_hex(2)
    room_obj = {"id": room_id, "name": name, "code": code, "invite_code": code, "players": 1,
                "max_players": max_players, "public": public, "address": "", "is_host": True,
                "created_at": now, "pid": None}
    cheats = data.get("cheats")
    if isinstance(cheats, bool):  # sala creada desde Bease: la invitacion lleva los cheats y la clave
        inv = {"v": 1, "p": pw, "n": name, "c": code, "ch": int(cheats)}
        room_obj["cheats"] = cheats
        room_obj["invite_code"] = _b64url_encode(
            json.dumps(inv, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    internal = {"mode": "registered", "password": pw, "pid": None, "seen_running": True}
    with _LOCK:
        _ROOM = room_obj
        _ROOM_INTERNAL = internal
    # La sesion la hospeda el propio juego (relay de Menyoo): Bease solo guarda el codigo
    # para invitar. No escribe auto_join ni lanza nada.
    with _LOCK:
        _PENDING = None
    _PRESENCE_DIRTY.set()
    return 200, {"ok": True, "room": _room_public(),
                 "message": _t("Codigo registrado. Ya puedes copiar la invitacion.",
                               "Code registered. You can now copy the invite.")}


def _room_leave(data):
    global _PENDING, _INCOMING
    _stop_room_server()
    with _LOCK:
        _PENDING = None
        _INCOMING = None
    _PRESENCE_DIRTY.set()
    try:
        _sync_presence(force=True)
    except Exception:  # noqa: BLE001
        pass
    return 200, {"ok": True}


def _room_invite(data):
    uid = str(data.get("user_id") if data.get("user_id") is not None else "").strip()
    if not re.fullmatch(r"[0-9]{5,25}", uid):
        return 400, {"ok": False, "error": "invalid_user_id",
                     "message": _t("ID de usuario de Discord no valido.", "Invalid Discord user ID.")}
    with _LOCK:
        room = _ROOM
        pend = _PENDING
    invite = ""
    if room:
        invite = str(room.get("invite_code") or "")
    if not invite and pend:
        invite = str(pend.get("invite_code") or "")
    if not invite:
        return 400, {"ok": False, "error": "no_room",
                     "message": _t("No hay ninguna sala activa que invitar.",
                                   "There is no active room to invite to.")}
    try:
        _sync_presence(force=True)
    except Exception:  # noqa: BLE001
        pass
    sent = False
    conn = None
    try:
        conn = _rpc_ensure()
    except Exception:  # noqa: BLE001
        conn = None
    if conn is not None:
        try:
            sent = bool(conn.send_join_invite(uid))
        except Exception:  # noqa: BLE001
            sent = False
    return 200, {"ok": True, "sent_via_discord": sent, "invite_code": invite,
                 "method": "rpc" if sent else "code"}


# --------------------------------------------------------------------------- worker / state / dispatch
def _cleanup_state():
    global _PENDING, _INCOMING, _OAUTH, _LAST_GAME_CHECK, _LAST_GAME_RUNNING, _LAST_GAME_RUNNING_AT
    now = time.time()
    expired_mgr = None
    with _OAUTH_LOCK:
        mgr = _OAUTH
        if mgr is not None and now - float(mgr.get("created_at") or now) > OAUTH_READY_TTL:
            _OAUTH = None
            expired_mgr = mgr
    if expired_mgr is not None:
        _finish_oauth_error(expired_mgr, "oauth_timeout")
        threading.Thread(target=_teardown_oauth, args=(expired_mgr,), daemon=True).start()
    with _LOCK:
        inc = _INCOMING
        if inc is not None and now - float(inc.get("received_at") or now) > _INCOMING_TTL:
            _INCOMING = None
        pending = _PENDING
        room_internal = _ROOM_INTERNAL
        need_check = now - _LAST_GAME_CHECK >= 1.2
        if need_check:
            _LAST_GAME_CHECK = now
    if not pending and not room_internal:
        return
    running = None
    if need_check:
        try:
            running = bool(_srv().game_running())
        except Exception:  # noqa: BLE001
            running = None
        with _LOCK:
            _LAST_GAME_RUNNING = running
            _LAST_GAME_RUNNING_AT = now
    if pending:
        clear = False
        if not pending.get("seen_running") and now > float(pending.get("expires_at") or 0):
            clear = True
        elif running is not None:
            if pending.get("already_running") or pending.get("seen_running"):
                if not running:
                    clear = True
            else:
                if running:
                    with _LOCK:
                        pending["seen_running"] = True
                elif now - float(pending.get("started_at") or now) > 35.0:
                    clear = True
        if clear:
            with _LOCK:
                if _PENDING is pending:
                    _PENDING = None
            _PRESENCE_DIRTY.set()
    # Sala que alojas: si saliste del juego (cerraste VODKA o saliste desde Menyoo sin volver
    # a Bease), se nota y se cierra el servidor dedicado en vez de dejarlo huerfano.
    if room_internal and running is not None:
        if running:
            with _LOCK:
                if _ROOM_INTERNAL is room_internal:
                    room_internal["seen_running"] = True
        elif room_internal.get("seen_running"):
            _stop_room_server()
            _PRESENCE_DIRTY.set()
            try:
                bease_toast.show(_t("Saliste de tu sala", "You left your room"),
                                  _t("Se cerró porque saliste del juego.", "It closed because you left the game."),
                                  "info")
            except Exception:  # noqa: BLE001
                pass


def _state_dict():
    _ensure_boot()
    _ensure_worker()
    _cleanup_state()
    _maybe_auto_refresh()
    _kick_friends_refresh()
    with _SERVERS_LOCK:
        servers = [dict(s, tags=list(s.get("tags") or [])) for s in _SERVERS]
        relays = [dict(r) for r in _RELAYS]
        updated = _SERVERS_UPDATED
        refreshing = _SERVERS_REFRESHING
        serr = _SERVERS_ERROR
    with _LOCK:
        last_error = _LAST_ERROR
        incoming = {k: _INCOMING[k] for k in ("id", "kind", "label", "accepted", "error")} if _INCOMING else None
        notice = dict(_NOTICE) if _NOTICE else None
    return {
        "ok": True,
        "discord": _discord_public(),
        "servers": servers,
        "relays": relays,
        "servers_updated": updated,
        "servers_refreshing": refreshing,
        "servers_error": serr,
        "room": _room_public(),
        "friends": _friends_public(),
        "bease_friends": _friends_view(),
        "menyoo": _menyoo_state_safe(),
        "online_required": True,
        "pending_join": _pending_public(),
        "last_error": last_error,
        "incoming_join": incoming,
        "notice": notice,
    }


def _handle_refresh(data):
    _start_refresh()
    return 200, {"ok": True, "refreshing": True}


def _worker_loop():
    while not _SHUTDOWN_DONE:
        try:
            _cleanup_state()
            _kick_friends_refresh()
            if isinstance(_SESSION.get("user"), dict):
                _rpc_ensure()  # sin conexion no llega el "Unirse" (lleva su propio freno)
                _process_incoming()
            _sync_presence()
            _sync_friend_presence()
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.35)


def _ensure_worker():
    global _WORKER_STARTED
    if _WORKER_STARTED:
        return
    with _WORKER_LOCK:
        if _WORKER_STARTED:
            return
        _WORKER_STARTED = True
    threading.Thread(target=_worker_loop, daemon=True, name="bease-online-worker").start()


def quick_summary():
    try:
        _ensure_boot()
        with _LOCK:
            return {"configured": bool(_client_id()),
                    "logged_in": isinstance(_SESSION.get("user"), dict),
                    "mode": _SESSION.get("mode") if isinstance(_SESSION.get("user"), dict) else "none",
                    "room": bool(_ROOM), "pending_join": bool(_PENDING)}
    except Exception:  # noqa: BLE001
        return {"configured": False, "logged_in": False, "mode": "none", "room": False, "pending_join": False}


def dispatch(method, path, data=None):
    _ensure_boot()
    _ensure_worker()
    data = data if isinstance(data, dict) else {}
    if method == "GET":
        if path == "/api/online/state":
            return 200, _state_dict()
        if path == "/api/online/relay":
            return _relay_state()
        return 404, {"ok": False, "error": "not_found"}
    if method == "POST":
        if path == "/api/online/servers/refresh":
            return _handle_refresh(data)
        if path == "/api/online/discord/config":
            return _discord_config(data)
        if path == "/api/online/discord/login":
            return _discord_login(data)
        if path == "/api/online/discord/logout":
            return _discord_logout(data)
        if path == "/api/online/join":
            return _join_request(data)
        if path == "/api/online/room/relay":
            return _room_relay(data)
        if path == "/api/online/room/create":
            return _room_create(data)
        if path == "/api/online/incoming":
            return _incoming_answer(data)
        if path == "/api/online/friends/offer":
            return _friend_offer(data)
        if path == "/api/online/room/register":
            return _room_register(data)
        if path == "/api/online/room/leave":
            return _room_leave(data)
        if path == "/api/online/room/invite":
            return _room_invite(data)
        if path == "/api/online/friends/add":
            return _friend_add(data)
        if path == "/api/online/friends/remove":
            return _friend_remove(data)
        if path == "/api/online/friends/rename":
            return _friend_rename(data)
        if path == "/api/online/profile/nick":
            return _set_own_nick(data)
        if path == "/api/online/friends/rotate":
            return _friend_rotate(data)
        if path == "/api/online/friends/invite":
            return _friend_invite(data)
        if path == "/api/online/friends/join":
            return _friends_join(data)
        return 404, {"ok": False, "error": "not_found"}
    return 405, {"ok": False, "error": "method_not_allowed"}


# --------------------------------------------------------------------------- shutdown
def _atexit_shutdown():
    try:
        shutdown()
    except Exception:  # noqa: BLE001
        pass


def shutdown():
    global _SHUTDOWN_DONE, _PENDING, _INCOMING, _RPC, _OAUTH
    _SHUTDOWN_DONE = True
    _stop_room_server()
    with _LOCK:
        conn = _RPC
        _RPC = None
        _PENDING = None
        _INCOMING = None
    if conn is not None:
        try:
            conn.set_activity(None)
        except Exception:  # noqa: BLE001
            pass
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    with _OAUTH_LOCK:
        mgr = _OAUTH
        _OAUTH = None
    if mgr is not None:
        _teardown_oauth(mgr)
