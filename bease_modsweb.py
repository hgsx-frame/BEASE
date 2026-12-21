"""Webs de mods integradas en Bease (ViceMods, Catalogo 2, PortWatch).

Modulo independiente del servidor: expone ``dispatch(method, path, query, data)``
y hace import perezoso de ``bease_server`` para evitar ciclos. Solo stdlib.
La red externa se permite exclusivamente bajo demanda y contra la allowlist.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import html as _html
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from html.parser import HTMLParser
from typing import Any

try:  # integracion opcional con analisis de seguridad (bease_modsafe)
    import bease_modsafe as _modsafe
    _MODSAFE_AVAILABLE = True
except Exception:  # noqa: BLE001
    _modsafe = None
    _MODSAFE_AVAILABLE = False

# --------------------------------------------------------------------------- constantes

MAX_CATALOG_BYTES = 6 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 2 * 1024 * 1024 * 1024
MAX_REDIRECTS = 5
CATALOG_TIMEOUT = 8
DOWNLOAD_TIMEOUT = 30
CATALOG_TTL_MS = 10 * 60 * 1000
DETAIL_TTL_MS = 10 * 60 * 1000
GITHUB_TTL_MS = 20 * 60 * 1000
FAIL_TTL_MS = 60 * 1000
STAGING_TTL_SEC = 30 * 60
CACHE_MAX_BYTES = 4 * 1024 * 1024

WEB_HOSTS = frozenset({
    "vicemods.net", "www.vicemods.net",
    "portwatch-vi.xyz", "www.portwatch-vi.xyz",
    "vicemods6.com", "www.vicemods6.com",
    "viper-mods.com", "www.viper-mods.com",
})
GITHUB_HOSTS = frozenset({
    "api.github.com", "github.com", "objects.githubusercontent.com",
    "release-assets.githubusercontent.com", "codeload.github.com",
})
ALLOWED_HOSTS = WEB_HOSTS | GITHUB_HOSTS

SOURCES: dict[str, dict[str, Any]] = {
    "vicemods": {
        "name": "ViceMods",
        "home": "https://vicemods.net/",
        "note": "Catalogo HTML de mods para el juego.",
        "base": "https://vicemods.net",
        "categories": [
            ("vehicles", "Vehiculos"), ("scripts", "Scripts"), ("maps", "Mapas"),
            ("player-models", "Modelos de jugador"), ("weapons", "Armas"),
            ("graphics", "Graficos"), ("sound", "Sonido"), ("tools", "Herramientas"),
            ("misc", "Varios"),
        ],
        "per_page": 24,
    },
    "portwatch": {
        "name": "PortWatch",
        "home": "https://portwatch-vi.xyz/mods/",
        "note": "Catalogo JSON de PortWatch.",
        "base": "https://portwatch-vi.xyz",
        "categories": [
            ("menus", "Menus"), ("launchers", "Launchers"), ("multiplayer", "Multijugador"),
            ("hooks", "Hooks"), ("fixes", "Arreglos"), ("graphics", "Graficos"),
            ("fun", "Diversion"), ("other", "Otros"),
        ],
        "per_page": 24,
    },
    "vicemods6": {
        "name": "Vice Mods VI",
        "home": "https://vicemods6.com/",
        "note": "Catalogo HTML de Vice Mods VI, todos los mods revisados y escaneados antes de publicar.",
        "base": "https://vicemods6.com",
        "categories": [
            ("vehicles", "Vehiculos"), ("visuals", "Visuales"), ("environment", "Entorno"),
            ("gameplay", "Jugabilidad"), ("world", "Mundo"), ("ui", "IU"),
            ("audio", "Audio"), ("scripts", "Scripts"), ("characters", "Personajes"),
            ("weapons", "Armas"), ("tools", "Herramientas"),
        ],
        "per_page": 24,
    },
    "vipermods": {
        "name": "VIper Mods",
        "home": "https://viper-mods.com/mods",
        "note": "Catalogo de VIper; la web declara verificacion SHA-256 de sus mods.",
        "base": "https://viper-mods.com",
        "categories": [
            ("trainers", "Trainers"), ("appearance", "Apariencia"), ("vehicles", "Vehiculos"),
            ("gameplay", "Jugabilidad"), ("roleplay", "Roleplay"), ("vr-camera", "VR y camara"),
            ("multiplayer", "Multijugador"), ("weapons", "Armas"), ("performance", "Rendimiento"),
            ("audio-radio", "Audio y radio"), ("controls", "Controles"), ("tools", "Herramientas"),
        ],
        "per_page": 24,
    },
}

SORT_OPTIONS = [
    {"id": "relevance", "label": "Relevancia"},
    {"id": "popular", "label": "Populares"},
    {"id": "newest", "label": "Recientes"},
    {"id": "updated", "label": "Actualizados"},
    {"id": "downloads", "label": "Mas descargados"},
    {"id": "likes", "label": "Mas gustados"},
    {"id": "rating", "label": "Mejor valorados"},
]
_SORT_IDS = {s["id"] for s in SORT_OPTIONS}

_SORT_LABELS_EN = {
    "relevance": "Relevance", "popular": "Popular", "newest": "Newest",
    "updated": "Updated", "downloads": "Most downloaded", "likes": "Most liked",
    "rating": "Top rated", "Mejor valorados": "Top rated",
}

_SOURCES_EN = {
    "vicemods": {
        "note": "HTML mod catalog for the game.",
        "categories": {
            "vehicles": "Vehicles", "scripts": "Scripts", "maps": "Maps",
            "player-models": "Player models", "weapons": "Weapons",
            "graphics": "Graphics", "sound": "Sound", "tools": "Tools",
            "misc": "Misc",
        },
    },
    "portwatch": {
        "note": "PortWatch JSON catalog.",
        "categories": {
            "menus": "Menus", "launchers": "Launchers", "multiplayer": "Multiplayer",
            "hooks": "Hooks", "fixes": "Fixes", "graphics": "Graphics",
            "fun": "Fun", "other": "Other",
        },
    },
    "vicemods6": {
        "note": "HTML mod catalog for Vice Mods VI. All mods reviewed and scanned before publishing.",
        "categories": {
            "vehicles": "Vehicles", "visuals": "Visuals", "environment": "Environment",
            "gameplay": "Gameplay", "world": "World", "ui": "UI",
            "audio": "Audio", "scripts": "Scripts", "characters": "Characters",
            "weapons": "Weapons", "tools": "Tools",
        },
    },
    "vipermods": {
        "note": "VIper catalog; the site states its mods are SHA-256 verified.",
        "categories": {
            "trainers": "Trainers", "appearance": "Appearance", "vehicles": "Vehicles",
            "gameplay": "Gameplay", "roleplay": "Roleplay", "vr-camera": "VR & camera",
            "multiplayer": "Multiplayer", "weapons": "Weapons", "performance": "Performance",
            "audio-radio": "Audio & radio", "controls": "Controls", "tools": "Tools",
        },
    },
}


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
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
_TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
_FILE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_GH_PART_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

_CACHE: dict[str, Any] | None = None
_CACHE_LOCK = __import__("threading").RLock()


class ModWebError(Exception):
    def __init__(self, code: str, message: str, status: int = 502, external_url: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = int(status)
        self.external_url = external_url or ""


def _err(code: str, message: str, status: int = 502, external_url: str = "") -> ModWebError:
    return ModWebError(code, message, status, external_url)


def _now_ms() -> int:
    return int(time.time() * 1000)


def _srv():
    import bease_server  # noqa: PLC0415
    return bease_server


def _data_dir() -> str:
    return str(_srv().DATA_DIR)


def _mods_dir() -> str:
    return str(_srv().mods_dir())


def _mods_info() -> dict:
    return _srv().mods_info()


def _game_running() -> bool:
    if os.environ.get("BEASE_MODWEBS_TEST") == "1" and os.environ.get("BEASE_MODWEBS_TEST_GAME_RUNNING") == "1":
        return True
    return bool(_srv().game_running())


def _version() -> str:
    try:
        return str(_srv().read_version() or "0.0.0")
    except Exception:  # noqa: BLE001
        return "0.0.0"


def _ua() -> str:
    return f"Bease/{_version()} modwebs"


# --------------------------------------------------------------------------- allowlist / red

def _test_map() -> dict[str, str] | None:
    if os.environ.get("BEASE_MODWEBS_TEST") != "1":
        return None
    raw = os.environ.get("BEASE_MODWEBS_TEST_MAP", "").strip()
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict):
        return None
    out: dict[str, str] = {}
    for host, origin in data.items():
        if not isinstance(host, str) or not isinstance(origin, str):
            continue
        h = host.strip().lower()
        if not h or not re.fullmatch(r"[a-z0-9.-]+", h):
            continue
        try:
            p = urllib.parse.urlsplit(origin.strip())
        except ValueError:
            continue
        if p.scheme not in ("http", "https") or not p.hostname:
            continue
        if p.path not in ("", "/") or p.query or p.fragment or p.username or p.password:
            continue
        out[h] = f"{p.scheme}://{p.netloc}"
    return out or None


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _rewrite_url(url: str) -> str:
    try:
        p = urllib.parse.urlsplit(str(url))
    except ValueError:
        raise _err("not_allowed", _t("La direccion no es valida.", "The address is not valid."), 502)
    host = (p.hostname or "").lower()
    if not host or p.username or p.password:
        raise _err("not_allowed", _t("La direccion no esta permitida.", "The address is not allowed."), 502)
    tm = _test_map()
    if tm is not None:
        if host not in tm:
            raise _err("not_allowed", _t("La direccion no esta permitida.", "The address is not allowed."), 502)
        origin = urllib.parse.urlsplit(tm[host])
        path = p.path or "/"
        return urllib.parse.urlunsplit((origin.scheme, origin.netloc, path, p.query, ""))
    if p.scheme != "https":
        raise _err("not_allowed", _t("Solo se permite HTTPS.", "Only HTTPS is allowed."), 502)
    try:
        port = p.port
    except ValueError:
        raise _err("not_allowed", _t("El puerto no es valido.", "The port is not valid."), 502)
    if port not in (None, 443):
        raise _err("not_allowed", _t("Solo se permite el puerto 443.", "Only port 443 is allowed."), 502)
    if host not in ALLOWED_HOSTS:
        raise _err("not_allowed", _t("La direccion no esta permitida.", "The address is not allowed."), 502)
    if _is_ip(host):
        raise _err("not_allowed", _t("No se permiten direcciones IP.", "IP addresses are not allowed."), 502)
    return urllib.parse.urlunsplit(("https", p.netloc, p.path or "/", p.query, ""))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_NoRedirect())


def _read_limited(resp, max_bytes: int) -> bytes:
    length = resp.headers.get("Content-Length")
    if length:
        try:
            if int(length) > max_bytes:
                raise _err("too_big", _t("La respuesta es demasiado grande.", "The response is too large."), 413)
        except ValueError:
            pass
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = resp.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise _err("too_big", _t("La respuesta es demasiado grande.", "The response is too large."), 413)
        chunks.append(chunk)
    return b"".join(chunks)


def _http_error(exc: urllib.error.HTTPError, host: str) -> ModWebError:
    status = int(getattr(exc, "code", 0) or 0)
    if host == "api.github.com" and status in (403, 429):
        return _err("rate_limit", _t("GitHub no responde ahora (limite temporal); abre la ficha original.",
                                     "GitHub is not responding right now (temporary limit); open the original page."), 429)
    if status == 404:
        return _err("upstream_error", _t("El recurso ya no existe en la web de origen.", "The resource no longer exists on the source site."), 502)
    return _err("upstream_error", _t("La web de origen no respondio correctamente.", "The source site did not respond correctly."), 502)


def fetch(url: str, max_bytes: int = MAX_CATALOG_BYTES, timeout: int = CATALOG_TIMEOUT,
          follow: bool = True, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """GET seguro con allowlist, redirecciones manuales y limite de bytes."""
    current = str(url)
    req_headers = {"User-Agent": _ua(), "Accept": "*/*"}
    if headers:
        req_headers.update({str(k): str(v) for k, v in headers.items()})
    for hop in range(MAX_REDIRECTS + 1):
        target = _rewrite_url(current)
        host = (urllib.parse.urlsplit(current).hostname or "").lower()
        req = urllib.request.Request(target, headers=req_headers, method="GET")
        try:
            resp = _opener().open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            status = int(getattr(exc, "code", 0) or 0)
            if 300 <= status < 400:
                loc = exc.headers.get("Location") if exc.headers else None
                exc.close()
                if not follow:
                    return {"status": status, "headers": dict(exc.headers or {}), "body": b"", "url": current}
                if not loc:
                    raise _err("bad_upstream", _t("La redireccion no tiene destino.", "The redirect has no destination."), 502)
                current = urllib.parse.urljoin(current, loc)
                continue
            err = _http_error(exc, host)
            try:
                exc.close()
            except Exception:  # noqa: BLE001
                pass
            raise err
        except (socket.timeout, TimeoutError):
            raise _err("timeout", _t("La web de origen tardo demasiado en responder.", "The source site took too long to respond."), 504)
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, (socket.timeout, TimeoutError)):
                raise _err("timeout", _t("La web de origen tardo demasiado en responder.", "The source site took too long to respond."), 504)
            raise _err("offline", _t("No se pudo conectar con la web de origen. Comprueba tu conexion.", "Could not connect to the source site. Check your connection."), 502)
        except OSError:
            raise _err("offline", _t("No se pudo conectar con la web de origen. Comprueba tu conexion.", "Could not connect to the source site. Check your connection."), 502)
        with resp:
            status = int(getattr(resp, "status", 200) or 200)
            if 300 <= status < 400:
                loc = resp.headers.get("Location")
                if not follow:
                    return {"status": status, "headers": dict(resp.headers or {}), "body": b"", "url": current}
                if not loc:
                    raise _err("bad_upstream", _t("La redireccion no tiene destino.", "The redirect has no destination."), 502)
                current = urllib.parse.urljoin(current, loc)
                continue
            if status >= 400:
                raise _http_error(resp, host)  # type: ignore[arg-type]
            body = _read_limited(resp, max_bytes)
            return {"status": status, "headers": dict(resp.headers or {}), "body": body, "url": current}
    raise _err("bad_upstream", _t("Demasiadas redirecciones.", "Too many redirects."), 502)


def _fetch_text(url: str, max_bytes: int = MAX_CATALOG_BYTES, timeout: int = CATALOG_TIMEOUT,
                follow: bool = True, headers: dict[str, str] | None = None) -> dict[str, Any]:
    res = fetch(url, max_bytes=max_bytes, timeout=timeout, follow=follow, headers=headers)
    try:
        text = res["body"].decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        text = ""
    return {"status": res["status"], "headers": res["headers"], "text": text, "url": res["url"]}


def _fetch_json(url: str, max_bytes: int = MAX_CATALOG_BYTES, timeout: int = CATALOG_TIMEOUT,
                headers: dict[str, str] | None = None) -> Any:
    res = fetch(url, max_bytes=max_bytes, timeout=timeout, headers=headers)
    try:
        return json.loads(res["body"].decode("utf-8"))
    except Exception:  # noqa: BLE001
        raise _err("bad_upstream", _t("La web de origen devolvio datos no validos.", "The source site returned invalid data."), 502)


def _download_to(url: str, dest: str,
                 timeout: int = DOWNLOAD_TIMEOUT, expected_sha: str = "") -> tuple[str, int, str]:
    """Descarga streaming a ``dest`` validando allowlist y tamano. Devuelve sha, size, url final."""
    current = str(url)
    part = dest + ".part"
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
    except OSError as exc:
        raise _err("install_failed", _t(f"No se pudo preparar la descarga: {exc}",
                                        f"Could not prepare the download: {exc}"), 500)
    h = hashlib.sha256()
    total = 0
    try:
        for hop in range(MAX_REDIRECTS + 1):
            target = _rewrite_url(current)
            logical_host = (urllib.parse.urlsplit(current).hostname or "").lower()
            if hop == 0 and not (urllib.parse.urlsplit(target).path or "").lower().endswith(".zip"):
                raise _err("not_auto", _t("Solo se pueden instalar archivos .zip.", "Only .zip files can be installed."), 422)
            req = urllib.request.Request(target, headers={"User-Agent": _ua(), "Accept": "application/octet-stream"}, method="GET")
            try:
                resp = _opener().open(req, timeout=timeout)
            except urllib.error.HTTPError as exc:
                status = int(getattr(exc, "code", 0) or 0)
                if 300 <= status < 400:
                    loc = exc.headers.get("Location") if exc.headers else None
                    exc.close()
                    if not loc:
                        raise _err("bad_upstream", _t("La redireccion no tiene destino.", "The redirect has no destination."), 502)
                    current = urllib.parse.urljoin(current, loc)
                    continue
                err = _http_error(exc, logical_host)
                try:
                    exc.close()
                except Exception:  # noqa: BLE001
                    pass
                raise err
            except (socket.timeout, TimeoutError):
                raise _err("timeout", _t("La descarga tardo demasiado.", "The download took too long."), 504)
            except urllib.error.URLError as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, (socket.timeout, TimeoutError)):
                    raise _err("timeout", _t("La descarga tardo demasiado.", "The download took too long."), 504)
                raise _err("offline", _t("No se pudo descargar el archivo. Comprueba tu conexion.", "Could not download the file. Check your connection."), 502)
            except OSError:
                raise _err("offline", _t("No se pudo descargar el archivo. Comprueba tu conexion.", "Could not download the file. Check your connection."), 502)
            with resp:
                status = int(getattr(resp, "status", 200) or 200)
                if 300 <= status < 400:
                    loc = resp.headers.get("Location")
                    if not loc:
                        raise _err("bad_upstream", _t("La redireccion no tiene destino.", "The redirect has no destination."), 502)
                    current = urllib.parse.urljoin(current, loc)
                    continue
                if status >= 400:
                    raise _http_error(resp, logical_host)  # type: ignore[arg-type]
                with open(part, "wb") as fh:
                    while True:
                        chunk = resp.read(64 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        h.update(chunk)
                        fh.write(chunk)
                break
        else:
            raise _err("bad_upstream", _t("Demasiadas redirecciones.", "Too many redirects."), 502)
        if total <= 0:
            raise _err("bad_upstream", _t("El archivo descargado esta vacio.", "The downloaded file is empty."), 502)
        digest = h.hexdigest()
        if expected_sha and digest.lower() != expected_sha.lower():
            raise _err("checksum_mismatch", _t("El archivo no coincide con el SHA-256 esperado.", "The file does not match the expected SHA-256."), 400)
        os.replace(part, dest)
        return digest, total, current
    finally:
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass


# --------------------------------------------------------------------------- HTML tree

_VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})


class _Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "_Node | None"):
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []
        self.parent = parent


class _TreeParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("document", {}, None)
        self.stack: list[_Node] = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _Node(tag.lower(), {str(k).lower(): (v or "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag.lower() not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = _Node(tag.lower(), {str(k).lower(): (v or "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        t = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == t:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def _tree(text: str) -> _Node:
    p = _TreeParser()
    try:
        p.feed(text or "")
        p.close()
    except Exception:  # noqa: BLE001
        pass
    return p.root


def _classes(node: _Node) -> set[str]:
    return set((node.attrs.get("class") or "").split())


def _walk(node: _Node):
    yield node
    for ch in node.children:
        if isinstance(ch, _Node):
            yield from _walk(ch)


def _find_all(node: _Node, tag: str | None = None, cls: str | None = None,
              id_: str | None = None, attrs: dict[str, str] | None = None) -> list[_Node]:
    out: list[_Node] = []
    for n in _walk(node):
        if tag is not None and n.tag != tag:
            continue
        if cls is not None and cls not in _classes(n):
            continue
        if id_ is not None and n.attrs.get("id") != id_:
            continue
        if attrs:
            if any(n.attrs.get(k) != v for k, v in attrs.items()):
                continue
        out.append(n)
    return out


def _first(node: _Node, tag: str | None = None, cls: str | None = None,
           id_: str | None = None, attrs: dict[str, str] | None = None) -> _Node | None:
    found = _find_all(node, tag=tag, cls=cls, id_=id_, attrs=attrs)
    return found[0] if found else None


def _raw_text(node: _Node | None, skip: tuple[str, ...] = ("script", "style", "noscript")) -> str:
    if node is None:
        return ""
    parts: list[str] = []

    def rec(n: _Node):
        if n.tag in skip:
            return
        for ch in n.children:
            if isinstance(ch, str):
                parts.append(ch)
            else:
                rec(ch)
        if n.tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "br", "tr", "section", "article"):
            parts.append("\n")

    rec(node)
    text = "".join(parts)
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t\f\v\u00a0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _text(node: _Node | None) -> str:
    return re.sub(r"\s+", " ", _raw_text(node)).strip()


def _trunc(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def _parse_count(text: str, words: tuple[str, ...]) -> int | None:
    pat = r"([0-9][0-9.,]*\s*[kKmM]?)\s*(?:" + "|".join(re.escape(w) for w in words) + r")\b"
    m = re.search(pat, text or "", re.I)
    if not m:
        return None
    raw = m.group(1).replace(" ", "").replace(",", ".")
    mult = 1
    if raw and raw[-1].lower() == "k":
        mult, raw = 1000, raw[:-1]
    elif raw and raw[-1].lower() == "m":
        mult, raw = 1_000_000, raw[:-1]
    try:
        return int(float(raw) * mult)
    except (TypeError, ValueError):
        return None


def _version_from_text(text: str) -> str:
    m = re.search(r"(?<![A-Za-z0-9_.])v?\d+(?:\.\d+){1,3}(?:[-+][A-Za-z0-9._-]+)?(?![A-Za-z0-9_])",
                  text or "", re.I)
    return m.group(0) if m else ""


def _normalize_version(raw: str) -> str:
    t = re.sub(r"\s+", " ", (raw or "").strip())
    if not t:
        return ""
    t = re.sub(r"^(?:version|versi\u00f3n)\s*[:\-]?\s*", "", t, flags=re.I)
    m = re.match(r"^v?(\d+(?:\.\d+){1,3})(?:[\s-]+([A-Za-z][A-Za-z0-9._-]*))?\b", t)
    if m:
        out = "v" + m.group(1)
        if m.group(2):
            out += "-" + m.group(2)
        return out
    return _version_from_text(t) or t[:60]


def _category_id(source: str, raw: str) -> str:
    import unicodedata

    def norm(value: str) -> str:
        s = unicodedata.normalize("NFKD", value or "")
        s = "".join(ch for ch in s if not unicodedata.combining(ch))
        return re.sub(r"[\s_-]+", " ", s).strip().casefold()

    value = (raw or "").strip()
    if not value:
        return ""
    key = norm(value)
    cats = SOURCES.get(source, {}).get("categories", [])
    for cid, _label in cats:
        if cid == value.lower():
            return cid
    for cid, label in cats:
        if key and key in (norm(cid), norm(label)):
            return cid
    return value


def _node_children(node: _Node) -> list[_Node]:
    return [ch for ch in node.children if isinstance(ch, _Node)]


def _facts_map(tree: _Node) -> dict[str, _Node]:
    facts: dict[str, _Node] = {}
    for dt in _find_all(tree, tag="dt"):
        label = _text(dt).strip().lower()
        parent = dt.parent
        if not label or parent is None:
            continue
        children = _node_children(parent)
        try:
            idx = children.index(dt)
        except ValueError:
            continue
        for sib in children[idx + 1:]:
            if sib.tag == "dd":
                facts.setdefault(label, sib)
                break
            if sib.tag == "dt":
                break
    return facts


def _visible_text(text: str) -> str:
    tree = _tree(text or "")
    body = _first(tree, tag="body")
    skip = ("script", "style", "noscript", "template", "svg", "head", "title")
    return re.sub(r"\s+", " ", _raw_text(body if body is not None else tree, skip=skip)).strip()


def _parse_total(text: str, per_page: int) -> int | None:
    vis = _visible_text(text)
    m = re.search(r"\bShowing\s+[0-9][0-9.,]*\s*[-\u2013\u2014]\s*[0-9][0-9.,]*\s+of\s+([0-9][0-9.,]*)",
                  vis, re.I)
    if m:
        try:
            return int(re.sub(r"[.,]", "", m.group(1)))
        except ValueError:
            pass
    m = re.search(r"(?:page|pagina)\s+\d+\s+(?:of|de)\s+(\d+)", vis, re.I)
    if m:
        try:
            return int(m.group(1)) * per_page
        except ValueError:
            pass
    for m in re.finditer(r"([0-9][0-9.,]*)\s+(?:mods|resultados|results)\b", vis, re.I):
        before = vis[max(0, m.start() - 6):m.start()].lower()
        if re.search(r"gt[a]\s+$", before):
            continue
        try:
            return int(re.sub(r"[.,]", "", m.group(1)))
        except ValueError:
            continue
    return None


def _size_text(size: int | None) -> str:
    if not isinstance(size, int) or size < 0:
        return ""
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def _parse_size_text(text: str) -> int | None:
    m = re.search(r"([0-9]+(?:[.,][0-9]+)?)\s*(B|KB|MB|GB|KiB|MiB|GiB)\b", text or "", re.I)
    if not m:
        return None
    val = float(m.group(1).replace(",", "."))
    unit = m.group(2).lower()
    mult = {"b": 1, "kb": 1024, "kib": 1024, "mb": 1024 ** 2, "mib": 1024 ** 2,
            "gb": 1024 ** 3, "gib": 1024 ** 3}.get(unit, 1)
    return int(val * mult)


def _category_label(source: str, cat: str) -> str:
    for cid, label in SOURCES.get(source, {}).get("categories", []):
        if cid == cat:
            en = _SOURCES_EN.get(source, {}).get("categories", {}).get(cid)
            return _t(label, en) if en else label
    return cat


def _categories_payload(source: str) -> list[dict[str, str]]:
    return [{"id": "all", "label": _t("Todo", "All")}] + [
        {"id": cid, "label": _category_label(source, cid)}
        for cid, _label in SOURCES[source]["categories"]
    ]


def _sorts_payload() -> list[dict[str, str]]:
    return [{"id": item["id"],
             "label": _t(item["label"], _SORT_LABELS_EN[item["id"]])}
            for item in SORT_OPTIONS]


def _absolute(base: str, href: str) -> str:
    return urllib.parse.urljoin(base, _html.unescape(href or ""))


# --------------------------------------------------------------------------- cache

def _cache_path() -> str:
    return os.path.join(_data_dir(), "modwebs-cache.json")


def _empty_cache() -> dict[str, Any]:
    return {"v": 1, "catalogs": {}, "details": {}, "github": {}, "files": {}}


def _load_cache() -> dict[str, Any]:
    global _CACHE
    with _CACHE_LOCK:
        if _CACHE is not None:
            return _CACHE
        data: Any = None
        try:
            with open(_cache_path(), "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:  # noqa: BLE001
            data = None
        if not isinstance(data, dict):
            data = _empty_cache()
        for k in ("catalogs", "details", "github", "files"):
            if not isinstance(data.get(k), dict):
                data[k] = {}
        data["v"] = 1
        _CACHE = data
        return data


def _atomic_write(path: str, data: bytes) -> None:
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = path + f".{os.getpid()}.{secrets.token_hex(3)}.tmp"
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


def _prune_cache(c: dict[str, Any]) -> None:
    cutoff = _now_ms() - 24 * 60 * 60 * 1000
    for sec in ("catalogs", "details", "github"):
        d = c.get(sec) or {}
        for k in list(d.keys()):
            try:
                if int(d[k].get("ts") or 0) < cutoff:
                    d.pop(k, None)
            except Exception:  # noqa: BLE001
                d.pop(k, None)
    try:
        raw = json.dumps(c, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except Exception:  # noqa: BLE001
        return
    if len(raw) <= CACHE_MAX_BYTES:
        return
    entries: list[tuple[int, str, str]] = []
    for sec in ("catalogs", "details", "github"):
        for k, v in (c.get(sec) or {}).items():
            entries.append((int(v.get("ts") or 0), sec, k))
    entries.sort()
    for _ts, sec, k in entries:
        if len(raw) <= CACHE_MAX_BYTES:
            break
        c.get(sec, {}).pop(k, None)
        try:
            raw = json.dumps(c, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except Exception:  # noqa: BLE001
            return
    if len(raw) > CACHE_MAX_BYTES:
        c["files"] = {}
        c["details"] = {}
        c["catalogs"] = {}
        c["github"] = {}


def _save_cache() -> None:
    with _CACHE_LOCK:
        c = _load_cache()
        _prune_cache(c)
        try:
            raw = json.dumps(c, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            _atomic_write(_cache_path(), raw)
        except Exception:  # noqa: BLE001
            pass


def _lang_key(section: str, key: str) -> str:
    # fichas y catalogos llevan textos ya traducidos: una entrada por idioma
    return f"{key}|{_ui_lang()}" if section in ("catalogs", "details") else key


def _cache_get(section: str, key: str) -> dict[str, Any] | None:
    full = _lang_key(section, key)
    with _CACHE_LOCK:
        entries = _load_cache().get(section) or {}
        v = entries.get(full)
        if isinstance(v, dict):
            return v
        if full != key:
            for other in (f"{key}|es", f"{key}|en", key):
                v = entries.get(other)
                if isinstance(v, dict):
                    return dict(v, ts=0)  # caducada: solo sirve si falla la red
        return None


def _cache_put(section: str, key: str, value: dict[str, Any]) -> None:
    key = _lang_key(section, key)
    with _CACHE_LOCK:
        c = _load_cache()
        value = dict(value)
        value["ts"] = _now_ms()
        c.setdefault(section, {})[key] = value
        _save_cache()


def _cache_put_file(file_id: str, data: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        c = _load_cache()
        c.setdefault("files", {})[file_id] = dict(data)
        _save_cache()


def _cache_get_file(file_id: str) -> dict[str, Any] | None:
    with _CACHE_LOCK:
        c = _load_cache()
        v = (c.get("files") or {}).get(file_id)
        return v if isinstance(v, dict) else None


def _fresh(entry: dict[str, Any] | None, ttl: int) -> bool:
    return bool(entry and (_now_ms() - int(entry.get("ts") or 0)) <= ttl)


# --------------------------------------------------------------------------- validacion

def _validate_source(source: object) -> str:
    s = str(source or "").strip().lower()
    if s not in SOURCES:
        raise _err("bad_source", _t("Fuente de mods no valida.", "Invalid mod source."), 400)
    return s


def _validate_id(value: object) -> str:
    s = str(value or "").strip()
    if not _ID_RE.fullmatch(s):
        raise _err("bad_id", _t("Identificador de mod no valido.", "Invalid mod ID."), 400)
    return s


def _validate_catalog_params(query: dict[str, Any]) -> tuple[str, str, str, str, int, int, bool, bool, bool, bool]:
    source = _validate_source(_q1(query, "source"))
    q = _q1(query, "q").strip()
    if len(q) > 80:
        raise _err("bad_request", _t("La busqueda es demasiado larga.", "The search is too long."), 400)
    cat = _q1(query, "cat").strip().lower()
    if cat in ("", "all"):
        cat = ""
    elif cat not in {c[0] for c in SOURCES[source]["categories"]}:
        raise _err("bad_request", _t("Categoria no valida.", "Invalid category."), 400)
    sort = _q1(query, "sort").strip().lower() or "relevance"
    if sort not in _SORT_IDS:
        raise _err("bad_request", _t("Orden no valido.", "Invalid sort order."), 400)
    try:
        page = int(_q1(query, "page") or "1")
    except (TypeError, ValueError):
        raise _err("bad_request", _t("Pagina no valida.", "Invalid page."), 400)
    if page < 1 or page > 50:
        raise _err("bad_request", _t("Pagina fuera de rango.", "Page out of range."), 400)
    flags = []
    for name in ("verified", "safe", "rated", "vodka"):
        raw = _q1(query, name).strip().lower()
        if raw not in ("", "0", "false", "1", "true", "on"):
            raise _err("bad_request", _t("Filtro no valido.", "Invalid filter."), 400)
        flags.append(1 if raw in ("1", "true", "on") else 0)
    verified, safe, rated, vodka = flags
    return source, q, cat, sort, page, verified, safe, rated, vodka


def _q1(query: dict[str, Any], key: str) -> str:
    v = (query or {}).get(key)
    if isinstance(v, list):
        v = v[0] if v else ""
    return str(v or "")


# --------------------------------------------------------------------------- normalizacion

def _item(source: str, id_: str, name: str, summary: str = "", author: str = "",
          category: str = "", version: str = "", downloads: int | None = None,
          likes: int | None = None, works_vodka: bool | None = None,
          page_url: str = "", verified: bool | None = None,
          verification: dict | None = None, safety: dict | None = None,
          rating: dict | None = None, badges: list | None = None) -> dict[str, Any]:
    return {
        "source": source, "id": id_, "name": _trunc(name or id_, 180),
        "summary": _trunc(summary or "", 300), "author": _trunc(author or "", 120),
        "category": category or "", "category_label": _category_label(source, category),
        "version": version or "", "downloads": downloads, "likes": likes,
        "works_vodka": works_vodka, "page_url": page_url,
        "verified": verified,
        "verification": verification or {"status": "unknown", "by": ""},
        "safety": safety or {"status": "unknown", "by": ""},
        "rating": rating,  # dict {value, count, scale} or None
        "badges": badges or [],
    }


def _sort_items(items: list[dict[str, Any]], sort: str, q: str = "") -> list[dict[str, Any]]:
    def n(v):
        return v if isinstance(v, (int, float)) else -1

    if sort == "downloads":
        return sorted(items, key=lambda x: (n(x.get("downloads")), (x.get("name") or "").lower()), reverse=True)
    if sort in ("popular", "likes"):
        return sorted(items, key=lambda x: (n(x.get("likes")), n(x.get("downloads")), (x.get("name") or "").lower()), reverse=True)
    if sort == "newest":
        return list(items)
    if sort == "updated":
        return list(items)
    if sort == "rating":
        # order by rating.value desc, rating.count desc, downloads desc, name
        def _rating_val(x):
            r = x.get("rating")
            if not r: return (0, 0, 0, "")
            try: vr = float(r.get("value") or 0)
            except: vr = 0
            try: cr = int(r.get("count") or 0)
            except: cr = 0
            return (vr, cr, n(x.get("downloads")), (x.get("name") or "").lower())
        return sorted(items, key=_rating_val, reverse=True)
    if q:
        ql = q.casefold()
        return sorted(items, key=lambda x: (0 if ql in (x.get("name") or "").casefold() else 1,
                                            (x.get("name") or "").lower()))
    return list(items)


def _catalog_response(source: str, items: list[dict[str, Any]], page: int, total: int | None,
                      has_more: bool, fetched_at: int | None = None, stale: bool = False,
                      offline: bool = False, message: str = "") -> dict[str, Any]:
    return {
        "ok": True, "source": source, "source_name": SOURCES[source]["name"],
        "home": SOURCES[source]["home"], "items": items,
        "total": total, "page": page, "has_more": bool(has_more),
        "categories": _categories_payload(source), "sorts": _sorts_payload(),
        "fetched_at": int(fetched_at or _now_ms()), "stale": bool(stale),
        "offline": bool(offline), "message": message or "",
    }


def _paginate(items: list[dict[str, Any]], page: int, per_page: int) -> tuple[list[dict[str, Any]], bool]:
    start = (page - 1) * per_page
    chunk = items[start:start + per_page]
    return chunk, len(items) > start + per_page


# --------------------------------------------------------------------------- ViceMods

def _vice_sort(sort: str) -> str:
    return {
        "relevance": "trending", "popular": "rating", "downloads": "downloads",
        "newest": "newest", "updated": "updated", "likes": "rating", "rating": "rating",
    }.get(sort, "newest")


def _vice_catalog_url(page: int, cat: str, sort: str, q: str) -> str:
    base = SOURCES["vicemods"]["base"]
    if cat:
        path = f"/mods/category/{urllib.parse.quote(cat, safe='')}"
    else:
        path = "/mods"
    params = {"page": str(page), "sort": _vice_sort(sort)}
    if q:
        params["q"] = q
    return base + path + "?" + urllib.parse.urlencode(params)


def _parse_vice_catalog(text: str, base: str, source: str = "vicemods") -> list[dict[str, Any]]:
    tree = _tree(text)
    out: list[dict[str, Any]] = []
    for card in _find_all(tree, tag="a", cls="mod-card"):
        href = _absolute(base, card.attrs.get("href") or "")
        p = urllib.parse.urlsplit(href)
        parts = [x for x in p.path.split("/") if x]
        if len(parts) < 2 or parts[0] != "mods":
            continue
        slug = parts[1]
        if not _ID_RE.fullmatch(slug):
            continue
        name = _text(_first(card, tag="h3")) or _text(_first(card, tag="h2")) or slug
        summary = _text(_first(card, tag="p", cls="desc")) or _text(_first(card, tag="p"))
        author = _text(_first(card, tag="span", cls="name"))
        category = _category_id(source, _text(_first(card, tag="span", cls="mod-category")))
        ctext = _text(card)
        ver_node = _first(card, cls="version")
        if ver_node is not None:
            version = _normalize_version(_text(ver_node))
        else:
            span_text = " ".join(_text(s) for s in _find_all(card, tag="span"))
            version = _version_from_text(span_text)
        downloads = _parse_count(ctext, ("downloads", "descargas"))
        likes = _parse_count(ctext, ("likes", "stars", "gusta"))
        works = True if "vodka" in ctext.casefold() else None
        icon = _first(card, tag="i", cls="fa-download")
        if downloads is None and icon is not None:
            downloads = _to_int(_text(icon.parent))
        out.append(_item(source, slug, name, summary, author, category, version,
                         downloads, likes, works, href))
    return out


def _vice_catalog(query: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    source, q, cat, sort, page, verified, safe, rated, vodka = _validate_catalog_params(query)
    key = f"vicemods|{q.casefold()}|{cat}|{sort}|{page}"
    cached = _cache_get("catalogs", key)
    if _fresh(cached, CATALOG_TTL_MS):
        return dict(cached["data"]), False
    per = SOURCES[source]["per_page"]
    try:
        if q:
            all_items: list[dict[str, Any]] = []
            for pnum in range(1, min(6, max(3, page + 1)) + 1):
                res = _fetch_text(_vice_catalog_url(pnum, cat, sort, q))
                all_items.extend(_parse_vice_catalog(res["text"], SOURCES[source]["base"]))
            ql = q.casefold()
            filtered = [it for it in all_items
                        if ql in (it.get("name") or "").casefold()
                        or ql in (it.get("summary") or "").casefold()
                        or ql in (it.get("author") or "").casefold()]
            filtered = _sort_items(filtered, sort, q)
            chunk, more = _paginate(filtered, page, per)
            total = len(filtered)
            data = _catalog_response(source, chunk, page, total, more)
        else:
            res = _fetch_text(_vice_catalog_url(page, cat, sort, q))
            items = _parse_vice_catalog(res["text"], SOURCES[source]["base"])
            if sort != "rating":  # la web ya ordena por valoracion
                items = _sort_items(items, sort)
            total = _parse_total(res["text"], per)
            more = bool(items) and len(items) >= per and page < 50
            data = _catalog_response(source, items[:per], page, total, more)
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando catalogo guardado.", "Offline: showing saved catalog.")})
            return data, True
        raise
    _cache_put("catalogs", key, {"data": data})
    return data, False


# --------------------------------------------------------------------------- Catalogo 2

def _c2_sort(sort: str) -> str:
    return {
        "relevance": "best", "popular": "best", "downloads": "downloads",
        "newest": "new", "updated": "updated", "likes": "best", "rating": "best",
    }.get(sort, "new")


def _c2_catalog_url(page: int, cat: str, sort: str, q: str) -> str:
    params = {"page": str(page), "sort": _c2_sort(sort)}
    if q:
        params["q"] = q
    if cat:
        params["cat"] = cat
    return SOURCES["catalog2"]["base"] + "/en/mods?" + urllib.parse.urlencode(params)


def _parse_c2_catalog(text: str, base: str, source: str = "catalog2") -> list[dict[str, Any]]:
    tree = _tree(text)
    out: list[dict[str, Any]] = []
    for card in _find_all(tree, tag="a", cls="card"):
        href = _absolute(base, card.attrs.get("href") or "")
        p = urllib.parse.urlsplit(href)
        parts = [x for x in p.path.split("/") if x]
        if len(parts) < 3 or parts[0] != "en" or parts[1] != "mods":
            continue
        slug = card.attrs.get("data-mod") or parts[2]
        if not _ID_RE.fullmatch(slug or ""):
            continue
        name = _text(_first(card, tag="h3")) or slug
        summary = _text(_first(card, tag="p", cls="card-sum")) or _text(_first(card, tag="p"))
        ctext = _text(card)
        author = ""
        m = re.search(r"\bby\s+([A-Za-z0-9_. -]{2,60})", ctext, re.I)
        if m:
            author = m.group(1).strip()
        category = ""
        for cid, _label in SOURCES[source]["categories"]:
            if re.search(r"\b" + re.escape(cid) + r"\b", ctext, re.I):
                category = cid
                break
        if not category and "18+" in ctext:
            category = "adult"
        version = _version_from_text(ctext)
        downloads = _parse_count(ctext, ("downloads", "descargas"))
        likes = _parse_count(ctext, ("stars", "likes", "gusta"))
        works = True if "vodka" in ctext.casefold() else None
        out.append(_item(source, slug, name, summary, author, category, version,
                         downloads, likes, works, href))
    return out


def _c2_catalog(query: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    source, q, cat, sort, page, verified, safe, rated, vodka = _validate_catalog_params(query)
    key = f"catalog2|{q.casefold()}|{cat}|{sort}|{page}"
    cached = _cache_get("catalogs", key)
    if _fresh(cached, CATALOG_TTL_MS):
        return dict(cached["data"]), False
    per = SOURCES[source]["per_page"]
    try:
        res = _fetch_text(_c2_catalog_url(page, cat, sort, q))
        items = _parse_c2_catalog(res["text"], SOURCES[source]["base"])
        if sort != "rating":
            items = _sort_items(items, sort, q)
        total = _parse_total(res["text"], per)
        more = bool(items) and len(items) >= per and page < 50
        data = _catalog_response(source, items[:per], page, total, more)
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando catalogo guardado.", "Offline: showing saved catalog.")})
            return data, True
        raise
    _cache_put("catalogs", key, {"data": data})
    return data, False


# --------------------------------------------------------------------------- PortWatch

def _portwatch_url() -> str:
    return SOURCES["portwatch"]["base"] + "/api/lab/mods"


def _portwatch_devs(mod: dict[str, Any]) -> str:
    devs = mod.get("devs")
    names: list[str] = []
    if isinstance(devs, list):
        for d in devs:
            if isinstance(d, str):
                names.append(d)
            elif isinstance(d, dict):
                n = d.get("name") or d.get("username") or d.get("handle")
                if n:
                    names.append(str(n))
    return ", ".join(names[:3])


def _portwatch_latest_release(mod: dict[str, Any]) -> dict[str, Any] | None:
    rels = mod.get("releases")
    if not isinstance(rels, list):
        return None
    rels = [r for r in rels if isinstance(r, dict)]
    if not rels:
        return None
    releases = [r for r in rels if str(r.get("channel") or "").lower() == "release"] or rels

    def key(r):
        return str(r.get("publishedAt") or r.get("published_at") or "")

    return sorted(releases, key=key, reverse=True)[0]


def _portwatch_item(mod: dict[str, Any], source: str = "portwatch") -> dict[str, Any] | None:
    if not isinstance(mod, dict):
        return None
    id_ = str(mod.get("id") or mod.get("slug") or "").strip()
    if not _ID_RE.fullmatch(id_):
        return None
    name = str(mod.get("name") or id_)
    summary = str(mod.get("summary") or "")
    if not summary:
        summary = _trunc(_raw_text(_tree(str(mod.get("body") or ""))), 300)
    category = str(mod.get("category") or "")
    works = mod.get("works") if isinstance(mod.get("works"), list) else []
    works_vodka = any(str(w.get("build") or "").lower() == "vodka" for w in works if isinstance(w, dict))
    rel = _portwatch_latest_release(mod)
    version = str(rel.get("version") or "") if rel else ""
    likes = mod.get("likes")
    if not isinstance(likes, int):
        likes = None
    flag = mod.get("verified") if isinstance(mod.get("verified"), bool) else None
    status = {True: "verified", False: "unverified", None: "unknown"}[flag]
    return _item(source, id_, name, summary, _portwatch_devs(mod), category, version,
                 None, likes, works_vodka, SOURCES[source]["base"] + "/mods/" + urllib.parse.quote(id_),
                 verified=flag, verification={"status": status, "by": "source" if flag is not None else ""})


def _portwatch_raw() -> tuple[list[dict[str, Any]], bool]:
    key = "portwatch|__raw__"
    cached = _cache_get("catalogs", key)
    if _fresh(cached, CATALOG_TTL_MS):
        return [m for m in (cached.get("mods") or []) if isinstance(m, dict)], False
    try:
        raw = _fetch_json(_portwatch_url(), max_bytes=MAX_CATALOG_BYTES)
        mods = raw.get("mods") if isinstance(raw, dict) else None
        if not isinstance(mods, list):
            raise _err("bad_upstream", _t("PortWatch devolvio un catalogo no valido.", "PortWatch returned an invalid catalog."), 502)
        clean = [m for m in mods if isinstance(m, dict)]
        _cache_put("catalogs", key, {"mods": clean})
        return clean, False
    except ModWebError:
        if cached:
            return [m for m in (cached.get("mods") or []) if isinstance(m, dict)], True
        raise


def _portwatch_all() -> tuple[list[dict[str, Any]], bool]:
    key = "portwatch|__all__"
    cached = _cache_get("catalogs", key)
    if _fresh(cached, CATALOG_TTL_MS):
        data = cached.get("data") or {}
        return list(data.get("items") or []), False
    try:
        mods, raw_stale = _portwatch_raw()
        items = [it for it in (_portwatch_item(m) for m in mods) if it]
        if not raw_stale:
            _cache_put("catalogs", key, {"data": {"items": items}})
        return items, raw_stale
    except ModWebError:
        if cached:
            data = cached.get("data") or {}
            return list(data.get("items") or []), True
        raise


def _portwatch_catalog(query: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    source, q, cat, sort, page, verified, safe, rated, vodka = _validate_catalog_params(query)
    items, stale = _portwatch_all()
    if q:
        ql = q.casefold()
        items = [it for it in items
                 if ql in (it.get("name") or "").casefold()
                 or ql in (it.get("summary") or "").casefold()
                 or ql in (it.get("author") or "").casefold()]
    if cat:
        items = [it for it in items if it.get("category") == cat]
    items = [it for it in items if _passes(it, verified, safe, rated, vodka)]
    items = _sort_items(items, sort, q)
    chunk, more = _paginate(items, page, SOURCES[source]["per_page"])
    data = _catalog_response(source, chunk, page, len(items), more, stale=stale,
                             offline=stale,
                             message=_t("Sin conexion: mostrando catalogo guardado.", "Offline: showing saved catalog.") if stale else "")
    return data, stale


# --------------------------------------------------------------------------- GitHub

def _parse_github_url(url: str) -> dict[str, str] | None:
    try:
        p = urllib.parse.urlsplit(str(url))
    except ValueError:
        return None
    if (p.hostname or "").lower() != "github.com" or p.scheme not in ("https", "http"):
        return None
    parts = [urllib.parse.unquote(x) for x in p.path.split("/") if x]
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1]
    if not _GH_PART_RE.fullmatch(owner) or not _GH_PART_RE.fullmatch(repo):
        return None
    if len(parts) == 2:
        return {"kind": "repo", "owner": owner, "repo": repo}
    if parts[2] != "releases":
        return None
    if len(parts) == 4 and parts[3] == "latest":
        return {"kind": "latest", "owner": owner, "repo": repo}
    if len(parts) >= 5 and parts[3] == "tag":
        tag = "/".join(parts[4:])
        if tag:
            return {"kind": "tag", "owner": owner, "repo": repo, "tag": tag}
    if len(parts) >= 6 and parts[3] == "download":
        tag = "/".join(parts[4:-1])
        asset = parts[-1]
        if tag and asset:
            return {"kind": "asset", "owner": owner, "repo": repo, "tag": tag, "asset": asset}
    return None


def _github_asset_file(owner: str, repo: str, asset: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    name = str(asset.get("name") or "")
    if not name.lower().endswith(".zip"):
        return None
    url = str(asset.get("browser_download_url") or "")
    try:
        _rewrite_url(url)
    except ModWebError:
        return None
    size = asset.get("size")
    if not isinstance(size, int):
        size = None
    digest = str(asset.get("digest") or "")
    sha = digest[7:].lower() if digest.lower().startswith("sha256:") else ""
    label = name
    return _file_option("github", f"{owner}/{repo}", "", label, url, filename=name, size=size,
                        sha256=sha, auto=True)


def _github_release(owner: str, repo: str, tag: str | None) -> list[dict[str, Any]]:
    key = f"{owner}/{repo}|{tag or 'latest'}"
    cached = _cache_get("github", key)
    if _fresh(cached, GITHUB_TTL_MS):
        return list(cached.get("assets") or [])
    if tag:
        url = f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}"
    else:
        url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
    try:
        data = _fetch_json(url, headers={"Accept": "application/vnd.github+json"})
    except ModWebError as exc:
        if exc.code == "rate_limit":
            raise
        if exc.status == 502 and ("ya no existe" in exc.message or "no longer exists" in exc.message):
            return []
        raise
    assets = data.get("assets") if isinstance(data, dict) else None
    if not isinstance(assets, list):
        return []
    files: list[dict[str, Any]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        item = _github_asset_file(owner, repo, asset)
        if item:
            files.append(item)
    _cache_put("github", key, {"assets": files})
    return files


def _github_files_from_url(url: str, label: str = "", sha256: str = "",
                           size: int | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    parsed = _parse_github_url(url)
    if parsed is None:
        host = urllib.parse.urlsplit(url).hostname or _t("externo", "external")
        opt, internal = _external_option(url, _t(
            f"Enlace externo ({host}): se abre en el navegador.",
            f"External link ({host}): opens in the browser."))
        return [opt], [internal], ""
    if parsed["kind"] == "asset":
        if not parsed["asset"].lower().endswith(".zip"):
            opt, internal = _external_option(url, _t("El archivo no es un ZIP instalable.", "The file is not an installable ZIP."))
            return [opt], [internal], ""
        try:
            _rewrite_url(url)
        except ModWebError:
            opt, internal = _external_option(url, _t("El enlace de descarga no esta permitido.", "The download link is not allowed."))
            return [opt], [internal], ""
        opt, internal = _file_option("github", f"{parsed['owner']}/{parsed['repo']}", "", label or parsed["asset"],
                                     url, filename=parsed["asset"], size=size, sha256=sha256, auto=True)
        return [opt], [internal], ""
    try:
        files = _github_release(parsed["owner"], parsed["repo"], parsed.get("tag"))
    except ModWebError as exc:
        if exc.code == "rate_limit":
            opt, internal = _external_option(url, _t("GitHub no responde ahora (limite temporal); abre la ficha original.", "GitHub is not responding right now (temporary limit); open the original page."))
            return [opt], [internal], "rate_limit"
        opt, internal = _external_option(url, _t("No se pudo consultar GitHub para este mod.", "Could not query GitHub for this mod."))
        return [opt], [internal], "unreachable"
    if files:
        return [x[0] for x in files], [x[1] for x in files], ""
    opt, internal = _external_option(url, _t("La release de GitHub no tiene assets .zip.", "The GitHub release has no .zip assets."))
    return [opt], [internal], ""


# --------------------------------------------------------------------------- opciones de archivo

def _file_id(source: str, mod_id: str, version: str, url: str, filename: str) -> str:
    raw = f"{source}|{mod_id}|{version}|{url}|{filename}".encode("utf-8", "replace")
    return hashlib.sha256(raw).hexdigest()[:32]


def _file_option(source: str, mod_id: str, version: str, label: str, url: str,
                 filename: str = "", size: int | None = None, sha256: str = "",
                 auto: bool = True, reason: str = "", external_url: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    fn = os.path.basename(filename or urllib.parse.urlsplit(url).path or "")
    fid = _file_id(source, mod_id, version, url, fn)
    opt = {
        "file_id": fid, "label": label or fn or _t("Archivo", "File"),
        "filename": fn, "fmt": "zip" if auto else "",
        "size": size if isinstance(size, int) else None,
        "size_text": _size_text(size if isinstance(size, int) else None),
        "auto_install": bool(auto), "reason": reason or "",
    }
    if external_url:
        opt["external_url"] = external_url
    internal = {
        "file_id": fid, "source": source, "id": mod_id, "version": version,
        "url": url, "filename": fn, "size": size if isinstance(size, int) else None,
        "sha256": sha256 or "", "label": opt["label"], "auto_install": bool(auto),
        "reason": reason or "", "external_url": external_url or "",
    }
    return opt, internal


def _external_option(url: str, reason: str, label: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    return _file_option("external", "", "", label or _t("Version externa", "External version"),
                        url, auto=False, reason=reason, external_url=url)


def _classify_url(source: str, mod_id: str, version: str, url: str, label: str = "",
                  filename: str = "", size: int | None = None, sha256: str = "") -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    if not url:
        return [], [], ""
    if _parse_github_url(url) is not None:
        return _github_files_from_url(url, label, sha256=sha256, size=size)
    try:
        p = urllib.parse.urlsplit(url)
        _rewrite_url(url)
    except (ModWebError, ValueError):
        host = urllib.parse.urlsplit(url).hostname or _t("externo", "external")
        opt, internal = _external_option(url, _t(
            f"Enlace externo ({host}): se abre en el navegador.",
            f"External link ({host}): opens in the browser."))
        return [opt], [internal], ""
    path = (p.path or "").lower()
    if not path.endswith(".zip"):
        ext = os.path.splitext(path)[1].lower().lstrip(".") or _t("desconocido", "unknown")
        opt, internal = _external_option(url, _t(
            f"Formato no instalable ({ext}): se abre en el navegador.",
            f"Non-installable format ({ext}): opens in the browser."))
        return [opt], [internal], ""
    opt, internal = _file_option(source, mod_id, version, label, url, filename=filename or os.path.basename(p.path),
                                 size=size, sha256=sha256, auto=True)
    return [opt], [internal], ""


def _dedupe_files(files: list[dict[str, Any]], internals: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    kept: list[tuple[dict[str, Any], dict[str, Any]]] = []
    seen_ids: set[str] = set()
    auto_index: dict[str, int] = {}

    def rank(opt: dict[str, Any], internal: dict[str, Any]) -> tuple[int, int, int]:
        return (1 if isinstance(opt.get("size"), int) else 0,
                1 if (internal.get("sha256") or "") else 0,
                1 if (opt.get("label") or "") else 0)

    for opt, internal in zip(files, internals):
        fid = str(opt.get("file_id") or "")
        if not fid or fid in seen_ids:
            continue
        if opt.get("auto_install"):
            fn = str(opt.get("filename") or "").strip().lower()
            key = fn or fid
            idx = auto_index.get(key)
            if idx is not None:
                prev_opt, prev_int = kept[idx]
                if rank(opt, internal) > rank(prev_opt, prev_int):
                    seen_ids.discard(str(prev_opt.get("file_id") or ""))
                    kept[idx] = (opt, internal)
                    seen_ids.add(fid)
                continue
            auto_index[key] = len(kept)
            kept.append((opt, internal))
            seen_ids.add(fid)
        else:
            kept.append((opt, internal))
            seen_ids.add(fid)
    return [x[0] for x in kept], [x[1] for x in kept]


# --------------------------------------------------------------------------- detalles

def _detail_response(source: str, mod_id: str, name: str, summary: str, description: str,
                     author: str, version: str, category: str, licence: str,
                     works: list[str], works_vodka: bool | None, page_url: str,
                     repo_url: str, files: list[dict[str, Any]], external_url: str,
                     note: str = "", verified: bool | None = None,
                     verification: dict | None = None, safety: dict | None = None,
                     rating: dict | None = None, badges: list | None = None) -> dict[str, Any]:
    return {
        "ok": True, "source": source, "source_name": SOURCES[source]["name"],
        "id": mod_id, "name": _trunc(name or mod_id, 180), "summary": _trunc(summary or "", 300),
        "description": _trunc(description or "", 8000), "author": _trunc(author or "", 160),
        "version": version or "", "category": category or "",
        "category_label": _category_label(source, category or ""),
        "licence": licence or "", "works_vodka": works_vodka, "works": works or [],
        "page_url": page_url, "repo_url": repo_url or "", "files": files,
        "external_url": external_url or page_url, "note": note or "",
        "verified": verified,
        "verification": verification or {"status": "unknown", "by": ""},
        "safety": safety or {"status": "unknown", "by": ""},
        "rating": rating,  # dict {value, count, scale} or None
        "badges": badges or [],
    }


def _licence_from_tree(tree: _Node) -> str:
    for li in _find_all(tree, tag="li"):
        spans = _find_all(li, tag="span")
        if len(spans) >= 2:
            key = _text(spans[0]).strip().lower()
            if key in ("license", "licence", "licencia"):
                val = _trunc(_text(spans[1]), 60)
                if val:
                    return val
    m = re.search(r"\b(?:licen[cs]e|licencia)\s*[:\-]\s*([^\n]{1,80})", _text(tree), re.I)
    return m.group(1).strip() if m else ""


def _parse_vice_detail(text: str, base: str, slug: str) -> dict[str, Any]:
    tree = _tree(text)
    page_url = base + "/mods/" + urllib.parse.quote(slug)
    name = _text(_first(tree, tag="h1")) or _text(_first(tree, tag="title")) or slug
    description_node = (_first(tree, cls="mod-description") or _first(tree, cls="description"))
    if description_node is None:
        for cand in _find_all(tree, cls="markdown"):
            if "version-changelog" not in _classes(cand):
                description_node = cand
                break
    if description_node is None:
        description_node = _first(tree, tag="article") or _first(tree, tag="main")
    description = _raw_text(description_node) if description_node is not None else _raw_text(tree)
    author = _text(_first(tree, cls="author")) or _text(_first(tree, tag="span", cls="name"))
    if not author:
        banner = _first(tree, cls="curated-banner")
        if banner is not None:
            m = re.search(r"Originally created by\s+(.{1,80}?)(?:\.|,|$)", _text(banner))
            if m:
                author = m.group(1).strip()
    category = _category_id("vicemods", _text(_first(tree, cls="mod-category")))
    ver_node = _first(tree, cls="version") or _first(tree, cls="version-name")
    if ver_node is not None:
        version = _version_from_text(_text(ver_node).split()[0] if _text(ver_node) else "")
    else:
        version = _normalize_version(_version_from_text(_text(tree)))
    licence = _licence_from_tree(tree)
    works_vodka = True if "vodka" in _text(tree).casefold() else None
    repo_url = ""
    for a in _find_all(tree, tag="a"):
        href = _absolute(base, a.attrs.get("href") or "")
        if _parse_github_url(href) is not None:
            repo_url = href
            break
    links: list[str] = []
    for a in _find_all(tree, tag="a"):
        href = _absolute(base, a.attrs.get("href") or "")
        if not href:
            continue
        p = urllib.parse.urlsplit(href)
        if f"/mods/{slug}/download/" in p.path:
            links.append(href)
        elif p.path.lower().endswith(".zip"):
            links.append(href)
    # dedupe y limita
    links = list(dict.fromkeys(links))[:10]
    rating = None
    summary_node = _first(tree, cls="rating-summary")
    if summary_node is not None:
        count = re.search(r"([\d,]+)\s+ratings?", _text(summary_node))
        rating = _rating(_text(_first(summary_node, cls="rating-big")), count.group(1) if count else None)
    return {
        "name": name, "description": description, "author": author, "category": category,
        "version": version, "licence": licence, "works_vodka": works_vodka,
        "works": ["vodka"] if works_vodka else [], "page_url": page_url,
        "rating": rating,
        "repo_url": repo_url, "links": links, "summary": _trunc(description, 300),
    }


def _resolve_vice_link(link: str, slug: str, version: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    p = urllib.parse.urlsplit(link)
    if f"/mods/{slug}/download/" in p.path:
        try:
            page = _fetch_text(link)
        except ModWebError as exc:
            opt, internal = _external_option(link, _t("No se pudo resolver el enlace de descarga.", "Could not resolve the download link."))
            return [opt], [internal], ""
        tree = _tree(page["text"])
        to = ""
        for a in _find_all(tree, tag="a"):
            href = a.attrs.get("href") or ""
            if "/leaving?" in href or href.startswith("leaving?"):
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
                vals = qs.get("to") or qs.get("url") or []
                if vals:
                    to = urllib.parse.unquote(vals[0])
                    break
        if to:
            return _classify_url("vicemods", slug, version, to, _t("Descarga", "Download"))
        # fallback: enlace .zip directo en la pagina intermedia
        for a in _find_all(tree, tag="a"):
            href = _absolute(link, a.attrs.get("href") or "")
            if href.lower().endswith(".zip"):
                return _classify_url("vicemods", slug, version, href, _t("Descarga", "Download"))
        opt, internal = _external_option(link, _t("Enlace externo: se abre en el navegador.", "External link: opens in the browser."))
        return [opt], [internal], ""
    return _classify_url("vicemods", slug, version, link, _t("Descarga", "Download"))


def _vice_detail(query: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    source = _validate_source(_q1(query, "source"))
    mod_id = _validate_id(_q1(query, "id"))
    key = f"vicemods|{mod_id}"
    cached = _cache_get("details", key)
    if _fresh(cached, DETAIL_TTL_MS):
        return dict(cached["data"]), list(cached.get("internal") or []), False
    try:
        res = _fetch_text(SOURCES[source]["base"] + "/mods/" + urllib.parse.quote(mod_id))
        parsed = _parse_vice_detail(res["text"], SOURCES[source]["base"], mod_id)
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando ficha guardada.", "Offline: showing saved details.")})
            return data, list(cached.get("internal") or []), True
        raise
    files: list[dict[str, Any]] = []
    internals: list[dict[str, Any]] = []
    for link in parsed["links"]:
        f, i, _rate = _resolve_vice_link(link, mod_id, parsed["version"])
        files.extend(f)
        internals.extend(i)
    files, internals = _dedupe_files(files, internals)
    data = _detail_response(source, mod_id, parsed["name"], parsed["summary"], parsed["description"],
                            parsed["author"], parsed["version"], parsed["category"], parsed["licence"],
                            parsed["works"], parsed["works_vodka"], parsed["page_url"],
                            parsed["repo_url"], files, parsed["page_url"],
                            rating=parsed.get("rating"), **_trust_fields(source))
    for internal in internals:
        _cache_put_file(internal["file_id"], internal)
    _cache_put("details", key, {"data": data, "internal": internals})
    return data, internals, False


def _parse_c2_detail(text: str, base: str, slug: str) -> dict[str, Any]:
    tree = _tree(text)
    facts = _facts_map(tree)
    page_url = base + "/en/mods/" + urllib.parse.quote(slug)
    name = _text(_first(tree, tag="h1")) or _text(_first(tree, tag="title")) or slug
    description_node = (_first(tree, cls="mod-description") or _first(tree, cls="mp-desc")
                        or _first(tree, tag="article") or _first(tree, tag="main"))
    description = _raw_text(description_node) if description_node is not None else _raw_text(tree)
    summary = _text(_first(tree, cls="mp-sum")) or _trunc(description, 300)
    spec = _first(tree, cls="mp-spec")
    ver_dd = facts.get("version") or facts.get("versi\u00f3n")
    if ver_dd is not None:
        version = _normalize_version(_text(ver_dd))
    elif spec is not None:
        version = _normalize_version(_text(spec))
    else:
        version = ""
    author = _text(_first(tree, cls="author"))
    if not author:
        dd = facts.get("author") or facts.get("autor")
        if dd is not None:
            a = _first(dd, tag="a")
            author = _text(a) if a is not None else _text(dd)
            author = re.sub(r"\s+on\s+.*$", "", author, flags=re.I).strip()
    category = ""
    raw_cat = _text(_first(tree, cls="cat"))
    if raw_cat:
        category = _category_id("catalog2", raw_cat)
    if not category:
        for a in _find_all(tree, tag="a"):
            href = _absolute(base, a.attrs.get("href") or "")
            try:
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            except ValueError:
                continue
            vals = qs.get("cat") or []
            if vals and vals[0]:
                category = _category_id("catalog2", vals[0])
                if category:
                    break
    if not category:
        page_text = _text(tree)
        for cid, _label in SOURCES["catalog2"]["categories"]:
            if re.search(r"\b" + re.escape(cid) + r"\b", page_text, re.I):
                category = cid
                break
    works_vodka = True if "vodka" in _text(tree).casefold() else None
    repo_url = ""
    for a in _find_all(tree, tag="a"):
        href = _absolute(base, a.attrs.get("href") or "")
        if _parse_github_url(href) is not None:
            repo_url = href
            break
    entries: list[dict[str, str]] = []
    seen_hrefs: set[str] = set()
    for a in _find_all(tree, tag="a"):
        href = _absolute(base, a.attrs.get("href") or "")
        if href in seen_hrefs:
            continue
        p = urllib.parse.urlsplit(href)
        if "/source" not in p.path:
            continue
        qs = urllib.parse.parse_qs(p.query)
        f = (qs.get("f") or [""])[0]
        if not f.isdigit():
            continue
        seen_hrefs.add(href)
        entries.append({
            "href": href,
            "name": _text(_first(a, cls="mp-file-n")),
            "fmt": _text(_first(a, cls="mp-file-h")),
            "size_text": _text(_first(a, cls="mp-file-s")),
        })
    return {
        "name": name, "description": description, "author": author, "category": category,
        "version": version, "licence": "", "works_vodka": works_vodka,
        "works": ["vodka"] if works_vodka else [], "page_url": page_url,
        "repo_url": repo_url, "entries": entries, "summary": summary,
    }


def _resolve_c2_entry(entry: dict[str, str], slug: str, version: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    href = entry["href"]
    try:
        res = fetch(href, follow=False)
    except ModWebError:
        opt, internal = _external_option(href, _t("No se pudo resolver el enlace de descarga.", "Could not resolve the download link."))
        return [opt], [internal], ""
    status = int(res.get("status") or 0)
    if 300 <= status < 400:
        loc = (res.get("headers") or {}).get("Location") or (res.get("headers") or {}).get("location") or ""
        if not loc:
            opt, internal = _external_option(href, _t("La descarga no tiene destino.", "The download has no destination."))
            return [opt], [internal], ""
        label = entry.get("name") or ""
        return _classify_url("catalog2", slug, version, urllib.parse.urljoin(href, loc),
                             label, label)
    # 200: intentar enlaces .zip de la pagina
    text = (res.get("body") or b"").decode("utf-8", "replace")
    tree = _tree(text)
    for a in _find_all(tree, tag="a"):
        u = _absolute(href, a.attrs.get("href") or "")
        if u.lower().endswith(".zip"):
            return _classify_url("catalog2", slug, version, u, entry.get("name") or "")
    opt, internal = _external_option(href, _t("Enlace externo: se abre en el navegador.", "External link: opens in the browser."))
    return [opt], [internal], ""


def _c2_detail(query: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    source = _validate_source(_q1(query, "source"))
    mod_id = _validate_id(_q1(query, "id"))
    key = f"catalog2|{mod_id}"
    cached = _cache_get("details", key)
    if _fresh(cached, DETAIL_TTL_MS):
        return dict(cached["data"]), list(cached.get("internal") or []), False
    try:
        res = _fetch_text(SOURCES[source]["base"] + "/en/mods/" + urllib.parse.quote(mod_id))
        parsed = _parse_c2_detail(res["text"], SOURCES[source]["base"], mod_id)
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando ficha guardada.", "Offline: showing saved details.")})
            return data, list(cached.get("internal") or []), True
        raise
    files: list[dict[str, Any]] = []
    internals: list[dict[str, Any]] = []
    for entry in parsed["entries"][:10]:
        f, i, _rate = _resolve_c2_entry(entry, mod_id, parsed["version"])
        files.extend(f)
        internals.extend(i)
    files, internals = _dedupe_files(files, internals)
    data = _detail_response(source, mod_id, parsed["name"], parsed["summary"], parsed["description"],
                            parsed["author"], parsed["version"], parsed["category"], parsed["licence"],
                            parsed["works"], parsed["works_vodka"], parsed["page_url"],
                            parsed["repo_url"], files, parsed["page_url"],
                            **_trust_fields(source))
    for internal in internals:
        _cache_put_file(internal["file_id"], internal)
    _cache_put("details", key, {"data": data, "internal": internals})
    return data, internals, False


def _portwatch_files(mod: dict[str, Any], mod_id: str, version: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    rel = _portwatch_latest_release(mod)
    if rel:
        ext = str(rel.get("externalUrl") or rel.get("external_url") or "")
        sha = str(rel.get("sha256") or "").lower()
        if ext:
            files, internals, rate = _classify_url("portwatch", mod_id, version, ext,
                                                   str(rel.get("version") or _t("Descarga", "Download")), sha256=sha)
            if files:
                return files, internals, rate
    repo_url = str(mod.get("repoUrl") or mod.get("repo_url") or "")
    repo = str(mod.get("repo") or "")
    if str(mod.get("forge") or "").lower() == "github" and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        try:
            files = _github_release(repo.split("/", 1)[0], repo.split("/", 1)[1], None)
            if files:
                return [x[0] for x in files], [x[1] for x in files], ""
        except ModWebError as exc:
            if exc.code == "rate_limit":
                opt, internal = _external_option(repo_url or SOURCES["portwatch"]["home"],
                                                 _t("GitHub no responde ahora (limite temporal); abre la ficha original.", "GitHub is not responding right now (temporary limit); open the original page."))
                return [opt], [internal], "rate_limit"
    return [], [], ""


def _portwatch_detail(query: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    source = _validate_source(_q1(query, "source"))
    mod_id = _validate_id(_q1(query, "id"))
    key = f"portwatch|{mod_id}"
    cached = _cache_get("details", key)
    if _fresh(cached, DETAIL_TTL_MS):
        return dict(cached["data"]), list(cached.get("internal") or []), False
    items, stale = _portwatch_all()
    mod = None
    try:
        mods, stale = _portwatch_raw()
        for m in mods:
            if str(m.get("id") or m.get("slug") or "") == mod_id:
                mod = m
                break
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando ficha guardada.", "Offline: showing saved details.")})
            return data, list(cached.get("internal") or []), True
        raise
    if mod is None:
        if cached:
            return dict(cached["data"]), list(cached.get("internal") or []), stale
        raise _err("not_found", _t("Ese mod ya no esta en PortWatch.", "That mod is no longer on PortWatch."), 404)
    item = _portwatch_item(mod) or {}
    version = str(item.get("version") or "")
    files, internals, _rate = _portwatch_files(mod, mod_id, version)
    files, internals = _dedupe_files(files, internals)
    page_url = str(item.get("page_url") or SOURCES["portwatch"]["home"])
    repo_url = str(mod.get("repoUrl") or mod.get("repo_url") or "")
    works = mod.get("works") if isinstance(mod.get("works"), list) else []
    works_names = [str(w.get("build") or "") for w in works if isinstance(w, dict) and w.get("build")]
    works_vodka = any(x.lower() == "vodka" for x in works_names)
    data = _detail_response(source, mod_id, str(item.get("name") or mod_id), str(item.get("summary") or ""),
                            str(mod.get("body") or item.get("summary") or ""), str(item.get("author") or ""),
                            version, str(item.get("category") or ""), str(mod.get("licence") or ""),
                            works_names, works_vodka, page_url, repo_url, files,
                            (repo_url or page_url) if not files else (files[0].get("external_url") or page_url),
                            verified=item.get("verified"), verification=item.get("verification"))
    for internal in internals:
        _cache_put_file(internal["file_id"], internal)
    _cache_put("details", key, {"data": data, "internal": internals})
    return data, internals, stale


# --------------------------------------------------------------------------- confianza por fuente

# Solo lo que cada web declara; portwatch lo trae por mod.
SOURCE_TRUST: dict[str, tuple[str, str]] = {
    "vicemods": ("community", "unknown"),
    "portwatch": ("unknown", "unknown"),
    "vicemods6": ("reviewed", "scanned"),
    "vipermods": ("reviewed", "unknown"),
}


def _trust_fields(source: str) -> dict[str, Any]:
    ver, safe = SOURCE_TRUST.get(source, ("unknown", "unknown"))
    return {
        "verified": None,
        "verification": {"status": ver, "by": "source" if ver != "unknown" else ""},
        "safety": {"status": safe, "by": "source" if safe != "unknown" else ""},
    }


def _rating(value: Any, count: Any = None) -> dict[str, Any] | None:
    try:
        v = round(float(value), 1)
    except (TypeError, ValueError):
        return None
    if not 0 < v <= 5:
        return None
    try:
        c = int(str(count).replace(",", "")) if count is not None else None
    except ValueError:
        c = None
    if c == 0:
        return None
    return {"value": v, "count": c, "scale": 5}


def _ld_objects(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', text, re.S):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        for d in data if isinstance(data, list) else [data]:
            if not isinstance(d, dict):
                continue
            graph = d.get("@graph")
            out.extend(x for x in (graph if isinstance(graph, list) else [d]) if isinstance(x, dict))
    return out


def _by_title(node: _Node, pattern: str) -> re.Match | None:
    for el in _walk(node):
        m = re.fullmatch(pattern, str(el.attrs.get("title") or ""))
        if m:
            return m
    return None


def _to_int(raw: str) -> int | None:
    try:
        return int(re.sub(r"[.,]", "", raw))
    except ValueError:
        return None


# --------------------------------------------------------------------------- Vice Mods VI

_VM6_HREF = re.compile(r"/mods/([A-Za-z0-9][A-Za-z0-9.-]*)/([A-Za-z0-9][A-Za-z0-9._-]*)")


def _parse_vm6_catalog(text: str, base: str) -> list[dict[str, Any]]:
    source = "vicemods6"
    tree = _tree(text)
    labels = {en.casefold(): cid for cid, en in _SOURCES_EN[source]["categories"].items()}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for h2 in _find_all(tree, tag="h2"):
        link = _first(h2, tag="a")
        m = _VM6_HREF.fullmatch(link.attrs.get("href") or "") if link is not None else None
        if not m or m.group(1) == "c":
            continue
        mod_id = f"{m.group(1)}__{m.group(2)}"
        if mod_id in seen or not _ID_RE.fullmatch(mod_id):
            continue
        card: _Node | None = h2.parent
        while card is not None and _by_title(card, r"[\d,]+ downloads?") is None:
            card = card.parent
        if card is None or len(_find_all(card, tag="h2")) != 1:
            continue
        seen.add(mod_id)
        author = ""
        for a in _find_all(card, tag="a"):
            if (a.attrs.get("href") or "").startswith("/u/"):
                author = _text(a)
                break
        cats = []
        for span in _find_all(card, tag="span"):
            cid = labels.get(_text(span).casefold())
            if cid and cid not in cats:
                cats.append(cid)
        dl = _by_title(card, r"([\d,]+) downloads?")
        rt = _by_title(card, r"([\d.]+) out of 5 from ([\d,]+) ratings?")
        ctext = _text(card)
        badges = []
        if "Contains code" in ctext:
            badges.append("code")
        if "18+" in ctext:
            badges.append("adult")
        item = _item(source, mod_id, _text(link), _text(_first(card, tag="p", cls="line-clamp-2")),
                     author, cats[0] if cats else "", "", _to_int(dl.group(1)) if dl else None,
                     None, None, f"{base}/mods/{m.group(1)}/{m.group(2)}",
                     rating=_rating(rt.group(1), rt.group(2)) if rt else None, badges=badges)
        item["_cats"] = cats
        out.append(item)
    return out


def _load_vm6(sort: str) -> list[dict[str, Any]]:
    base = SOURCES["vicemods6"]["base"]
    order = {"newest": "newest", "updated": "updated", "rating": "rating"}.get(sort, "")
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for page in range(1, 11):
        params = {"page": str(page)}
        if order:
            params["sort"] = order
        res = _fetch_text(base + "/mods?" + urllib.parse.urlencode(params))
        fresh = [it for it in _parse_vm6_catalog(res["text"], base) if it["id"] not in seen]
        if not fresh:
            break
        seen.update(it["id"] for it in fresh)
        items.extend(fresh)
    return items


# --------------------------------------------------------------------------- VIper Mods

# categoria de la web -> etiquetas que usan sus tarjetas
_VIPER_TAGS = {
    "trainers": {"trainer", "trainers"}, "appearance": {"appearance"}, "vehicles": {"vehicles"},
    "gameplay": {"gameplay"}, "roleplay": {"roleplay", "crime"}, "vr-camera": {"vr camera", "camera"},
    "multiplayer": {"multiplayer"}, "weapons": {"weapons"}, "performance": {"performance"},
    "audio-radio": {"audio radio"}, "controls": {"controls"}, "tools": {"tools", "utility"},
}


def _parse_viper_catalog(text: str, base: str) -> list[dict[str, Any]]:
    source = "vipermods"
    out: list[dict[str, Any]] = []
    for card in _find_all(_tree(text), tag="article", cls="card"):
        mod_id = card.attrs.get("data-id") or ""
        if not _ID_RE.fullmatch(mod_id):
            continue
        tags_node = _first(card, cls="mini-tags")
        tags = {_text(s).casefold() for s in _find_all(tags_node, tag="span")} if tags_node else set()
        cats = [cid for cid, names in _VIPER_TAGS.items() if names & tags]
        dl = _by_title(card, r"([\d,]+) downloads?")
        author = re.sub(r"^by\s+", "", _text(_first(card, cls="by")))
        item = _item(source, mod_id, _text(_first(card, tag="h3")), _text(_first(card, tag="p", cls="desc")),
                     author, cats[0] if cats else "", "", _to_int(dl.group(1)) if dl else None,
                     None, None, f"{base}/mods/{mod_id}",
                     badges=["external"] if "external" in tags else [])
        item["_cats"] = cats
        out.append(item)
    return out


def _load_viper(sort: str) -> list[dict[str, Any]]:
    base = SOURCES["vipermods"]["base"]
    return _parse_viper_catalog(_fetch_text(base + "/mods")["text"], base)


# --------------------------------------------------------------------------- Catalogo 3

_GDB_CATS = {"c-performance": "performance", "c-gameplay": "gameplay", "c-trainer": "trainers",
             "c-loader": "loaders", "c-graphics": "graphics"}


def _parse_gdb_catalog(text: str, base: str) -> list[dict[str, Any]]:
    source = "catalog3"
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for card in _find_all(_tree(text), tag="article", cls="mod-card"):
        mod_id = card.attrs.get("data-mod") or ""
        if mod_id in seen or not _ID_RE.fullmatch(mod_id):
            continue
        seen.add(mod_id)
        cat = ""
        icon = _first(card, cls="mod-ic")
        if icon is not None:
            cat = next((_GDB_CATS[c] for c in _classes(icon) if c in _GDB_CATS), "")
        repo = ""
        for a in _find_all(card, tag="a"):
            href = a.attrs.get("href") or ""
            if href.startswith("https://github.com/"):
                repo = href
                break
        name = _text(_first(card, tag="h3")) or mod_id
        rel = re.search(r"Latest:.*?\bv(\d+(?:\.\d+)+)", _text(_first(card, cls="mod-rel")))
        author = repo.split("/")[3] if repo else ""
        works = True if "vodka" in _text(card).casefold() else None
        item = _item(source, mod_id, name,
                     _text(_first(card, cls="mod-desc")) or _text(_first(card, cls="mod-outcome")),
                     author, cat, "v" + rel.group(1) if rel else "", None, None, works,
                     f"{base}/mods#{mod_id}", badges=["open_source"] if repo else [])
        item["_cats"] = [cat] if cat else []
        item["_repo"] = repo
        out.append(item)
    return out


def _load_gdb(sort: str) -> list[dict[str, Any]]:
    base = SOURCES["catalog3"]["base"]
    return _parse_gdb_catalog(_fetch_text(base + "/mods")["text"], base)


# --------------------------------------------------------------------------- catalogo local comun

_LOCAL_LOADERS = {"vicemods6": _load_vm6, "vipermods": _load_viper, "catalog3": _load_gdb}


def _local_items(source: str, sort: str) -> tuple[list[dict[str, Any]], bool]:
    order = sort if source == "vicemods6" and sort in ("newest", "updated", "rating") else ""
    key = f"{source}|__all__|{order}"
    cached = _cache_get("catalogs", key)
    if _fresh(cached, CATALOG_TTL_MS):
        return list(cached.get("items") or []), False
    try:
        items = _LOCAL_LOADERS[source](sort)
        if not items:
            raise _err("bad_upstream", _t("La web de origen cambio de formato o no devolvio mods.",
                                          "The source site changed its format or returned no mods."), 502)
    except ModWebError:
        if cached:
            return list(cached.get("items") or []), True
        raise
    _cache_put("catalogs", key, {"items": items})
    return list(items), False


def _local_catalog(query: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    source, q, cat, sort, page, verified, safe, rated, vodka = _validate_catalog_params(query)
    items, stale = _local_items(source, sort)
    trust = _trust_fields(source)
    items = [dict(it, **trust, category_label=_category_label(source, it.get("category") or "")) for it in items]
    if q:
        ql = q.casefold()
        items = [it for it in items
                 if ql in (it.get("name") or "").casefold()
                 or ql in (it.get("summary") or "").casefold()
                 or ql in (it.get("author") or "").casefold()]
    if cat:
        items = [it for it in items if cat in (it.get("_cats") or [])]
    items = [it for it in items if _passes(it, verified, safe, rated, vodka)]
    items = _sort_items(items, sort, q)
    chunk, more = _paginate(items, page, SOURCES[source]["per_page"])
    chunk = [{k: v for k, v in it.items() if not k.startswith("_")} for it in chunk]
    data = _catalog_response(source, chunk, page, len(items), more, stale=stale, offline=stale,
                             message=_t("Sin conexion: mostrando catalogo guardado.",
                                        "Offline: showing saved catalog.") if stale else "")
    return data, stale


def _passes(item: dict[str, Any], verified: int, safe: int, rated: int, vodka: int) -> bool:
    if verified and (item.get("verification") or {}).get("status") not in ("verified", "reviewed"):
        return False
    if safe and (item.get("safety") or {}).get("status") not in ("safe", "scanned"):
        return False
    if rated and not item.get("rating"):
        return False
    if vodka and item.get("works_vodka") is not True:
        return False
    return True


# --------------------------------------------------------------------------- fichas de las webs nuevas

def _local_page(source: str, mod_id: str) -> tuple[str, str]:
    base = SOURCES[source]["base"]
    if source == "vicemods6":
        author, sep, slug = mod_id.partition("__")
        if not sep or not slug:
            raise _err("bad_id", _t("Identificador de mod no valido.", "Invalid mod ID."), 400)
        url = f"{base}/mods/{urllib.parse.quote(author)}/{urllib.parse.quote(slug)}"
    else:
        url = f"{base}/mods/{urllib.parse.quote(mod_id)}"
    return url, _fetch_text(url)["text"]


def _local_detail(query: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    source = _validate_source(_q1(query, "source"))
    mod_id = _validate_id(_q1(query, "id"))
    key = f"{source}|{mod_id}"
    cached = _cache_get("details", key)
    if _fresh(cached, DETAIL_TTL_MS):
        return dict(cached["data"]), list(cached.get("internal") or []), False
    try:
        items, _stale = _local_items(source, "relevance")
        item = next((it for it in items if it.get("id") == mod_id), None)
        files: list[dict[str, Any]] = []
        internals: list[dict[str, Any]] = []
        licence, repo_url, description, gh_error, page_name = "", "", "", "", ""
        version = str(item.get("version") or "") if item else ""
        if source == "catalog3":
            if item is None:
                raise _err("not_found", _t("Ese mod ya no esta en la lista.", "That mod is no longer listed."), 404)
            page_url, repo_url = item["page_url"], item.get("_repo") or ""
            description = item.get("summary") or ""
            if repo_url:
                files, internals, gh_error = _classify_url(source, mod_id, version, repo_url)
                if gh_error and cached:
                    raise _err("offline", gh_error, 502)
        else:
            page_url, text = _local_page(source, mod_id)
            tree = _tree(text)
            meta: dict[str, Any] = {}
            for obj in _ld_objects(text):
                if obj.get("@type") in ("CreativeWork", "SoftwareApplication") and obj.get("name"):
                    meta = obj
                    break
            page_name = str(meta.get("name") or "")
            description = str(meta.get("description") or "")
            for head in _find_all(tree, tag="h2"):
                title = _text(head).casefold()
                if (title == "description" or title.startswith("about ")) and head.parent is not None:
                    node = head.parent
                    while node.parent is not None and len(_text(node)) <= len(title) + 40:
                        node = node.parent
                    body = _raw_text(node).strip()
                    if body.casefold().startswith(title):
                        body = body[len(title):].lstrip()
                    if len(body) > len(description):
                        description = body
                    break
            version = str(meta.get("version") or meta.get("softwareVersion") or version)
            licence = str(meta.get("license") or "")
            for a in _find_all(tree, tag="a"):
                href = a.attrs.get("href") or ""
                gh = _parse_github_url(href)
                if gh and not href.rstrip("/").endswith(("/viper", "/viper-mod-manager/releases")):
                    repo_url = href
                    break
            opt, internal = _external_option(page_url, _t(
                "Esta web instala desde su propia aplicacion: se abre en el navegador.",
                "This site installs through its own app: opens in the browser."))
            files, internals = [opt], [internal]
    except ModWebError:
        if cached:
            data = dict(cached["data"])
            data.update({"stale": True, "offline": True, "message": _t("Sin conexion: mostrando ficha guardada.", "Offline: showing saved details.")})
            return data, list(cached.get("internal") or []), True
        raise
    files, internals = _dedupe_files(files, internals)
    name = (item or {}).get("name") or page_name or mod_id
    author = (item or {}).get("author") or ""
    works_vodka = (item or {}).get("works_vodka")
    data = _detail_response(source, mod_id, name, (item or {}).get("summary") or description,
                            description, author, version, (item or {}).get("category") or "", licence,
                            ["vodka"] if works_vodka else [], works_vodka, page_url, repo_url, files,
                            page_url, rating=(item or {}).get("rating"), badges=(item or {}).get("badges"),
                            **_trust_fields(source))
    for internal in internals:
        _cache_put_file(internal["file_id"], internal)
    if not gh_error:
        _cache_put("details", key, {"data": data, "internal": internals})
    return data, internals, False


def _get_detail(query: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    source = _validate_source(_q1(query, "source"))
    _validate_id(_q1(query, "id"))
    if source == "vicemods":
        return _vice_detail(query)
    if source == "catalog2":
        return _c2_detail(query)
    if source == "portwatch":
        return _portwatch_detail(query)
    return _local_detail(query)


# --------------------------------------------------------------------------- catalogo / detalle publicos

def sources_payload() -> dict[str, Any]:
    out = []
    for sid, src in SOURCES.items():
        host = urllib.parse.urlsplit(src["base"]).hostname or ""
        ver, safe = SOURCE_TRUST[sid]
        caps = ["catalog", "search", "category", "sort", "pagination"]
        if sid == "portwatch" or ver in ("verified", "reviewed"):
            caps.append("verified")
        if sid == "vicemods6":
            caps.append("rating")
        out.append({
            "id": sid, "name": src["name"], "home": src["home"],
            "note": _t(src["note"], _SOURCES_EN[sid]["note"]),
            "hosts": [host, "www." + host],
            "trust": {"reviewed": True if sid == "portwatch" or ver == "reviewed" else None,
                      "scanned": True if safe == "scanned" else None},
            "capabilities": caps,
            "kind": "json" if sid == "portwatch" else "html",
        })
    return {"ok": True, "sources": out}


def get_catalog(query: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    source, _q, _cat, _sort, page, verified, safe, rated, vodka = _validate_catalog_params(query)
    if source == "portwatch":
        data, _stale = _portwatch_catalog(query)
        return 200, data
    if source in _LOCAL_LOADERS:
        data, _stale = _local_catalog(query)
        return 200, data
    # webs paginadas en su servidor: la confianza es la de la fuente
    ver, safety = SOURCE_TRUST[source]
    missing = ""
    if verified and ver not in ("verified", "reviewed"):
        missing = _t("Esta web no declara verificacion de sus mods.", "This site does not state that its mods are verified.")
    elif safe and safety not in ("safe", "scanned"):
        missing = _t("Esta web no declara analisis de seguridad.", "This site does not state any security scan.")
    elif rated:
        missing = _t("Esta web no muestra valoraciones en su catalogo.", "This site shows no ratings in its catalog.")
    if missing:
        return 200, _catalog_response(source, [], page, 0, False, message=missing)
    data, _stale = (_vice_catalog if source == "vicemods" else _c2_catalog)(query)
    data = dict(data)
    trust = _trust_fields(source)
    data["items"] = [dict(it, **trust) for it in data.get("items", [])]
    if vodka:
        data["items"] = [it for it in data["items"] if it.get("works_vodka") is True]
        data["total"] = None
    return 200, data


def get_detail(query: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    data, _internal, _stale = _get_detail(query)
    return 200, data


# --------------------------------------------------------------------------- staging

def _staging_root() -> str:
    return os.path.join(_data_dir(), "modwebs-staging")


def _staging_dir(token: str) -> str:
    return os.path.join(_staging_root(), token)


def _cleanup_staging() -> None:
    root = _staging_root()
    if not os.path.isdir(root):
        return
    now = time.time()
    try:
        names = os.listdir(root)
    except OSError:
        return
    for name in names:
        if not _TOKEN_RE.fullmatch(name):
            continue
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        try:
            meta = None
            mp = os.path.join(d, "meta.json")
            if os.path.isfile(mp):
                with open(mp, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
            created = float(meta.get("created_at") or 0) if isinstance(meta, dict) else 0.0
            if not created:
                created = os.path.getmtime(d)
            if now - created > STAGING_TTL_SEC:
                shutil.rmtree(d, ignore_errors=True)
        except Exception:  # noqa: BLE001
            shutil.rmtree(d, ignore_errors=True)


def _zip_plan(archive: str, mods_dir: str) -> tuple[zipfile.ZipFile, list[zipfile.ZipInfo], list[str], list[dict[str, Any]], list[str], list[str], int, int]:
    zf = zipfile.ZipFile(archive)
    infos = [i for i in zf.infolist() if not i.is_dir()]
    if not infos:
        zf.close()
        raise _err("bad_request", _t("El ZIP esta vacio.", "The ZIP is empty."), 400)
    names = [i.filename.replace("\\", "/") for i in infos]
    srv = _srv()
    err = srv._check_zip_names(names)
    if err:
        zf.close()
        raise _err("bad_request", err, 400)
    err = srv._zip_validate(zf, infos, MAX_UNCOMPRESSED_BYTES,
                            _t("El ZIP es demasiado grande.", "The ZIP is too large."))
    if err:
        zf.close()
        raise _err("bad_request", err, 400)
    root = os.path.abspath(mods_dir)
    plan: list[dict[str, Any]] = []
    conflicts: list[str] = []
    plugins: list[str] = []
    total_bytes = 0
    for info, name in zip(infos, names):
        rel = name.strip("/")
        if not rel:
            continue
        parts = rel.split("/")
        if any(p in ("", ".", "..") for p in parts):
            zf.close()
            raise _err("bad_request", _t("El ZIP contiene rutas no seguras.", "The ZIP contains unsafe paths."), 400)
        dest = os.path.abspath(os.path.join(root, *parts))
        if not dest.startswith(root + os.sep):
            zf.close()
            raise _err("bad_request", _t("El ZIP contiene rutas no seguras.", "The ZIP contains unsafe paths."), 400)
        size = int(info.file_size or 0)
        total_bytes += size
        conflict = bool(os.path.exists(dest))
        if conflict:
            conflicts.append(rel)
        if rel.lower().endswith((".asi", ".dll")) and "/" not in rel:
            plugins.append(rel)
        plan.append({"path": rel, "size": size, "conflict": conflict})
    return zf, infos, names, plan, conflicts, plugins, len(plan), total_bytes


def _prepare_response(meta: dict[str, Any], plan: list[dict[str, Any]], conflicts: list[str],
                      plugins: list[str], total_files: int, total_bytes: int, archive: dict[str, Any],
                      warnings: list[str]) -> dict[str, Any]:
    out = {
        "ok": True, "token": meta["token"], "source": meta["source"],
        "source_name": SOURCES.get(meta["source"], {}).get("name", meta["source"]),
        "id": meta["id"], "name": meta.get("name") or meta["id"],
        "version": meta.get("version") or "", "author": meta.get("author") or "",
        "page_url": meta.get("page_url") or "", "file_id": meta.get("file_id") or "",
        "label": meta.get("label") or "", "archive": archive,
        "files": plan[:200], "files_truncated": total_files > 200,
        "total_files": total_files, "total_bytes": total_bytes,
        "conflicts": conflicts, "plugins": plugins, "mods_dir": meta["mods_dir"],
        "warnings": warnings,
    }
    safety = meta.get("safety")
    if safety:
        out["safety"] = safety
    return out


def prepare(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    source = _validate_source(data.get("source"))
    mod_id = _validate_id(data.get("id"))
    file_id = str(data.get("file_id") or "").strip()
    if not _FILE_ID_RE.fullmatch(file_id):
        raise _err("bad_id", _t("Archivo de descarga no valido.", "Invalid download file."), 400)
    detail, internals, _stale = _get_detail({"source": source, "id": mod_id})
    file_opt = next((f for f in (detail.get("files") or []) if str(f.get("file_id")) == file_id), None)
    if file_opt is None:
        raise _err("not_found", _t("Ese archivo ya no esta disponible. Vuelve a abrir la ficha.", "That file is no longer available. Reopen the details page."), 404)
    if not file_opt.get("auto_install"):
        ext = file_opt.get("external_url") or detail.get("external_url") or ""
        raise _err("not_auto", file_opt.get("reason") or _t("Ese archivo solo esta disponible en la web original.", "That file is only available on the original website."), 422, ext)
    internal = next((x for x in internals if str(x.get("file_id")) == file_id), None)
    if internal is None:
        internal = _cache_get_file(file_id)
    if not internal or not internal.get("url"):
        raise _err("not_found", _t("No se pudo resolver el archivo. Vuelve a abrir la ficha.", "Could not resolve the file. Reopen the details page."), 404)
    _cleanup_staging()
    token = secrets.token_hex(16)
    sdir = _staging_dir(token)
    os.makedirs(sdir, exist_ok=True)
    archive_path = os.path.join(sdir, "archive.zip")
    filename = os.path.basename(str(internal.get("filename") or "") or "archive.zip")
    if not filename.lower().endswith(".zip"):
        filename = "archive.zip"
    expected_sha = str(internal.get("sha256") or "")
    try:
        sha, size, _final = _download_to(str(internal["url"]), archive_path, expected_sha=expected_sha)
        zf, infos, names, plan, conflicts, plugins, total_files, total_bytes = _zip_plan(archive_path, _mods_dir())
        with zf:
            pass
        # analisis de seguridad con bease_modsafe (si esta disponible)
        safety_report = None
        if _MODSAFE_AVAILABLE and _modsafe is not None:
            try:
                safety_report = _modsafe.scan_zip(archive_path)
            except Exception:  # noqa: BLE001
                safety_report = None
        if safety_report is None:
            safety_report = {"level": "unknown", "label_es": "Sin analizar", "label_en": "Not analyzed",
                             "summary_es": "Modulo de analisis no disponible.", "summary_en": "Safety module not available.",
                             "flags": [], "stats": {}, "truncated": False,
                             "disclaimer_es": DISCLAIMER_ES if 'DISCLAIMER_ES' in globals() else "Analisis estatico basico; no sustituye a un antivirus.",
                             "disclaimer_en": DISCLAIMER_EN if 'DISCLAIMER_EN' in globals() else "Basic static analysis; not a substitute for antivirus."}
        meta_safety = safety_report
        warnings: list[str] = []
        if _game_running():
            warnings.append(_t("Cierra VODKA antes de instalar: el commit se bloqueara.", "Close VODKA before installing: the commit will be blocked."))
        if conflicts:
            warnings.append(_t("Sustituye archivos existentes: se guardara copia en mods-backups.", "Existing files will be replaced: a copy will be saved in mods-backups."))
        sl = safety_report.get("level") if isinstance(safety_report, dict) else "unknown"
        if sl == "danger":
            warnings.append(_t("Riesgo detectado en el analisis estatico: no instalar salvo que aceptes el riesgo.", "Risk detected in static analysis: do not install unless you accept the risk."))
        elif sl == "caution":
            warnings.append(_t("El analisis estatico indica que revisar antes de instalar.", "Static analysis suggests reviewing before installing."))
        meta = {
            "token": token, "source": source, "id": mod_id, "name": detail.get("name") or mod_id,
            "version": detail.get("version") or "", "author": detail.get("author") or "",
            "page_url": detail.get("page_url") or "", "file_id": file_id,
            "label": file_opt.get("label") or "", "mods_dir": _mods_dir(),
            "archive": {"filename": filename, "size": size, "sha256": sha},
            "safety": meta_safety,
            "created_at": time.time(), "file": internal,
        }
        _atomic_write(os.path.join(sdir, "meta.json"),
                      json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        return 200, _prepare_response(meta, plan, conflicts, plugins, total_files, total_bytes,
                                      meta["archive"], warnings)
    except Exception:
        shutil.rmtree(sdir, ignore_errors=True)
        raise


def _safe_id_for_backup(value: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", value or "mod").strip("._-")
    return (s or "mod")[:80]


def _backup_conflicts(root: str, conflicts: list[str], mod_id: str) -> tuple[str, int]:
    if not conflicts:
        return "", 0
    bkdir = os.path.join(_data_dir(), "mods-backups")
    try:
        os.makedirs(bkdir, exist_ok=True)
    except OSError as exc:
        raise _err("install_failed", _t(f"No se pudo crear la carpeta de backups: {exc}",
                                        f"Could not create the backups folder: {exc}"), 500)
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = os.path.join(bkdir, f"modwebs-{stamp}-{_safe_id_for_backup(mod_id)}.zip")
    dest = base
    n = 1
    while os.path.exists(dest):
        dest = base[:-4] + f"-{n}.zip"
        n += 1
    count = 0
    try:
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel in conflicts:
                src = os.path.abspath(os.path.join(root, *rel.split("/")))
                if not src.startswith(os.path.abspath(root) + os.sep):
                    continue
                if os.path.isfile(src):
                    zf.write(src, rel)
                    count += 1
                elif os.path.isdir(src):
                    for dp, _dns, fns in os.walk(src):
                        for fn in fns:
                            full = os.path.join(dp, fn)
                            arc = rel + "/" + os.path.relpath(full, src).replace("\\", "/")
                            zf.write(full, arc)
                            count += 1
        if count <= 0:
            try:
                os.remove(dest)
            except OSError:
                pass
            return "", 0
        return dest, count
    except Exception as exc:  # noqa: BLE001
        try:
            if os.path.exists(dest):
                os.remove(dest)
        except OSError:
            pass
        raise _err("install_failed", _t(f"No se pudo crear el backup de mods: {exc}",
                                        f"Could not create the mods backup: {exc}"), 500)


def commit(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    token = str(data.get("token") or "").strip()
    if not _TOKEN_RE.fullmatch(token):
        raise _err("bad_request", _t("Token de instalacion no valido.", "Invalid install token."), 400)
    sdir = _staging_dir(token)
    mp = os.path.join(sdir, "meta.json")
    if not os.path.isdir(sdir) or not os.path.isfile(mp):
        raise _err("staging_missing", _t("La descarga temporal ya no esta disponible. Vuelve a intentarlo.", "The temporary download is no longer available. Try again."), 404)
    try:
        with open(mp, "r", encoding="utf-8") as fh:
            meta = json.load(fh)
    except Exception:  # noqa: BLE001
        shutil.rmtree(sdir, ignore_errors=True)
        raise _err("staging_missing", _t("La descarga temporal ya no esta disponible. Vuelve a intentarlo.", "The temporary download is no longer available. Try again."), 404)
    if not isinstance(meta, dict):
        shutil.rmtree(sdir, ignore_errors=True)
        raise _err("staging_missing", _t("La descarga temporal ya no esta disponible. Vuelve a intentarlo.", "The temporary download is no longer available. Try again."), 404)
    try:
        created = float(meta.get("created_at") or 0)
    except (TypeError, ValueError):
        created = 0
    if not created or time.time() - created > STAGING_TTL_SEC:
        shutil.rmtree(sdir, ignore_errors=True)
        raise _err("staging_missing", _t("La descarga temporal ya no esta disponible. Vuelve a intentarlo.", "The temporary download is no longer available. Try again."), 404)
    # bloqueo por seguridad: danger sin accept_risk explicito
    safety_level = (meta.get("safety") or {}).get("level")
    accept_risk = data.get("accept_risk")
    accept_risk = accept_risk is True or str(accept_risk).lower() in ("true", "1", "on")
    if safety_level == "danger" and not accept_risk:
        raise _err("unsafe_archive", _t("El analisis estatico detecto riesgo en este ZIP. Para instalar de todos modos envia accept_risk:true.", "Static analysis detected risk in this ZIP. To install anyway, send accept_risk:true."), 409)
    if _game_running():
        raise _err("game_running", _t("Cierra VODKA antes de instalar mods.", "Close VODKA before installing mods."), 409)
    archive = os.path.join(sdir, "archive.zip")
    if not os.path.isfile(archive):
        shutil.rmtree(sdir, ignore_errors=True)
        raise _err("staging_missing", _t("La descarga temporal ya no esta disponible. Vuelve a intentarlo.", "The temporary download is no longer available. Try again."), 404)
    root = _mods_dir()
    try:
        zf, infos, names, plan, conflicts, _plugins, _total_files, _total_bytes = _zip_plan(archive, root)
    except ModWebError:
        raise
    except Exception as exc:  # noqa: BLE001
        shutil.rmtree(sdir, ignore_errors=True)
        raise _err("install_failed", _t(f"No se pudo leer el ZIP descargado: {exc}",
                                        f"Could not read the downloaded ZIP: {exc}"), 500)
    with zf:
        backup, backed = _backup_conflicts(root, conflicts, str(meta.get("id") or "mod"))
        written = 0
        try:
            os.makedirs(root, exist_ok=True)
            root_abs = os.path.abspath(root)
            for info, name in zip(infos, names):
                rel = name.strip("/")
                if not rel:
                    continue
                parts = rel.split("/")
                if any(p in ("", ".", "..") for p in parts):
                    raise _err("install_failed", _t("El ZIP contiene rutas no seguras.", "The ZIP contains unsafe paths."), 500)
                dest = os.path.abspath(os.path.join(root_abs, *parts))
                if not dest.startswith(root_abs + os.sep):
                    raise _err("install_failed", _t("El ZIP contiene rutas no seguras.", "The ZIP contains unsafe paths."), 500)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                tmp = dest + ".tmp"
                try:
                    with zf.open(info) as fin, open(tmp, "wb") as fout:
                        shutil.copyfileobj(fin, fout, length=1 << 20)
                    os.replace(tmp, dest)
                    written += 1
                finally:
                    try:
                        if os.path.exists(tmp):
                            os.remove(tmp)
                    except OSError:
                        pass
        except ModWebError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise _err("install_failed", _t(f"No se pudo instalar el mod: {exc}",
                                            f"Could not install the mod: {exc}"), 500)
    shutil.rmtree(sdir, ignore_errors=True)
    name = str(meta.get("name") or meta.get("id") or "Mod")
    msg = _t(f"{name} instalado en mods ({written} archivos). Cierra y vuelve a abrir VODKA para cargarlo.",
             f"{name} installed in mods ({written} files). Close and reopen VODKA to load it.")
    return 200, {
        "ok": True, "message": msg, "files_written": written,
        "conflicts_backed_up": backed, "backup": backup, "mods": _mods_info(),
    }


def cancel(data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    token = str(data.get("token") or "").strip()
    if not _TOKEN_RE.fullmatch(token):
        raise _err("bad_request", _t("Token de instalacion no valido.", "Invalid install token."), 400)
    shutil.rmtree(_staging_dir(token), ignore_errors=True)
    return 200, {"ok": True, "message": _t("Preparacion cancelada.", "Preparation cancelled.")}


# --------------------------------------------------------------------------- dispatch

def dispatch(method: str, path: str, query: dict[str, Any] | None = None,
             data: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    m = str(method or "").upper()
    p = str(path or "")
    q = query if isinstance(query, dict) else {}
    d = data if isinstance(data, dict) else {}
    try:
        if m == "GET":
            if p == "/api/modwebs/sources":
                return 200, sources_payload()
            if p == "/api/modwebs/catalog":
                return get_catalog(q)
            if p == "/api/modwebs/detail":
                return get_detail(q)
            return 404, {"ok": False, "error": "not_found", "message": _t("Ruta de mods no encontrada.", "Mods route not found.")}
        if m == "POST":
            if p == "/api/modwebs/prepare":
                return prepare(d)
            if p == "/api/modwebs/commit":
                return commit(d)
            if p == "/api/modwebs/cancel":
                return cancel(d)
            return 404, {"ok": False, "error": "not_found", "message": _t("Ruta de mods no encontrada.", "Mods route not found.")}
        return 405, {"ok": False, "error": "bad_request", "message": _t("Metodo no permitido.", "Method not allowed.")}
    except ModWebError as exc:
        out: dict[str, Any] = {"ok": False, "error": exc.code, "message": exc.message}
        if exc.external_url:
            out["external_url"] = exc.external_url
        return exc.status, out
    except Exception:  # noqa: BLE001
        return 500, {"ok": False, "error": "internal", "message": _t("No se pudo procesar la solicitud de mods.", "Could not process the mods request.")}
