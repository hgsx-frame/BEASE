"""Bease - backend local (solo stdlib). Gestiona VODKA 0.7.7 sin tocar vodka.exe.

v0.3.7: asistente inicial (carpetas, tema, fuentes, sonidos, partidas), mods,
partidas (importar/exportar), deteccion del PC con rendimiento estimado,
presets recomendados Series X/S, instalador de VODKA incluido y actualizaciones
de Bease y VODKA.
"""
from __future__ import annotations

import ctypes
import datetime as _dt
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import threading
import time
import urllib.request
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(APP_DIR, "web")
VODKA_PAYLOAD_DIR = os.path.join(APP_DIR, "vodka")
MENYOO_DIR = os.path.join(APP_DIR, "menyoo")
MENYOO_PAYLOAD = os.path.join(MENYOO_DIR, "menyoo-4.3.1-mods.zip")
MENYOO_MANIFEST = os.path.join(MENYOO_DIR, "manifest.json")
MENYOO_VERSION = "4.3.1"
MENYOO_DLL = "MenyooDX12.dll"

# Carpeta de VODKA: variable de entorno > config guardada > rutas habituales
DEFAULT_BASE = r"C:\VODKA"
LAUNCHER_X = "Abrir VODKA (Series X).cmd"
LAUNCHER_S = "Abrir VODKA.cmd"
HIDDEN_LAUNCHER = "lanzar-oculto.vbs"
LOG_NAME = "vodka-ultima-sesion.log"
GAME_DEFAULT = r"C:\Games\YourGame"
GAME_EXE = "game_scarlett_master.exe"

SETTINGS_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "larp", "data", "7952987A")
SETTINGS = os.path.join(SETTINGS_DIR, "settings.ini")

DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Bease")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
PREFS_FILE = os.path.join(DATA_DIR, "prefs.json")
FEEDBACK_FILE = os.path.join(DATA_DIR, "feedback.json")
DEFAULT_PREFS: dict = {
    "christmas": True, "sounds": True, "volume": 0.7, "snow": True,
    "theme": "light", "font_pack": "snow", "sound_pack": "snow",
}
PREFS_THEMES = ("light", "dark", "bubblegum", "lime")
PREFS_FONTS = ("snow", "classic", "modern", "mono")
PREFS_SOUNDS = ("snow", "crystal", "retro")

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200

try:
    import bease_online as _online
    _ONLINE_IMPORT_ERROR = ""
except Exception as _exc:  # noqa: BLE001
    _online = None
    _ONLINE_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"

try:
    import bease_modsweb as _modsweb
    _MODSWEB_IMPORT_ERROR = ""
except Exception as _exc:  # noqa: BLE001
    _modsweb = None
    _MODSWEB_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"


def _read_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _write_bytes_atomic(path: str, data: bytes) -> None:
    """Escribe un archivo via temporal + os.replace; nunca trunca el destino."""
    d = os.path.dirname(path) or "."
    tmp = os.path.join(d, f".{os.path.basename(path)}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def _unique_path(base: str) -> str:
    """Devuelve `base` o `base-1`, `base-2`... si ya existe."""
    if not os.path.exists(base):
        return base
    n = 1
    while os.path.exists(f"{base}-{n}"):
        n += 1
    return f"{base}-{n}"


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Constante JSON no permitida: {value}")


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write_bytes_atomic(path, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def read_config() -> dict:
    data = _read_json(CONFIG_FILE)
    return data if isinstance(data, dict) else {}


def write_config(cfg: dict) -> None:
    _write_json(CONFIG_FILE, cfg if isinstance(cfg, dict) else {})


def _clean_dir(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip().strip('"').strip()


def _looks_vodka_dir(path: str) -> bool:
    if not path or not os.path.isdir(path):
        return False
    return any(os.path.isfile(os.path.join(path, n)) for n in ("vodka.exe", LAUNCHER_X, LAUNCHER_S))


def _looks_game_dir(path: str) -> bool:
    return bool(path) and os.path.isdir(path) and os.path.isfile(os.path.join(path, GAME_EXE))


def base_dir() -> str:
    env = os.environ.get("BEASE_VODKA_DIR", "").strip().strip('"')
    cfg = read_config().get("vodka_dir", "")
    for cand in (env, cfg, DEFAULT_BASE, os.path.join(os.path.dirname(APP_DIR), "VODKA")):
        if cand and _looks_vodka_dir(cand):
            return os.path.abspath(cand)
    return os.path.abspath(cfg) if cfg else DEFAULT_BASE


def cmd_paths() -> dict:
    base = base_dir()
    return {"x": os.path.join(base, LAUNCHER_X), "s": os.path.join(base, LAUNCHER_S)}


def log_path() -> str:
    return os.path.join(base_dir(), LOG_NAME)


def _launcher_game_dir() -> str:
    for key in ("x", "s"):
        try:
            text = open(cmd_paths()[key], "r", encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        m = re.search(r'set\s+"LARP_GAME_DIR=([^"]+)"', text)
        if m and _looks_game_dir(m.group(1)):
            return m.group(1)
    return ""


def game_dir() -> str:
    env = _clean_dir(os.environ.get("BEASE_GAME_DIR"))
    cfg = _clean_dir(read_config().get("game_dir"))
    for cand in (env, cfg, _launcher_game_dir(), GAME_DEFAULT):
        if _looks_game_dir(cand):
            return os.path.abspath(cand)
    return os.path.abspath(cfg or GAME_DEFAULT)


def saves_dir() -> str:
    cfg = _clean_dir(read_config().get("saves_dir"))
    return os.path.abspath(cfg) if cfg else os.path.join(SETTINGS_DIR, "saves")


def vodka_payload_info() -> dict:
    exe = os.path.join(VODKA_PAYLOAD_DIR, "vodka.exe")
    marker = _read_json(os.path.join(VODKA_PAYLOAD_DIR, "version.json"))
    size = 0
    files = 0
    if os.path.isdir(VODKA_PAYLOAD_DIR):
        for dp, _dns, fns in os.walk(VODKA_PAYLOAD_DIR):
            for fn in fns:
                try:
                    size += os.path.getsize(os.path.join(dp, fn))
                    files += 1
                except OSError:
                    pass
    return {
        "available": os.path.isfile(exe),
        "dir": VODKA_PAYLOAD_DIR,
        "version": str(marker.get("version") or "").strip() or None,
        "size": size,
        "files": files,
    }


def vodka_version() -> str:
    marker = _read_json(os.path.join(base_dir(), ".bease-vodka.json"))
    v = str(marker.get("version") or "").strip()
    if v:
        return v
    payload = vodka_payload_info().get("version")
    return str(payload or "0.7.7")


def config_info() -> dict:
    base = base_dir()
    game = game_dir()
    saves = saves_dir()
    cfg = read_config()
    return {
        "vodka_dir": base,
        "vodka_found": _looks_vodka_dir(base),
        "launchers": {k: os.path.isfile(p) for k, p in cmd_paths().items()},
        "game_dir": game,
        "game_found": _looks_game_dir(game),
        "saves_dir": saves,
        "saves_exists": os.path.isdir(saves),
        "setup_done": bool(cfg.get("setup_done")),
        "vodka_version": vodka_version(),
        "payload": vodka_payload_info(),
        "preset": cfg.get("preset"),
    }


def set_paths(changes: object) -> tuple[bool, str, dict]:
    if not isinstance(changes, dict) or not changes:
        return False, "No hay cambios.", config_info()
    allowed = ("vodka_dir", "game_dir", "saves_dir", "setup_done")
    unknown = [k for k in changes if k not in allowed]
    if unknown:
        return False, f"Campo no válido: {unknown[0]}", config_info()
    for key in ("vodka_dir", "game_dir", "saves_dir"):
        if key in changes and not isinstance(changes.get(key), str):
            return False, f"Valor no válido para {key}.", config_info()
    if "setup_done" in changes and not isinstance(changes.get("setup_done"), bool):
        return False, "Valor no válido para setup_done.", config_info()
    cfg = read_config()
    messages: list[str] = []
    if "vodka_dir" in changes:
        raw = _clean_dir(changes.get("vodka_dir"))
        if not raw:
            cfg.pop("vodka_dir", None)
            messages.append("Carpeta de VODKA en automático.")
        else:
            if not os.path.isdir(raw):
                return False, "La carpeta de VODKA no existe.", config_info()
            if not _looks_vodka_dir(raw):
                return False, "Esa carpeta no contiene VODKA (vodka.exe o los lanzadores).", config_info()
            cfg["vodka_dir"] = os.path.abspath(raw)
            messages.append("Carpeta de VODKA guardada.")
    if "game_dir" in changes:
        raw = _clean_dir(changes.get("game_dir"))
        if not raw:
            cfg.pop("game_dir", None)
            messages.append("Carpeta del juego en automático.")
        else:
            if not _looks_game_dir(raw):
                return False, f"Esa carpeta no contiene el juego ({GAME_EXE}).", config_info()
            cfg["game_dir"] = os.path.abspath(raw)
            messages.append("Carpeta del juego guardada.")
    if "saves_dir" in changes:
        raw = _clean_dir(changes.get("saves_dir"))
        if not raw:
            cfg.pop("saves_dir", None)
            messages.append("Carpeta de partidas en automático.")
        else:
            if not os.path.isdir(raw):
                return False, "La carpeta de partidas no existe.", config_info()
            cfg["saves_dir"] = os.path.abspath(raw)
            messages.append("Carpeta de partidas guardada.")
    if "setup_done" in changes:
        cfg["setup_done"] = changes.get("setup_done") is True
        if cfg["setup_done"]:
            messages.append("Asistente completado.")
    try:
        write_config(cfg)
    except OSError as exc:
        return False, f"No se pudo guardar: {exc}", config_info()
    return True, " ".join(messages) or "Guardado.", config_info()


def set_vodka_dir(path: object) -> tuple[bool, str, dict]:
    return set_paths({"vodka_dir": path})

# ----------------------------------------------------------------------------- catalogo F10
CATALOG_FILE = os.path.join(APP_DIR, "f10_catalog.json")


def _load_catalog() -> list[dict]:
    try:
        with open(CATALOG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:  # noqa: BLE001
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for s in data.get("settings", []) if isinstance(data, dict) else []:
        if not isinstance(s, dict):
            continue
        key = str(s.get("key", "")).strip()
        choices = [str(c) for c in (s.get("choices") or [])]
        if not key or not choices or key in seen:
            continue
        seen.add(key)
        out.append({
            "key": key,
            "label": str(s.get("label") or key),
            "about": str(s.get("about") or ""),
            "page": "untested" if s.get("page") == "untested" else "picture",
            "choices": choices,
            "when": str(s.get("when") or "now"),
            "env": s.get("env") or None,
        })
    return out


CATALOG = _load_catalog()

# Lista blanca = todas las opciones que VODKA ofrece en su menu F10.
ALLOWED: dict[str, list[str]] = {s["key"]: list(s["choices"]) for s in CATALOG}
if not ALLOWED:  # respaldo minimo si falta el catalogo
    ALLOWED = {
        "upscaler_mode": ["native", "ultra quality", "quality", "balanced", "performance", "ultra performance"],
        "frame_generation": ["off", "2x", "3x", "4x"],
        "texture_detail": ["full", "1 level down", "2 levels down"],
        "global_illumination_quality": ["low", "medium", "high", "ultra"],
        "reflection_quality": ["low", "medium", "high", "ultra"],
        "mirror_quality": ["low", "medium", "high", "ultra"],
        "volumetrics_quality": ["low", "medium", "high", "ultra"],
        "volumetrics_lighting_quality": ["low", "medium", "high", "ultra"],
        "volumetrics_raymarch_resolution_unclamped": ["on", "off"],
        "ray_reconstruction": ["on", "off"],
        "frame_warp": ["on", "off"],
        "reflex": ["off", "on", "boost"],
        "upscaler_sharpening": ["off", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1"],
        "motion_blur": ["on", "off"],
        "rain_fix": ["on", "off"],
    }

SHUTDOWN_FLAG = threading.Event()
EDGE_PROC = None
HTTPD = None
WINDOW = None  # ventana pywebview (la asigna Bease.py)
_STATE_LOCK = threading.RLock()


# ----------------------------------------------------------------------------- utils
def _run(args: list[str], timeout: float = 20) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                              creationflags=CREATE_NO_WINDOW, errors="replace")
    except Exception as exc:  # noqa: BLE001
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def game_running() -> bool:
    r = _run(["tasklist", "/FI", "IMAGENAME eq vodka.exe", "/NH"])
    return "vodka.exe" in (r.stdout or "").lower()


def _backup_name(prefix: str = "settings.ini.bak-bease-") -> str:
    with _STATE_LOCK:
        base = prefix + _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        name, n = base, 1
        while os.path.exists(os.path.join(SETTINGS_DIR, name)):
            name = f"{base}-{n}"
            n += 1
        return name


def _split_lines(raw: str) -> list[str]:
    if raw.endswith("\n"):
        raw = raw[:-1]
    return [ln[:-1] if ln.endswith("\r") else ln for ln in raw.split("\n")]


def _read_lines(path: str) -> list[str]:
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as fh:
        return _split_lines(fh.read())


def _read_lines_strict(path: str) -> list[str]:
    """Lectura estricta UTF-8 para operaciones de escritura (no sustituye bytes)."""
    with open(path, "r", encoding="utf-8", errors="strict", newline="") as fh:
        return _split_lines(fh.read())


def _write_lines(path: str, lines: list[str]) -> None:
    _write_bytes_atomic(path, ("\n".join(lines) + "\n").encode("utf-8"))


# ----------------------------------------------------------------------------- prefs UI
def read_prefs() -> dict:
    prefs = dict(DEFAULT_PREFS)
    try:
        with open(PREFS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:  # noqa: BLE001
        return prefs
    if not isinstance(data, dict):
        return prefs
    for key, default in DEFAULT_PREFS.items():
        if key not in data:
            continue
        val = data[key]
        if isinstance(default, bool):
            if isinstance(val, bool):
                prefs[key] = val
        elif key == "volume":
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                continue
            num = float(val)
            if not math.isfinite(num):
                continue
            prefs[key] = round(max(0.0, min(1.0, num)), 2)
        elif key == "theme" and val in PREFS_THEMES:
            prefs[key] = val
        elif key == "font_pack" and val in PREFS_FONTS:
            prefs[key] = val
        elif key == "sound_pack" and val in PREFS_SOUNDS:
            prefs[key] = val
    return prefs


def save_prefs(changes: object) -> tuple[bool, object]:
    if not isinstance(changes, dict) or not changes:
        return False, "No hay cambios de ambiente."
    with _STATE_LOCK:
        prefs = read_prefs()
        changed = False
        for key, val in changes.items():
            if key not in DEFAULT_PREFS:
                return False, f"Opción no válida: {key}"
            default = DEFAULT_PREFS[key]
            if isinstance(default, bool):
                if not isinstance(val, bool):
                    return False, f"Valor no válido para {key}."
            elif key == "volume":
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    return False, "Volumen no válido."
                num = float(val)
                if not math.isfinite(num):
                    return False, "Volumen no válido."
                val = round(max(0.0, min(1.0, num)), 2)
            elif key == "theme":
                if val not in PREFS_THEMES:
                    return False, "Tema no válido."
            elif key == "font_pack":
                if val not in PREFS_FONTS:
                    return False, "Paquete de fuentes no válido."
            elif key == "sound_pack":
                if val not in PREFS_SOUNDS:
                    return False, "Paquete de sonidos no válido."
            if prefs[key] != val:
                prefs[key] = val
                changed = True
        if changed:
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
                tmp = PREFS_FILE + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(prefs, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, PREFS_FILE)
            except OSError as exc:
                return False, f"No se pudieron guardar las preferencias: {exc}"
    return True, prefs


# ----------------------------------------------------------------------------- settings
def read_settings() -> dict[str, str]:
    out: dict[str, str] = {}
    if not os.path.isfile(SETTINGS):
        return out
    for ln in _read_lines(SETTINGS):
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith(";") or s.startswith("["):
            continue
        if "=" in s:
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def save_settings(changes: object) -> tuple[bool, str, list[str]]:
    if game_running():
        return False, "Cierra el juego antes de editar los ajustes.", []
    if not isinstance(changes, dict) or not changes:
        return False, "No hay cambios que guardar.", []
    clean: dict[str, str] = {}
    for k, v in changes.items():
        if not isinstance(k, str) or k not in ALLOWED:
            return False, f"Ajuste no permitido: {k}", []
        if isinstance(v, (list, dict)) or v is None:
            return False, f"Valor no válido para {k}: {v}", []
        v = str(v).strip()
        if v not in ALLOWED[k]:
            return False, f"Valor no válido para {k}: {v}", []
        clean[k] = v
    with _STATE_LOCK:
        if not os.path.isfile(SETTINGS):
            return False, "No se encontró settings.ini.", []
        try:
            lines = _read_lines_strict(SETTINGS)
        except UnicodeDecodeError:
            return False, "settings.ini no usa UTF-8 válido; no se modificó.", []
        except OSError as exc:
            return False, f"No se pudo leer settings.ini: {exc}", []
        current = read_settings()
        positions: dict[str, list[int]] = {}
        for i, ln in enumerate(lines):
            m = re.match(r"^(\s*)([A-Za-z0-9_]+)(\s*)=(.*)$", ln)
            if m:
                positions.setdefault(m.group(2), []).append(i)
        replacements: dict[int, str] = {}
        deletions: set[int] = set()
        missing: dict[str, str] = {}
        changed: list[str] = []
        for k, v in clean.items():
            if current.get(k) == v:
                continue
            pos = positions.get(k)
            if pos:
                # read_settings da prioridad a la ultima aparicion: se actualiza esa
                # y se eliminan las anteriores para que el archivo quede coherente.
                replacements[pos[-1]] = f"{k} = {v}"
                deletions.update(pos[:-1])
                changed.append(k)
            else:
                missing[k] = v
                changed.append(k)
        if not changed:
            return True, "Sin cambios.", []
        new_lines = [replacements.get(i, ln) for i, ln in enumerate(lines) if i not in deletions]
        if missing:
            idx = next((i for i, ln in enumerate(new_lines) if ln.strip() == "[untested]"), len(new_lines))
            ins = idx
            while ins > 0 and not new_lines[ins - 1].strip():
                ins -= 1
            for k, v in missing.items():
                new_lines.insert(ins, f"{k} = {v}")
                ins += 1
        try:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            _write_lines(SETTINGS, new_lines)
        except OSError as exc:
            return False, f"No se pudo guardar settings.ini: {exc}", []
    return True, f"Guardado ({len(changed)} cambio{'s' if len(changed) != 1 else ''}). Backup creado; se aplica al relanzar VODKA.", changed


# ----------------------------------------------------------------------------- raw settings (config libre)
_RAW_LINE = re.compile(r"^\s*([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$")


def read_raw_settings() -> dict:
    if not os.path.isfile(SETTINGS):
        return {"ok": False, "error": "No se encontró settings.ini."}
    try:
        with open(SETTINGS, "r", encoding="utf-8", errors="replace", newline="") as fh:
            text = fh.read()
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo leer settings.ini: {exc}"}
    return {"ok": True, "text": text.replace("\r\n", "\n"), "path": SETTINGS}


def save_raw_settings(text: object) -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de editar settings.ini."}
    if not isinstance(text, str):
        return {"ok": False, "error": "Texto no válido."}
    if "\x00" in text:
        return {"ok": False, "error": "El texto contiene caracteres no válidos."}
    if len(text) > 250_000:
        return {"ok": False, "error": "El texto es demasiado grande."}
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    warnings: list[str] = []
    seen: dict[str, int] = {}
    known = 0
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith(";") or (s.startswith("[") and s.endswith("]")):
            continue
        m = _RAW_LINE.match(ln)
        if not m:
            return {"ok": False, "error": f"Línea {i}: formato no válido (se esperaba clave = valor)."}
        key, val = m.group(1), m.group(2)
        if key in seen:
            return {"ok": False, "error": f"Línea {i}: la clave '{key}' ya aparecía en la línea {seen[key]}."}
        seen[key] = i
        if key in ALLOWED:
            known += 1
            if val not in ALLOWED[key]:
                warnings.append(f"Línea {i}: «{key} = {val}» no es un valor habitual del F10 (VODKA podría ignorarlo).")
        else:
            warnings.append(f"Línea {i}: clave desconocida «{key}» (VODKA la ignorará).")
    if known == 0:
        return {"ok": False, "error": "No hay ninguna clave conocida de VODKA; no se guardó nada."}
    if not os.path.isfile(SETTINGS):
        return {"ok": False, "error": "No se encontró settings.ini."}
    try:
        with _STATE_LOCK:
            with open(SETTINGS, "r", encoding="utf-8", errors="strict", newline="") as fh:
                fh.read()
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            _write_lines(SETTINGS, lines)
    except UnicodeDecodeError:
        return {"ok": False, "error": "settings.ini no usa UTF-8 válido; no se modificó."}
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo guardar settings.ini: {exc}"}
    n = len(warnings)
    msg = "settings.ini guardado con copia de seguridad" + (f" ({n} aviso{'s' if n != 1 else ''})." if n else ".")
    return {"ok": True, "message": msg, "warnings": warnings, "text": "\n".join(lines) + "\n"}


# ----------------------------------------------------------------------------- stream budget
def _is_cmd_comment(line: str) -> bool:
    s = line.lstrip()
    if s.startswith("::"):
        return True
    return bool(re.match(r"@?rem(?:\s|$)", s.lower()))


def _cmd_launcher_lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def read_stream_budget() -> int | None:
    try:
        text = open(cmd_paths()["x"], "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    found: int | None = None
    for line in _cmd_launcher_lines(text):
        if _is_cmd_comment(line):
            continue
        m = re.search(r"--stream-budget\s+(\d+)", line)
        if m:
            found = int(m.group(1))
    return found


def set_stream_budget(value: object) -> tuple[bool, str]:
    if game_running():
        return False, "Cierra el juego antes de editar el stream budget."
    if isinstance(value, bool):
        return False, "Valor no válido."
    if isinstance(value, int):
        budget = value
    elif isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        budget = int(value.strip())
    else:
        return False, "Valor no válido."
    if not (1024 <= budget <= 8192):
        return False, "El stream budget debe estar entre 1024 y 8192 MB."
    with _STATE_LOCK:
        path = cmd_paths()["x"]
        if not os.path.isfile(path):
            return False, "No se encontró el lanzador de Series X."
        try:
            with open(path, "r", encoding="utf-8", errors="replace", newline="") as fh:
                text = fh.read()
        except OSError as exc:
            return False, f"No se pudo leer el lanzador: {exc}"
        lines = _cmd_launcher_lines(text)
        new_lines: list[str] = []
        replaced = 0
        for line in lines:
            if _is_cmd_comment(line):
                new_lines.append(line)
                continue
            new_line, n = re.subn(r"(--stream-budget\s+)\d+", rf"\g<1>{budget}", line)
            if n:
                replaced += n
                new_lines.append(new_line)
            else:
                new_lines.append(line)
        if replaced == 0:
            return False, "No se encontró --stream-budget en el lanzador."
        old = read_stream_budget()
        if old == budget:
            return True, "Sin cambios."
        bak = _unique_path(path + ".bak-bease-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
        try:
            shutil.copy2(path, bak)
            _write_bytes_atomic(path, "".join(new_lines).encode("utf-8"))
        except OSError as exc:
            return False, f"No se pudo guardar el lanzador: {exc}"
    return True, f"Stream budget actualizado a {budget} MB."


# ----------------------------------------------------------------------------- backups
def list_backups() -> list[dict]:
    out = []
    try:
        names = os.listdir(SETTINGS_DIR)
    except OSError:
        return out
    for name in names:
        if not name.startswith("settings.ini.bak"):
            continue
        p = os.path.join(SETTINGS_DIR, name)
        try:
            st = os.stat(p)
        except OSError:
            continue
        out.append({
            "name": name,
            "size": st.st_size,
            "mtime": st.st_mtime,
            "date": _dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M:%S"),
        })
    out.sort(key=lambda b: b["mtime"], reverse=True)
    return out


def restore_backup(name: object) -> tuple[bool, str]:
    if game_running():
        return False, "Cierra el juego antes de restaurar una copia."
    if not isinstance(name, str) or not name.startswith("settings.ini.bak") or "/" in name or "\\" in name or ".." in name:
        return False, "Copia no válida."
    src = os.path.join(SETTINGS_DIR, name)
    if not os.path.isfile(src):
        return False, "La copia ya no existe."
    with _STATE_LOCK:
        if not os.path.isfile(SETTINGS):
            return False, "No se encontró settings.ini para respaldar antes de restaurar."
        tmp = os.path.join(SETTINGS_DIR, f".restore.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            shutil.copy2(src, tmp)
            os.replace(tmp, SETTINGS)
        except OSError as exc:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            return False, f"No se pudo restaurar la copia: {exc}"
    return True, f"Copia restaurada: {name}. Se aplica al relanzar VODKA."


# ----------------------------------------------------------------------------- game control
def launch_game(console: object = "x") -> tuple[bool, str]:
    console = str(console if console is not None and str(console).strip() else "x").strip().lower()
    if console not in ("x", "s"):
        return False, "Perfil no válido."
    if game_running():
        return False, "VODKA ya está abierto."
    try:
        osum = online_summary()
    except Exception:  # noqa: BLE001
        osum = {}
    if (bool(osum.get("room")) or bool(osum.get("pending_join"))) and not menyoo_status().get("installed"):
        return False, "Menyoo DX12 es obligatorio para jugar online. Instálalo en mods desde Bease."
    base = base_dir()
    exe = os.path.join(base, "vodka.exe")
    if not os.path.isfile(exe):
        return False, f"No se encontró vodka.exe en {base}. Revisa la carpeta de VODKA en Ajustes."
    game = game_dir()
    game_exe = os.path.join(game, GAME_EXE)
    if not os.path.isfile(game_exe):
        return False, f"No se encontró {GAME_EXE} en {game}. Revisa la carpeta del juego en Ajustes."
    if "%" in base or "%" in game:
        return False, "Las rutas con '%' no son compatibles con el lanzador; usa carpetas sin '%'."
    profile = "series-x" if console == "x" else "series-s"
    budget = 2600 if console == "x" else 3200
    local = os.environ.get("LOCALAPPDATA", "")
    env = os.environ.copy()
    env.update({
        "LARP_GAME_DIR": game,
        "LARP_DATA_DIR": os.path.join(local, "larp", "data"),
        "LARP_CACHE_DIR": os.path.join(local, "larp", "cache"),
        "LARP_DLSS_PATH": os.path.join(base, "dlss"),
        "LARP_STREAMLINE_DIR": os.path.join(base, "streamline"),
        "LARP_MFG_UNLOCKER": os.path.join(base, "mfg", "MFGUnlocker.dll"),
        "LARP_FSR_PATH": os.path.join(base, "fsr"),
        "LARP_RESOLUTION": "1920x1080",
        "LARP_FRAME_RATE": "60",
        "LARP_COMPACT_TEXTURES": "0",
        "LARP_KEPT_MIPS_MB": "64",
        "LARP_WEATHER_FIX": "1",
        "LARP_RAIN_FIX": "1",
        "LARP_LOG_FILE": os.path.join(base, LOG_NAME),
        # El overlay Bease recompilado hereda el tema claro/oscuro elegido en Bease.
        "LARP_OVERLAY_THEME": "bease-dark" if read_prefs().get("theme") == "dark" else "bease",
    })
    try:
        subprocess.Popen([exe, "run", game_exe, "--execute", "--console", profile,
                          "--stream-budget", str(budget)],
                         cwd=base, env=env,
                         creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        return False, f"No se pudo lanzar: {exc}"
    label = "Series X" if console == "x" else "Series S"
    return True, f"Lanzando VODKA ({label})..."


def stop_game() -> tuple[bool, str]:
    ps = (
        "$p = Get-Process vodka -ErrorAction SilentlyContinue; "
        "if($p){ $p.CloseMainWindow() | Out-Null; "
        "if($p.WaitForExit(12000)){ 'closed' } else { 'timeout' } } else { 'notrunning' }"
    )
    r = _run(["powershell", "-NoProfile", "-Command", ps], timeout=25)
    res = (r.stdout or "").strip().lower()
    if res == "closed":
        return True, "VODKA se está cerrando."
    if res == "notrunning":
        return True, "VODKA no estaba abierto."
    if res == "timeout":
        return False, "VODKA no respondió al cierre; ciérralo manualmente."
    return False, "No se pudo cerrar el juego."


# ----------------------------------------------------------------------------- log parser
_NUM = r"-?\d+(?:\.\d+)?"


def _last_match(pattern: str, text: str, flags: int = 0):
    ms = list(re.finditer(pattern, text, flags))
    return ms[-1] if ms else None


_ISSUE_ACTIONS = ("settings", "raw", "backups", "mods", "logs", "")
_ISSUE_MAX = 12
_ISSUE_EXAMPLES_MAX = 3
_ISSUE_FIXES_MAX = 3
_ISSUE_TEXT_MAX = 240
_LOG_CRASH_TAIL = 256_000
_UNKNOWN_KEY_RE = re.compile(r"unknown key\s+[`'\"\u2018\u201c]?([^`'\"\u2019\u201d,\s]+)")
_LEVEL_RE = re.compile(r"\b(WARN|ERROR)\b")


def _clip240(value: object, limit: int = _ISSUE_TEXT_MAX) -> str:
    try:
        text = str(value if value is not None else "")
    except Exception:  # noqa: BLE001
        return ""
    text = text.replace("\r", " ").replace("\n", " ").replace("\x00", " ").strip()
    if len(text) > limit:
        text = text[: max(0, limit - 1)].rstrip() + "\u2026"
    return text[:limit]


def _make_issue(issue_id: str, severity: str, title: str, detail: str, count: int,
                examples, fixes) -> dict:
    ex: list[str] = []
    for item in examples or []:
        line = _clip240(item)
        if line:
            ex.append(line)
        if len(ex) >= _ISSUE_EXAMPLES_MAX:
            break
    fx: list[dict] = []
    for item in fixes or []:
        if isinstance(item, dict):
            text = _clip240(item.get("text"))
            action = item.get("action") if item.get("action") in _ISSUE_ACTIONS else ""
        else:
            text = _clip240(item)
            action = ""
        if not text:
            continue
        fx.append({"text": text, "action": action})
        if len(fx) >= _ISSUE_FIXES_MAX:
            break
    if not fx:
        fx.append({"text": "Revisa Ajustes y Config libre.", "action": "settings"})
    try:
        n = int(count)
    except (TypeError, ValueError):
        n = 1
    return {
        "id": str(issue_id),
        "severity": "bad" if severity == "bad" else "warn",
        "title": _clip240(title),
        "detail": _clip240(detail),
        "count": max(1, n),
        "examples": ex,
        "fixes": fx,
    }


def _read_tail_lines(path: str, max_bytes: int = _LOG_CRASH_TAIL) -> tuple[list[str], float | None]:
    try:
        if not path or not os.path.isfile(path):
            return [], None
        st = os.stat(path)
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - max_bytes))
            data = fh.read().decode("utf-8", errors="replace")
        return data.splitlines(), st.st_mtime
    except (OSError, ValueError):
        return [], None


def _classify_log_issues(lines, log_mtime, info) -> list[dict]:
    """Clasifica el final del log de la ultima sesion en issues estables y acotados."""
    buckets: dict[str, dict] = {}
    src_lines = [str(ln) for ln in (lines or [])]
    settings_hits: list[tuple[str, str]] = []
    dlss_hits: list[str] = []
    gpu_hits: list[str] = []
    shader_hits: list[str] = []
    hitch_lines: list[str] = []
    fps_low_lines: list[str] = []
    dualsense_hits: list[str] = []
    error_hits: list[str] = []

    for ln in src_lines:
        low = ln.lower()
        m_level = _LEVEL_RE.search(ln)
        is_warn = bool(m_level and m_level.group(1) == "WARN")
        is_err = bool(m_level and m_level.group(1) == "ERROR")
        m_key = _UNKNOWN_KEY_RE.search(ln)
        if m_key and ("settings.ini" in low or is_warn or is_err):
            settings_hits.append((ln, m_key.group(1).strip("`'\",.;:")))
            continue
        if is_warn or is_err:
            if ("streamline" in low or "dlss" in low or "dlfgpresent" in low
                    or "invalid backbuffer" in low):
                dlss_hits.append(ln)
                continue
            if ("outside the host policy" in low or "host dll:" in low
                    or ("shader" in low and ("rejected" in low or "refused" in low or "policy" in low))):
                shader_hits.append(ln)
                continue
            if ("root signature" in low or "host view heap" in low
                    or "over-budget" in low or "pipeline" in low):
                gpu_hits.append(ln)
                continue
            if "dualsense" in low and "audio endpoint" in low:
                dualsense_hits.append(ln)
                continue
        else:
            if "root signature" in low or "host view heap" in low or "over-budget" in low:
                gpu_hits.append(ln)
                continue
            if "outside the host policy" in low:
                shader_hits.append(ln)
                continue
            if "dlfgpresent" in low or "invalid backbuffer" in low:
                dlss_hits.append(ln)
                continue
            if "dualsense" in low and "audio endpoint" in low:
                dualsense_hits.append(ln)
                continue
        if "hitch: frame interval" in low:
            hitch_lines.append(ln)
        if is_err:
            error_hits.append(ln)
        if "fps," in low and "ms/frame" in low:
            mm = re.search(r"(\d+(?:\.\d+)) fps,", ln)
            if mm:
                try:
                    if float(mm.group(1)) < 30.0:
                        fps_low_lines.append(ln)
                except ValueError:
                    pass

    if settings_hits:
        keys: list[str] = []
        for _ln, key in settings_hits:
            if key and key not in keys:
                keys.append(key)
        key_txt = ", ".join(keys[:8]) + ("\u2026" if len(keys) > 8 else "")
        buckets["settings_unknown_keys"] = _make_issue(
            "settings_unknown_keys", "warn", "Claves desconocidas en settings.ini",
            f"{len(settings_hits)} l\u00edneas de settings.ini con claves que VODKA ignora: {key_txt}.",
            len(settings_hits), [h[0] for h in settings_hits[-_ISSUE_EXAMPLES_MAX:]],
            [{"text": "Quita o corrige esas claves en Config libre", "action": "raw"}],
        )
    if dlss_hits:
        buckets["dlss_streamline"] = _make_issue(
            "dlss_streamline", "warn", "Avisos de DLSS / Streamline",
            f"{len(dlss_hits)} avisos de Streamline/DLSS en la \u00faltima sesi\u00f3n (backbuffer o generaci\u00f3n de fotogramas).",
            len(dlss_hits), dlss_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": "Ajusta DLSS y la generaci\u00f3n de fotogramas en Ajustes, o prueba sin FG",
              "action": "settings"},
             {"text": "Revisa las claves de DLSS/Streamline en Config libre", "action": "raw"}],
        )
    if gpu_hits:
        buckets["gpu_pipeline"] = _make_issue(
            "gpu_pipeline", "warn", "Avisos de pipeline gr\u00e1fico",
            f"{len(gpu_hits)} avisos de pipeline/descriptores (root signature, host view heap u over-budget).",
            len(gpu_hits), gpu_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": "Revisa Ajustes y Config libre, y reinicia VODKA", "action": "settings"},
             {"text": "Comprueba que no haya claves raras en Config libre", "action": "raw"}],
        )
    if shader_hits:
        buckets["shader_policy"] = _make_issue(
            "shader_policy", "warn", "Shaders o DLL rechazados por el host",
            f"{len(shader_hits)} avisos de shaders o DLL rechazados por la pol\u00edtica del host.",
            len(shader_hits), shader_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": "Revisa la carpeta shader-replace y Config libre", "action": "raw"},
             {"text": "Revisa los mods instalados si el aviso viene de una DLL", "action": "mods"}],
        )
    fps_val = info.get("fps") if isinstance(info, dict) else None
    fps_low = isinstance(fps_val, (int, float)) and not isinstance(fps_val, bool) and float(fps_val) < 30.0
    if hitch_lines or fps_low or fps_low_lines:
        parts: list[str] = []
        if hitch_lines:
            parts.append(f"{len(hitch_lines)} tirones (hitch: frame interval)")
        if fps_low:
            parts.append(f"FPS medio bajo ({float(fps_val):g} fps)")
        elif fps_low_lines:
            parts.append("FPS por debajo de 30")
        count = len(hitch_lines) or len(fps_low_lines) or 1
        ex_lines = (hitch_lines + fps_low_lines)[-_ISSUE_EXAMPLES_MAX:]
        buckets["hitches"] = _make_issue(
            "hitches", "warn", "Tirones o FPS bajos",
            "; ".join(parts) + " en la \u00faltima sesi\u00f3n.",
            count, ex_lines,
            [{"text": "Baja el preset o la calidad en Ajustes", "action": "settings"}],
        )
    card = info.get("card") if isinstance(info, dict) else None
    if isinstance(card, dict):
        vals: list[tuple[str, int]] = []
        for key in ("level", "over_target_samples", "refused"):
            raw = card.get(key)
            if isinstance(raw, (int, float)) and not isinstance(raw, bool) and raw > 0:
                vals.append((key, int(raw)))
        if vals:
            card_line = next((ln for ln in reversed(src_lines) if "card memory summary" in ln.lower()), "")
            buckets["vram_pressure"] = _make_issue(
                "vram_pressure", "warn", "Presi\u00f3n de memoria de v\u00eddeo (VRAM)",
                "La \u00faltima tarjeta de memoria indica presi\u00f3n de VRAM: "
                + ", ".join(f"{k}={v}" for k, v in vals) + ".",
                max(v for _k, v in vals), [card_line] if card_line else [],
                [{"text": "Baja texturas, resoluci\u00f3n o generaci\u00f3n de fotogramas en Ajustes",
                  "action": "settings"}],
            )
    if dualsense_hits:
        buckets["dualsense_haptics"] = _make_issue(
            "dualsense_haptics", "warn", "DualSense sin h\u00e1pticas por USB",
            f"{len(dualsense_hits)} avisos: no se encontr\u00f3 el endpoint de audio del DualSense.",
            len(dualsense_hits), dualsense_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": "Conecta el mando DualSense por USB", "action": ""}],
        )
    if error_hits:
        buckets["generic_errors"] = _make_issue(
            "generic_errors", "bad", "Errores en la \u00faltima sesi\u00f3n",
            f"{len(error_hits)} l\u00edneas ERROR no clasificadas en la \u00faltima sesi\u00f3n.",
            len(error_hits), error_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": "Exporta los logs para revisarlos", "action": "logs"},
             {"text": "Revisa los Ajustes en busca de valores raros", "action": "settings"}],
        )

    # crashes.log: mismo directorio que SETTINGS; solo si es de esta sesion (o no hay log).
    try:
        crash_path = os.path.join(os.path.dirname(SETTINGS), "crashes.log")
        crash_lines, crash_mtime = _read_tail_lines(crash_path)
        if crash_lines and crash_mtime is not None and (log_mtime is None or crash_mtime >= log_mtime):
            hits = [ln for ln in crash_lines if "unhandled exception" in ln.lower()]
            if hits:
                buckets["crash"] = _make_issue(
                    "crash", "bad", "Cierre inesperado (crash)",
                    f"{len(hits)} excepci\u00f3n(es) no controlada(s) en crashes.log de la \u00faltima sesi\u00f3n.",
                    len(hits), hits[-_ISSUE_EXAMPLES_MAX:],
                    [{"text": "Restaura una copia de seguridad de settings.ini en Copias", "action": "backups"},
                     {"text": "Exporta los logs para revisarlos", "action": "logs"}],
                )
    except Exception:  # noqa: BLE001
        pass
    # stalls.log: en dirname(dirname(SETTINGS)); solo si es mas nuevo que el log de sesion.
    try:
        stall_path = os.path.join(os.path.dirname(os.path.dirname(SETTINGS)), "stalls.log")
        stall_lines, stall_mtime = _read_tail_lines(stall_path)
        if (stall_lines and stall_mtime is not None and log_mtime is not None
                and stall_mtime >= log_mtime):
            hits = [ln for ln in stall_lines if "stall:" in ln.lower()]
            if hits:
                buckets["stall"] = _make_issue(
                    "stall", "bad", "Cuelgue (stall) detectado",
                    f"{len(hits)} marcas de stall en stalls.log de la \u00faltima sesi\u00f3n.",
                    len(hits), hits[-_ISSUE_EXAMPLES_MAX:],
                    [{"text": "Baja los ajustes en Ajustes", "action": "settings"},
                     {"text": "Restaura una copia de seguridad en Copias", "action": "backups"}],
                )
    except Exception:  # noqa: BLE001
        pass

    ordered = sorted(buckets.values(),
                     key=lambda it: (0 if it.get("severity") == "bad" else 1, str(it.get("id", ""))))
    return ordered[:_ISSUE_MAX]


def _log_diagnosis(info: dict) -> dict:
    issues = info.get("issues") if isinstance(info.get("issues"), list) else []
    bad = [it for it in issues if isinstance(it, dict) and it.get("severity") == "bad"]
    warns = [it for it in issues if isinstance(it, dict) and it.get("severity") == "warn"]
    errors = info.get("errors") if isinstance(info.get("errors"), list) else []
    raw_hitches = info.get("hitches")
    hitches = int(raw_hitches) if isinstance(raw_hitches, (int, float)) and not isinstance(raw_hitches, bool) else 0
    raw_warnings = info.get("warnings")
    warnings = int(raw_warnings) if isinstance(raw_warnings, (int, float)) and not isinstance(raw_warnings, bool) else 0
    if not info.get("exists"):
        if bad:
            return {"status": "bad",
                    "summary": _clip240(f"{len(bad)} problema(s) grave(s) detectado(s) en crashes.log.")}
        if warns:
            return {"status": "warn", "summary": _clip240(f"{len(warns)} aviso(s) detectado(s).")}
        return {"status": "ok", "summary": "Sin datos de sesi\u00f3n todav\u00eda."}
    if bad or errors:
        nb, nw = len(bad), len(warns)
        if nb:
            summary = (f"{nb} problema{'s' if nb != 1 else ''} grave{'s' if nb != 1 else ''} y "
                       f"{nw} aviso{'s' if nw != 1 else ''} en la \u00faltima sesi\u00f3n.")
        else:
            summary = (f"{nw} aviso{'s' if nw != 1 else ''} y errores en la \u00faltima sesi\u00f3n.")
        return {"status": "bad", "summary": _clip240(summary)}
    if warns or hitches or warnings:
        n = len(warns)
        if n:
            summary = f"{n} aviso{'s' if n != 1 else ''} en la \u00faltima sesi\u00f3n."
        else:
            summary = "Sin problemas graves; hay avisos en la \u00faltima sesi\u00f3n."
        return {"status": "warn", "summary": _clip240(summary)}
    return {"status": "ok", "summary": "Sin problemas detectados en la \u00faltima sesi\u00f3n."}


def read_log(max_bytes: int = 380_000) -> dict:
    info: dict = {
        "exists": False, "mtime": None, "fps": None, "ms_frame": None, "fps_history": [],
        "card": None, "dlss": None, "water": None, "frame_gen": None, "errors": [],
        "warnings": 0, "hitches": 0, "updated": None,
        "issues": [], "diagnosis": {"status": "ok", "summary": "Sin datos de sesi\u00f3n todav\u00eda."},
    }
    log_lines: list[str] = []
    log_mtime: float | None = None
    st = None
    try:
        st = os.stat(log_path())
    except OSError:
        st = None
    data: str | None = None
    if st is not None:
        info["exists"] = True
        info["mtime"] = st.st_mtime
        log_mtime = st.st_mtime
        try:
            with open(log_path(), "rb") as fh:
                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                fh.seek(max(0, size - max_bytes))
                data = fh.read().decode("utf-8", errors="replace")
        except OSError:
            data = None
    if data is not None:
        lines = data.splitlines()
        log_lines = lines
        fps_matches = re.findall(r"(\d+(?:\.\d+)) fps, (\d+(?:\.\d+)) ms/frame", data)
        if fps_matches:
            info["fps"] = float(fps_matches[-1][0])
            info["ms_frame"] = float(fps_matches[-1][1])
            info["fps_history"] = [round(float(a), 1) for a, _ in fps_matches[-40:]]
        if lines:
            info["updated"] = lines[-1][:19]
        card_lines = [ln for ln in lines if "card memory summary" in ln]
        if card_lines:
            ln = card_lines[-1]

            def grab(key: str, cast=float):
                m = re.search(rf"\b{re.escape(key)}=({_NUM})", ln)
                if not m:
                    return None
                try:
                    return cast(m.group(1))
                except ValueError:
                    return m.group(1)

            card = {
                "card_mb": grab("card_mb", int), "budget_mb": grab("budget_mb", int),
                "target_mb": grab("target_mb", int), "budget_samples": grab("budget_samples", int),
                "over_target_samples": grab("over_target_samples", int),
                "at_budget_samples": grab("at_budget_samples", int),
                "min_headroom_mb": grab("min_headroom_mb", int), "window_refused": grab("window_refused", int),
                "refused": grab("refused", int), "level": grab("level", int),
                "pools": None, "when": ln[:19],
            }
            mp = re.search(r"pools=(.*?) ram_mb=", ln)
            if mp:
                card["pools"] = mp.group(1)
            info["card"] = card
        m = _last_match(r"DLSS: feature made ([^\n]+)", data)
        if m:
            body = m.group(1)
            d = {"raw": body.strip()}
            for key in ("render", "output"):
                mm = re.search(rf"\b{key}=(\S+)", body)
                if mm:
                    d[key] = mm.group(1)
            mm = re.search(r"perf_quality=(\d+)", body)
            if mm:
                d["perf_quality"] = int(mm.group(1))
            mm = re.search(r'preset="([^"]+)"', body)
            if mm:
                d["preset"] = mm.group(1)
            mm = re.search(r"ray_reconstruction=(\w+)", body)
            if mm:
                d["ray_reconstruction"] = mm.group(1)
            info["dlss"] = d
        m = _last_match(r"water reflections: temporal resolve ([^\n]+)", data)
        if m:
            body = m.group(1)
            d = {"raw": body.strip()}
            for key in ("traced", "written"):
                mm = re.search(rf"\b{key}=\(([^)]*)\)", body)
                if mm:
                    d[key] = "(" + mm.group(1) + ")"
            mm = re.search(r"full_record=(\w+)", body)
            if mm:
                d["full_record"] = mm.group(1)
            info["water"] = d
        m = _last_match(r"DLSS frame generation: ([^\n]+)", data)
        if m:
            body = m.group(1)
            mm = re.search(r"presented_each=(\d+)", body)
            if mm:
                info["frame_gen"] = int(mm.group(1))
        errs = [ln.strip() for ln in lines if " ERROR " in ln]
        info["errors"] = [e[:240] for e in errs[-4:]]
        info["hitches"] = sum(1 for ln in lines if "hitch: frame interval" in ln)
        info["warnings"] = sum(1 for ln in lines if " WARN " in ln)
    try:
        issues = _classify_log_issues(log_lines, log_mtime, info)
    except Exception:  # noqa: BLE001
        issues = []
    info["issues"] = issues[:_ISSUE_MAX]
    try:
        info["diagnosis"] = _log_diagnosis(info)
    except Exception:  # noqa: BLE001
        info["diagnosis"] = {"status": "ok", "summary": "Sin datos de sesi\u00f3n todav\u00eda."}
    return info


def online_summary() -> dict:
    if _online is None:
        return {"available": False, "error": _ONLINE_IMPORT_ERROR}
    try:
        res = _online.quick_summary()
        res["available"] = True
        return res
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": str(exc)}


def online_dispatch(method: str, path: str, data: dict | None = None) -> tuple[int, dict]:
    if _online is None:
        return 503, {"ok": False, "error": "online_unavailable", "message": _ONLINE_IMPORT_ERROR}
    try:
        return _online.dispatch(method, path, data or {})
    except Exception as exc:  # noqa: BLE001
        return 500, {"ok": False, "error": "online_error", "message": str(exc)}


def modwebs_dispatch(method: str, path: str, query: dict | None = None,
                     data: dict | None = None) -> tuple[int, dict]:
    if _modsweb is None:
        return 500, {
            "ok": False, "error": "internal",
            "message": "El modulo de webs de mods no esta disponible.",
        }
    try:
        return _modsweb.dispatch(method, path, query or {}, data or {})
    except Exception:  # noqa: BLE001
        return 500, {
            "ok": False, "error": "internal",
            "message": "No se pudo procesar la solicitud de mods.",
        }


def state() -> dict:
    running = game_running()
    cfg = read_config()
    return {
        "ok": True,
        "game_running": running,
        "settings": read_settings(),
        "stream_budget": read_stream_budget(),
        "allowed": ALLOWED,
        "log": read_log(),
        "console_default": "x",
        "paths": {"base": base_dir(), "settings": SETTINGS, "log": log_path()},
        "vodka_found": _looks_vodka_dir(base_dir()),
        "version": read_version(),
        "vodka_version": vodka_version(),
        "setup_done": bool(cfg.get("setup_done")),
        "preset": cfg.get("preset"),
        "theme": read_prefs().get("theme", "light"),
        "online": online_summary(),
        "menyoo": menyoo_status(),
    }


# ----------------------------------------------------------------------------- updates / changelog
VERSION_FILE = os.path.join(APP_DIR, "VERSION")
CHANGELOG_FILE = os.path.join(APP_DIR, "changelog.json")
UPDATE_CONFIG_FILE = os.path.join(APP_DIR, "update_config.json")
DEFAULT_MANIFEST_URL = "https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json"


def read_version() -> str:
    try:
        with open(VERSION_FILE, "r", encoding="utf-8") as fh:
            return fh.read().strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def read_local_changelog() -> list:
    try:
        with open(CHANGELOG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except Exception:  # noqa: BLE001
        return []


def read_update_config() -> dict:
    try:
        with open(UPDATE_CONFIG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("manifest_url", DEFAULT_MANIFEST_URL)
            return data
    except Exception:  # noqa: BLE001
        pass
    return {"manifest_url": DEFAULT_MANIFEST_URL}


def write_update_config(cfg: dict) -> None:
    with open(UPDATE_CONFIG_FILE, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)


def _version_tuple(v: str) -> tuple:
    parts = re.findall(r"\d+", str(v))
    return tuple(int(p) for p in parts[:4]) if parts else (0,)


def check_update(manifest_url: str | None = None, save_manifest: bool = False) -> dict:
    current = read_version()
    cfg = read_update_config()
    if manifest_url is not None:
        manifest_url = str(manifest_url).strip()
        if manifest_url and not re.match(r"^https?://", manifest_url, re.I):
            return {"ok": False, "error": "La URL debe empezar por http:// o https://"}
        if save_manifest and manifest_url != cfg.get("manifest_url", ""):
            cfg["manifest_url"] = manifest_url
            write_update_config(cfg)
    url = manifest_url if manifest_url is not None else cfg.get("manifest_url", "")
    vcur = vodka_version()
    base = {
        "ok": True, "current": current, "configured": bool(url), "latest": None, "behind": False,
        "notes": "", "download_url": None, "changelog": read_local_changelog(),
        "manifest_saved": bool(save_manifest and manifest_url is not None),
        "bease": {"current": current, "latest": None, "behind": False, "notes": "", "download_url": None},
        "vodka": {"current": vcur, "latest": None, "behind": False, "notes": "", "download_url": None},
    }
    if not url:
        return base
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + current, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read(512_000).decode("utf-8", errors="replace")
        data = json.loads(raw)
        if not isinstance(data, dict) or "version" not in data:
            return {**base, "ok": False, "error": "El manifiesto no contiene 'version'."}
        latest = str(data.get("version", "")).strip()
        base["latest"] = latest
        base["behind"] = _version_tuple(latest) > _version_tuple(current)
        base["notes"] = str(data.get("notes", "") or "")
        base["download_url"] = data.get("download_url") or None
        base["bease"] = {"current": current, "latest": latest, "behind": base["behind"],
                         "notes": base["notes"], "download_url": base["download_url"]}
        if isinstance(data.get("changelog"), list) and data["changelog"]:
            base["changelog"] = data["changelog"]
        v = data.get("vodka") if isinstance(data.get("vodka"), dict) else {}
        if v.get("version"):
            vl = str(v.get("version")).strip()
            base["vodka"] = {
                "current": vcur, "latest": vl, "behind": _version_tuple(vl) > _version_tuple(vcur),
                "notes": str(v.get("notes", "") or ""), "download_url": v.get("download_url") or None,
            }
        return base
    except Exception as exc:  # noqa: BLE001
        return {**base, "ok": False, "error": str(exc)}


# ----------------------------------------------------------------------------- exportar logs
EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Bease exportaciones")


def _safe_read(path: str, limit: int = 8_000_000) -> bytes | None:
    try:
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as fh:
            return fh.read(limit)
    except OSError:
        return None


def export_logs() -> dict:
    """Empaqueta logs y configuracion en un ZIP dentro de Documentos\\Bease exportaciones."""
    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        zip_path = os.path.join(EXPORT_DIR, f"Bease-logs-{stamp}.zip")
        n = 1
        while os.path.exists(zip_path):
            zip_path = os.path.join(EXPORT_DIR, f"Bease-logs-{stamp}-{n}.zip")
            n += 1
        files: list[str] = []
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            def add_bytes(arc: str, data: bytes | None) -> None:
                if data is None:
                    return
                zf.writestr(arc, data)
                files.append(arc)

            def add_text(arc: str, text: str) -> None:
                add_bytes(arc, text.encode("utf-8"))

            add_bytes("logs/vodka-ultima-sesion.log", _safe_read(log_path(), 32_000_000))
            add_bytes("logs/ViceConsole.log", _safe_read(os.path.join(base_dir(), "ViceConsole.log"), 8_000_000))
            add_bytes("config/settings.ini", _safe_read(SETTINGS, 500_000))
            add_bytes("config/launcher-config.json", _safe_read(os.path.join(base_dir(), "launcher-config.json"), 500_000))
            add_bytes("config/lanzador-series-x.cmd", _safe_read(cmd_paths()["x"], 100_000))
            add_bytes("config/lanzador-series-s.cmd", _safe_read(cmd_paths()["s"], 100_000))
            add_bytes("config/lanzar-oculto.vbs", _safe_read(os.path.join(base_dir(), HIDDEN_LAUNCHER), 100_000))
            add_bytes("bease/prefs.json", _safe_read(PREFS_FILE, 100_000))
            add_bytes("bease/feedback.json", _safe_read(FEEDBACK_FILE, 100_000))
            add_bytes("bease/config.json", _safe_read(CONFIG_FILE, 100_000))
            add_bytes("bease/update_config.json", _safe_read(UPDATE_CONFIG_FILE, 100_000))
            add_bytes("bease/VERSION", _safe_read(VERSION_FILE, 10_000))
            add_bytes("bease/changelog.json", _safe_read(CHANGELOG_FILE, 500_000))
            try:
                add_text("bease/estado.json", json.dumps(state(), ensure_ascii=False, indent=2, default=str))
            except Exception:  # noqa: BLE001
                pass
            ps = (
                "$ErrorActionPreference='SilentlyContinue';"
                "'OS: ' + (Get-CimInstance Win32_OperatingSystem).Caption;"
                "'Build: ' + (Get-CimInstance Win32_OperatingSystem).BuildNumber;"
                "'CPU: ' + (Get-CimInstance Win32_Processor).Name;"
                "'RAM GB: ' + [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1);"
                "Get-CimInstance Win32_VideoController | ForEach-Object { 'GPU: ' + $_.Name + ' | driver ' + $_.DriverVersion + ' | ' + $_.CurrentHorizontalResolution + 'x' + $_.CurrentVerticalResolution + ' @ ' + $_.CurrentRefreshRate + ' Hz' }"
            )
            r = _run(["powershell", "-NoProfile", "-Command", ps], timeout=25)
            add_text("sistema/resumen-sistema.txt", "Bease · resumen del sistema\n\n" + ((r.stdout or "").strip() or "(sin datos del sistema)") + "\n")
            add_text("LEEME.txt",
                     "Exportación de logs de Bease\n"
                     f"Generada: {_dt.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n"
                     "Contenido:\n"
                     "- logs/: último log de sesión de VODKA y ViceConsole.\n"
                     "- config/: settings.ini, launcher-config.json y lanzadores .cmd.\n"
                     "- bease/: preferencias, config de actualizaciones, versión y estado analizado.\n"
                     "- sistema/: resumen de hardware y sistema operativo.\n")
        return {"ok": True, "path": zip_path, "name": os.path.basename(zip_path), "dir": EXPORT_DIR,
                "size": os.path.getsize(zip_path), "files": files}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo exportar: {exc}"}


def export_config() -> dict:
    """Exporta la configuracion de Bease (sin secretos ni logs) a un ZIP atomico."""
    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"Bease-config-{stamp}.zip"
        zip_path = os.path.join(EXPORT_DIR, name)
        n = 1
        while os.path.exists(zip_path):
            name = f"Bease-config-{stamp}-{n}.zip"
            zip_path = os.path.join(EXPORT_DIR, name)
            n += 1
        payload: dict[str, bytes] = {}
        files: list[str] = []
        settings_bytes = _safe_read(SETTINGS, 2_000_000)
        if settings_bytes is not None:
            payload["settings.ini"] = settings_bytes
            files.append("settings.ini")
        payload["prefs.json"] = json.dumps(read_prefs(), ensure_ascii=False, indent=2).encode("utf-8")
        files.append("prefs.json")
        payload["config.json"] = json.dumps(read_config(), ensure_ascii=False, indent=2).encode("utf-8")
        files.append("config.json")
        files.append("manifest.json")
        manifest = {
            "app": "Bease",
            "version": read_version(),
            "exported_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "source": "bease-config",
            "files": list(files),
        }
        payload["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        tmp = os.path.join(EXPORT_DIR, f".{name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
                for arc in files:
                    zf.writestr(arc, payload[arc])
            os.replace(tmp, zip_path)
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
        return {"ok": True, "path": zip_path, "name": name, "dir": EXPORT_DIR,
                "size": os.path.getsize(zip_path), "files": list(files),
                "message": f"Configuraci\u00f3n exportada: {name}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo exportar la configuraci\u00f3n: {exc}"}


def open_export_location(select_path: object = None) -> bool:
    try:
        os.makedirs(EXPORT_DIR, exist_ok=True)
        if isinstance(select_path, str) and os.path.isfile(select_path) and os.path.dirname(os.path.abspath(select_path)) == os.path.abspath(EXPORT_DIR):
            subprocess.Popen(f'explorer /select,"{select_path}"')
        else:
            os.startfile(EXPORT_DIR)
        return True
    except Exception:  # noqa: BLE001
        return False


# ----------------------------------------------------------------------------- migrar configuracion
MIGRATE_MAX_BYTES = 2 * 1024 * 1024
_MIGRATE_OWN_REASON = "Es la configuración actual de Bease."


def _same_path(a: str, b: str) -> bool:
    try:
        if os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b)):
            return True
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except OSError:
        return False


def _migrate_importable(path: str, size: int) -> tuple[bool, str]:
    try:
        if not os.path.isfile(path):
            return False, "El archivo no existe o no es un archivo regular."
    except OSError:
        return False, "No se pudo leer el archivo."
    if _same_path(path, SETTINGS):
        return False, _MIGRATE_OWN_REASON
    if size > MIGRATE_MAX_BYTES:
        return False, "El archivo supera 2 MiB."
    try:
        with open(path, "rb") as fh:
            data = fh.read(MIGRATE_MAX_BYTES + 1)
        if len(data) > MIGRATE_MAX_BYTES:
            return False, "El archivo supera 2 MiB."
        data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return False, "El archivo no es UTF-8 válido."
    except OSError:
        return False, "No se pudo leer el archivo."
    return True, ""


def _parse_settings_text(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for ln in str(text or "").splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith(";") or s.startswith("["):
            continue
        if "=" in s:
            k, v = s.split("=", 1)
            k = k.strip()
            if k:
                out[k] = v.strip()
    return out


def _skip_reason(key: str, value: str) -> str:
    if key not in ALLOWED:
        return "Clave desconocida en el catálogo de Bease."
    if value == "default":
        return "Valor 'default' no importable."
    return "Valor no permitido en Bease."


def _migrate_meta_from(path: str) -> dict | None:
    try:
        if not os.path.isfile(path):
            return None
        if os.stat(path).st_size > 512_000:
            return None
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return None
        meta: dict = {"source": os.path.basename(path)}
        for key in ("perfil", "modo", "generacion", "carpeta_juego", "pantalla"):
            val = data.get(key)
            if isinstance(val, (str, int, float, bool)):
                meta[key] = _clip240(val, 160) if isinstance(val, str) else val
        fecha = data.get("fecha")
        if isinstance(fecha, str):
            meta["fecha"] = _clip240(fecha, 40)
        elif isinstance(data.get("ultimas"), dict):
            for val in data["ultimas"].values():
                if isinstance(val, dict) and isinstance(val.get("fecha"), str):
                    meta["fecha"] = _clip240(val["fecha"], 40)
                    break
        if os.path.basename(path) == "launcher-config.json":
            launch = data.get("launch") if isinstance(data.get("launch"), dict) else {}
            if isinstance(launch.get("console"), str):
                meta["console"] = _clip240(launch["console"], 40)
            if isinstance(data.get("version"), (str, int, float)):
                meta["version"] = data["version"]
        return meta if len(meta) > 1 else None
    except Exception:  # noqa: BLE001
        return None


def _migrate_profile_entry(path: str, profile: str, kind: str, meta: dict | None = None) -> dict:
    entry: dict = {"profile": str(profile), "path": path, "kind": kind,
                   "mtime": None, "bytes": 0, "importable": False}
    if meta:
        entry["meta"] = dict(meta)
    try:
        st = os.stat(path)
        entry["mtime"] = st.st_mtime
        entry["bytes"] = int(st.st_size)
    except OSError:
        entry["reason"] = "No se pudo leer el archivo."
        return entry
    importable, reason = _migrate_importable(path, int(st.st_size))
    entry["importable"] = importable
    if reason:
        entry["reason"] = reason
    if importable:
        try:
            with open(path, "r", encoding="utf-8", errors="strict") as fh:
                text = fh.read()
            skipped = []
            for key, val in _parse_settings_text(text).items():
                if key not in ALLOWED or val not in ALLOWED[key]:
                    skipped.append({"key": key, "value": val, "reason": _skip_reason(key, val)})
            if skipped:
                entry["skipped"] = skipped
        except (OSError, UnicodeDecodeError):
            entry["importable"] = False
            entry["reason"] = "No se pudo leer el archivo como texto UTF-8."
    return entry


def _migrate_sources_data() -> list[dict]:
    sources: list[dict] = []
    mio_profiles: list[dict] = []
    try:
        appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
        mio_root = os.path.join(appdata, "MioLauncherVI")
        meta = _migrate_meta_from(os.path.join(mio_root, "miolauncher.json"))
        data_dir = os.path.join(mio_root, "data")
        if os.path.isdir(data_dir):
            try:
                names = os.listdir(data_dir)
            except OSError:
                names = []
            for name in sorted(names, key=str.lower):
                pdir = os.path.join(data_dir, name)
                if _is_reparse_or_link(pdir) or not os.path.isdir(pdir):
                    continue
                ini = os.path.join(pdir, "settings.ini")
                if _is_reparse_or_link(ini) or not os.path.isfile(ini):
                    continue
                mio_profiles.append(_migrate_profile_entry(ini, name, "miolauncher", meta))
            mio_profiles.sort(key=lambda e: (-(e.get("mtime") or 0), str(e.get("profile", "")).lower()))
    except Exception:  # noqa: BLE001
        mio_profiles = []
    sources.append({"id": "miolauncher", "label": "MioLauncherVI",
                    "found": bool(mio_profiles), "profiles": mio_profiles})

    vodka_profiles: list[dict] = []
    try:
        base = base_dir()
        meta_v = _migrate_meta_from(os.path.join(base, "launcher-config.json"))
        if os.path.isdir(base):
            try:
                names = os.listdir(base)
            except OSError:
                names = []
            for name in names:
                low = name.lower()
                if not (low.startswith("settings-") and low.endswith(".ini") and len(low) > len("settings-.ini")):
                    continue
                p = os.path.join(base, name)
                if _is_reparse_or_link(p) or not os.path.isfile(p):
                    continue
                vodka_profiles.append(_migrate_profile_entry(p, name[:-4], "vodka", meta_v))
            vodka_profiles.sort(key=lambda e: (-(e.get("mtime") or 0), str(e.get("profile", "")).lower()))
    except Exception:  # noqa: BLE001
        vodka_profiles = []
    sources.append({"id": "vodka", "label": "VODKA",
                    "found": bool(vodka_profiles), "profiles": vodka_profiles})
    return sources


def _is_settings_name(name: str) -> bool:
    low = str(name or "").lower()
    return low == "settings.ini" or (
        low.startswith("settings-") and low.endswith(".ini") and len(low) > len("settings-.ini"))


def scan_config_folder(path: object) -> dict:
    """Analiza solo lectura una carpeta buscando settings.ini/settings-*.ini (<=3 niveles)."""
    raw = _clean_dir(path)
    if not raw or not os.path.isabs(raw):
        return {"ok": False, "error": "Indica una ruta de carpeta absoluta y válida."}
    try:
        if not os.path.isdir(raw):
            return {"ok": False, "error": "La carpeta indicada no existe."}
        root_abs = os.path.abspath(raw)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo leer la carpeta: {exc}"}
    candidates: list[dict] = []
    meta_files: dict[str, list[str]] = {}
    max_entries = 2_000
    max_depth = 3
    entries_seen = 0
    try:
        stack: list[tuple[str, tuple[str, ...], int]] = [(root_abs, (), 0)]
        while stack and entries_seen < max_entries:
            cur_abs, rel_parts, depth = stack.pop()
            try:
                names = sorted(os.listdir(cur_abs), key=str.lower)
            except OSError:
                continue
            subdirs: list[tuple[str, tuple[str, ...], int]] = []
            for name in names:
                if entries_seen >= max_entries:
                    break
                entries_seen += 1
                p = os.path.join(cur_abs, name)
                if _is_reparse_or_link(p):
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                new_depth = depth + 1
                if stat.S_ISDIR(st.st_mode):
                    if new_depth < max_depth:
                        subdirs.append((p, rel_parts + (name,), new_depth))
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue
                low = name.lower()
                if low in ("miolauncher.json", "launcher-config.json"):
                    meta_files.setdefault(cur_abs, []).append(p)
                    continue
                if not _is_settings_name(name) or new_depth > max_depth:
                    continue
                if low == "settings.ini" and rel_parts:
                    profile = rel_parts[-1]
                else:
                    profile = os.path.splitext(name)[0]
                candidates.append({"profile": profile, "path": p, "dir": cur_abs,
                                   "name": name, "rel": "/".join(rel_parts + (name,))})
            for sub in reversed(subdirs):
                stack.append(sub)
    except Exception:  # noqa: BLE001
        pass

    meta_cache: dict[str, dict | None] = {}

    def meta_for(dir_abs: str) -> dict | None:
        key = os.path.normcase(dir_abs)
        if key in meta_cache:
            return meta_cache[key]
        merged: dict = {}
        d = dir_abs
        found = False
        while True:
            for mp in meta_files.get(d, []):
                part = _migrate_meta_from(mp)
                if part:
                    merged.update(part)
                    found = True
            if os.path.normcase(d) == os.path.normcase(root_abs):
                break
            parent = os.path.dirname(d)
            if not parent or parent == d:
                break
            d = parent
        meta_cache[key] = merged if found else None
        return meta_cache[key]

    entries: list[dict] = []
    for cand in candidates:
        rel_parts = str(cand["rel"]).split("/")
        name_low = str(cand["name"]).lower()
        if name_low.startswith("settings-"):
            kind = "vodka"
        elif len(rel_parts) >= 3 and rel_parts[-3].lower() == "data" and name_low == "settings.ini":
            kind = "miolauncher"
        else:
            kind = "custom"
        entries.append(_migrate_profile_entry(cand["path"], cand["profile"], kind,
                                             meta_for(cand["dir"])))
    entries.sort(key=lambda e: (-(e.get("mtime") or 0), str(e.get("profile", "")).lower(),
                                str(e.get("path", "")).lower()))

    has_mio_meta = any(os.path.basename(mp).lower() == "miolauncher.json"
                       for files in meta_files.values() for mp in files)
    has_vodka_meta = any(os.path.basename(mp).lower() == "launcher-config.json"
                         for files in meta_files.values() for mp in files)
    has_mio_layout = any(str(e.get("kind")) == "miolauncher" for e in entries)
    has_vodka = any(str(e.get("kind")) == "vodka" for e in entries)
    if not entries:
        top_kind = "none"
    elif all((not e.get("importable")) and e.get("reason") == _MIGRATE_OWN_REASON for e in entries):
        top_kind = "bease"
    elif has_mio_meta or has_mio_layout:
        top_kind = "miolauncher"
    elif has_vodka or has_vodka_meta:
        top_kind = "vodka"
    else:
        top_kind = "custom"
    if top_kind in ("miolauncher", "vodka", "bease"):
        for entry in entries:
            entry["kind"] = top_kind
    return {"ok": True, "path": root_abs, "kind": top_kind, "profiles": entries}


def _write_migrated_settings(values: dict[str, str]) -> tuple[bool, int, str, str]:
    """Aplica values a SETTINGS conservando formato. (ok, applied, backup, error)."""
    if not values:
        return True, 0, "", ""
    with _STATE_LOCK:
        try:
            lines = _read_lines_strict(SETTINGS)
        except UnicodeDecodeError:
            return False, 0, "", "settings.ini no usa UTF-8 válido; no se modificó."
        except OSError as exc:
            return False, 0, "", f"No se pudo leer settings.ini: {exc}"
        current = read_settings()
        positions: dict[str, list[int]] = {}
        for i, ln in enumerate(lines):
            m = re.match(r"^(\s*)([A-Za-z0-9_]+)(\s*)=(.*)$", ln)
            if m:
                positions.setdefault(m.group(2), []).append(i)
        replacements: dict[int, str] = {}
        deletions: set[int] = set()
        missing: dict[str, str] = {}
        applied = 0
        for k, v in values.items():
            if current.get(k) == v:
                continue
            pos = positions.get(k)
            if pos:
                replacements[pos[-1]] = f"{k} = {v}"
                deletions.update(pos[:-1])
            else:
                missing[k] = v
            applied += 1
        if applied == 0:
            return True, 0, "", ""
        new_lines = [replacements.get(i, ln) for i, ln in enumerate(lines) if i not in deletions]
        if missing:
            idx = next((i for i, ln in enumerate(new_lines) if ln.strip() == "[untested]"), len(new_lines))
            ins = idx
            while ins > 0 and not new_lines[ins - 1].strip():
                ins -= 1
            for k, v in missing.items():
                new_lines.insert(ins, f"{k} = {v}")
                ins += 1
        try:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            backup_path = os.path.join(SETTINGS_DIR, _backup_name())
            shutil.copy2(SETTINGS, backup_path)
            _write_lines(SETTINGS, new_lines)
        except OSError as exc:
            return False, 0, "", f"No se pudo guardar settings.ini: {exc}"
    return True, applied, backup_path, ""


def migrate_config(data: dict) -> tuple[int, dict]:
    """Vista previa o aplicacion de la configuracion importada (solo escribe en SETTINGS)."""
    if not isinstance(data, dict):
        return 400, {"ok": False, "error": "Solicitud no válida."}
    if not os.path.isfile(SETTINGS):
        return 400, {"ok": False, "error": "No se encontró settings.ini de Bease."}
    apply = bool(data.get("apply"))
    source_id = ""
    profile_name = ""
    target_path = ""
    raw_path = data.get("path")
    if isinstance(raw_path, str) and _clean_dir(raw_path):
        p = _clean_dir(raw_path)
        if not os.path.isabs(p):
            return 400, {"ok": False, "error": "La ruta debe ser absoluta."}
        if not p.lower().endswith(".ini"):
            return 400, {"ok": False, "error": "El archivo debe ser un .ini."}
        if not os.path.isfile(p):
            return 400, {"ok": False, "error": "El archivo indicado no existe."}
        if _same_path(p, SETTINGS):
            return 400, {"ok": False, "error": _MIGRATE_OWN_REASON}
        try:
            if os.stat(p).st_size > MIGRATE_MAX_BYTES:
                return 400, {"ok": False, "error": "El archivo supera 2 MiB."}
            with open(p, "r", encoding="utf-8", errors="strict") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            return 400, {"ok": False, "error": "El archivo no es UTF-8 válido."}
        except OSError as exc:
            return 400, {"ok": False, "error": f"No se pudo leer el archivo: {exc}"}
        target_path = os.path.abspath(p)
        profile_name = os.path.splitext(os.path.basename(target_path))[0]
        source_id = "custom"
    else:
        src = data.get("source")
        src = src.strip().lower() if isinstance(src, str) else ""
        if src not in ("miolauncher", "vodka"):
            return 400, {"ok": False,
                         "error": "Indica una fuente válida (miolauncher o vodka) o una ruta."}
        profile = data.get("profile")
        profile = profile.strip() if isinstance(profile, str) else ""
        sources = _migrate_sources_data()
        src_obj = next((s for s in sources if s.get("id") == src), None)
        profs = [p for p in (src_obj or {}).get("profiles", []) if isinstance(p, dict)]
        chosen = None
        if profile:
            chosen = next((p for p in profs if str(p.get("profile")) == profile), None)
        elif profs:
            chosen = profs[0]
        if chosen is None:
            if profile:
                return 400, {"ok": False, "error": "Ese perfil no existe en la fuente indicada."}
            return 400, {"ok": False,
                         "error": "No se encontraron configuraciones en la fuente indicada."}
        if not chosen.get("importable"):
            return 400, {"ok": False,
                         "error": f"No se puede importar ese perfil: {chosen.get('reason') or 'no disponible.'}"}
        target_path = str(chosen.get("path") or "")
        profile_name = str(chosen.get("profile") or profile)
        source_id = src
        try:
            with open(target_path, "r", encoding="utf-8", errors="strict") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            return 400, {"ok": False, "error": f"No se pudo leer el archivo de configuración: {exc}"}

    if apply and game_running():
        return 409, {"ok": False, "error": "Cierra VODKA antes de migrar la configuración."}

    cur = read_settings()
    changes: list[dict] = []
    skipped_preview: list[dict] = []
    skipped_apply: list[dict] = []
    apply_values: dict[str, str] = {}
    same_count = 0
    for key, val in _parse_settings_text(text).items():
        if key in ALLOWED:
            current = cur.get(key, "")
            if val in ALLOWED[key]:
                if current == val:
                    status = "same"
                    same_count += 1
                else:
                    status = "apply"
                    apply_values[key] = val
            else:
                status = "invalid"
            changes.append({"key": key, "current": current, "imported": val, "status": status})
            if status == "invalid":
                skip = {"key": key, "value": val, "reason": _skip_reason(key, val)}
                skipped_preview.append(skip)
                skipped_apply.append(dict(skip))
        else:
            skip = {"key": key, "value": val, "reason": _skip_reason(key, val)}
            skipped_preview.append(skip)
            skipped_apply.append(dict(skip))

    if not apply:
        return 200, {"ok": True, "source": source_id, "profile": profile_name, "path": target_path,
                     "changes": changes, "skipped": skipped_preview, "apply_required": True}

    ok, applied, backup_path, err = _write_migrated_settings(apply_values)
    if not ok:
        return 500, {"ok": False, "error": err}
    if applied:
        msg = (f"Configuración migrada: {applied} ajuste{'s' if applied != 1 else ''} "
               f"aplicado{'s' if applied != 1 else ''}.")
        if skipped_apply:
            msg += (f" {len(skipped_apply)} clave{'s' if len(skipped_apply) != 1 else ''} "
                    f"omitida{'s' if len(skipped_apply) != 1 else ''}.")
    else:
        msg = "Sin cambios: los ajustes ya coinciden con la configuración de Bease."
    return 200, {"ok": True, "source": source_id, "profile": profile_name, "path": target_path,
                 "applied": applied, "same": same_count, "skipped": skipped_apply,
                 "backup": backup_path, "settings": read_settings(), "message": msg}


# ----------------------------------------------------------------------------- feedback (contador anonimo)
# Contador gratuito Abacus: /hit/<ns>/<clave> suma 1 y devuelve {"value": n}; /get/<ns>/<clave> lo consulta.
# El autor puede ver los totales en:
#   https://abacus.jasoncameron.dev/get/hgsx-frame/bease_yes
#   https://abacus.jasoncameron.dev/get/hgsx-frame/bease_no
#   https://abacus.jasoncameron.dev/get/hgsx-frame/bease_opens
COUNTER_BASE = os.environ.get("BEASE_COUNTER_BASE", "https://abacus.jasoncameron.dev").rstrip("/")
COUNTER_NS = os.environ.get("BEASE_COUNTER_NS", "hgsx-frame")
COUNTER_KEYS = {"opens": "bease_opens", "yes": "bease_yes", "no": "bease_no"}
PROMPT_LAUNCHES = (4, 5)
_FEEDBACK_LOCK = threading.Lock()


def read_feedback() -> dict:
    data = _read_json(FEEDBACK_FILE)
    launches = data.get("launches", 0)
    try:
        launches = max(0, int(launches))
    except (TypeError, ValueError):
        launches = 0
    answered = data.get("answered")
    pending = data.get("pending")
    return {
        "launches": launches,
        "answered": answered if answered in ("yes", "no") else None,
        "pending": pending if pending in ("yes", "no") else None,
    }


def write_feedback(data: dict) -> None:
    try:
        _write_json(FEEDBACK_FILE, data)
    except OSError:
        pass


def _counter_hit(key: str, timeout: float = 6.0) -> bool:
    url = f"{COUNTER_BASE}/hit/{COUNTER_NS}/{key}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + read_version(), "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:  # noqa: BLE001
        return False


def _flush_pending_vote() -> bool:
    with _FEEDBACK_LOCK:
        data = read_feedback()
        pending = data.get("pending")
        if pending not in ("yes", "no"):
            return False
        # Consumir el pendiente de forma atomica: un unico flush puede golpear el contador.
        data["pending"] = None
        write_feedback(data)
    if not _counter_hit(COUNTER_KEYS[pending]):
        with _FEEDBACK_LOCK:
            data = read_feedback()
            if data.get("pending") is None and data.get("answered") == pending:
                data["pending"] = pending
                write_feedback(data)
        return False
    return True


def _startup_counter() -> None:
    _counter_hit(COUNTER_KEYS["opens"])
    _flush_pending_vote()


def register_launch() -> dict:
    """Suma un arranque; en el 4.º y 5.º arranque (sin voto) la UI muestra el popup."""
    with _FEEDBACK_LOCK:
        data = read_feedback()
        data["launches"] += 1
        write_feedback(data)
    threading.Thread(target=_startup_counter, daemon=True).start()
    return data


def feedback_prompt() -> dict:
    data = read_feedback()
    answered = data.get("answered") in ("yes", "no")
    show = (not answered) and (not data.get("pending")) and data.get("launches") in PROMPT_LAUNCHES
    return {"ok": True, "show": show, "launches": data.get("launches", 0), "answered": answered}


def submit_feedback(vote: object) -> dict:
    vote = str(vote or "").strip().lower()
    if vote not in ("yes", "no"):
        return {"ok": False, "error": "Voto no válido."}
    with _FEEDBACK_LOCK:
        data = read_feedback()
        if data.get("answered") in ("yes", "no"):
            return {"ok": True, "already": True, "counted": False, "message": "Gracias, ya habías votado."}
        data["answered"] = vote
        data["pending"] = vote
        write_feedback(data)
    counted = _counter_hit(COUNTER_KEYS[vote])
    if counted:
        with _FEEDBACK_LOCK:
            data = read_feedback()
            if data.get("pending") == vote:
                data["pending"] = None
                write_feedback(data)
    msg = "¡Gracias por tu voto!" if counted else "¡Gracias! Tu voto se enviará cuando haya conexión."
    return {"ok": True, "counted": counted, "message": msg}


# ----------------------------------------------------------------------------- deteccion del PC y rendimiento estimado
_HW_CACHE: dict = {"at": 0.0, "data": None}

# Resoluciones de salida estimadas: (resolucion, etiqueta, factor de carga).
RESOLUTIONS = [
    ("1920x1080", "1080p", 1.0),
    ("2560x1440", "1440p", 0.68),
    ("3840x2160", "4K", 0.42),
]

# Rendimiento relativo de GPU con una RTX 4060 8 GB como 100.
_GPU_RULES: list[tuple[str, int]] = [
    (r"\bRTX\s*5090\b", 320), (r"\bRTX\s*5080\b", 245), (r"\bRTX\s*5070\s*TI\b", 198),
    (r"\bRTX\s*5070\b", 162), (r"\bRTX\s*5060\s*TI\b", 124), (r"\bRTX\s*5060\b", 110),
    (r"\bRTX\s*5050\b", 72),
    (r"\bRTX\s*4090\b", 255), (r"\bRTX\s*4080\b", 212), (r"\bRTX\s*4070\s*TI\s*SUPER\b", 180),
    (r"\bRTX\s*4070\s*TI\b", 156), (r"\bRTX\s*4070\s*SUPER\b", 142), (r"\bRTX\s*4070\b", 128),
    (r"\bRTX\s*4060\s*TI\b", 114), (r"\bRTX\s*4060\b", 100),
    (r"\bRTX\s*3090\s*TI\b", 186), (r"\bRTX\s*3090\b", 174), (r"\bRTX\s*3080\s*TI\b", 158),
    (r"\bRTX\s*3080\b", 142), (r"\bRTX\s*3070\s*TI\b", 132), (r"\bRTX\s*3070\b", 122),
    (r"\bRTX\s*3060\s*TI\b", 108), (r"\bRTX\s*3060\b", 92), (r"\bRTX\s*3050\b", 62),
    (r"\bRTX\s*2080\s*TI\b", 132), (r"\bRTX\s*2080\s*SUPER\b", 118), (r"\bRTX\s*2080\b", 108),
    (r"\bRTX\s*2070\s*SUPER\b", 102), (r"\bRTX\s*2070\b", 92), (r"\bRTX\s*2060\s*SUPER\b", 86),
    (r"\bRTX\s*2060\b", 78),
    (r"\bGTX\s*1660\s*TI\b", 64), (r"\bGTX\s*1660\s*SUPER\b", 62), (r"\bGTX\s*1660\b", 56),
    (r"\bGTX\s*1650\s*SUPER\b", 50), (r"\bGTX\s*1650\b", 42), (r"\bGTX\s*1630\b", 25),
    (r"\bGTX\s*1080\s*TI\b", 90), (r"\bGTX\s*1080\b", 72), (r"\bGTX\s*1070\s*TI\b", 66),
    (r"\bGTX\s*1070\b", 58), (r"\bGTX\s*1060\b", 48), (r"\bGTX\s*1050\s*TI\b", 32),
    (r"\bGTX\s*1050\b", 28),
    (r"\bRX\s*9070\s*XT\b", 185), (r"\bRX\s*9070\b", 160), (r"\bRX\s*9060\s*XT\b", 112),
    (r"\bRX\s*7900\s*XTX\b", 225), (r"\bRX\s*7900\s*XT\b", 198), (r"\bRX\s*7900\s*GRE\b", 172),
    (r"\bRX\s*7800\s*XT\b", 150), (r"\bRX\s*7700\s*XT\b", 134), (r"\bRX\s*7600\s*XT\b", 100),
    (r"\bRX\s*7600\b", 88),
    (r"\bRX\s*6950\s*XT\b", 166), (r"\bRX\s*6900\s*XT\b", 156), (r"\bRX\s*6800\s*XT\b", 146),
    (r"\bRX\s*6800\b", 134), (r"\bRX\s*6750\s*XT\b", 120), (r"\bRX\s*6700\s*XT\b", 112),
    (r"\bRX\s*6650\s*XT\b", 86), (r"\bRX\s*6600\s*XT\b", 82), (r"\bRX\s*6600\b", 75),
    (r"\bRX\s*6500\s*XT\b", 46), (r"\bRX\s*6400\b", 32), (r"\bRX\s*5700\s*XT\b", 70),
    (r"\bRX\s*5600\s*XT\b", 56), (r"\bRX\s*5500\s*XT\b", 40), (r"\bRX\s*580\b", 30),
    (r"\bARC\s*B580\b", 104), (r"\bARC\s*B570\b", 90), (r"\bARC\s*A770\b", 82),
    (r"\bARC\s*A750\b", 72), (r"\bARC\s*A580\b", 60), (r"\bARC\s*A380\b", 36),
]

# fps base (antes de Frame Generation) con una RTX 4060 8 GB a 1080p.
BASE_FPS_X = 21.0   # perfil Series X (GI ultra, volumetricos ultra, FG 3x, 60 fps)
BASE_FPS_S = 30.0   # perfil Series S (mas ligero, FG 3x, 60 fps)
FG_FACTOR = 3.0
FRAME_CAP = 60.0


def _gpu_score(name: str, vram_gb: float) -> int:
    n = re.sub(r"\s+", " ", str(name or "").upper())
    score = 0
    for pattern, value in _GPU_RULES:
        if re.search(pattern, n):
            score = value
            break
    if not score:
        v = vram_gb or 0.0
        score = 150 if v >= 16 else 115 if v >= 12 else 88 if v >= 8 else 60 if v >= 6 else 38 if v >= 4 else 22
    if vram_gb and vram_gb <= 8 and score >= 110:
        score = int(score * 0.94)  # las versiones de 8 GB rinden algo menos que sus hermanas de 12-16 GB
    return max(5, score)


def _vram_factor(vram_gb: float, preset: str) -> float:
    v = vram_gb or 0.0
    p = PRESETS.get(preset) if "PRESETS" in globals() else None
    family = (p or {}).get("family") or ("x" if preset == "x" else "s")
    if family == "x":
        return 1.0 if v >= 8 else 0.86 if v >= 6 else 0.62 if v >= 4 else 0.4
    return 1.0 if v >= 8 else 0.92 if v >= 6 else 0.7 if v >= 4 else 0.45


def _cpu_factor(cores: int) -> float:
    if cores >= 12:
        return 1.0
    if cores >= 8:
        return 0.97
    if cores >= 6:
        return 0.92
    if cores >= 4:
        return 0.84
    return 0.72


def _ram_factor(ram_gb: float) -> float:
    return 1.0 if ram_gb >= 32 else 0.97 if ram_gb >= 16 else 0.9 if ram_gb >= 12 else 0.8 if ram_gb >= 8 else 0.65


def _powershell_json(script: str, timeout: float = 30.0):
    r = _run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], timeout=timeout)
    text = (r.stdout or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def _vram_bytes(value: object) -> int:
    if isinstance(value, int):
        return value if value > 0 else 0
    if isinstance(value, list) and len(value) == 8:
        try:
            return int.from_bytes(bytes(int(v) & 0xFF for v in value), "little")
        except (TypeError, ValueError):
            return 0
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return 0
    return 0


_HW_SCRIPT = r"""
$ErrorActionPreference='SilentlyContinue'
$cpu = Get-CimInstance Win32_Processor | Sort-Object NumberOfCores -Descending | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
$gpus = @(Get-CimInstance Win32_VideoController | Where-Object { $_.Name -notmatch 'Basic Display|Remote|Parsec|Virtual|Meta|Oculus' } | ForEach-Object { [pscustomobject]@{ name=[string]$_.Name; ram=[double]$_.AdapterRAM; driver=[string]$_.DriverVersion; rx=[int]$_.CurrentHorizontalResolution; ry=[int]$_.CurrentVerticalResolution; hz=[int]$_.CurrentRefreshRate } })
$reg = @()
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' -ErrorAction SilentlyContinue | ForEach-Object {
  $desc = $_.GetValue('DriverDesc')
  if ($desc) { $reg += [pscustomobject]@{ name=[string]$desc; vram=$_.GetValue('HardwareInformation.qwMemorySize') } }
}
[pscustomobject]@{ cpu=[string]$cpu.Name; cores=[int]$cpu.NumberOfCores; threads=[int]$cpu.NumberOfLogicalProcessors; ram=[double]$cs.TotalPhysicalMemory; os=[string]$os.Caption; gpus=$gpus; reg=$reg } | ConvertTo-Json -Depth 5 -Compress
"""


def detect_hardware(force: bool = False) -> dict:
    now = time.time()
    if not force and _HW_CACHE.get("data") and now - float(_HW_CACHE.get("at") or 0) < 60:
        return dict(_HW_CACHE["data"])
    raw = _powershell_json(_HW_SCRIPT) or {}
    if isinstance(raw, list):
        raw = raw[0] if raw and isinstance(raw[0], dict) else {}
    if not isinstance(raw, dict):
        raw = {}
    gpus_raw = raw.get("gpus") or []
    if isinstance(gpus_raw, dict):
        gpus_raw = [gpus_raw]
    reg_raw = raw.get("reg") or []
    if isinstance(reg_raw, dict):
        reg_raw = [reg_raw]

    def norm(s: object) -> str:
        return re.sub(r"\s+", " ", str(s or "").strip()).upper()

    vrams: list[tuple[str, int]] = []
    for item in reg_raw if isinstance(reg_raw, list) else []:
        if isinstance(item, dict):
            vrams.append((norm(item.get("name")), _vram_bytes(item.get("vram"))))
    gpus: list[dict] = []
    for item in gpus_raw if isinstance(gpus_raw, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        vram = 0
        nn = norm(name)
        for rn, rv in vrams:
            if rn and rv and (rn == nn or rn in nn or nn in rn):
                vram = max(vram, rv)
                break
        if not vram:
            try:
                vram = int(float(item.get("ram") or 0))  # AdapterRAM se corta en 4 GB
            except (TypeError, ValueError):
                vram = 0
        gpus.append({
            "name": name,
            "vram_gb": round(vram / (1024 ** 3), 1) if vram else 0.0,
            "driver": str(item.get("driver") or "").strip(),
            "rx": int(item.get("rx") or 0),
            "ry": int(item.get("ry") or 0),
            "hz": int(item.get("hz") or 0),
        })

    def is_discrete(g: dict) -> bool:
        return bool(re.search(r"NVIDIA|GEFORCE|RTX|GTX|RADEON\s*RX|\bRX\s*\d|ARC\s*[AB]\d", norm(g.get("name"))))

    primary = None
    for g in gpus:
        if is_discrete(g) and (primary is None or g["vram_gb"] > primary["vram_gb"]):
            primary = g
    if primary is None and gpus:
        primary = max(gpus, key=lambda g: g["vram_gb"])
    name = primary["name"] if primary else ""
    up = norm(name)
    vendor = "NVIDIA" if re.search(r"NVIDIA|GEFORCE|RTX|GTX", up) else "AMD" if re.search(r"AMD|RADEON|\bRX\b", up) else "Intel" if re.search(r"INTEL|ARC", up) else "Otro"
    vram_gb = float(primary["vram_gb"]) if primary else 0.0
    resolution = f"{primary['rx']}x{primary['ry']}" if primary and primary["rx"] and primary["ry"] else ""
    try:
        ram_gb = round(float(raw.get("ram") or 0) / (1024 ** 3), 1)
    except (TypeError, ValueError):
        ram_gb = 0.0
    cores = int(raw.get("cores") or 0)
    hw = {
        "cpu": str(raw.get("cpu") or "").strip(),
        "cores": cores,
        "threads": int(raw.get("threads") or 0),
        "ram_gb": ram_gb,
        "os": str(raw.get("os") or "").strip(),
        "gpu": name,
        "gpu_vendor": vendor,
        "vram_gb": vram_gb,
        "driver": primary["driver"] if primary else "",
        "resolution": resolution,
        "refresh": int(primary["hz"] or 0) if primary else 0,
        "gpu_score": _gpu_score(name, vram_gb),
        "gpus": [g["name"] for g in gpus],
    }
    _HW_CACHE["at"] = now
    _HW_CACHE["data"] = hw
    return dict(hw)


def _verdict(fps: float) -> str:
    if fps >= 58:
        return "60 fps (tope)"
    if fps >= 48:
        return "Muy fluido"
    if fps >= 36:
        return "Fluido"
    if fps >= 26:
        return "Jugable"
    if fps >= 18:
        return "Justo"
    return "Limitado"


def hardware_report(force: bool = False) -> dict:
    hw = detect_hardware(force)
    score = float(hw.get("gpu_score") or 0)
    cf = _cpu_factor(int(hw.get("cores") or 0))
    rf = _ram_factor(float(hw.get("ram_gb") or 0))
    estimates = []
    for pid, preset in PRESETS.items():
        base = float(preset["base_fps"])
        fg = float(preset["fg_factor"])
        vf = _vram_factor(float(hw.get("vram_gb") or 0), pid)
        for res, label, res_factor in RESOLUTIONS:
            base_fps = base * (score / 100.0) * res_factor * vf * cf * rf
            presented = min(FRAME_CAP, base_fps * fg)
            estimates.append({
                "preset": pid,
                "preset_name": preset["name"],
                "badge": preset["badge"],
                "family": preset["family"],
                "resolution": res,
                "label": label,
                "base_fps": round(base_fps, 1),
                "fps": int(round(presented)),
                "verdict": _verdict(presented),
            })
    return {
        "ok": True,
        "hardware": hw,
        "estimates": estimates,
        "note": "Estimación orientativa según tu GPU, VRAM, CPU y RAM. Los fps son con el factor de Frame Generation de cada modo (tope de 60 fps); la fluidez real depende del juego y del streaming de texturas.",
    }


# ----------------------------------------------------------------------------- perfiles recomendados (Series X / Series S)
# Perfil Series X: el recomendado y estable usado en la sesion (GI ultra, volumetricos
# ultra sin clamp, DLSS Balanced + FG 3x + Reflex boost + Frame Warp, 60 fps, lluvia/clima
# arreglados, texturas 1 nivel menos). Se lanza con el .cmd de Series X (--stream-budget 2600).
SERIES_X_SETTINGS: dict[str, str] = {
    "frame_rate": "60", "upscaler": "dlss", "frame_generator": "dlss", "antilag2": "off",
    "reflex": "boost", "frame_warp": "on", "motion_blur": "off", "first_person": "off",
    "darner_mouse": "on", "language": "default", "rt_dynamic_shadows": "off",
    "rt_local_shadows": "low", "rt_directional_shadows": "low", "rt_lod_light_shadows": "off",
    "directional_shadow_quality": "high", "local_shadow_quality": "high",
    "shadow_soft_shadows": "high", "shadow_particle_shadows": "off", "tree_quality": "medium",
    "alpha_transmission": "high", "global_illumination_quality": "ultra",
    "reflection_quality": "ultra", "water_reflection_ssr": "on", "water_reflection_res_x": "2048",
    "water_reflection_res_y": "1024", "async_compute_enabled": "on", "transfer_queues_enabled": "on",
    "small_cull_threshold": "2", "decal_quality": "low", "imposter_quality": "low",
    "vehicle_hd_count": "0", "shadow_long_shadows": "off", "tree_tessellation_enabled": "off",
    "damage_models_enabled": "off", "shadow_alpha_shadow_quality": "low",
    "volumetrics_quality": "ultra", "volumetrics_lighting_quality": "ultra",
    "volumetrics_raymarch_resolution_unclamped": "on", "particle_quality": "low", "map_msaa": "off",
    "mirror_quality": "ultra", "ssro_sample_count": "8", "bvh_quality": "low", "nvapi_cvv": "on",
    "ray_reconstruction": "off", "upscaler_sharpener": "rcas", "texture_detail": "1 level down",
    "neural_rendering": "off", "frame_generation": "3x", "upscaler_mode": "balanced",
    "perf_alerts": "off", "upscaler_sharpening": "0.2", "rain_fix": "on",
}

# Perfil Series S: la configuracion ligera usada antes en la Series S (GI alta, reflejos
# medios, volumetricos bajos, DLSS Quality + FG 3x, texturas por defecto). Se lanza con
# el .cmd normal (--stream-budget 3200).
SERIES_S_SETTINGS: dict[str, str] = {
    "frame_rate": "60", "upscaler": "dlss", "frame_generator": "dlss", "antilag2": "off",
    "reflex": "boost", "frame_warp": "off", "motion_blur": "off", "first_person": "off",
    "darner_mouse": "on", "language": "default", "rt_dynamic_shadows": "off",
    "rt_local_shadows": "low", "rt_directional_shadows": "low", "rt_lod_light_shadows": "off",
    "directional_shadow_quality": "high", "local_shadow_quality": "high",
    "shadow_soft_shadows": "high", "shadow_particle_shadows": "off", "tree_quality": "medium",
    "alpha_transmission": "high", "global_illumination_quality": "high",
    "reflection_quality": "medium", "water_reflection_ssr": "on", "water_reflection_res_x": "1024",
    "water_reflection_res_y": "512", "async_compute_enabled": "on", "transfer_queues_enabled": "on",
    "small_cull_threshold": "2", "decal_quality": "low", "imposter_quality": "low",
    "vehicle_hd_count": "0", "shadow_long_shadows": "off", "tree_tessellation_enabled": "off",
    "damage_models_enabled": "off", "shadow_alpha_shadow_quality": "low",
    "volumetrics_quality": "low", "volumetrics_lighting_quality": "low",
    "volumetrics_raymarch_resolution_unclamped": "off", "particle_quality": "low", "map_msaa": "off",
    "mirror_quality": "low", "ssro_sample_count": "2", "bvh_quality": "low", "nvapi_cvv": "on",
    "ray_reconstruction": "off", "upscaler_sharpener": "rcas", "texture_detail": "full",
    "neural_rendering": "off", "frame_generation": "3x", "upscaler_mode": "quality",
    "perf_alerts": "off", "upscaler_sharpening": "off", "rain_fix": "on",
}


# Perfil Series X optimizado: parte de Series X y cambia FG 4x, densidad de ciudad/trafico
# al 75%, grass LOD 0.75 y VRS. Mismo stream budget de Series X (--stream-budget 2600).
X_OPT_SETTINGS: dict[str, str] = {
    "frame_rate": "60",
    "upscaler": "dlss",
    "frame_generator": "dlss",
    "reflex": "boost",
    "frame_warp": "on",
    "motion_blur": "off",
    "first_person": "off",
    "rt_dynamic_shadows": "off",
    "rt_local_shadows": "low",
    "rt_directional_shadows": "low",
    "rt_lod_light_shadows": "off",
    "directional_shadow_quality": "high",
    "local_shadow_quality": "high",
    "shadow_soft_shadows": "high",
    "shadow_particle_shadows": "off",
    "tree_quality": "medium",
    "alpha_transmission": "high",
    "global_illumination_quality": "ultra",
    "reflection_quality": "ultra",
    "water_reflection_ssr": "on",
    "water_reflection_res_x": "2048",
    "water_reflection_res_y": "1024",
    "async_compute_enabled": "on",
    "transfer_queues_enabled": "on",
    "small_cull_threshold": "2",
    "decal_quality": "low",
    "imposter_quality": "low",
    "vehicle_hd_count": "0",
    "shadow_long_shadows": "off",
    "tree_tessellation_enabled": "off",
    "damage_models_enabled": "off",
    "shadow_alpha_shadow_quality": "low",
    "volumetrics_quality": "ultra",
    "volumetrics_lighting_quality": "ultra",
    "volumetrics_raymarch_resolution_unclamped": "on",
    "particle_quality": "low",
    "map_msaa": "off",
    "mirror_quality": "ultra",
    "ssro_sample_count": "8",
    "bvh_quality": "low",
    "ray_reconstruction": "off",
    "upscaler_sharpener": "rcas",
    "texture_detail": "1 level down",
    "neural_rendering": "off",
    "frame_generation": "4x",
    "upscaler_mode": "balanced",
    "perf_alerts": "off",
    "upscaler_sharpening": "0.2",
    "rain_fix": "on",
    "crowd_density": "75%",
    "traffic_density": "75%",
    "grass_lod": "0.75",
    "vrs_enabled": "on",
}

# Perfil Series X ultra calidad: DLSS 5 (Neural Rendering) a 1080p nativo con DLAA, FG y
# Frame Warp off, texturas 2 niveles menos. Mismo stream budget de Series X.
X_ULTRA_SETTINGS: dict[str, str] = {
    "frame_rate": "60",
    "upscaler": "dlss",
    "upscaler_mode": "native",
    "upscaler_sharpener": "rcas",
    "upscaler_sharpening": "0.2",
    "neural_rendering": "on",
    "neural_rendering_scale": "75%",
    "frame_generator": "dlss",
    "frame_generation": "off",
    "reflex": "boost",
    "frame_warp": "off",
    "ray_reconstruction": "off",
    "motion_blur": "off",
    "depth_of_field": "off",
    "first_person": "off",
    "texture_detail": "2 levels down",
    "rt_dynamic_shadows": "off",
    "rt_local_shadows": "low",
    "rt_directional_shadows": "low",
    "rt_lod_light_shadows": "off",
    "directional_shadow_quality": "high",
    "local_shadow_quality": "high",
    "shadow_soft_shadows": "high",
    "shadow_particle_shadows": "off",
    "shadow_long_shadows": "off",
    "shadow_alpha_shadow_quality": "low",
    "tree_quality": "medium",
    "tree_tessellation_enabled": "off",
    "alpha_transmission": "high",
    "global_illumination_quality": "ultra",
    "reflection_quality": "ultra",
    "water_reflection_ssr": "on",
    "water_reflection_res_x": "2048",
    "water_reflection_res_y": "1024",
    "volumetrics_quality": "ultra",
    "volumetrics_lighting_quality": "ultra",
    "volumetrics_raymarch_resolution_unclamped": "off",
    "particle_quality": "low",
    "decal_quality": "low",
    "imposter_quality": "low",
    "vehicle_hd_count": "0",
    "damage_models_enabled": "off",
    "mirror_quality": "ultra",
    "ssro_sample_count": "4",
    "bvh_quality": "low",
    "map_msaa": "off",
    "small_cull_threshold": "2",
    "async_compute_enabled": "on",
    "transfer_queues_enabled": "on",
    "vrs_enabled": "on",
    "perf_alerts": "off",
    "rain_fix": "on",
}

# Perfil Ultra rendimiento: DLSS Performance + FG 3x, todo lo visual en low/minimo y
# texturas 2 niveles menos. Pensado para 16 GB de RAM / 6 GB de VRAM (stream budget 3200).
PERF_SETTINGS: dict[str, str] = {
    "frame_rate": "60",
    "upscaler": "dlss",
    "upscaler_mode": "performance",
    "upscaler_sharpener": "rcas",
    "upscaler_sharpening": "0.2",
    "frame_generator": "dlss",
    "frame_generation": "3x",
    "reflex": "on",
    "frame_warp": "off",
    "ray_reconstruction": "off",
    "neural_rendering": "off",
    "motion_blur": "off",
    "depth_of_field": "off",
    "texture_detail": "2 levels down",
    "texture_streaming_quality": "low",
    "texture_quality": "low",
    "ped_max_texture_quality": "low",
    "ped_prop_max_texture_quality": "low",
    "vehicle_max_texture_quality": "low",
    "weapon_max_texture_quality": "low",
    "decal_quality": "low",
    "imposter_quality": "low",
    "vehicle_hd_count": "0",
    "damage_models_enabled": "off",
    "decoration_resolution_shift": "3",
    "global_illumination_quality": "low",
    "reflection_quality": "low",
    "mirror_quality": "low",
    "water_reflection_ssr": "off",
    "water_reflection_res_x": "256",
    "water_reflection_res_y": "128",
    "water_quality": "low",
    "water_lighting_quality": "low",
    "water_simulation_quality": "low",
    "water_surface_wave_sim_quality": "low",
    "water_tessellation_quality": "low",
    "volumetrics_quality": "low",
    "volumetrics_lighting_quality": "low",
    "volumetrics_raymarch_resolution_unclamped": "off",
    "particle_quality": "low",
    "map_msaa": "off",
    "ssro_sample_count": "1",
    "bvh_quality": "low",
    "rt_dynamic_shadows": "off",
    "rt_local_shadows": "low",
    "rt_directional_shadows": "low",
    "rt_lod_light_shadows": "off",
    "directional_shadow_quality": "low",
    "local_shadow_quality": "low",
    "shadow_soft_shadows": "low",
    "shadow_particle_shadows": "off",
    "shadow_long_shadows": "off",
    "shadow_alpha_shadow_quality": "low",
    "shadow_alpha_tinted_shadows": "off",
    "shadow_grass_shadows": "low",
    "directional_screen_space_shadow_quality": "0",
    "world_height_shadow_quality": "0",
    "tree_quality": "low",
    "tree_tessellation_enabled": "off",
    "tessellation": "low",
    "alpha_transmission": "low",
    "grass_lod": "0.25",
    "lod_scale": "0.5",
    "draw_scale": "50%",
    "crowd_density": "25%",
    "traffic_density": "25%",
    "fur_display_quality": "low",
    "hair_gpu_memory_budget": "low",
    "hair_simulation_quality": "low",
    "pom_quality": "low",
    "timecycle_quality": "low",
    "deepsurface_quality": "low",
    "subsurface_scatter_quality": "low",
    "lighting_quality": "low",
    "small_cull_threshold": "4",
    "async_compute_enabled": "on",
    "transfer_queues_enabled": "on",
    "vrs_enabled": "on",
    "perf_alerts": "off",
    "rain_fix": "on",
}


def _preset_settings(raw: dict[str, str]) -> dict[str, str]:
    """Solo claves que Bease puede escribir en settings.ini (catalogo F10 + ALLOWED)."""
    return {k: v for k, v in raw.items() if k in ALLOWED and v in ALLOWED[k]}


PRESETS: dict[str, dict] = {
    "x": {
        "id": "x", "name": "Series X (recomendado)", "badge": "Series X", "family": "x",
        "console": "series-x", "stream_budget": 2600,
        "summary": "GI ultra, volumetricos ultra sin limite, DLSS Balanced + FG 3x + Reflex boost + Frame Warp, 60 fps, texturas 1 nivel menos. Estable en Series X.",
        "hint": "", "stock": False,
        "settings": _preset_settings(SERIES_X_SETTINGS),
        "base_fps": BASE_FPS_X, "fg_factor": FG_FACTOR,
    },
    "s": {
        "id": "s", "name": "Series S (la usada)", "badge": "Series S", "family": "s",
        "console": "series-s", "stream_budget": 3200,
        "summary": "GI alta, reflejos medios, volumetricos bajos, DLSS Quality + FG 3x, 60 fps, texturas full. Mas ligero para PCs modestos.",
        "hint": "", "stock": False,
        "settings": _preset_settings(SERIES_S_SETTINGS),
        "base_fps": BASE_FPS_S, "fg_factor": FG_FACTOR,
    },
    "x_opt": {
        "id": "x_opt", "name": "Series X optimizado", "badge": "X optimizado", "family": "x",
        "console": "series-x", "stream_budget": 2600,
        "summary": "Series X optimizado: misma calidad que X con FG 4x, densidad de ciudad y tráfico al 75%, grass LOD 0.75 y VRS. Más margen en ciudad.",
        "hint": "GPU de 8 GB o más; pensado para Series X (stream budget 2600).",
        "stock": False,
        "settings": _preset_settings(X_OPT_SETTINGS),
        "base_fps": 21.0, "fg_factor": 4.0,
    },
    "x_ultra": {
        "id": "x_ultra", "name": "Series X ultra calidad", "badge": "X ultra calidad", "family": "x",
        "console": "series-x", "stream_budget": 2600,
        "summary": "Series X ultra calidad: DLSS 5 (Neural Rendering al 75%) con DLSS nativo (DLAA), FG y Frame Warp off, texturas 2 niveles menos. Modo de calidad/escaparate.",
        "hint": "DLSS 5 (Neural Rendering): GPU NVIDIA RTX compatible, driver 610.88 o superior y DLL de DLSS 5; 8 GB de VRAM (12 GB recomendado).",
        "stock": False,
        "settings": _preset_settings(X_ULTRA_SETTINGS),
        "base_fps": 8.0, "fg_factor": 1.0,
    },
    "perf": {
        "id": "perf", "name": "Ultra rendimiento", "badge": "Ultra rendimiento", "family": "s",
        "console": "series-s", "stream_budget": 3200,
        "summary": "Ultra rendimiento: DLSS Performance, FG 3x, GI/reflejos/agua/sombras al mínimo y texturas 2 niveles menos. Para PCs con 16 GB de RAM y 6 GB de VRAM.",
        "hint": "16 GB de RAM y 6 GB de VRAM; DLSS Performance y calidades al mínimo.",
        "stock": False,
        "settings": _preset_settings(PERF_SETTINGS),
        "base_fps": 30.0, "fg_factor": 3.0,
    },
    "s_stock": {
        "id": "s_stock", "name": "Series S de serie", "badge": "Series S de serie", "family": "s",
        "console": "series-s", "stream_budget": 3200,
        "summary": "Series S de serie: settings.ini sin overrides; restaura los valores de serie del juego.",
        "hint": "Valores de serie, sin overrides.",
        "stock": True,
        "settings": {},
        "base_fps": 30.0, "fg_factor": 1.0,
    },
}


def preset_list() -> list[dict]:
    cur = read_settings()
    has = os.path.isfile(SETTINGS)
    out = []
    for p in PRESETS.values():
        stock = bool(p.get("stock"))
        if stock:
            matches = bool(has and not cur)
            differences = 0 if matches else len(cur)
        else:
            diff = [k for k, v in p["settings"].items() if str(cur.get(k, "")) != v]
            matches = bool(has and not diff)
            differences = len(diff)
        out.append({
            "id": p["id"], "name": p["name"], "badge": p["badge"], "family": p["family"],
            "console": p["console"], "stream_budget": p["stream_budget"],
            "summary": p["summary"], "hint": p.get("hint", ""), "stock": stock,
            "matches": matches, "differences": differences,
            "settings": {} if stock else p["settings"],
        })
    return out


def _apply_stock_preset(pid: str, p: dict) -> tuple[bool, str]:
    if game_running():
        return False, "Cierra el juego antes de editar los ajustes."
    removed = 0
    with _STATE_LOCK:
        try:
            removed = len(read_settings())
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            if os.path.isfile(SETTINGS):
                shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            _write_bytes_atomic(SETTINGS, b"[picture]\n\n[untested]\n")
        except OSError as exc:
            return False, f"No se pudo guardar settings.ini: {exc}"
    try:
        cfg = read_config()
        if cfg.get("preset") != pid:
            cfg["preset"] = pid
            write_config(cfg)
    except OSError:
        pass
    if removed:
        return True, f"Perfil {p['name']} aplicado: ajustes de serie sin overrides ({removed} claves quitadas). Backup creado. Reinicia VODKA para verlo."
    return True, "Ya tenías los ajustes de serie."


def apply_preset(pid: object) -> tuple[bool, str]:
    pid = str(pid or "").lower()
    p = PRESETS.get(pid)
    if not p:
        return False, "Perfil no válido."
    if p.get("stock"):
        return _apply_stock_preset(pid, p)
    ok, msg, changed = save_settings(p["settings"])
    if not ok:
        return False, msg
    try:
        cfg = read_config()
        if cfg.get("preset") != pid:
            cfg["preset"] = pid
            write_config(cfg)
    except OSError:
        pass
    if changed:
        return True, f"Perfil {p['name']} aplicado ({len(changed)} cambios). Reinicia VODKA para verlo."
    return True, f"Ya tenias el perfil {p['name']}."


# ----------------------------------------------------------------------------- partidas guardadas
def _saves_stats(d: str) -> tuple[int, int, float | None]:
    files = 0
    size = 0
    newest = None
    for dp, _dns, fns in os.walk(d):
        for fn in fns:
            p = os.path.join(dp, fn)
            try:
                st = os.stat(p)
            except OSError:
                continue
            files += 1
            size += st.st_size
            if newest is None or st.st_mtime > newest:
                newest = st.st_mtime
    return files, size, newest


def _saves_backups() -> list[dict]:
    out: list[dict] = []
    bk = os.path.join(DATA_DIR, "saves-backups")
    if os.path.isdir(bk):
        for fn in sorted(os.listdir(bk), reverse=True):
            p = os.path.join(bk, fn)
            if fn.lower().endswith(".zip") and os.path.isfile(p):
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append({
                    "name": fn, "path": p, "size": st.st_size,
                    "when": _dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
                if len(out) >= 8:
                    break
    return out


def saves_info() -> dict:
    d = saves_dir()
    exists = os.path.isdir(d)
    files, size, newest = _saves_stats(d) if exists else (0, 0, None)
    return {
        "ok": True, "dir": d, "exists": exists, "files": files, "size": size,
        "newest": _dt.datetime.fromtimestamp(newest).strftime("%Y-%m-%d %H:%M") if newest else None,
        "backups": _saves_backups(), "game_running": game_running(),
    }


def _zip_folder(zf: zipfile.ZipFile, folder: str, root_name: str, arc_prefix: str = "") -> int:
    count = 0
    for dp, _dns, fns in os.walk(folder):
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            zf.write(full, f"{arc_prefix}{root_name}/{rel}")
            count += 1
    return count


def export_saves() -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de exportar las partidas."}
    d = saves_dir()
    files, _size, _newest = _saves_stats(d) if os.path.isdir(d) else (0, 0, None)
    if not files:
        return {"ok": False, "error": "No hay partidas guardadas en esa carpeta."}
    with _STATE_LOCK:
        try:
            os.makedirs(EXPORT_DIR, exist_ok=True)
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            dest = os.path.join(EXPORT_DIR, f"Partidas {stamp}.zip")
            n = 1
            while os.path.exists(dest):
                dest = os.path.join(EXPORT_DIR, f"Partidas {stamp}-{n}.zip")
                n += 1
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
                written = _zip_folder(zf, d, "saves")
        except OSError as exc:
            return {"ok": False, "error": f"No se pudo exportar: {exc}"}
    return {
        "ok": True, "path": dest, "name": os.path.basename(dest), "files": written,
        "size": os.path.getsize(dest), "message": f"{written} archivos exportados. Se aplican al importar o copiar el ZIP.",
    }


def _check_zip_names(names: list[str]) -> str:
    for n in names:
        parts = n.split("/")
        if n.startswith("/") or "\\" in n or ":" in parts[0] or any(p == ".." for p in parts):
            return "El ZIP contiene rutas no seguras."
    return ""


_ZIP_READ_ERRORS = (OSError, zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError, ValueError)


def _zip_validate(zf: zipfile.ZipFile, infos: list[zipfile.ZipInfo], max_bytes: int, too_big_msg: str) -> str:
    """Lee todo el ZIP comprobando CRC, cifrado, compresion y tamano real descomprimido.

    Se ejecuta antes de escribir nada en destino: un ZIP corrupto o una bomba
    devuelven error controlado sin dejar archivos parciales.
    """
    try:
        declared = sum(int(i.file_size or 0) for i in infos)
    except (TypeError, ValueError):
        return "El ZIP no es válido."
    if declared > max_bytes:
        return too_big_msg
    actual = 0
    try:
        for i in infos:
            with zf.open(i) as fin:
                while True:
                    chunk = fin.read(1 << 20)
                    if not chunk:
                        break
                    actual += len(chunk)
                    if actual > max_bytes:
                        return too_big_msg
    except Exception as exc:  # noqa: BLE001
        return f"No se pudo leer el ZIP (dañado o cifrado): {exc}"
    return ""


def import_saves(zip_path: object) -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de importar partidas."}
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src) or not src.lower().endswith(".zip"):
        return {"ok": False, "error": "Indica la ruta de un archivo .zip valido."}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo abrir el ZIP: {exc}"}
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            return {"ok": False, "error": "El ZIP esta vacio."}
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 4_000_000_000, "El ZIP es demasiado grande para partidas guardadas.")
        if err:
            return {"ok": False, "error": err}
        strip = "saves/" if all(n.startswith("saves/") for n in names) else ""
        rels = [(n[len(strip):] if strip else n).strip("/") for n in names]
        if any((not r) or len(r.split("/")) < 2 or not re.match(r"^0009\d{12}$", r.split("/")[0]) for r in rels):
            return {"ok": False, "error": "El ZIP no parece de partidas guardadas (se esperan carpetas 0009.../...)."}
        d = saves_dir()
        targets: list[tuple[zipfile.ZipInfo, str]] = []
        for i, n in zip(infos, names):
            rel = (n[len(strip):] if strip else n).strip("/")
            if not rel:
                continue
            out = os.path.abspath(os.path.join(d, *rel.split("/")))
            if not (out == d or out.startswith(d + os.sep)):
                return {"ok": False, "error": "El ZIP contiene rutas no seguras."}
            targets.append((i, rel))
        if not targets:
            return {"ok": False, "error": "El ZIP no contiene archivos de partida."}
        try:
            os.makedirs(d, exist_ok=True)
            backup_path = None
            existing, _s, _n = _saves_stats(d)
            if existing:
                bkdir = os.path.join(DATA_DIR, "saves-backups")
                os.makedirs(bkdir, exist_ok=True)
                stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
                backup_path = os.path.join(bkdir, f"partidas-backup-{stamp}.zip")
                with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zb:
                    _zip_folder(zb, d, "saves")
            for i, rel in targets:
                out = os.path.join(d, *rel.split("/"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with zf.open(i) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
        except _ZIP_READ_ERRORS as exc:
            return {"ok": False, "error": f"No se pudo importar: {exc}"}
    msg = f"{len(targets)} archivos importados en la carpeta de partidas."
    if backup_path:
        msg += " Se guardo una copia de las partidas anteriores."
    return {"ok": True, "message": msg, "files": len(targets), "backup": backup_path, "path": src}


def open_in_explorer(path: str) -> bool:
    try:
        if not os.path.isdir(path):
            return False
        os.startfile(path)  # noqa: S606
        return True
    except Exception:  # noqa: BLE001
        return False


# ----------------------------------------------------------------------------- mods
MOD_SKIP_NAMES = {"desktop.ini", "thumbs.db"}


def mods_dir() -> str:
    cfg = _read_json(os.path.join(base_dir(), "launcher-config.json"))
    paths = cfg.get("paths") if isinstance(cfg.get("paths"), dict) else {}
    md = _clean_dir(paths.get("modsDir", ""))
    return os.path.abspath(md) if md else os.path.join(base_dir(), "mods")


def menyoo_dll_path() -> str:
    return os.path.join(mods_dir(), MENYOO_DLL)


def menyoo_disabled_path() -> str:
    return menyoo_dll_path() + ".disabled"


def menyoo_stuff_dir() -> str:
    """Misma prioridad que el proxy de Menyoo DX12 (exe en base_dir())."""
    env = _clean_dir(os.environ.get("BEASE_MENYOO_STUFF_DIR"))
    if env:
        return os.path.abspath(env)
    md = mods_dir()
    if os.path.isdir(os.path.join(md, "menyooStuff")):
        return os.path.join(md, "menyooStuff")
    md_norm = os.path.normpath(md)
    if os.path.basename(md_norm).lower() in ("mods", "plugins"):
        parent = os.path.dirname(md_norm)
        if os.path.isdir(os.path.join(parent, "menyooStuff")):
            return os.path.join(parent, "menyooStuff")
        return os.path.join(parent, "menyooStuff")
    return os.path.join(base_dir(), "menyooStuff")


def menyoo_status() -> dict:
    try:
        md = mods_dir()
        dll = os.path.join(md, MENYOO_DLL)
        dll_present = os.path.isfile(dll)
        disabled = os.path.isfile(dll + ".disabled")
        stuff = menyoo_stuff_dir()
        rvas = os.path.isfile(os.path.join(stuff, "rvas.json"))
        names = os.path.isfile(os.path.join(stuff, "names.json"))
        stuff_present = bool(rvas and names)
        installed = bool(dll_present and stuff_present)
        missing = []
        if not dll_present:
            missing.append(MENYOO_DLL)
        if not rvas:
            missing.append("menyooStuff/rvas.json")
        if not names:
            missing.append("menyooStuff/names.json")
        ver = ""
        try:
            with open(os.path.join(stuff, "version.txt"), "r", encoding="utf-8", errors="replace") as fh:
                ver = fh.read(64).strip()
        except OSError:
            ver = ""
        return {
            "required": True,
            "version": MENYOO_VERSION,
            "installed": installed,
            "dll_present": dll_present,
            "enabled": dll_present,
            "disabled": disabled,
            "stuff_present": stuff_present,
            "dll_path": dll,
            "stuff_dir": stuff,
            "missing": missing,
            "game_running": bool(game_running()),
            "payload_present": bool(os.path.isfile(MENYOO_PAYLOAD) and os.path.isfile(MENYOO_MANIFEST)),
            "version_file": ver,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "required": True,
            "version": MENYOO_VERSION,
            "installed": False,
            "dll_present": False,
            "enabled": False,
            "disabled": False,
            "stuff_present": False,
            "dll_path": "",
            "stuff_dir": "",
            "missing": [MENYOO_DLL, "menyooStuff/rvas.json", "menyooStuff/names.json"],
            "game_running": False,
            "payload_present": False,
            "version_file": "",
            "error": str(exc),
        }


def menyoo_require() -> tuple[bool, str]:
    st = menyoo_status()
    if st.get("installed"):
        return True, ""
    if st.get("disabled") and not st.get("dll_present"):
        return False, "Menyoo DX12 está desactivado en mods. Actívalo o reinstálalo para jugar online."
    return False, "Menyoo DX12 es obligatorio para jugar online. Instálalo en mods desde Bease."


def _file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


MENYOO_CORE_FILES = ("rvas.json", "names.json", "menyooConfig.example.ini",
                     "keybinds.example.ini", "version.txt")
MENYOO_MARKERS = ((".menyoo_mods_installed", "mods\\MenyooDX12.dll\n"),
                  ("install_proxy.txt", "mods\\MenyooDX12.dll\n"),
                  ("install_mode.txt", "both\n"))


def install_menyoo() -> dict:
    if game_running():
        return {"ok": False, "error": "game_running",
                "message": "Cierra VODKA antes de instalar Menyoo DX12."}
    if not os.path.isfile(MENYOO_PAYLOAD) or not os.path.isfile(MENYOO_MANIFEST):
        return {"ok": False, "error": "payload_missing",
                "message": "No se encontró el paquete de Menyoo incluido en Bease."}
    corrupt = {"ok": False, "error": "payload_corrupt",
               "message": "El paquete de Menyoo incluido en Bease está dañado."}
    try:
        manifest = _read_json(MENYOO_MANIFEST)
        want_dll_sha = str(manifest.get("dll_sha256") or "").lower()
        want_zip_sha = str(manifest.get("payload_sha256") or "").lower()
        want_size = int(manifest.get("payload_size") or 0)
        if (not re.fullmatch(r"[0-9a-f]{64}", want_dll_sha)
                or not re.fullmatch(r"[0-9a-f]{64}", want_zip_sha) or want_size <= 0):
            return corrupt
    except Exception:  # noqa: BLE001
        return corrupt
    try:
        if os.path.getsize(MENYOO_PAYLOAD) != want_size or _file_sha256(MENYOO_PAYLOAD) != want_zip_sha:
            return corrupt
    except OSError:
        return corrupt
    try:
        zf = zipfile.ZipFile(MENYOO_PAYLOAD)
    except (OSError, zipfile.BadZipFile):
        return corrupt
    with zf:
        infos = zf.infolist()
        names = [i.filename for i in infos]
        err = _check_zip_names(names)
        if err:
            return corrupt
        required = {"MenyooDX12.dll", "LICENSE", "menyooStuff/rvas.json", "menyooStuff/names.json"}
        if not required.issubset(set(names)):
            return corrupt
        try:
            dll_bytes = zf.read("MenyooDX12.dll")
        except _ZIP_READ_ERRORS:
            return corrupt
        if hashlib.sha256(dll_bytes).hexdigest() != want_dll_sha:
            return corrupt
        dll_path = menyoo_dll_path()
        disabled_path = menyoo_disabled_path()
        stuff_dir = menyoo_stuff_dir()
        copied = 0
        skipped = 0
        try:
            if os.path.isfile(disabled_path):
                bkdir = os.path.join(DATA_DIR, "mods-backups")
                os.makedirs(bkdir, exist_ok=True)
                stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                bk = os.path.join(bkdir, f"MenyooDX12.dll.disabled.{stamp}.bak")
                n = 1
                while os.path.exists(bk):
                    bk = os.path.join(bkdir, f"MenyooDX12.dll.disabled.{stamp}-{n}.bak")
                    n += 1
                shutil.copy2(disabled_path, bk)
            md = mods_dir()
            os.makedirs(md, exist_ok=True)
            tmp_dll = dll_path + ".tmp"
            try:
                with open(tmp_dll, "wb") as fh:
                    fh.write(dll_bytes)
                    fh.flush()
                    try:
                        os.fsync(fh.fileno())
                    except OSError:
                        pass
                os.replace(tmp_dll, dll_path)
            finally:
                try:
                    if os.path.exists(tmp_dll):
                        os.remove(tmp_dll)
                except OSError:
                    pass
            os.makedirs(stuff_dir, exist_ok=True)
            stuff_abs = os.path.abspath(stuff_dir)
            for info in infos:
                nm = info.filename
                if info.is_dir():
                    if nm.startswith("menyooStuff/"):
                        rel_d = nm[len("menyooStuff/"):].strip("/")
                        if rel_d:
                            out_dir = os.path.abspath(os.path.join(stuff_abs, *rel_d.split("/")))
                            if out_dir != stuff_abs and out_dir.startswith(stuff_abs + os.sep):
                                os.makedirs(out_dir, exist_ok=True)
                    continue
                if not nm.startswith("menyooStuff/"):
                    continue
                rel = nm[len("menyooStuff/"):]
                if not rel:
                    continue
                parts = rel.split("/")
                if any(p in ("", ".", "..") for p in parts):
                    continue
                out = os.path.abspath(os.path.join(stuff_abs, *parts))
                if not out.startswith(stuff_abs + os.sep):
                    continue
                is_core = (rel in MENYOO_CORE_FILES
                           or (rel.startswith("languages/") and rel != "languages/es-ES.json"))
                if os.path.isfile(out) and not is_core:
                    skipped += 1
                    continue
                os.makedirs(os.path.dirname(out), exist_ok=True)
                tmp_out = out + ".tmp"
                try:
                    with zf.open(info) as fin, open(tmp_out, "wb") as fout:
                        shutil.copyfileobj(fin, fout, length=1 << 20)
                    os.replace(tmp_out, out)
                finally:
                    try:
                        if os.path.exists(tmp_out):
                            os.remove(tmp_out)
                    except OSError:
                        pass
                copied += 1
            for mname, mval in MENYOO_MARKERS:
                mp = os.path.join(stuff_abs, mname)
                want = mval.encode("utf-8")
                try:
                    with open(mp, "rb") as fh:
                        cur = fh.read(256)
                except OSError:
                    cur = None
                if cur != want:
                    _write_bytes_atomic(mp, want)
            if os.path.isfile(disabled_path):
                os.remove(disabled_path)
        except _ZIP_READ_ERRORS as exc:
            if isinstance(exc, OSError):
                return {"ok": False, "error": "install_failed",
                        "message": f"No se pudo instalar Menyoo: {exc}"}
            return corrupt
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "install_failed",
                    "message": f"No se pudo instalar Menyoo: {exc}"}
    return {
        "ok": True,
        "message": "Menyoo DX12 4.3.1 instalado en mods. Cierra y vuelve a abrir VODKA para cargarlo.",
        "dll": dll_path,
        "stuff_dir": stuff_dir,
        "files_copied": copied,
        "files_skipped": skipped,
        "version": MENYOO_VERSION,
        "menyoo": menyoo_status(),
        "mods": mods_info(),
    }


def _mod_entries() -> list[dict]:
    d = mods_dir()
    out: list[dict] = []
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d), key=str.lower):
        p = os.path.join(d, name)
        if os.path.isdir(p):
            size = 0
            count = 0
            for dp, _dn, fns in os.walk(p):
                for fn in fns:
                    try:
                        size += os.path.getsize(os.path.join(dp, fn))
                        count += 1
                    except OSError:
                        pass
            out.append({"name": name, "display": name, "path": p, "kind": "folder", "enabled": None,
                        "size": size, "files": count, "toggle": False})
            continue
        low = name.lower()
        if low in MOD_SKIP_NAMES:
            continue
        try:
            size = os.path.getsize(p)
        except OSError:
            size = 0
        if low.endswith(".disabled"):
            base = name[: -len(".disabled")]
            plugin = base.lower().endswith((".asi", ".dll"))
            out.append({"name": name, "display": base, "path": p, "kind": "plugin" if plugin else "other",
                        "enabled": False, "size": size, "files": 1, "toggle": plugin})
        elif low.endswith((".asi", ".dll")):
            out.append({"name": name, "display": name, "path": p, "kind": "plugin", "enabled": True,
                        "size": size, "files": 1, "toggle": True})
        else:
            out.append({"name": name, "display": name, "path": p, "kind": "other", "enabled": True,
                        "size": size, "files": 1, "toggle": False})
    return out


def mods_info() -> dict:
    d = mods_dir()
    items = _mod_entries()
    active = sum(1 for m in items if m.get("toggle") and m.get("enabled"))
    disabled = sum(1 for m in items if m.get("toggle") and not m.get("enabled"))
    return {
        "ok": True, "dir": d, "exists": os.path.isdir(d), "mods": items,
        "active": active, "disabled": disabled, "game_running": game_running(),
        "menyoo": menyoo_status(),
    }


def toggle_mod(name: object) -> tuple[bool, str]:
    if game_running():
        return False, "Cierra VODKA antes de activar o desactivar mods."
    d = mods_dir()
    raw = name if isinstance(name, str) else ""
    clean = os.path.basename(raw)
    if not clean or clean != raw:
        return False, "Mod no valido."
    p = os.path.join(d, clean)
    if not os.path.isfile(p):
        return False, "Ese mod ya no existe."
    low = clean.lower()
    try:
        if low.endswith(".disabled"):
            target = clean[: -len(".disabled")]
            if not target.lower().endswith((".asi", ".dll")):
                return False, "Solo se pueden activar plugins .asi o .dll."
            q = os.path.join(d, target)
            if os.path.exists(q):
                return False, "Ya existe un archivo activo con ese nombre."
            os.rename(p, q)
            return True, f"{target} activado. Se carga al abrir VODKA."
        if low.endswith((".asi", ".dll")):
            q = p + ".disabled"
            if os.path.exists(q):
                return False, "Ya existe una version desactivada de ese mod."
            os.rename(p, q)
            return True, f"{clean} desactivado. VODKA ya no lo cargara."
    except OSError as exc:
        return False, f"No se pudo renombrar: {exc}"
    return False, "Ese archivo no es un plugin .asi o .dll."


def install_mod_zip(zip_path: object) -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de instalar mods."}
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src) or not src.lower().endswith(".zip"):
        return {"ok": False, "error": "Indica la ruta de un archivo .zip valido."}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo abrir el ZIP: {exc}"}
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            return {"ok": False, "error": "El ZIP esta vacio."}
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 3_000_000_000, "El ZIP es demasiado grande.")
        if err:
            return {"ok": False, "error": err}
        d = mods_dir()
        try:
            os.makedirs(d, exist_ok=True)
            written = 0
            for i, n in zip(infos, names):
                rel = n.strip("/")
                if not rel:
                    continue
                out = os.path.abspath(os.path.join(d, *rel.split("/")))
                if not out.startswith(d + os.sep):
                    return {"ok": False, "error": "El ZIP contiene rutas no seguras."}
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with zf.open(i) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
                written += 1
        except _ZIP_READ_ERRORS as exc:
            return {"ok": False, "error": f"No se pudo instalar: {exc}"}
    plugins = [n.strip("/") for n in names if n.lower().endswith((".asi", ".dll")) and "/" not in n.strip("/")]
    msg = f"{written} archivos instalados en la carpeta de mods."
    if plugins:
        msg += f" Plugins: {', '.join(plugins[:4])}."
    elif any(n.lower().endswith((".asi", ".dll")) for n in names):
        msg += " Los plugins vienen en subcarpetas: comprueba que VODKA los cargue."
    msg += " Se aplican al abrir VODKA."
    entry = {"ok": True, "mode": "zip", "message": msg, "files": written, "plugins": plugins}
    entry.update(mods_info())
    return entry


MOD_INSTALL_MAX_FILES = 50_000
MOD_INSTALL_MAX_BYTES = 3_000_000_000
_MOD_BAD_CHARS = set('<>:"/\\|?*')
_MOD_RESERVED_RE = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$", re.I)


def _safe_mod_relpath(name: object) -> str:
    """Ruta relativa segura con '/' o '' si el nombre no vale para Windows."""
    raw = str(name or "").replace("\\", "/")
    parts: list[str] = []
    for part in raw.split("/"):
        if part in ("", "."):
            continue
        if part == ".." or any(ch in _MOD_BAD_CHARS or ord(ch) < 32 for ch in part):
            return ""
        if part.endswith((" ", ".")) or part.startswith(" "):
            return ""
        if _MOD_RESERVED_RE.match(part):
            return ""
        parts.append(part)
    return "/".join(parts)


def _is_reparse_or_link(path: str) -> bool:
    try:
        if os.path.islink(path):
            return True
    except OSError:
        return True
    try:
        isj = getattr(os.path, "isjunction", None)
        if isj is not None and isj(path):
            return True
    except OSError:
        return True
    try:
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            return True
    except OSError:
        return True
    return False


def _path_within(child: str, parent: str) -> bool:
    """True si child es parent o queda dentro de parent (case-insensitive en Windows)."""
    try:
        c = os.path.normcase(os.path.abspath(child))
        p = os.path.normcase(os.path.abspath(parent))
        if os.path.commonpath([c, p]) == p:
            return True
    except ValueError:
        pass
    try:
        c = os.path.normcase(os.path.realpath(child))
        p = os.path.normcase(os.path.realpath(parent))
        return os.path.commonpath([c, p]) == p
    except ValueError:
        return False


def _install_mod_file(src: str) -> dict:
    if _is_reparse_or_link(src):
        return {"ok": False, "error": "No se permiten enlaces simbólicos como mod."}
    base = os.path.basename(src)
    safe = _safe_mod_relpath(base)
    if not safe or "/" in safe or safe != base:
        return {"ok": False, "error": "El nombre del archivo no es válido para instalar como mod."}
    root = os.path.abspath(mods_dir())
    dest = os.path.abspath(os.path.join(root, safe))
    if not _path_within(dest, root) or os.path.normcase(dest) == os.path.normcase(root):
        return {"ok": False, "error": "Ruta de destino no segura."}
    if os.path.isdir(dest):
        return {"ok": False, "error": f"Ya existe una carpeta con el nombre {safe} en la carpeta de mods."}
    if os.path.lexists(dest) and _is_reparse_or_link(dest):
        return {"ok": False, "error": f"El destino {safe} es un enlace simbólico."}
    try:
        os.makedirs(root, exist_ok=True)
        shutil.copyfile(src, dest)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo instalar el mod: {exc}"}
    low = safe.lower()
    plugins = [safe] if low.endswith((".asi", ".dll")) else []
    msg = f"{safe} instalado en la carpeta de mods."
    if plugins:
        msg += " Se aplica al abrir VODKA."
    entry = {"ok": True, "mode": "file", "message": msg, "files": 1, "plugins": plugins}
    entry.update(mods_info())
    return entry


def _install_mod_folder(src: str) -> dict:
    src_abs = os.path.abspath(src)
    if _is_reparse_or_link(src_abs):
        return {"ok": False, "error": "No se permiten enlaces simbólicos como origen del mod."}
    root = os.path.abspath(mods_dir())
    if _path_within(src_abs, root):
        return {"ok": False, "error": "La carpeta de origen no puede estar dentro de la carpeta de mods."}
    if _path_within(root, src_abs):
        return {"ok": False, "error": "La carpeta de origen no puede contener la carpeta de mods."}
    entries: list[tuple[str, str, int]] = []
    total = 0
    try:
        stack: list[tuple[str, str]] = [(src_abs, "")]
        while stack:
            cur_abs, rel_dir = stack.pop()
            try:
                names = sorted(os.listdir(cur_abs), key=str.lower)
            except OSError as exc:
                return {"ok": False, "error": f"No se pudo leer la carpeta de origen: {exc}"}
            subdirs: list[tuple[str, str]] = []
            for name in names:
                p = os.path.join(cur_abs, name)
                rel = f"{rel_dir}/{name}" if rel_dir else name
                if _is_reparse_or_link(p):
                    return {"ok": False,
                            "error": f"La carpeta contiene enlaces simbólicos o accesos no permitidos: {rel}"}
                try:
                    st = os.stat(p)
                except OSError as exc:
                    return {"ok": False, "error": f"No se pudo leer {rel}: {exc}"}
                if stat.S_ISDIR(st.st_mode):
                    subdirs.append((p, rel))
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue
                safe = _safe_mod_relpath(rel)
                if not safe or safe != rel:
                    return {"ok": False,
                            "error": f"La carpeta contiene un nombre de archivo no seguro: {name}"}
                size = int(st.st_size)
                entries.append((p, safe, size))
                total += size
                if len(entries) > MOD_INSTALL_MAX_FILES:
                    return {"ok": False,
                            "error": f"La carpeta supera el máximo de {MOD_INSTALL_MAX_FILES} archivos."}
                if total > MOD_INSTALL_MAX_BYTES:
                    return {"ok": False, "error": "La carpeta supera el tamaño máximo de 3 GB."}
            for sub in reversed(subdirs):
                stack.append(sub)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo leer la carpeta de origen: {exc}"}
    if not entries:
        return {"ok": False, "error": "La carpeta está vacía o no contiene archivos."}
    written = 0
    try:
        os.makedirs(root, exist_ok=True)
        for sp, rel, _sz in entries:
            out = os.path.abspath(os.path.join(root, *rel.split("/")))
            if not _path_within(out, root) or os.path.normcase(out) == os.path.normcase(root):
                return {"ok": False, "error": "Ruta no segura en la carpeta."}
            if os.path.isdir(out):
                return {"ok": False,
                        "error": f"Ya existe una carpeta llamada '{os.path.basename(out)}' en la carpeta de mods."}
            if os.path.lexists(out) and _is_reparse_or_link(out):
                return {"ok": False, "error": f"El destino '{rel}' es un enlace simbólico."}
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(sp, out)
            written += 1
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo instalar la carpeta: {exc}"}
    rels = [rel for _sp, rel, _sz in entries]
    plugins = [rel for rel in rels if rel.lower().endswith((".asi", ".dll")) and "/" not in rel]
    msg = f"{written} archivos instalados en la carpeta de mods."
    if plugins:
        msg += f" Plugins: {', '.join(plugins[:4])}."
    elif any(rel.lower().endswith((".asi", ".dll")) for rel in rels):
        msg += " Los plugins vienen en subcarpetas: comprueba que VODKA los cargue."
    msg += " Se aplican al abrir VODKA."
    entry = {"ok": True, "mode": "folder", "message": msg, "files": written, "plugins": plugins}
    entry.update(mods_info())
    return entry


def install_mod_source(path: object) -> dict:
    """Instala un mod desde ZIP, archivo suelto (.asi/.dll/.ini/.lua...) o carpeta."""
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de instalar mods."}
    src = _clean_dir(path)
    if not src or "\x00" in src:
        return {"ok": False, "error": "Indica la ruta de un archivo o carpeta de mod válida."}
    if not os.path.exists(src):
        if src.lower().endswith(".zip"):
            return {"ok": False, "error": "Indica la ruta de un archivo .zip valido."}
        return {"ok": False, "error": "La ruta indicada no existe."}
    if os.path.isfile(src):
        if src.lower().endswith(".zip"):
            return install_mod_zip(src)
        return _install_mod_file(src)
    if os.path.isdir(src):
        return _install_mod_folder(src)
    return {"ok": False, "error": "Tipo de ruta no compatible: elige un archivo o una carpeta."}


def delete_mod(name: object) -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de borrar mods."}
    d = mods_dir()
    raw = name if isinstance(name, str) else ""
    clean = os.path.basename(raw)
    if not clean or clean != raw or clean in (".", ".."):
        return {"ok": False, "error": "Mod no valido."}
    p = os.path.join(d, clean)
    if not os.path.exists(p):
        return {"ok": False, "error": "Ese mod ya no existe."}
    try:
        bkdir = os.path.join(DATA_DIR, "mods-backups")
        os.makedirs(bkdir, exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = os.path.join(bkdir, f"{clean}.{stamp}.zip")
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
            if os.path.isdir(p):
                _zip_folder(zf, p, clean)
            else:
                zf.write(p, clean)
        if os.path.isdir(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo borrar: {exc}"}
    return {"ok": True, "message": f"{clean} borrado. Copia guardada en {dest}", "backup": dest, **mods_info()}


# ----------------------------------------------------------------------------- VODKA incluido (instalacion todo de una)
def _cmd_percent(value: str) -> str:
    """Escapa % literales en valores de set "..." de un .cmd (cmd expande %VAR%)."""
    return value.replace("%", "%%")


def _launcher_text(console: str, base: str, game: str) -> str:
    c = str(console if console is not None and str(console).strip() else "x").strip().lower()
    if c not in ("x", "s"):
        raise ValueError("Perfil de consola no válido.")
    is_x = c == "x"
    budget = 2600 if is_x else 3200
    profile = "series-x" if is_x else "series-s"
    b = _cmd_percent(base)
    g = _cmd_percent(game)
    lines = [
        "@echo off",
        "setlocal",
        f'set "BASE={b}"',
        f'set "LARP_GAME_DIR={g}"',
        'set "LARP_DATA_DIR=%LOCALAPPDATA%\\larp\\data"',
        'set "LARP_CACHE_DIR=%LOCALAPPDATA%\\larp\\cache"',
        'set "LARP_DLSS_PATH=%BASE%\\dlss"',
        'set "LARP_STREAMLINE_DIR=%BASE%\\streamline"',
        'set "LARP_MFG_UNLOCKER=%BASE%\\mfg\\MFGUnlocker.dll"',
        'set "LARP_FSR_PATH=%BASE%\\fsr"',
        'set "LARP_RESOLUTION=1920x1080"',
        'set "LARP_FRAME_RATE=60"',
        "rem sin compactacion constante de texturas (tirones)",
        'set "LARP_COMPACT_TEXTURES=0"',
        "rem tope de texturas de zonas ya no cargadas en VRAM (64 MB)",
        'set "LARP_KEPT_MIPS_MB=64"',
        "rem arreglos oficiales 0.7.7 para build 1.0.2.1: clima dinamico y lluvia",
        'set "LARP_WEATHER_FIX=1"',
        'set "LARP_RAIN_FIX=1"',
        "rem log de la ultima sesion",
        'set "LARP_LOG_FILE=%BASE%\\vodka-ultima-sesion.log"',
        "rem el tema del overlay (Bease claro u oscuro) lo pone Bease al lanzar",
        'cd /d "%BASE%"',
        f'wscript.exe //nologo //B "%~dp0{HIDDEN_LAUNCHER}" "%BASE%\\vodka.exe" run "%LARP_GAME_DIR%\\{GAME_EXE}" --execute --console {profile} --stream-budget {budget}',
        "endlocal",
    ]
    return "\r\n".join(lines) + "\r\n"


def _hidden_launcher_vbs() -> str:
    lines = [
        "Option Explicit",
        "Dim sh, fso, exe, args, i, a",
        "If WScript.Arguments.Count = 0 Then WScript.Quit 2",
        'Set sh = CreateObject("WScript.Shell")',
        'Set fso = CreateObject("Scripting.FileSystemObject")',
        "sh.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)",
        "exe = WScript.Arguments(0)",
        'args = ""',
        "For i = 1 To WScript.Arguments.Count - 1",
        "  a = WScript.Arguments(i)",
        '  If i > 1 Then args = args & " "',
        '  args = args & """" & a & """"',
        "Next",
        'sh.Run """" & exe & """ " & args, 0, False',
    ]
    return "\r\n".join(lines) + "\r\n"


def _encode_cmd_text(text: str) -> bytes:
    """Codifica .cmd en la pagina OEM que usa cmd.exe al leer lotes (strict)."""
    try:
        cp = f"cp{int(ctypes.windll.kernel32.GetOEMCP())}"
        return text.encode(cp, "strict")
    except (UnicodeEncodeError, LookupError, OSError, AttributeError, ValueError) as exc:
        raise ValueError(
            "La ruta contiene caracteres que no se pueden representar en la codificación OEM de cmd.exe: "
            f"{exc}"
        ) from exc


def _encode_vbs_text(text: str) -> bytes:
    """Codifica .vbs en la pagina ANSI del sistema (mbcs) que usa WSH (strict)."""
    try:
        return text.encode("mbcs", "strict")
    except (UnicodeEncodeError, LookupError) as exc:
        raise ValueError(
            "La ruta contiene caracteres que no se pueden representar en la codificación ANSI de Windows: "
            f"{exc}"
        ) from exc


def _check_launcher_paths(base: str, game: str) -> str:
    if "%" in base or "%" in game:
        return (
            "Las rutas con '%' no son compatibles con el lanzador oculto de VBScript "
            "(WshShell.Run expande variables de entorno). Usa carpetas sin '%'."
        )
    return ""


def vodka_install_status() -> dict:
    info = vodka_payload_info()
    base = base_dir()
    return {
        "ok": True, "payload": info, "target": base, "installed_version": vodka_version(),
        "game_running": game_running(), "game_dir": game_dir(),
        "launchers": {
            **{k: os.path.isfile(p) for k, p in cmd_paths().items()},
            "vbs": os.path.isfile(os.path.join(base, HIDDEN_LAUNCHER)),
        },
    }


def install_vodka(dest: object = None) -> tuple[bool, str, dict]:
    if game_running():
        return False, "Cierra VODKA antes de instalar.", vodka_install_status()
    if dest is not None and not isinstance(dest, str):
        return False, "Destino no válido.", vodka_install_status()
    payload = VODKA_PAYLOAD_DIR
    if not os.path.isfile(os.path.join(payload, "vodka.exe")):
        return False, "Bease no incluye los archivos de VODKA (falta la carpeta vodka).", vodka_install_status()
    raw = _clean_dir(dest) or base_dir()
    dest = os.path.abspath(raw)
    game = game_dir()
    err = _check_launcher_paths(dest, game)
    if err:
        return False, err, vodka_install_status()
    try:
        launcher_bytes = {
            HIDDEN_LAUNCHER: _encode_vbs_text(_hidden_launcher_vbs()),
            LAUNCHER_X: _encode_cmd_text(_launcher_text("x", dest, game)),
            LAUNCHER_S: _encode_cmd_text(_launcher_text("s", dest, game)),
        }
    except ValueError as exc:
        return False, f"No se pudieron generar los lanzadores: {exc}", vodka_install_status()
    try:
        os.makedirs(dest, exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        for rel in ("vodka.exe", "vodka-launcher.exe"):
            src = os.path.join(payload, rel)
            tgt = os.path.join(dest, rel)
            if os.path.isfile(src) and os.path.isfile(tgt):
                try:
                    shutil.copy2(tgt, _unique_path(f"{tgt}.bak-bease-{stamp}"))
                except OSError:
                    pass
        for dp, _dns, fns in os.walk(payload):
            rel_dir = os.path.relpath(dp, payload)
            target_dir = dest if rel_dir == "." else os.path.join(dest, rel_dir)
            os.makedirs(target_dir, exist_ok=True)
            for fn in fns:
                if rel_dir == "." and fn in ("version.json", LAUNCHER_X, LAUNCHER_S, HIDDEN_LAUNCHER):
                    continue
                if fn.lower().startswith("vodka.exe.bak") or fn.lower().endswith((".cmd", ".bat")) and rel_dir == ".":
                    continue
                shutil.copy2(os.path.join(dp, fn), os.path.join(target_dir, fn))
        # Lanzadores: primero el .vbs (los .cmd lo invocan) y luego los .cmd, con
        # rollback de lo ya escrito si algo falla.
        order = (HIDDEN_LAUNCHER, LAUNCHER_X, LAUNCHER_S)
        old_bytes: dict[str, bytes | None] = {}
        for name in order:
            target = os.path.join(dest, name)
            if os.path.isdir(target):
                raise IsADirectoryError(f"'{target}' es un directorio; no se puede escribir el lanzador")
            old_bytes[name] = open(target, "rb").read() if os.path.isfile(target) else None
        written: list[str] = []
        try:
            for name in order:
                _write_bytes_atomic(os.path.join(dest, name), launcher_bytes[name])
                written.append(name)
        except Exception:
            for name in reversed(written):
                target = os.path.join(dest, name)
                prev = old_bytes[name]
                try:
                    if prev is None:
                        if os.path.isfile(target):
                            os.remove(target)
                    else:
                        _write_bytes_atomic(target, prev)
                except OSError:
                    pass
            raise
        info = vodka_payload_info()
        version = str(info.get("version") or "0.7.7")
        _write_json(os.path.join(dest, ".bease-vodka.json"), {
            "version": version, "installed_at": _dt.datetime.now().isoformat(timespec="seconds"), "source": "Bease",
        })
        set_vodka_dir(dest)
        return True, f"VODKA {version} instalado en {dest} con sus dos lanzadores.", vodka_install_status()
    except Exception as exc:  # noqa: BLE001
        return False, f"No se pudo instalar VODKA: {exc}", vodka_install_status()


# ----------------------------------------------------------------------------- actualizaciones (Bease y VODKA)
UPDATES_DIR = os.path.join(DATA_DIR, "updates")


def _manifest_raw() -> tuple[dict | None, str]:
    url = read_update_config().get("manifest_url", "")
    if not url:
        return None, "No hay manifiesto configurado."
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + read_version(), "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(512_000).decode("utf-8", errors="replace")
        data = json.loads(raw)
        if not isinstance(data, dict) or "version" not in data:
            return None, "El manifiesto no contiene 'version'."
        return data, ""
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _download_zip(url: str, name: str) -> tuple[bool, str, str]:
    if not re.match(r"^https?://", url or "", re.I):
        return False, "", "URL de descarga no valida."
    try:
        os.makedirs(UPDATES_DIR, exist_ok=True)
    except OSError as exc:
        return False, "", f"No se pudo crear la carpeta de descargas: {exc}"
    dest = os.path.join(UPDATES_DIR, os.path.basename(name))
    part = dest + ".part"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + read_version()})
        with urllib.request.urlopen(req, timeout=180) as resp, open(part, "wb") as fh:
            total = 0
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                total += len(chunk)
                if total > 2_500_000_000:
                    raise ValueError("archivo demasiado grande")
                fh.write(chunk)
        os.replace(part, dest)
        return True, dest, ""
    except Exception as exc:  # noqa: BLE001
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        return False, "", f"No se pudo descargar: {exc}"


def update_download(target: object, url: object = None) -> dict:
    target = str(target or "bease").lower()
    dl = str(url or "").strip()
    manifest = None
    if not dl:
        manifest, err = _manifest_raw()
        if manifest is None:
            return {"ok": False, "error": err or "No se pudo leer el manifiesto."}
        if target == "vodka":
            v = manifest.get("vodka") if isinstance(manifest.get("vodka"), dict) else {}
            dl = str(v.get("download_url") or "")
        else:
            dl = str(manifest.get("download_url") or "")
    if not dl:
        return {"ok": False, "error": "El manifiesto no tiene enlace de descarga para " + ("VODKA." if target == "vodka" else "Bease.")}
    name = os.path.basename(urlparse(dl).path) or f"{target}-update.zip"
    if not name.lower().endswith(".zip"):
        name += ".zip"
    ok, path, err = _download_zip(dl, name)
    if not ok:
        return {"ok": False, "error": err}
    try:
        size = os.path.getsize(path)
    except OSError:
        size = 0
    return {"ok": True, "path": path, "name": name, "size": size, "target": target}


def apply_vodka_update(zip_path: object) -> dict:
    if game_running():
        return {"ok": False, "error": "Cierra VODKA antes de actualizar."}
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src):
        return {"ok": False, "error": "Indica la ruta del ZIP de VODKA."}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo abrir el ZIP: {exc}"}
    base = base_dir()
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        # Tope razonable para una actualizacion de VODKA: 4 GB declarados y reales.
        err = _zip_validate(zf, infos, 4_000_000_000, "El ZIP de VODKA es demasiado grande.")
        if err:
            return {"ok": False, "error": err}
        prefix = ""
        if "vodka.exe" not in names:
            roots = {n.split("/", 1)[0] for n in names if "/" in n}
            if len(roots) == 1:
                cand = next(iter(roots)) + "/"
                if cand + "vodka.exe" in names:
                    prefix = cand
        if prefix + "vodka.exe" not in names:
            return {"ok": False, "error": "Ese ZIP no contiene vodka.exe."}
        skip_roots = {"mods", "webview", "menyooStuff", "scripts", "shader-replace-backup"}
        skip_files = {"settings.ini", "launcher-config.json", ".bease-vodka.json"}
        new_version = None
        if prefix + "version.json" in names:
            try:
                v = json.loads(zf.read(prefix + "version.json").decode("utf-8", errors="replace"))
                if isinstance(v, dict) and v.get("version"):
                    new_version = str(v["version"]).strip()
            except Exception:  # noqa: BLE001
                pass
        try:
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            exe = os.path.join(base, "vodka.exe")
            if os.path.isfile(exe):
                shutil.copy2(exe, _unique_path(f"{exe}.bak-bease-{stamp}"))
            count = 0
            for i, n in zip(infos, names):
                rel = n[len(prefix):]
                if not rel:
                    continue
                top = rel.split("/", 1)[0].lower()
                low = rel.lower()
                if top in skip_roots or low in skip_files or low.endswith((".cmd", ".bat", ".disabled")):
                    continue
                out = os.path.abspath(os.path.join(base, *rel.split("/")))
                if not out.startswith(base + os.sep):
                    continue
                os.makedirs(os.path.dirname(out), exist_ok=True)
                tmp = f"{out}.bease-tmp-{os.getpid()}-{threading.get_ident()}"
                try:
                    with zf.open(i) as fin, open(tmp, "wb") as fout:
                        shutil.copyfileobj(fin, fout)
                    os.replace(tmp, out)
                finally:
                    try:
                        if os.path.exists(tmp):
                            os.remove(tmp)
                    except OSError:
                        pass
                count += 1
        except _ZIP_READ_ERRORS as exc:
            return {"ok": False, "error": f"No se pudo actualizar VODKA: {exc}"}
    if not new_version:
        new_version = vodka_version()
    try:
        _write_json(os.path.join(base, ".bease-vodka.json"), {
            "version": new_version, "installed_at": _dt.datetime.now().isoformat(timespec="seconds"), "source": "Bease update",
        })
    except OSError:
        pass
    return {"ok": True, "message": f"VODKA actualizado a {new_version} ({count} archivos). Se conservan tus mods y ajustes.", "version": new_version, "files": count}


def apply_bease_update(zip_path: object) -> dict:
    """Prepara la actualizacion de Bease: extrae el ZIP y lanza un script que
    sustituye los archivos en cuanto se cierre Bease y lo vuelve a abrir."""
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src):
        return {"ok": False, "error": "Indica la ruta del ZIP de Bease."}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"No se pudo abrir el ZIP: {exc}"}
    stage = os.path.join(DATA_DIR, "update", "staging")
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 6_000_000_000, "El ZIP es demasiado grande.")
        if err:
            return {"ok": False, "error": err}
        prefix = ""
        if "Bease.py" not in names:
            roots = {n.split("/", 1)[0] for n in names if "/" in n}
            if len(roots) == 1:
                cand = next(iter(roots)) + "/"
                if cand + "Bease.py" in names:
                    prefix = cand
        if prefix + "Bease.py" not in names or prefix + "bease_server.py" not in names:
            return {"ok": False, "error": "Ese ZIP no parece una version de Bease (falta Bease.py)."}
        try:
            if os.path.isdir(stage):
                shutil.rmtree(stage, ignore_errors=True)
            os.makedirs(stage, exist_ok=True)
            for i, n in zip(infos, names):
                rel = n[len(prefix):].strip("/")
                if not rel:
                    continue
                out = os.path.abspath(os.path.join(stage, *rel.split("/")))
                if not (out == stage or out.startswith(stage + os.sep)):
                    continue
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with zf.open(i) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
        except _ZIP_READ_ERRORS as exc:
            shutil.rmtree(stage, ignore_errors=True)
            return {"ok": False, "error": f"No se pudo extraer la actualizacion: {exc}"}
    try:
        new_version = open(os.path.join(stage, "VERSION"), "r", encoding="utf-8").read().strip()
    except OSError:
        new_version = "?"
    script = os.path.join(DATA_DIR, "update", "aplicar-actualizacion.cmd")
    pid = os.getpid()
    lines = [
        "@echo off",
        "setlocal",
        f'set "STAGE={stage}"',
        f'set "DEST={APP_DIR}"',
        f"title Bease - actualizando a {new_version}",
        f"echo Actualizando Bease a {new_version}... No cierres esta ventana.",
        ":wait",
        f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul',
        "if not errorlevel 1 (",
        "  timeout /t 1 /nobreak >nul",
        "  goto wait",
        ")",
        'robocopy "%STAGE%" "%DEST%" /E /R:2 /W:1 >nul',
        "if errorlevel 8 (",
        "  echo No se pudo copiar la actualizacion. Abre Bease a mano.",
        "  pause",
        "  exit /b 1",
        ")",
        'start "" "%DEST%\\Abrir Bease.cmd"',
        "exit /b 0",
    ]
    try:
        with open(script, "w", encoding="utf-8", newline="\r\n") as fh:
            fh.write("\n".join(lines) + "\n")
        subprocess.Popen(["cmd.exe", "/c", script], cwd=os.path.dirname(script),
                         creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo lanzar la actualizacion: {exc}"}
    return {"ok": True, "message": f"Bease se actualizara a {new_version} y se reiniciara en unos segundos.", "version": new_version}


# ----------------------------------------------------------------------------- http
_MIME = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json; charset=utf-8",
    ".woff2": "font/woff2", ".mp3": "audio/mpeg", ".wav": "audio/wav",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "Bease/0.3.7"

    def log_message(self, fmt, *args):  # silencio
        return

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8", extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _json(self, code: int, obj: dict):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > 2_000_000:
            return {}
        try:
            data = json.loads(self.rfile.read(n).decode("utf-8"), parse_constant=_reject_json_constant)
            return data if isinstance(data, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def _csrf_ok(self) -> tuple[bool, int, str]:
        """Host loopback + mismo Origin/Referer + Content-Type JSON en todo POST."""
        try:
            port = int(self.server.server_address[1])
        except (AttributeError, IndexError, TypeError, ValueError):
            return False, 403, "Servidor no válido."
        host = (self.headers.get("Host") or "").strip()
        hostname = ""
        host_port: int | None = None
        if host.startswith("["):
            end = host.find("]")
            if end != -1:
                hostname = host[1:end].lower()
                rest = host[end + 1:]
                if rest.startswith(":") and rest[1:].isdigit():
                    host_port = int(rest[1:])
        elif ":" in host:
            h, p = host.rsplit(":", 1)
            hostname = h.lower()
            if p.isdigit():
                host_port = int(p)
        elif host:
            hostname = host.lower()
        if hostname not in ("127.0.0.1", "localhost", "::1") or host_port != port:
            return False, 403, "Host no permitido."

        def same_origin(value: str) -> bool:
            try:
                u = urlparse(value.strip())
            except ValueError:
                return False
            if u.scheme != "http" or u.username or u.password:
                return False
            if (u.hostname or "").lower() not in ("127.0.0.1", "localhost", "::1"):
                return False
            try:
                return u.port == port
            except ValueError:
                return False

        origin = self.headers.get("Origin")
        if origin is not None and (not origin.strip() or not same_origin(origin)):
            return False, 403, "Origen no permitido."
        referer = self.headers.get("Referer")
        if referer is not None and (not referer.strip() or not same_origin(referer)):
            return False, 403, "Origen no permitido."
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ctype != "application/json":
            return False, 415, "Content-Type debe ser application/json."
        return True, 200, ""

    def _shutdown(self):
        SHUTDOWN_FLAG.set()
        if _online is not None:
            try:
                _online.shutdown()
            except Exception:  # noqa: BLE001
                pass
        win = WINDOW
        if win is not None:
            try:
                win.destroy()
            except Exception:  # noqa: BLE001
                pass

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path.startswith("/api/online/"):
                code, obj = online_dispatch("GET", path)
                self._json(code, obj)
                return
            if path.startswith("/api/modwebs/"):
                code, obj = modwebs_dispatch("GET", path, parse_qs(urlparse(self.path).query), {})
                self._json(code, obj)
                return
            if path == "/api/state":
                self._json(200, state())
                return
            if path == "/api/backups":
                self._json(200, {"ok": True, "backups": list_backups()})
                return
            if path == "/api/updates":
                self._json(200, {"ok": True, "version": read_version(), "changelog": read_local_changelog(), "config": read_update_config()})
                return
            if path == "/api/catalog":
                self._json(200, {"ok": True, "settings": CATALOG, "allowed": ALLOWED})
                return
            if path == "/api/prefs":
                self._json(200, {"ok": True, "prefs": read_prefs(), "defaults": DEFAULT_PREFS})
                return
            if path == "/api/config/migrate/sources":
                self._json(200, {"ok": True, "sources": _migrate_sources_data()})
                return
            if path == "/api/settings/raw":
                res = read_raw_settings()
                self._json(200 if res.get("ok") else 404, res)
                return
            if path == "/api/config":
                self._json(200, {"ok": True, **config_info()})
                return
            if path == "/api/feedback":
                self._json(200, feedback_prompt())
                return
            if path == "/api/setup":
                self._json(200, {"ok": True, **config_info()})
                return
            if path == "/api/detect":
                _qs = parse_qs(urlparse(self.path).query)
                _force = str((_qs.get("force") or [""])[0]).lower() in ("1", "true", "yes")
                self._json(200, hardware_report(force=_force))
                return
            if path == "/api/presets":
                self._json(200, {"ok": True, "presets": preset_list()})
                return
            if path == "/api/saves":
                self._json(200, saves_info())
                return
            if path == "/api/mods":
                self._json(200, mods_info())
                return
            if path == "/api/vodka/status":
                self._json(200, vodka_install_status())
                return
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"ok": False, "error": str(exc)})
            return
        # static
        try:
            decoded = unquote(path, encoding="utf-8", errors="strict")
        except UnicodeDecodeError:
            self._send(400, b"bad path", "text/plain")
            return
        rel = "index.html" if decoded in ("/", "") else decoded.lstrip("/")
        segs = rel.split("/")
        if (
            not decoded.startswith("/")
            or "\x00" in decoded
            or "\\" in decoded
            or any(seg == ".." for seg in segs)
            or (segs and ":" in segs[0])
            or os.path.isabs(rel)
        ):
            self._send(400, b"bad path", "text/plain")
            return
        web_root = os.path.realpath(WEB_DIR)
        full = os.path.realpath(os.path.join(web_root, *segs))
        try:
            inside = os.path.commonpath([web_root, full]) == web_root and full != web_root
        except ValueError:
            inside = False
        if not inside:
            self._send(400, b"bad path", "text/plain")
            return
        if not os.path.isfile(full):
            self._send(404, b"not found", "text/plain")
            return
        ctype = _MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        try:
            with open(full, "rb") as fh:
                self._send(200, fh.read(), ctype)
        except OSError:
            self._send(500, b"error", "text/plain")

    def do_POST(self):  # noqa: N802
        ok, code, error = self._csrf_ok()
        if not ok:
            self._json(code, {"ok": False, "error": error})
            return
        path = urlparse(self.path).path
        data = self._body()
        try:
            if path.startswith("/api/online/"):
                code, obj = online_dispatch("POST", path, data)
                self._json(code, obj)
                return
            if path.startswith("/api/modwebs/"):
                code, obj = modwebs_dispatch("POST", path, {}, data)
                self._json(code, obj)
                return
            if path == "/api/launch":
                ok, msg = launch_game(data.get("console", "x"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "game_running": game_running()})
            elif path == "/api/stop":
                ok, msg = stop_game()
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "game_running": game_running()})
            elif path == "/api/settings":
                ok, msg, changed = save_settings(data.get("changes"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "changed": changed, "settings": read_settings()})
            elif path == "/api/settings/raw":
                res = save_raw_settings(data.get("text"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/stream_budget":
                ok, msg = set_stream_budget(data.get("value"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "stream_budget": read_stream_budget()})
            elif path == "/api/restore":
                ok, msg = restore_backup(data.get("name", ""))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "settings": read_settings()})
            elif path == "/api/prefs":
                ok, res = save_prefs(data.get("changes") if "changes" in data else data)
                if ok:
                    self._json(200, {"ok": True, "prefs": res})
                else:
                    self._json(400, {"ok": False, "error": res})
            elif path == "/api/update/config":
                raw_url = data.get("manifest_url")
                url = raw_url.strip() if isinstance(raw_url, str) else ""
                if not isinstance(raw_url, str) or not re.match(r"^https?://\S+$", url, re.I):
                    self._json(400, {"ok": False, "error": "Falta manifest_url o no es una URL http(s) válida."})
                else:
                    cfg = read_update_config()
                    cfg["manifest_url"] = url
                    write_update_config(cfg)
                    self._json(200, {"ok": True, "config": cfg})
            elif path == "/api/export_logs":
                res = export_logs()
                self._json(200 if res.get("ok") else 500, res)
            elif path == "/api/config/export":
                res = export_config()
                self._json(200 if res.get("ok") else 500, res)
            elif path == "/api/config/migrate/scan":
                res = scan_config_folder(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/config/migrate":
                code, res = migrate_config(data)
                self._json(code, res)
            elif path == "/api/open_exports":
                ok = open_export_location(data.get("path"))
                self._json(200 if ok else 400, {"ok": ok})
            elif path == "/api/update/check":
                res = check_update(data.get("manifest_url"), save_manifest=True)
                self._json(200 if res.get("ok") else 400, res)
            elif path in ("/api/config", "/api/setup"):
                ok, msg, info = set_paths(data)
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **info})
            elif path == "/api/preset/apply":
                ok, msg = apply_preset(data.get("preset"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "presets": preset_list(), "settings": read_settings()})
            elif path == "/api/saves/export":
                res = export_saves()
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/saves/import":
                res = import_saves(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/saves/open":
                ok = open_in_explorer(saves_dir())
                self._json(200, {"ok": ok, "message": "" if ok else "La carpeta de partidas no existe todavia.", "dir": saves_dir()})
            elif path == "/api/mods/toggle":
                ok, msg = toggle_mod(data.get("name"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **mods_info()})
            elif path == "/api/mods/install":
                res = install_mod_source(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/mods/menyoo/install":
                res = install_menyoo()
                if res.get("ok"):
                    _code = 200
                elif res.get("error") == "game_running":
                    _code = 409
                elif res.get("error") in ("payload_missing", "payload_corrupt"):
                    _code = 400
                else:
                    _code = 500
                self._json(_code, res)
            elif path == "/api/mods/delete":
                res = delete_mod(data.get("name"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/mods/open":
                try:
                    os.makedirs(mods_dir(), exist_ok=True)
                except OSError:
                    pass
                ok = open_in_explorer(mods_dir())
                self._json(200, {"ok": ok, "message": "" if ok else "No se pudo abrir la carpeta de mods.", "dir": mods_dir()})
            elif path == "/api/vodka/install":
                ok, msg, st = install_vodka(data.get("dest"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **st})
            elif path == "/api/update/download":
                res = update_download(data.get("target"), data.get("url"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/vodka/apply_update":
                res = apply_vodka_update(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/update/apply_bease":
                res = apply_bease_update(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/feedback":
                res = submit_feedback(data.get("vote"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/ping":
                self._json(200, {"ok": True})
            elif path == "/api/shutdown":
                self._json(200, {"ok": True})
                threading.Thread(target=self._shutdown, daemon=True).start()
            else:
                self._json(404, {"ok": False, "error": "not found"})
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"ok": False, "error": str(exc)})
