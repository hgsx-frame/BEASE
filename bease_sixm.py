"""SixM integration for Bease.

Directory browsing, favourites, SixM Launcher detection/launch and SixM account
sign-in using the same loopback PKCE S256 flow as the official SixM Launcher.

Contracts observed on sixm.win / SixM Launcher 0.2.44 (2026-12-21):
- Directory: GET https://auth.sixm.win/v1/community/servers
  -> {"servers": [...], "nextCursor": str|null}; optional ?after=<cursor>.
- Discovery: GET https://auth.sixm.win/.well-known/sixm-accounts
  -> issuer, web.launcher_sign_in, launcher.token_endpoint, launcher.callback_path, launcher.pkce.
- Sign-in page: <launcher_sign_in>?port=<port>&state=<state>&code_challenge=<S256>
  -> redirects to http://127.0.0.1:<port><callback_path>?code=...&state=... (or ?error=...&state=...).
- Token exchange: POST <token_endpoint> JSON {"code", "code_verifier"}.
- Profile: GET https://auth.sixm.win/v1/me with Authorization: Bearer <token>.
- Deep link registered by the launcher: sixm://join/official-online (SixM.exe --from-browser).
  The 0.2.44 launcher exposes no public deep link for community servers. Direct join
  replicates what the launcher does after Join (observed in sixm_launcher.exe 0.2.44):
  POST <issuer>/v1/join-token JSON {"audience": "pin:<tls_pin>"} with Bearer session,
  then Private-Pair.ps1 -Role Player -LaunchHost -LauncherPid <Bease> -LauncherStartsGame
  -LoginStdin -TrustedPin <pin>, answering its start_game handshake with
  "game_starter:<pid>" and writing "sixm:<join token>" to its stdin when it asks for
  admission. The game is started by Start-VisibleGame.ps1 exactly as the launcher does.
"""

import base64
import ctypes
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
DIRECTORY_URL = "https://auth.sixm.win/v1/community/servers"
DISCOVERY_URL = "https://auth.sixm.win/.well-known/sixm-accounts"
EXPECTED_ISSUER = "https://auth.sixm.win"
EXPECTED_WEB_ORIGIN = "https://sixm.win"
OFFICIAL_URI = "sixm://join/official-online"
OFFICIAL_SERVER_ID = "sixm-official-online"
CACHE_TTL_S = 60.0
REFRESH_MIN_GAP_S = 10.0
LOGIN_TIMEOUT_S = 300.0
MAX_BODY_BYTES = 4 * 1024 * 1024
MAX_TOKEN_BYTES = 64 * 1024
MAX_PAGES = 20
DPAPI_ENTROPY = b"Bease.SixM.Session.v1"
JOIN_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]{16,4096}$")
JOIN_LINE_RE = re.compile(r"^sixm:[A-Za-z0-9._-]{16,4095}$")
JOIN_STATE_TEXT = {
    "validating_installation": "Comprobando la instalación de SixM…",
    "starting_game": "Iniciando el juego…",
    "waiting_for_runtime": "Esperando a que el juego cargue el personaje…",
    "admission_required": "Autenticando con tu cuenta de SixM…",
    "authenticating": "Iniciando sesión en el servidor…",
    "connecting": "Conectando al servidor con TLS fijado…",
    "preparing_character": "Preparando el personaje en el servidor…",
    "synchronising_world": "Sincronizando el mundo compartido…",
    "spawning": "Aplicando el punto de aparición…",
    "connected": "Conectado al servidor de SixM.",
    "online": "Conectado al servidor de SixM.",
    "disconnecting": "Desconectando del servidor…",
    "disconnected": "Desconectado. El juego sigue abierto.",
}

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:\[\]]{1,253}$")
_PIN_RE = re.compile(r"^sha256/[A-Za-z0-9+/=]{40,64}$")
_RELEASE_RE = re.compile(r"^release-[a-f0-9]{32}$")
_VERSION_RE = re.compile(r"^[0-9]+(?:\.[0-9]+){1,3}$")
_CODE_RE = re.compile(r"^[A-Za-z0-9._~+/=-]{8,1024}$")
_STATE_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


def _t(es: str, en: str) -> str:
    try:
        import bease_server
        return bease_server._t(es, en)
    except Exception:  # noqa: BLE001
        return es


def _bease_data_dir() -> str:
    home = os.environ.get("BEASE_HOME", "")
    if home:
        return os.path.join(home, "datos")
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Bease")


DATA_DIR = _bease_data_dir()
STORE_FILE = os.path.join(DATA_DIR, "sixm.json")
CACHE_FILE = os.path.join(DATA_DIR, "sixm_cache.json")

_STORE_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_REFRESH_LOCK = threading.Lock()
_REFRESH_DONE = threading.Event()
_LOGIN_LOCK = threading.Lock()
_JOIN_LOCK = threading.RLock()

_STORE = None
_CACHE = None
_REFRESHING = False
_LAST_TRY = 0.0
_LAST_ERROR = ""
_LOGIN = None
_JOIN = None


# --------------------------------------------------------------------------- basic helpers
def _clip(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    clean = "".join(ch for ch in value if ch >= " " and ch != "\x7f").strip()
    return clean[:limit]


def _clean_url(value, limit: int = 500) -> str:
    s = _clip(value, limit)
    if s.startswith("/"):
        s = EXPECTED_WEB_ORIGIN + s
    try:
        parts = urllib.parse.urlsplit(s)
        if parts.scheme in ("http", "https") and parts.netloc:
            return s
    except ValueError:
        pass
    return ""


def _https_url_on(value, host: str) -> str:
    s = _clean_url(value)
    try:
        parts = urllib.parse.urlsplit(s)
        if parts.scheme == "https" and (parts.hostname or "").lower() == host and parts.port is None:
            return s
    except ValueError:
        pass
    return ""


def _iso_to_epoch(value) -> int:
    s = _clip(value, 40)
    if not s:
        return 0
    try:
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return int(dt.timestamp())
    except (ValueError, OverflowError, OSError):
        return 0


def _atomic_write(path: str, data: bytes) -> None:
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


def _http_request(url: str, method: str = "GET", headers: dict | None = None,
                  body: bytes | None = None, timeout: float = 12.0,
                  max_bytes: int = MAX_BODY_BYTES) -> tuple[int, bytes]:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.netloc:
        raise ValueError("url_no_segura")
    h = {
        "Accept": "application/json",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "User-Agent": USER_AGENT,
        "Origin": EXPECTED_WEB_ORIGIN,
        "Referer": EXPECTED_WEB_ORIGIN + "/",
    }
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ValueError("respuesta_demasiado_grande")
        return int(getattr(resp, "status", 200) or 200), raw


def _http_error_message(exc: urllib.error.HTTPError) -> str:
    detail = ""
    try:
        raw = exc.read(16 * 1024)
        obj = json.loads(raw.decode("utf-8", "replace"))
        if isinstance(obj, dict):
            detail = _clip(obj.get("message") or obj.get("error_description") or obj.get("error") or "", 200)
    except Exception:  # noqa: BLE001
        detail = ""
    base = f"El servicio de SixM respondió HTTP {int(exc.code)}."
    return f"{base} {detail}".strip()


def _friendly_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return _http_error_message(exc)
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "El servicio de SixM tardó demasiado en responder."
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return "El servicio de SixM tardó demasiado en responder."
        return "No se pudo conectar con SixM. Revisa tu conexión a internet."
    if isinstance(exc, ValueError) and str(exc):
        return "Respuesta no válida de SixM."
    return "No se pudo completar la operación con SixM."


# --------------------------------------------------------------------------- DPAPI
class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes | None:
    if os.name != "nt":
        return None
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        buf = ctypes.create_string_buffer(data, len(data))
        blob_in = _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        blob_out = _DataBlob()
        ebuf = ctypes.create_string_buffer(DPAPI_ENTROPY, len(DPAPI_ENTROPY))
        entropy = _DataBlob(len(DPAPI_ENTROPY), ctypes.cast(ebuf, ctypes.POINTER(ctypes.c_char)))
        flags = 0x01  # CRYPTPROTECT_UI_FORBIDDEN
        if protect:
            ok = crypt32.CryptProtectData(ctypes.byref(blob_in), "Bease SixM session",
                                          ctypes.byref(entropy), None, None, flags,
                                          ctypes.byref(blob_out))
        else:
            ok = crypt32.CryptUnprotectData(ctypes.byref(blob_in), None,
                                            ctypes.byref(entropy), None, None, flags,
                                            ctypes.byref(blob_out))
        if not ok:
            return None
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))
    except Exception:  # noqa: BLE001
        return None


def _seal_token(token: str) -> str:
    raw = _dpapi(token.encode("utf-8"), True)
    if not raw:
        return ""
    return base64.b64encode(raw).decode("ascii")


def _unseal_token(sealed: str) -> str:
    try:
        raw = _dpapi(base64.b64decode(sealed.encode("ascii")), False)
        return raw.decode("utf-8") if raw else ""
    except Exception:  # noqa: BLE001
        return ""


# --------------------------------------------------------------------------- store
def _default_store() -> dict:
    return {"favs": [], "last_server": None, "account": None}


def _clean_account(obj) -> dict | None:
    if not isinstance(obj, dict):
        return None
    sealed = obj.get("sealed")
    if not isinstance(sealed, str) or not (32 <= len(sealed) <= 4096):
        return None
    user = obj.get("user") if isinstance(obj.get("user"), dict) else {}
    clean_user = {
        "player_id": _clip(user.get("player_id"), 64),
        "display_name": _clip(user.get("display_name"), 64) or "Cuenta SixM",
        "avatar": _clip(user.get("avatar"), 300),
    }
    issuer = _https_url_on(obj.get("issuer"), "auth.sixm.win") or EXPECTED_ISSUER
    saved_at = obj.get("saved_at") if isinstance(obj.get("saved_at"), (int, float)) else 0
    return {"sealed": sealed, "user": clean_user, "issuer": issuer, "saved_at": saved_at}


def _load_store() -> dict:
    global _STORE
    if _STORE is not None:
        return _STORE
    data = _default_store()
    try:
        with open(STORE_FILE, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        if isinstance(obj, dict):
            favs = obj.get("favs") if isinstance(obj.get("favs"), list) else []
            cleaned = []
            for item in favs:
                if isinstance(item, str) and _ID_RE.match(item) and item not in cleaned:
                    cleaned.append(item)
            data["favs"] = cleaned[:200]
            last = obj.get("last_server")
            data["last_server"] = last if isinstance(last, str) and _ID_RE.match(last) else None
            data["account"] = _clean_account(obj.get("account"))
    except FileNotFoundError:
        pass
    except Exception:  # noqa: BLE001
        data = _default_store()
    _STORE = data
    return _STORE


def _save_store() -> None:
    with _STORE_LOCK:
        data = _load_store()
        _atomic_write(STORE_FILE, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def _servers_snapshot() -> list:
    with _CACHE_LOCK:
        cache = _load_cache()
        return list(cache.get("servers") or [])


def _default_cache() -> dict:
    return {"updated": 0.0, "servers": [], "error": ""}


def _load_cache() -> dict:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    cache = _default_cache()
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        if isinstance(obj, dict) and isinstance(obj.get("servers"), list):
            cache["servers"] = [s for s in obj["servers"] if isinstance(s, dict) and _ID_RE.match(str(s.get("id") or ""))]
            upd = obj.get("updated")
            cache["updated"] = float(upd) if isinstance(upd, (int, float)) else 0.0
    except FileNotFoundError:
        pass
    except Exception:  # noqa: BLE001
        cache = _default_cache()
    _CACHE = cache
    return _CACHE


def _save_cache(servers: list, updated: float) -> None:
    global _CACHE
    cache = {"updated": updated, "servers": servers}
    with _CACHE_LOCK:
        _CACHE = cache
    try:
        _atomic_write(CACHE_FILE, json.dumps(cache, ensure_ascii=False).encode("utf-8"))
    except OSError:
        pass


# --------------------------------------------------------------------------- directory
def _clean_server(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    sid = raw.get("id")
    if not isinstance(sid, str) or not _ID_RE.match(sid):
        return None
    host = _clip(raw.get("host"), 253)
    if host and not _HOST_RE.match(host):
        host = ""
    port = raw.get("port")
    if isinstance(port, bool) or not isinstance(port, int) or not (1 <= port <= 65535):
        port = 0
    pin = _clip(raw.get("tls_pin"), 80)
    if pin and not _PIN_RE.match(pin):
        pin = ""
    address = _clip(raw.get("address"), 300)
    if not address and host and port:
        address = f"{host}:{port}"
    tags_in = raw.get("tags") if isinstance(raw.get("tags"), list) else []
    tags = []
    for item in tags_in[:12]:
        t = _clip(item, 24)
        if t and t not in tags:
            tags.append(t)
    players = raw.get("players")
    if isinstance(players, bool) or not isinstance(players, (int, float)):
        players = 0
    players = max(0, min(100000, int(players)))
    capacity = raw.get("capacity")
    if isinstance(capacity, bool) or not isinstance(capacity, (int, float)):
        capacity = 0
    capacity = max(0, min(100000, int(capacity)))
    official = bool(raw.get("official"))
    return {
        "id": sid,
        "name": _clip(raw.get("name"), 120) or sid,
        "description": _clip(raw.get("description"), 500),
        "icon": _clean_url(raw.get("icon")),
        "banner": _clean_url(raw.get("banner")),
        "language": _clip(raw.get("language"), 40),
        "region": _clip(raw.get("region"), 60),
        "gamemode": _clip(raw.get("gamemode"), 60),
        "tags": tags,
        "website": _clean_url(raw.get("website")),
        "discord": _clean_url(raw.get("discord")),
        "players": players,
        "capacity": capacity,
        "version": _clip(raw.get("version"), 24),
        "last_seen": _iso_to_epoch(raw.get("lastHeartbeat")),
        "official": official,
        "gameplay": bool(raw.get("gameplay")),
        "server_id": _clip(raw.get("server_id"), 80),
        "token_audience": _clip(raw.get("token_audience"), 24),
        "host": host,
        "port": port,
        "tls_pin": pin,
        "address": address,
        "direct_ready": bool(host and port and pin),
    }


def _fetch_directory() -> list:
    servers = []
    seen = set()
    cursor = ""
    for _page in range(MAX_PAGES):
        url = DIRECTORY_URL
        if cursor:
            if not isinstance(cursor, str) or len(cursor) > 128 or not re.match(r"^[A-Za-z0-9_\-=.]+$", cursor):
                break
            url = DIRECTORY_URL + "?" + urllib.parse.urlencode({"after": cursor})
        _status, raw = _http_request(url, timeout=12.0)
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("json_invalido") from None
        if not isinstance(obj, dict) or not isinstance(obj.get("servers"), list):
            raise ValueError("directorio_invalido")
        for item in obj["servers"]:
            s = _clean_server(item)
            if s and s["id"] not in seen:
                seen.add(s["id"])
                servers.append(s)
        nxt = obj.get("nextCursor")
        if not isinstance(nxt, str) or not nxt or nxt == cursor:
            break
        cursor = nxt
    if not servers:
        raise ValueError("directorio_vacio")
    servers.sort(key=lambda s: (not s["official"], s["name"].lower()))
    return servers


def _refresh_once() -> tuple[bool, str]:
    global _REFRESHING, _LAST_ERROR, _LAST_TRY
    with _REFRESH_LOCK:
        if _REFRESHING:
            wait = _REFRESH_DONE
        else:
            _REFRESHING = True
            _LAST_TRY = time.time()
            _REFRESH_DONE.clear()
            wait = None
    if wait is not None:
        wait.wait(15.0)
        with _CACHE_LOCK:
            return not bool(_LAST_ERROR), _LAST_ERROR
    ok, err = False, ""
    try:
        servers = _fetch_directory()
        _save_cache(servers, time.time())
        _LAST_ERROR = ""
        ok = True
    except Exception as exc:  # noqa: BLE001
        err = _friendly_error(exc)
        _LAST_ERROR = err
    finally:
        with _REFRESH_LOCK:
            _REFRESHING = False
            _REFRESH_DONE.set()
    return ok, err


def _maybe_bg_refresh() -> None:
    with _CACHE_LOCK:
        cache = _load_cache()
        updated = float(cache.get("updated") or 0.0)
    now = time.time()
    if updated and (now - updated) < CACHE_TTL_S:
        return
    with _REFRESH_LOCK:
        if _REFRESHING or (now - _LAST_TRY) < REFRESH_MIN_GAP_S:
            return
    threading.Thread(target=_refresh_once, daemon=True, name="bease-sixm-refresh").start()


# --------------------------------------------------------------------------- launcher detection
def _reg_value(root, subkey: str, name: str = ""):
    try:
        import winreg
        with winreg.OpenKey(root, subkey) as key:
            value, _kind = winreg.QueryValueEx(key, name)
            return value
    except Exception:  # noqa: BLE001
        return None


def _reg_protocol_command() -> str:
    if os.name != "nt":
        return ""
    try:
        import winreg
        value = _reg_value(winreg.HKEY_CURRENT_USER, r"Software\Classes\sixm\shell\open\command")
    except Exception:  # noqa: BLE001
        return ""
    return value if isinstance(value, str) else ""


def _install_base() -> str:
    candidates = []
    if os.name == "nt":
        try:
            import winreg
            loc = _reg_value(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SixM Launcher",
                             "InstallLocation")
            if isinstance(loc, str) and loc.strip():
                candidates.append(os.path.normpath(loc.strip().strip('"')))
        except Exception:  # noqa: BLE001
            pass
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        candidates.append(os.path.join(local, "Programs", "SixM Launcher"))
    for cand in candidates:
        if cand and os.path.isdir(cand):
            return cand
    return candidates[0] if candidates else ""


def _detect_install() -> dict:
    base = _install_base()
    info = {
        "found": False, "dir": base, "launcher_exe": "", "sixm_exe": "",
        "version": "", "active_release": "", "protocol": bool(_reg_protocol_command()),
    }
    if not base or not os.path.isdir(base):
        return info
    sixm_exe = os.path.join(base, "SixM.exe")
    if os.path.isfile(sixm_exe):
        info["sixm_exe"] = sixm_exe
    active = ""
    version = ""
    try:
        with open(os.path.join(base, "sixm-install.json"), "r", encoding="utf-8-sig") as fh:
            inst = json.load(fh)
        if isinstance(inst, dict):
            a = inst.get("active")
            if isinstance(a, str) and _RELEASE_RE.match(a):
                active = a
            v = inst.get("highest")
            if isinstance(v, str) and _VERSION_RE.match(v):
                version = v
    except Exception:  # noqa: BLE001
        pass
    releases = []
    if active:
        releases.append(active)
    try:
        for name in os.listdir(base):
            if _RELEASE_RE.match(name) and name not in releases:
                releases.append(name)
    except OSError:
        pass
    for rel in releases:
        rel_dir = os.path.join(base, rel)
        launcher = os.path.join(rel_dir, "sixm_launcher.exe")
        if os.path.isfile(launcher):
            info["launcher_exe"] = launcher
            info["active_release"] = rel
            break
    info["version"] = version
    info["found"] = bool(info["sixm_exe"] or info["launcher_exe"])
    return info


def _read_launcher_favourites() -> list:
    """Lee (solo lectura) los favoritos guardados por el launcher oficial de SixM."""
    try:
        path = os.path.join(os.environ.get("LOCALAPPDATA", ""), "SixM", "Launcher", "launcher.json")
        if not os.path.isfile(path) or os.path.getsize(path) > 2 * 1024 * 1024:
            return []
        with open(path, "r", encoding="utf-8-sig") as fh:
            obj = json.load(fh)
        favs = obj.get("favourites") if isinstance(obj, dict) else None
        if not isinstance(favs, list):
            return []
        out = []
        for item in favs[:200]:
            if isinstance(item, str) and item.startswith("dir-"):
                sid = item[4:]
                if _ID_RE.match(sid) and sid not in out:
                    out.append(sid)
        return out
    except Exception:  # noqa: BLE001
        return []


def _launch_process(argv: list, cwd: str) -> None:
    kwargs = {
        "cwd": cwd or None,
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    subprocess.Popen(argv, **kwargs)  # noqa: S603


# --------------------------------------------------------------------------- login (PKCE loopback)
class _CallbackHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # noqa: A003
        return

    def _page(self, code: int, title: str, text: str) -> None:
        body = (
            "<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{title}</title></head>"
            "<body style=\"font-family:system-ui,Segoe UI,sans-serif;background:#12091c;color:#f4ecff;"
            "display:grid;place-items:center;min-height:100vh;margin:0\">"
            f"<main style=\"max-width:520px;padding:32px;text-align:center\"><h1 style=\"font-size:22px\">{title}</h1>"
            f"<p style=\"line-height:1.5\">{text}</p></main></body></html>"
        ).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self):  # noqa: N802
        with _LOGIN_LOCK:
            session = _LOGIN
        if session is None:
            self._page(404, "SixM", _t("No hay un inicio de sesión activo en Bease.", "There is no active sign-in in Bease."))
            return
        parts = urllib.parse.urlsplit(self.path)
        if parts.path != session.callback_path:
            self._page(404, "SixM", _t("Página no encontrada.", "Page not found."))
            return
        qs = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
        def first(key):
            vals = qs.get(key) or [""]
            return vals[0] if isinstance(vals[0], str) else ""
        state = first("state")
        error = first("error")
        code = first("code")
        if not state or not hmac.compare_digest(state, session.state):
            self._page(400, _t("Enlace no válido", "Invalid link"), _t("Este aviso no corresponde al inicio de sesión que abrió Bease.", "This notice does not match the sign-in Bease opened."))
            return
        if error:
            msg = "Inicio de sesión cancelado en el navegador."
            _settle_login(session, "cancelled", msg)
            self._page(200, _t("Inicio cancelado", "Sign-in cancelled"), _t("Puedes cerrar esta pestaña y volver a Bease.", "You can close this tab and go back to Bease."))
            return
        if not code or not _CODE_RE.match(code):
            _settle_login(session, "error", "El navegador devolvió un código de inicio de sesión no válido.")
            self._page(400, _t("Código no válido", "Invalid code"), _t("Vuelve a Bease e inténtalo de nuevo.", "Go back to Bease and try again."))
            return
        with _LOGIN_LOCK:
            if session.exchanging or session.settled:
                self._page(200, "SixM", _t("Este inicio de sesión ya se está procesando en Bease.", "Bease is already processing this sign-in."))
                return
            session.exchanging = True
        self._page(200, _t("Ya puedes volver a Bease", "You can go back to Bease"),
                   _t("SixM terminó de autorizar el inicio de sesión. Vuelve a la ventana de Bease.", "SixM finished authorizing the sign-in. Go back to the Bease window."))
        threading.Thread(target=_exchange_and_finish, args=(session, code), daemon=True,
                         name="bease-sixm-token").start()


class _LoopbackServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class _LoginSession:
    def __init__(self, server, port: int, state: str, verifier: str, issuer: str,
                 token_endpoint: str, callback_path: str):
        self.server = server
        self.port = port
        self.state = state
        self.verifier = verifier
        self.issuer = issuer
        self.token_endpoint = token_endpoint
        self.callback_path = callback_path
        self.settled = False
        self.exchanging = False
        self.result = ""
        self.error = ""
        self.timer = None


def _settle_login(session: _LoginSession, result: str, error: str = "") -> None:
    with _LOGIN_LOCK:
        if session.settled:
            return
        session.settled = True
        session.result = result
        session.error = error
        if session.timer is not None:
            try:
                session.timer.cancel()
            except Exception:  # noqa: BLE001
                pass
    try:
        session.server.shutdown()
        session.server.server_close()
    except Exception:  # noqa: BLE001
        pass


def _expire_login(session: _LoginSession) -> None:
    _settle_login(session, "error", "El inicio de sesión caducó. Inténtalo de nuevo.")


def _load_discovery() -> dict:
    _status, raw = _http_request(DISCOVERY_URL, timeout=10.0, max_bytes=256 * 1024)
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("discovery_invalido") from None
    if not isinstance(obj, dict):
        raise ValueError("discovery_invalido")
    issuer = _https_url_on(obj.get("issuer"), "auth.sixm.win")
    if issuer != EXPECTED_ISSUER:
        raise ValueError("issuer_inesperado")
    web = obj.get("web") if isinstance(obj.get("web"), dict) else {}
    origin = _https_url_on(web.get("origin"), "sixm.win")
    if origin != EXPECTED_WEB_ORIGIN:
        raise ValueError("web_inesperada")
    sign_in = _https_url_on(web.get("launcher_sign_in"), "sixm.win")
    if not sign_in:
        raise ValueError("web_sin_login")
    launcher = obj.get("launcher") if isinstance(obj.get("launcher"), dict) else {}
    token_endpoint = _https_url_on(launcher.get("token_endpoint"), "auth.sixm.win")
    if not token_endpoint:
        raise ValueError("discovery_sin_token")
    callback_path = launcher.get("callback_path")
    if not isinstance(callback_path, str) or not callback_path.startswith("/") or len(callback_path) > 120 \
            or "?" in callback_path or "#" in callback_path or ".." in callback_path:
        raise ValueError("callback_invalido")
    pkce = launcher.get("pkce")
    if pkce not in (None, "S256"):
        raise ValueError("pkce_no_soportado")
    return {"issuer": issuer, "sign_in": sign_in, "token_endpoint": token_endpoint,
            "callback_path": callback_path}


def _extract_token(obj, depth: int = 0) -> str:
    if not isinstance(obj, dict) or depth > 3:
        return ""
    for key in ("token", "access_token", "session_token", "sessionToken", "accessToken"):
        v = obj.get(key)
        if isinstance(v, str) and 16 <= len(v) <= 8192:
            return v
    sess = obj.get("session")
    if isinstance(sess, str) and 16 <= len(sess) <= 8192:
        return sess
    for key in ("session", "tokens", "data", "result", "auth"):
        sub = obj.get(key)
        if isinstance(sub, dict):
            t = _extract_token(sub, depth + 1)
            if t:
                return t
    return ""


def _extract_profile(obj) -> dict:
    src = obj if isinstance(obj, dict) else {}
    for key in ("account", "user", "profile", "player", "data"):
        sub = src.get(key)
        if isinstance(sub, dict):
            src = {**src, **sub}
    def pick(limit: int, *keys) -> str:
        for k in keys:
            v = src.get(k)
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                s = _clip(str(v), limit)
                if s:
                    return s
        return ""
    return {
        "player_id": pick(64, "player_id", "playerId", "id"),
        "display_name": pick(64, "display_name", "displayName", "name", "username"),
        "avatar": pick(300, "avatar", "avatar_url", "image"),
    }


def _fetch_profile(token: str) -> tuple[dict, str]:
    """Devuelve (perfil, error). Un 401/403 invalida el token recién emitido."""
    url = EXPECTED_ISSUER + "/v1/me"
    try:
        _status, raw = _http_request(url, headers={"Authorization": "Bearer " + token},
                                     timeout=10.0, max_bytes=MAX_TOKEN_BYTES)
        obj = json.loads(raw.decode("utf-8"))
        return _extract_profile(obj), ""
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {}, "SixM rechazó la sesión iniciada. Inténtalo de nuevo."
        return {}, ""
    except Exception:  # noqa: BLE001
        return {}, ""


def _exchange_and_finish(session: _LoginSession, code: str) -> None:
    try:
        payload = json.dumps({"code": code, "code_verifier": session.verifier}).encode("utf-8")
        try:
            _status, raw = _http_request(session.token_endpoint, method="POST",
                                         headers={"Content-Type": "application/json"},
                                         body=payload, timeout=15.0, max_bytes=MAX_TOKEN_BYTES)
        except urllib.error.HTTPError as exc:
            _settle_login(session, "error", _http_error_message(exc))
            return
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _settle_login(session, "error", "El servicio de cuentas de SixM devolvió una respuesta no válida.")
            return
        token = _extract_token(obj)
        if not token:
            _settle_login(session, "error", "El servicio de cuentas de SixM no devolvió una sesión utilizable.")
            return
        profile, prof_err = _fetch_profile(token)
        if prof_err:
            _settle_login(session, "error", prof_err)
            return
        from_resp = _extract_profile(obj)
        user = {k: (profile.get(k) or from_resp.get(k) or "") for k in ("player_id", "display_name", "avatar")}
        user["display_name"] = user["display_name"] or "Cuenta SixM"
        sealed = _seal_token(token)
        if not sealed:
            _settle_login(session, "error", "No se pudo guardar la sesión de SixM de forma segura en este PC.")
            return
        with _STORE_LOCK:
            store = _load_store()
            store["account"] = {"sealed": sealed, "user": user, "issuer": session.issuer,
                                "saved_at": time.time()}
            _atomic_write(STORE_FILE, json.dumps(store, ensure_ascii=False, indent=2).encode("utf-8"))
        _settle_login(session, "ok", "")
    except Exception as exc:  # noqa: BLE001
        _settle_login(session, "error", _friendly_error(exc))


def _login_public() -> dict:
    with _LOGIN_LOCK:
        session = _LOGIN
    if session is None:
        return {"pending": False, "result": "", "error": ""}
    return {"pending": not session.settled, "result": session.result, "error": session.error}


def _login_start() -> tuple[int, dict]:
    global _LOGIN
    with _LOGIN_LOCK:
        old = _LOGIN
        _LOGIN = None
    if old is not None and not old.settled:
        _settle_login(old, "cancelled", "")
    try:
        disc = _load_discovery()
    except Exception as exc:  # noqa: BLE001
        msg = _friendly_error(exc)
        if isinstance(exc, ValueError):
            if str(exc) in ("issuer_inesperado", "web_inesperada", "web_sin_login", "discovery_sin_token",
                            "callback_invalido", "pkce_no_soportado", "discovery_invalido"):
                msg = "El servicio de cuentas de SixM no tiene el formato esperado."
        return 502, {"ok": False, "error": "discovery_failed", "message": msg, "state": _build_state()}
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    if not _STATE_RE.match(state) or not _CHALLENGE_RE.match(challenge):
        return 500, {"ok": False, "error": "crypto_failed", "message": "No se pudo generar el código de inicio de sesión.",
                     "state": _build_state()}
    try:
        server = _LoopbackServer(("127.0.0.1", 0), _CallbackHandler)
    except OSError:
        return 500, {"ok": False, "error": "listen_failed",
                     "message": "No se pudo abrir un puerto local en 127.0.0.1 para recibir el inicio de sesión.",
                     "state": _build_state()}
    port = int(server.server_address[1])
    if not (1024 <= port <= 65535):
        try:
            server.server_close()
        except Exception:  # noqa: BLE001
            pass
        return 500, {"ok": False, "error": "listen_failed", "message": "No se pudo abrir un puerto local válido.",
                     "state": _build_state()}
    session = _LoginSession(server, port, state, verifier, disc["issuer"],
                            disc["token_endpoint"], disc["callback_path"])
    with _LOGIN_LOCK:
        _LOGIN = session
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True,
                     name="bease-sixm-oauth").start()
    timer = threading.Timer(LOGIN_TIMEOUT_S, _expire_login, args=(session,))
    timer.daemon = True
    session.timer = timer
    timer.start()
    sep = "&" if "?" in disc["sign_in"] else "?"
    auth_url = disc["sign_in"] + sep + urllib.parse.urlencode(
        {"port": port, "state": state, "code_challenge": challenge})
    opened = False
    try:
        opened = bool(webbrowser.open(auth_url, new=2))
    except Exception:  # noqa: BLE001
        opened = False
    if not opened:
        _settle_login(session, "error", "No se pudo abrir el navegador para iniciar sesión en SixM.")
        return 500, {"ok": False, "error": "browser_failed",
                     "message": "No se pudo abrir el navegador para iniciar sesión en SixM.",
                     "state": _build_state()}
    return 200, {"ok": True, "state": _build_state()}


def _login_cancel() -> tuple[int, dict]:
    with _LOGIN_LOCK:
        session = _LOGIN
    if session is not None and not session.settled:
        _settle_login(session, "cancelled", "Inicio de sesión cancelado.")
    return 200, {"ok": True, "state": _build_state()}


def _login_clear() -> tuple[int, dict]:
    global _LOGIN
    with _LOGIN_LOCK:
        session = _LOGIN
        if session is None or not session.settled:
            return 200, {"ok": True, "state": _build_state()}
        _LOGIN = None
    return 200, {"ok": True, "state": _build_state()}


def _account_public() -> dict:
    with _STORE_LOCK:
        store = _load_store()
        acc = store.get("account")
        if not isinstance(acc, dict) or not acc.get("sealed"):
            return {"signed_in": False, "user": None}
        user = acc.get("user") if isinstance(acc.get("user"), dict) else {}
        return {
            "signed_in": True,
            "user": {
                "player_id": _clip(user.get("player_id"), 64),
                "display_name": _clip(user.get("display_name"), 64) or "Cuenta SixM",
                "avatar": _clip(user.get("avatar"), 300),
            },
        }


def _logout_remote(issuer: str, token: str) -> None:
    try:
        url = _https_url_on(issuer, "auth.sixm.win") or EXPECTED_ISSUER
        _http_request(url.rstrip("/") + "/api/auth/sign-out", method="POST",
                      headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                      body=b"{}", timeout=6.0, max_bytes=16 * 1024)
    except Exception:  # noqa: BLE001
        pass


def _logout() -> tuple[int, dict]:
    global _LOGIN
    with _LOGIN_LOCK:
        session = _LOGIN
        if session is not None and not session.settled:
            _settle_login(session, "cancelled", "")
        _LOGIN = None
    with _STORE_LOCK:
        store = _load_store()
        acc = store.get("account")
        store["account"] = None
        _atomic_write(STORE_FILE, json.dumps(store, ensure_ascii=False, indent=2).encode("utf-8"))
    if isinstance(acc, dict) and isinstance(acc.get("sealed"), str):
        token = _unseal_token(acc["sealed"])
        if token:
            issuer = acc.get("issuer") if isinstance(acc.get("issuer"), str) else EXPECTED_ISSUER
            threading.Thread(target=_logout_remote, args=(issuer, token), daemon=True,
                             name="bease-sixm-signout").start()
    return 200, {"ok": True, "state": _build_state()}


# --------------------------------------------------------------------------- actions
def _set_favourite(data: dict) -> tuple[int, dict]:
    sid = _clip(data.get("id"), 80)
    fav = data.get("favourite")
    if not _ID_RE.match(sid) or not isinstance(fav, bool):
        return 400, {"ok": False, "error": "bad_request", "message": "Solicitud de favorito no válida.",
                     "state": _build_state()}
    with _STORE_LOCK:
        store = _load_store()
        favs = [x for x in store.get("favs", []) if isinstance(x, str)]
        if fav and sid not in favs:
            favs.append(sid)
            favs = favs[-200:]
        elif not fav:
            favs = [x for x in favs if x != sid]
        store["favs"] = favs
        _atomic_write(STORE_FILE, json.dumps(store, ensure_ascii=False, indent=2).encode("utf-8"))
    return 200, {"ok": True, "state": _build_state()}


def _set_last_server(sid: str) -> None:
    with _STORE_LOCK:
        store = _load_store()
        store["last_server"] = sid
        _atomic_write(STORE_FILE, json.dumps(store, ensure_ascii=False, indent=2).encode("utf-8"))


def _open_official(inst: dict, srv: dict) -> tuple[int, dict]:
    err = ""
    if inst.get("protocol"):
        try:
            os.startfile(OFFICIAL_URI)  # noqa: S606
            err = ""
        except Exception as exc:  # noqa: BLE001
            err = str(exc)
    else:
        err = "protocol_not_registered"
    if err and inst.get("sixm_exe"):
        try:
            _launch_process([inst["sixm_exe"], "--from-browser", OFFICIAL_URI], inst.get("dir") or "")
            err = ""
        except Exception as exc:  # noqa: BLE001
            err = str(exc)
    if err:
        return 500, {"ok": False, "error": "launch_failed",
                     "message": "No se pudo abrir SixM para entrar a SixM Online.", "state": _build_state()}
    _set_last_server(srv["id"])
    return 200, {"ok": True, "mode": "official",
                 "message": "Se abrió SixM Online en el launcher de SixM.", "state": _build_state()}


def _open_launcher_exe(inst: dict) -> bool:
    exe = inst.get("launcher_exe") or ""
    if not exe or not os.path.isfile(exe):
        return False
    try:
        _launch_process([exe], os.path.dirname(exe))
        return True
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------------------------- direct join
_TRUSTED_PIN_RE = re.compile(r"^sha256/[A-Za-z0-9+/]{43}=$")


def _powershell_exe() -> str:
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    path = os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return path if os.path.isfile(path) else "powershell.exe"


def _resolve_join_ipv4(host: str) -> tuple[str, str]:
    h = (host or "").strip().strip("[]")
    try:
        ip = ipaddress.IPv4Address(h)
        if not (1 <= ip.packed[0] <= 223):
            return "", "La dirección IPv4 del servidor no es utilizable."
        return str(ip), ""
    except Exception:  # noqa: BLE001
        pass
    if not re.match(r"^[A-Za-z0-9.\-]{1,253}$", h):
        return "", "La dirección del servidor no es válida."
    try:
        infos = socket.getaddrinfo(h, 0, socket.AF_INET, socket.SOCK_STREAM)
    except Exception:  # noqa: BLE001
        return "", "No se pudo resolver la dirección IPv4 del servidor."
    for info in infos:
        try:
            ip = ipaddress.IPv4Address(info[4][0])
            if 1 <= ip.packed[0] <= 223:
                return str(ip), ""
        except Exception:  # noqa: BLE001
            continue
    return "", "El servidor no tiene una dirección IPv4 utilizable."


def _join_target(inst: dict) -> tuple[dict | None, str]:
    local = os.environ.get("LOCALAPPDATA", "")
    cfg_path = os.path.join(local, "SixM", "Launcher", "launcher.json")
    try:
        if not os.path.isfile(cfg_path) or os.path.getsize(cfg_path) > 2 * 1024 * 1024:
            return None, "SixM Launcher aún no tiene una instalación configurada. Abre SixM y prepara tu instalación."
        with open(cfg_path, "r", encoding="utf-8-sig") as fh:
            cfg = json.load(fh)
    except Exception:  # noqa: BLE001
        return None, "No se pudo leer la configuración del launcher de SixM."
    if not isinstance(cfg, dict):
        return None, "La configuración del launcher de SixM no es válida."
    active_id = cfg.get("active_install")
    installs = cfg.get("installs") if isinstance(cfg.get("installs"), list) else []
    sel = None
    for item in installs:
        if isinstance(item, dict) and item.get("id") == active_id:
            sel = item
            break
    if sel is None:
        return None, "SixM Launcher no tiene una instalación activa. Elige una en SixM → Instalaciones."
    host_id = sel.get("host")
    if host_id not in ("larp", "vodka", "larp-amd"):
        return None, "La instalación activa de SixM no usa un host compatible (LarpCity o VODKA)."
    host_dir = sel.get("host_dir") if isinstance(sel.get("host_dir"), str) else ""
    game_dir = sel.get("game_dir") if isinstance(sel.get("game_dir"), str) else ""
    if not host_dir or not os.path.isdir(host_dir):
        return None, "No se encontró la copia preparada de SixM. Prepara la instalación en SixM → Instalaciones."
    if not game_dir or not os.path.isdir(game_dir):
        return None, "No se encontró la carpeta del juego configurada en SixM."
    host_dir = os.path.normpath(host_dir)
    isolated = os.path.dirname(host_dir) if os.path.basename(host_dir).rstrip("\\/").lower() == "larp" else host_dir
    if not os.path.isdir(isolated):
        return None, "No se encontró la carpeta aislada de la instalación de SixM."
    try:
        with open(os.path.join(isolated, "sixm-host-profile.json"), "r", encoding="utf-8-sig") as fh:
            marker = json.load(fh)
    except Exception:  # noqa: BLE001
        return None, "La copia preparada de SixM no tiene su marcador de perfil (sixm-host-profile.json)."
    marker_host = marker.get("host") if isinstance(marker, dict) else None
    if marker_host in ("larp", "vodka", "larp-amd"):
        host_id = marker_host
    host_process = "vodka" if host_id == "vodka" else "larp"
    if not os.path.isfile(os.path.join(isolated, "Larp", "bin", host_process + ".exe")):
        return None, "La copia preparada de SixM no tiene el ejecutable del host (" + host_process + ".exe)."
    if not os.path.isfile(os.path.join(game_dir, "game_scarlett_master.exe")):
        return None, "La carpeta del juego configurada en SixM no contiene game_scarlett_master.exe."
    launcher_exe = inst.get("launcher_exe") if isinstance(inst, dict) else ""
    release_dir = os.path.dirname(launcher_exe) if isinstance(launcher_exe, str) and launcher_exe else ""
    if not release_dir or not os.path.isdir(release_dir):
        return None, "No se encontró la carpeta de la versión activa de SixM."
    for rel in ("Private-Pair.ps1", "Freeroam-Join.ps1", "Start-VisibleGame.ps1", "Prepare-OnlineContent.ps1",
                "online-content.json", "runtime-manifest.json", "sixm-client.exe",
                os.path.join("hosts", "host-profiles.json")):
        if not os.path.isfile(os.path.join(release_dir, rel)):
            return None, "Faltan archivos de SixM en su instalación (" + rel + "). Repara SixM desde su launcher."
    with_ui = (os.path.isfile(os.path.join(release_dir, "ui-manifest.json"))
               and os.path.isdir(os.path.join(release_dir, "ui_host")))
    return {
        "release_dir": release_dir,
        "isolated_host": isolated,
        "host_id": host_id,
        "host_process": host_process,
        "game_dir": os.path.normpath(game_dir),
        "private_pair": os.path.join(release_dir, "Private-Pair.ps1"),
        "start_visible": os.path.join(release_dir, "Start-VisibleGame.ps1"),
        "with_ui": with_ui,
        "powershell": _powershell_exe(),
    }, ""


def _session_token() -> tuple[str, str, str]:
    with _STORE_LOCK:
        store = _load_store()
        acc = store.get("account")
        if not isinstance(acc, dict) or not isinstance(acc.get("sealed"), str):
            return "", EXPECTED_ISSUER, "Inicia sesión con tu cuenta de SixM para conectarte."
        issuer = acc.get("issuer") if isinstance(acc.get("issuer"), str) else EXPECTED_ISSUER
        sealed = acc["sealed"]
    token = _unseal_token(sealed)
    if not token:
        return "", issuer, "No se pudo leer tu sesión de SixM guardada. Vuelve a iniciar sesión."
    return token, issuer, ""


def _request_join_token(token: str, issuer: str, pin: str) -> tuple[str, str]:
    base = _https_url_on(issuer, "auth.sixm.win") or EXPECTED_ISSUER
    url = base.rstrip("/") + "/v1/join-token"
    payload = json.dumps({"audience": "pin:" + pin}).encode("utf-8")
    try:
        _status, raw = _http_request(
            url, method="POST",
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            body=payload, timeout=15.0, max_bytes=MAX_TOKEN_BYTES)
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        if code in (401, 403):
            return "", "Tu sesión de SixM caducó o no es válida. Vuelve a iniciar sesión."
        if code == 429:
            return "", "SixM está limitando solicitudes. Espera un momento y reintenta."
        return "", "SixM rechazó la entrada al servidor. " + _http_error_message(exc)
    except Exception as exc:  # noqa: BLE001
        return "", _friendly_error(exc)
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "", "SixM devolvió una respuesta no válida al pedir la entrada."
    tok = obj.get("token") if isinstance(obj, dict) else None
    if not isinstance(tok, str) or not JOIN_TOKEN_RE.match(tok):
        return "", "SixM no devolvió un token de entrada utilizable."
    return tok, ""


def _join_public_locked() -> dict:
    j = _JOIN
    if not isinstance(j, dict):
        return {"id": "", "active": False, "phase": "", "message": "", "error": "", "server_id": "",
                "server_name": "", "host": "", "port": 0, "game_pid": 0, "started_at": 0.0, "finished_at": 0.0}
    return {
        "id": str(j.get("id") or ""),
        "active": bool(j.get("active")),
        "phase": str(j.get("phase") or ""),
        "message": str(j.get("message") or ""),
        "error": str(j.get("error") or ""),
        "server_id": str(j.get("server_id") or ""),
        "server_name": str(j.get("server_name") or ""),
        "host": str(j.get("host") or ""),
        "port": int(j.get("port") or 0),
        "game_pid": int(j.get("game_pid") or 0),
        "started_at": float(j.get("started_at") or 0.0),
        "finished_at": float(j.get("finished_at") or 0.0),
    }


def _join_public() -> dict:
    with _JOIN_LOCK:
        return _join_public_locked()


def _set_join(join_id: str, **fields) -> None:
    with _JOIN_LOCK:
        if isinstance(_JOIN, dict) and _JOIN.get("id") == join_id:
            _JOIN.update(fields)


def _owned_game_pid(isolated_host: str) -> int:
    try:
        path = os.path.join(isolated_host, "sixm-owned-game.json")
        if not os.path.isfile(path) or os.path.getsize(path) > 4096:
            return 0
        with open(path, "r", encoding="utf-8-sig") as fh:
            obj = json.load(fh)
        pid = obj.get("pid") if isinstance(obj, dict) else 0
        return int(pid) if isinstance(pid, int) and 0 < pid < 2 ** 31 else 0
    except Exception:  # noqa: BLE001
        return 0


def _pipe_write(proc: subprocess.Popen, text: str) -> bool:
    try:
        if proc.stdin is None:
            return False
        proc.stdin.write(text.encode("ascii"))
        proc.stdin.flush()
        return True
    except Exception:  # noqa: BLE001
        return False


def _start_visible_game(target: dict, isolated_host: str) -> subprocess.Popen:
    err_file = os.path.join(isolated_host, "sixm-start.err")
    argv = [target["powershell"], "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
            target["start_visible"], "-IsolatedHost", isolated_host, "-ErrorFile", err_file]
    kwargs = {
        "cwd": target["release_dir"], "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL, "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.Popen(argv, **kwargs)  # noqa: S603


def _join_friendly_fail(message: str) -> str:
    m = _clip(message, 400)
    low = m.lower()
    if "already has an open game" in low:
        return "Ya hay una partida abierta con este perfil de SixM. Ciérrala o desconéctate de SixM antes de conectar desde Bease."
    if "another application started this profile" in low:
        return "Otra aplicación abrió el perfil de SixM durante la conexión. Cierra SixM y el juego, y reintenta desde Bease."
    if "another join" in low or "join is in progress" in low:
        return "SixM ya tiene una conexión en curso. Espera o cancela esa conexión antes de conectar desde Bease."
    if "profile already has an open game" in low or "sixm-player.lock" in low:
        return "Otra conexión de SixM está usando este perfil. Desconéctate en SixM o cierra el juego y reintenta."
    if "timed out waiting for account admission" in low:
        return "SixM tardó demasiado en pedir la entrada de la cuenta. Reintenta la conexión."
    if "game startup failed" in low:
        return "No se pudo iniciar el juego con la instalación preparada de SixM. Revisa sixm-start.err en la carpeta de SixM o repara la instalación."
    if "files are damaged" in low or "runtime manifest" in low or "reinstall sixm" in low:
        return "Los archivos de SixM están dañados o no coinciden. Repara SixM desde su launcher y reintenta."
    if "selected game host differs" in low or "prepare this installation again" in low or "selected installation holds another host" in low:
        return "La copia preparada de SixM no coincide con el host o el juego. Vuelve a preparar la instalación en SixM → Instalaciones."
    if "character in this save cannot be shown" in low:
        return "El personaje de esta partida no se puede mostrar a otros jugadores. Carga una partida de mundo libre con Lucia o Jason y reintenta."
    if "spawn" in low and "loaded area" in low:
        return "Tu partida está fuera de la zona de aparición del servidor. Usa una partida de mundo libre cerca del punto de aparición y reintenta."
    if "launcher process identity mismatch" in low or "game's starter could not be checked" in low:
        return "SixM no pudo verificar que Bease inició el juego. Reinicia Bease y reintenta la conexión."
    if "wrong host module" in low or "differs from this release" in low or "missing or differs" in low:
        return "Los módulos de SixM en la copia del juego no coinciden con su versión. Repara la instalación de SixM y reintenta."
    if "requires a newer sixm" in low or "update required" in low:
        return "El servidor exige una versión más nueva de SixM. Actualiza SixM desde su launcher y reintenta."
    if "server is full" in low or "full" == low:
        return "El servidor está lleno. Prueba otro servidor o reintenta más tarde."
    return ("SixM: " + m) if m else "SixM no pudo completar la conexión."


def _kill_process_tree(proc: subprocess.Popen) -> None:
    try:
        if proc.poll() is not None:
            return
        if os.name == "nt":
            kwargs = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
                      "close_fds": True, "timeout": 8}
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            subprocess.run(["taskkill", "/PID", str(int(proc.pid)), "/T", "/F"], check=False, **kwargs)  # noqa: S603,S607
        else:
            proc.kill()
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def _join_worker(join_id: str, proc: subprocess.Popen, target: dict, srv: dict, pin: str,
                 ip: str, port: int, cancel_file: str) -> None:
    isolated = target["isolated_host"]
    last_lines: list[str] = []

    def set_state(phase: str, message: str, error: str | None = None) -> None:
        fields = {"phase": phase, "message": message}
        if error is not None:
            fields["error"] = error
        _set_join(join_id, **fields)

    try:
        if proc.stdout is None:
            set_state("failed", "SixM no pudo iniciar su proceso de conexión.", "SixM no pudo iniciar su proceso de conexión.")
            return
        while True:
            raw = proc.stdout.readline()
            if not raw:
                break
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            evt = None
            if line.startswith("{"):
                try:
                    evt = json.loads(line)
                except Exception:  # noqa: BLE001
                    evt = None
            if isinstance(evt, dict):
                event = str(evt.get("event") or "")
                if event == "start_game":
                    ih = _clip(evt.get("isolated_host"), 400) or isolated
                    _set_join(join_id, awaiting_starter_reply=True)
                    try:
                        starter = _start_visible_game(target, ih)
                        _set_join(join_id, starter=starter)
                        ok_write = _pipe_write(proc, "game_starter:%d\n" % int(starter.pid))
                        _set_join(join_id, awaiting_starter_reply=False)
                        if not ok_write:
                            set_state("failed", "No se pudo avisar a SixM de que el juego estaba arrancando.",
                                      "No se pudo avisar a SixM de que el juego estaba arrancando.")
                        else:
                            set_state("starting_game", JOIN_STATE_TEXT["starting_game"])
                    except Exception as exc:  # noqa: BLE001
                        reason = _clip(str(exc), 200) or "no se pudo iniciar el juego"
                        _pipe_write(proc, "game_starter_failed:" + reason.replace("\n", " ").replace("\r", " ") + "\n")
                        _set_join(join_id, awaiting_starter_reply=False)
                        msg = "No se pudo iniciar el juego: " + reason
                        set_state("failed", msg, msg)
                    continue
                if event == "launcher_state":
                    state = str(evt.get("state") or "")
                    raw_msg = _clip(str(evt.get("message") or ""), 400)
                    if state == "admission_required":
                        set_state("admission_required", JOIN_STATE_TEXT["admission_required"])
                        token, issuer, serr = _session_token()
                        tok, err = ("", serr) if serr else _request_join_token(token, issuer, pin)
                        if err:
                            set_state("failed", err, err)
                            try:
                                if proc.stdin is not None:
                                    proc.stdin.close()
                            except Exception:  # noqa: BLE001
                                pass
                            continue
                        login_line = "sixm:" + tok
                        if JOIN_LINE_RE.match(login_line) and _pipe_write(proc, login_line + "\n"):
                            _set_join(join_id, token_sent=True)
                            set_state("authenticating", "Entrada de SixM enviada. Conectando con el servidor…")
                        else:
                            msg = "No se pudo enviar la entrada de SixM al cliente."
                            set_state("failed", msg, msg)
                            try:
                                if proc.stdin is not None:
                                    proc.stdin.close()
                            except Exception:  # noqa: BLE001
                                pass
                        continue
                    if state == "failed":
                        msg = _join_friendly_fail(raw_msg)
                        set_state("failed", msg, msg)
                        continue
                    if state == "disconnecting":
                        set_state("disconnecting", JOIN_STATE_TEXT["disconnecting"])
                        continue
                    if state == "disconnected":
                        set_state("disconnected", JOIN_STATE_TEXT["disconnected"])
                        continue
                    if state == "connected":
                        gp = _owned_game_pid(isolated)
                        fields = {"phase": "connected", "message": JOIN_STATE_TEXT["connected"], "was_connected": True}
                        if gp:
                            fields["game_pid"] = gp
                        _set_join(join_id, **fields)
                        continue
                    friendly = JOIN_STATE_TEXT.get(state) or raw_msg or state or "Conectando con SixM…"
                    gp = _owned_game_pid(isolated) if state in ("waiting_for_runtime", "connecting", "authenticating",
                                                                "preparing_character", "synchronising_world", "spawning") else 0
                    if gp:
                        _set_join(join_id, game_pid=gp)
                    set_state(state or "working", friendly)
                    continue
                if event == "spawn_approach":
                    set_state("spawning", "Vuelve al juego y camina hasta el punto de aparición marcado.")
                    continue
                if event in ("leaving", "rejected", "login", "notice", "spawn_placement_retry",
                             "spawn_outside_loaded_area", "launcher.connection"):
                    continue
            if len(line) <= 400:
                last_lines.append(line)
                if len(last_lines) > 8:
                    last_lines.pop(0)
    except Exception as exc:  # noqa: BLE001
        msg = "La conexión directa con SixM falló: " + _clip(str(exc), 160)
        set_state("failed", msg, msg)
    finally:
        try:
            code = proc.wait(timeout=12)
        except Exception:  # noqa: BLE001
            _kill_process_tree(proc)
            try:
                code = proc.wait(timeout=4)
            except Exception:  # noqa: BLE001
                code = -1
        with _JOIN_LOCK:
            current = isinstance(_JOIN, dict) and _JOIN.get("id") == join_id
            if current:
                phase = str(_JOIN.get("phase") or "")
                err = str(_JOIN.get("error") or "")
                if _JOIN.get("active"):
                    if not err and phase != "failed":
                        stopping = bool(_JOIN.get("cancel_requested")) or phase in ("disconnected", "disconnecting")
                        if not stopping and code not in (0, None):
                            detail = ""
                            try:
                                err_path = os.path.join(isolated, "sixm-start.err")
                                if os.path.isfile(err_path) and os.path.getsize(err_path) <= 64 * 1024:
                                    with open(err_path, "r", encoding="utf-8", errors="replace") as fh:
                                        detail = _clip(fh.read()[-500:], 300)
                            except Exception:  # noqa: BLE001
                                detail = ""
                            if not detail and last_lines:
                                detail = _clip(last_lines[-1], 300)
                            err = "SixM cerró la conexión antes de terminar." + ((" " + detail) if detail else "")
                            _JOIN["error"] = err
                            _JOIN["phase"] = "failed"
                            _JOIN["message"] = err
                        elif stopping or phase == "connected":
                            _JOIN["phase"] = "disconnected"
                            if not _JOIN.get("was_connected") and _JOIN.get("cancel_requested"):
                                _JOIN["message"] = "Conexión con SixM cancelada."
                            else:
                                _JOIN["message"] = JOIN_STATE_TEXT["disconnected"]
                        else:
                            _JOIN["phase"] = "ended"
                            _JOIN["message"] = "Sesión de SixM finalizada."
                    _JOIN["active"] = False
                    _JOIN["finished_at"] = time.time()
                    _JOIN["process"] = None
                    _JOIN["starter"] = None
                    _JOIN["awaiting_starter_reply"] = False
        try:
            if cancel_file and os.path.exists(cancel_file):
                os.remove(cancel_file)
        except OSError:
            pass
        for stream in (proc.stdout, proc.stdin):
            try:
                if stream is not None:
                    stream.close()
            except Exception:  # noqa: BLE001
                pass


def _join_start(data: dict) -> tuple[int, dict]:
    global _JOIN
    sid = _clip(data.get("id"), 80)
    srv = None
    if sid:
        if not _ID_RE.match(sid):
            return 400, {"ok": False, "error": "bad_id", "message": "Servidor no válido.", "state": _build_state()}
        servers = _servers_snapshot()
        srv = next((s for s in servers if s.get("id") == sid), None)
        if srv is None:
            return 404, {"ok": False, "error": "not_found",
                         "message": "Ese servidor ya no está en el directorio de SixM. Actualiza la lista.",
                         "state": _build_state()}
    else:
        host_in = _clip(data.get("host"), 253)
        port_in = data.get("port")
        if isinstance(port_in, str) and port_in.strip().isdigit():
            port_in = int(port_in.strip())
        pin_in = _clip(data.get("tls_pin"), 80)
        if not _HOST_RE.match(host_in):
            return 400, {"ok": False, "error": "bad_host",
                         "message": "Escribe una dirección de servidor válida.", "state": _build_state()}
        if isinstance(port_in, bool) or not isinstance(port_in, int) or not (1 <= port_in <= 65535):
            return 400, {"ok": False, "error": "bad_port",
                         "message": "Escribe un puerto entre 1 y 65535.", "state": _build_state()}
        if not _TRUSTED_PIN_RE.match(pin_in):
            return 400, {"ok": False, "error": "bad_pin",
                         "message": "La clave TLS debe tener el formato sha256/<43 caracteres>=.", "state": _build_state()}
        srv = {"id": "manual", "name": _clip(data.get("name"), 120) or (host_in + ":" + str(port_in)),
               "host": host_in, "port": port_in, "tls_pin": pin_in, "token_audience": "pin", "official": False}
    pin = srv.get("tls_pin") or ""
    if not _TRUSTED_PIN_RE.match(pin):
        return 400, {"ok": False, "error": "bad_pin",
                     "message": "Este servidor no tiene una clave TLS válida para conexión directa.",
                     "state": _build_state()}
    audience = srv.get("token_audience") or ""
    if audience and audience != "pin":
        return 400, {"ok": False, "error": "incompatible",
                     "message": "Este servidor no anuncia admisión de cuenta compatible con SixM.",
                     "state": _build_state()}
    host = srv.get("host") or ""
    port = srv.get("port")
    if not host or not isinstance(port, int) or not (1 <= port <= 65535):
        return 400, {"ok": False, "error": "bad_address",
                     "message": "Este servidor no tiene dirección y puerto válidos.", "state": _build_state()}
    ip, ip_err = _resolve_join_ipv4(host)
    if ip_err:
        return 400, {"ok": False, "error": "bad_address", "message": ip_err, "state": _build_state()}
    inst = _detect_install()
    if not inst.get("found"):
        return 400, {"ok": False, "error": "not_installed",
                     "message": "SixM Launcher no está instalado en este PC. Instálalo desde sixm.win.",
                     "state": _build_state()}
    target, terr = _join_target(inst)
    if terr or not target:
        return 400, {"ok": False, "error": "setup_required", "message": terr or "La instalación de SixM no está lista.",
                     "state": _build_state()}
    token, _issuer, serr = _session_token()
    if serr:
        return 401, {"ok": False, "error": "sign_in", "message": serr, "state": _build_state()}
    with _JOIN_LOCK:
        if isinstance(_JOIN, dict) and _JOIN.get("active"):
            return 409, {"ok": False, "error": "busy",
                         "message": "Ya hay una conexión de SixM en curso. Espera o cancela la actual.",
                         "join": _join_public_locked(), "state": _build_state()}
        cancel_file = os.path.join(DATA_DIR, "sixm_join_cancel.txt")
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            if os.path.exists(cancel_file):
                os.remove(cancel_file)
        except OSError:
            pass
        argv = [
            target["powershell"], "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", target["private_pair"], "-Role", "Player", "-HostId", target["host_id"], "-LaunchHost",
            "-Address", ip, "-Port", str(port), "-IsolatedHost", target["isolated_host"],
            "-GameDirectory", target["game_dir"], "-LauncherPid", str(os.getpid()), "-LauncherStartsGame",
            "-CancelFile", cancel_file, "-LoginStdin", "-TrustedPin", pin,
        ]
        if target.get("with_ui"):
            argv.append("-WithUI")
        kwargs = {
            "cwd": target["release_dir"], "stdin": subprocess.PIPE, "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT, "close_fds": True, "bufsize": 0,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            proc = subprocess.Popen(argv, **kwargs)  # noqa: S603
        except Exception as exc:  # noqa: BLE001
            msg = "No se pudo iniciar el proceso de conexión de SixM: " + _clip(str(exc), 160)
            return 500, {"ok": False, "error": "launch_failed", "message": msg, "state": _build_state()}
        join_id = secrets.token_hex(8)
        _JOIN = {
            "id": join_id, "active": True, "phase": "starting",
            "message": "Iniciando conexión directa con SixM…", "error": "",
            "server_id": srv.get("id") or "", "server_name": srv.get("name") or "Servidor SixM",
            "host": host, "port": port, "game_pid": 0, "started_at": time.time(), "finished_at": 0.0,
            "process": proc, "starter": None, "cancel_file": cancel_file, "target": target,
            "pin": pin, "ip": ip, "token_sent": False, "awaiting_starter_reply": False,
            "was_connected": False, "cancel_requested": False,
        }
        threading.Thread(target=_join_worker, args=(join_id, proc, target, srv, pin, ip, port, cancel_file),
                         daemon=True, name="bease-sixm-join").start()
    if sid and sid != "manual":
        _set_last_server(sid)
    state = _build_state()
    return 200, {"ok": True, "mode": "direct", "message": "Iniciando conexión directa con SixM…",
                 "join": state.get("join"), "state": state}


def _join_cancel() -> tuple[int, dict]:
    proc = None
    unblock = False
    with _JOIN_LOCK:
        j = _JOIN
        if not isinstance(j, dict) or not j.get("active"):
            return 200, {"ok": True, "message": "No hay conexión de SixM en curso.", "state": _build_state()}
        cancel_file = j.get("cancel_file") or ""
        j["phase"] = "disconnecting"
        j["message"] = JOIN_STATE_TEXT["disconnecting"]
        j["cancel_requested"] = True
        if j.get("awaiting_starter_reply"):
            proc = j.get("process")
            unblock = True
    if cancel_file:
        try:
            os.makedirs(os.path.dirname(cancel_file), exist_ok=True)
            with open(cancel_file, "wb") as fh:
                fh.write(b"cancel\n")
        except OSError:
            return 500, {"ok": False, "error": "cancel_failed",
                         "message": "No se pudo cancelar la conexión de SixM.", "state": _build_state()}
    if unblock and proc is not None:
        # Private-Pair.ps1 blocks reading its start_game reply byte by byte without polling CancelFile.
        # An empty line makes it treat the join as cancelled and exit cleanly.
        _pipe_write(proc, "\n")
    return 200, {"ok": True, "message": "Cancelando conexión con SixM…", "state": _build_state()}


def _connect(data: dict) -> tuple[int, dict]:
    return _join_start(data)


def _open_launcher() -> tuple[int, dict]:
    inst = _detect_install()
    if not inst.get("found"):
        return 400, {"ok": False, "error": "not_installed",
                     "message": "SixM Launcher no está instalado en este PC. Instálalo desde sixm.win.",
                     "state": _build_state()}
    if not _open_launcher_exe(inst):
        return 500, {"ok": False, "error": "launch_failed",
                     "message": "No se pudo abrir el launcher de SixM.", "state": _build_state()}
    return 200, {"ok": True, "message": "Se abrió el launcher de SixM.", "state": _build_state()}


# --------------------------------------------------------------------------- state
def _build_state() -> dict:
    with _STORE_LOCK:
        store = _load_store()
        favs = [x for x in store.get("favs", []) if isinstance(x, str)]
        last = store.get("last_server")
    with _CACHE_LOCK:
        cache = _load_cache()
        servers = list(cache.get("servers") or [])
        updated = float(cache.get("updated") or 0.0)
    with _REFRESH_LOCK:
        refreshing = _REFRESHING
    return {
        "ok": True,
        "installed": bool(_detect_install().get("found")),
        "install": _detect_install(),
        "servers": servers,
        "servers_updated": updated,
        "servers_error": _LAST_ERROR if not servers or _LAST_ERROR else "",
        "refreshing": refreshing,
        "favourites": favs,
        "launcher_favourites": _read_launcher_favourites(),
        "last_server": last if isinstance(last, str) else "",
        "account": _account_public(),
        "login": _login_public(),
        "join": _join_public(),
    }


def _state_response() -> tuple[int, dict]:
    _maybe_bg_refresh()
    return 200, _build_state()


def _refresh_sync() -> tuple[int, dict]:
    ok, err = _refresh_once()
    state = _build_state()
    if not ok:
        return 502, {"ok": False, "error": "refresh_failed", "message": err or "No se pudo actualizar SixM.",
                     "state": state}
    return 200, {"ok": True, "state": state}


def dispatch(method: str, path: str, data: dict | None = None) -> tuple[int, dict]:
    data = data if isinstance(data, dict) else {}
    if method == "GET":
        if path == "/api/sixm/state":
            return _state_response()
        return 404, {"ok": False, "error": "not_found"}
    if method == "POST":
        if path == "/api/sixm/refresh":
            return _refresh_sync()
        if path == "/api/sixm/favourite":
            return _set_favourite(data)
        if path == "/api/sixm/connect":
            return _connect(data)
        if path == "/api/sixm/join/cancel":
            return _join_cancel()
        if path == "/api/sixm/open_launcher":
            return _open_launcher()
        if path == "/api/sixm/login/start":
            return _login_start()
        if path == "/api/sixm/login/cancel":
            return _login_cancel()
        if path == "/api/sixm/login/clear":
            return _login_clear()
        if path == "/api/sixm/logout":
            return _logout()
        return 404, {"ok": False, "error": "not_found"}
    return 405, {"ok": False, "error": "method_not_allowed"}


def quick_summary() -> dict:
    try:
        acc = _account_public()
        inst = _detect_install()
        with _CACHE_LOCK:
            cache = _load_cache()
        return {
            "installed": bool(inst.get("found")),
            "version": inst.get("version") or "",
            "servers": len(cache.get("servers") or []),
            "updated": float(cache.get("updated") or 0.0),
            "signed_in": bool(acc.get("signed_in")),
            "pending_login": bool(_login_public().get("pending")),
            "join_active": bool(_join_public().get("active")),
        }
    except Exception:  # noqa: BLE001
        return {"installed": False, "servers": 0, "signed_in": False, "pending_login": False, "join_active": False}
