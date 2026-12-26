"""Bease - backend local (solo stdlib). Gestiona VODKA/Tequila/LARP u otros lanzadores sin tocar sus ejecutables.

v0.3.7: asistente inicial (carpetas, tema, fuentes, sonidos, partidas), mods,
partidas (importar/exportar), deteccion del PC con rendimiento estimado,
presets recomendados Series X/S, instalador de VODKA 0.8.1 incluido,
compatibilidad AMD experimental y actualizaciones de Bease y VODKA.
"""
from __future__ import annotations

import struct
import colorsys
import bease_americasm
import ctypes
import datetime as _dt
import functools
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(APP_DIR, "web")
VODKA_PAYLOAD_DIR = os.path.join(APP_DIR, "vodka-incluido")
if not os.path.isdir(VODKA_PAYLOAD_DIR):
    VODKA_PAYLOAD_DIR = os.path.join(APP_DIR, "vodka")
MENYOO_DIR = os.path.join(APP_DIR, "menyoo")
MENYOO_MANIFEST = os.path.join(MENYOO_DIR, "manifest.json")


def _menyoo_bundle(path: str) -> tuple:
    """Version y paquete que trae esta instalacion: actualizar Bease no cambia los binarios de Menyoo."""
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
        version, payload = str(data["version"]), str(data["payload"])
        if re.fullmatch(r"\d+(\.\d+)+", version) and re.fullmatch(r"menyoo-[\d.]+-mods\.zip", payload):
            return version, payload
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return "4.3.2", "menyoo-4.3.2-mods.zip"


MENYOO_VERSION, _MENYOO_ZIP = _menyoo_bundle(MENYOO_MANIFEST)
MENYOO_PAYLOAD = os.path.join(MENYOO_DIR, _MENYOO_ZIP)
MENYOO_DLL = "MenyooDX12.dll"

# Carpeta de VODKA: variable de entorno > config guardada > rutas habituales
DEFAULT_BASE = r"C:\VODKA"
LAUNCHER_X = "Abrir VODKA (Series X).cmd"
LAUNCHER_S = "Abrir VODKA.cmd"
HIDDEN_LAUNCHER = "lanzar-oculto.vbs"
LOG_NAME = "vodka-ultima-sesion.log"
GTA_DEFAULT = r"C:\Games\YourGame"
GTA_EXE = "game_scarlett_master.exe"

SETTINGS_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "larp", "data", "7952987A")
SETTINGS = os.path.join(SETTINGS_DIR, "settings.ini")

# Bease.exe define BEASE_HOME (carpeta "Bease" junto al exe): ahi va todo lo de Bease
BEASE_HOME = os.environ.get("BEASE_HOME", "")
DATA_DIR = (os.path.join(BEASE_HOME, "datos") if BEASE_HOME
            else os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Bease"))
if BEASE_HOME:
    DEFAULT_VODKA = os.path.join(BEASE_HOME, "VODKA")
else:
    DEFAULT_VODKA = ""
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
PREFS_FILE = os.path.join(DATA_DIR, "prefs.json")
FEEDBACK_FILE = os.path.join(DATA_DIR, "feedback.json")
RECENT_SEARCH_FILE = os.path.join(DATA_DIR, "search_recent.json")
DEFAULT_PREFS: dict = {
    "christmas": True, "sounds": True, "volume": 0.7, "snow": True, "menu_sync": True,
    "theme": "light-blue", "ui_size": "normal", "ui_resize": False, "font_pack": "turbo", "sound_pack": "snow", "lang": "es",
    # Diseño de interfaz: Snow (animado, index.html) o Solid (plano, solid.html), cada uno con sus letras y sonidos.
    "ui_design": "snow", "font_pack_solid": "clara", "sound_pack_solid": "suave",
    "overlay_style": "classic",
    "overlay_theme": "auto",
    "overlay_lang": "auto",
    "overlay_scale": 100,
    "overlay_position": "center",
    "overlay_logo": True,
    "overlay_radius": 18,
    "overlay_shadow": True,
    "accent": "", "btn_shape": "default", "btn_style": "default", "anim": "full", "anim_style": "default", "win_fx": "default",
    "wallpaper": "default", "wall_c1": "", "wall_c2": "", "wall_c3": "", "wall_bg": "",
    "wall_mouse": "attract", "wall_click": "ripple", "wall_speed": "normal", "wall_amount": "normal",
}
PREFS_LOOK = {"btn_shape": ("default", "square", "pill", "liquid"), "btn_style": ("default", "flat", "outline", "neon"),
              "anim": ("full", "soft", "off"),
              "anim_style": ("default", "fundido", "deslizar", "zoom", "rebote", "voltear", "desenfoque", "cascada"),
              "wallpaper": ("default", "photo", "aurora", "fluid", "lava", "plasma", "stars", "constellation", "fireflies", "mesh", "matrix"),
              "wall_mouse": ("none", "attract", "repel", "follow"), "wall_click": ("none", "ripple", "sparks", "fireworks"),
              "wall_speed": ("slow", "normal", "fast"), "wall_amount": ("few", "normal", "many"),
              "win_fx": ("default", "fundido", "zoom", "persiana", "deslizar", "voltear", "circulo", "pixel")}
_ACCENT_RE = re.compile(r"#[0-9a-f]{6}")
PREFS_COLORS = ("accent", "wall_c1", "wall_c2", "wall_c3", "wall_bg")
# Snow solo tiene estos fondos; los demás (y Liquid Glass) son de Solid
SNOW_WALLS = ("default", "aurora", "stars", "photo")
PREFS_THEMES = ("light-blue", "light-pink", "light-green", "dark-blue", "dark-pink", "dark-green")
PREFS_UI_SIZES = ("small", "normal", "large")
PREFS_FONTS = ("turbo", "elegante", "moderna", "terminal", "ligera")
PREFS_SOUNDS = ("suave", "pulso", "snow", "wood", "bubble", "retro")  # los mismos en los dos disenos
UI_DESIGNS = ("snow", "solid")
PREFS_FONTS_SOLID = ("clara", "firme", "humana", "libro", "codigo", "fina")
PREFS_SOUNDS_SOLID = PREFS_SOUNDS
# Nombre que cada diseño da a las páginas citadas en los avisos: (español, inglés).
PAGE_NAMES = {
    "snow": {
        "graphics": ("Ajustes", "Settings"), "the_graphics": ("los Ajustes", "Settings"),
        "advanced": ("Config libre", "Free config"), "backups": ("Copias", "Backups"),
        "launcher_folder": ("Ajustes", "Settings"), "launcher_switch": ("Actualizar", "Update"),
    },
    "solid": {
        "graphics": ("Gráficos", "Graphics"), "the_graphics": ("Gráficos", "Graphics"),
        "advanced": ("Avanzado (F10)", "Advanced (F10)"), "backups": ("Partidas", "Saves"),
        "launcher_folder": ("Launchers", "Launchers"), "launcher_switch": ("Launchers", "Launchers"),
    },
}
PREFS_LANGS = ("es", "en")
OVERLAY_STYLES = ("classic",)  # overlay 2 (Bease) retirado: VODKA usa siempre su overlay clasico
OVERLAY_THEMES = ("auto", "light-blue", "light-pink", "light-green", "dark-blue", "dark-pink", "dark-green")
THEME_ALIASES = {
    "light": "light-blue", "dark": "dark-blue", "bubblegum": "light-pink", "lime": "light-green",
    "bease": "light-blue", "bease-light": "light-blue", "bease-dark": "dark-blue",
}
OVERLAY_LANGS = ("auto", "es", "en")
OVERLAY_POSITIONS = ("center", "top-left", "top-right", "bottom-left", "bottom-right")
PACK_KEYS = ("pack_ultimate", "pack_vice")
PACK_ENTITLEMENTS = {
    "pack_ultimate": "9PN4LLBR8RCH",  # Ultimate Edition Upgrade
    "pack_vice": "9PLVSSH8849X",      # Vice City Pack / Bonus Add-On Pack
}
DS_STRENGTHS = ("weak", "medium", "strong")
DS_BOOL_KEYS = ("ds_triggers", "ds_haptics")
DS_KEYS = (*DS_BOOL_KEYS, "ds_trigger_strength")
OVERLAY_PREF_KEYS = (
    "overlay_style", "overlay_theme", "overlay_lang",
    "overlay_scale", "overlay_position", "overlay_logo", "overlay_radius", "overlay_shadow",
)


def _canon_theme(value: object, default: str = "light-blue") -> str:
    if isinstance(value, str):
        if value in PREFS_THEMES:
            return value
        alias = THEME_ALIASES.get(value)
        if alias:
            return alias
    return default


def _canon_overlay_theme(value: object) -> str:
    if isinstance(value, str):
        if value in OVERLAY_THEMES:
            return value
        alias = THEME_ALIASES.get(value)
        if alias:
            return alias
    return "auto"


def _ui_lang() -> str:
    try:
        with open(PREFS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get("lang") in PREFS_LANGS:
            return data["lang"]
    except Exception:  # noqa: BLE001
        pass
    return "es"


def _t(es: str, en: str) -> str:
    return en if _ui_lang() == "en" else es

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

try:
    import bease_sixm as _sixm
    _SIXM_IMPORT_ERROR = ""
except Exception as _exc:  # noqa: BLE001
    _sixm = None
    _SIXM_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"


import bease_console
import bease_menusync
import bease_launchers
bease_launchers.load_local(sys.modules[__name__])
import bease_optimize
import bease_padexit
import bease_windows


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


def _vodka_pack_defaults() -> dict:
    """Valores iniciales de los packs: los que ya tenga VODKA en launcher-config.json."""
    cfg = _read_json(os.path.join(base_dir(), "launcher-config.json"))
    launch = cfg.get("launch") if isinstance(cfg.get("launch"), dict) else {}
    return {
        "pack_ultimate": launch.get("ultimateEdition") is True,
        "pack_vice": launch.get("viceCityPack") is True,
    }


def pack_flags(cfg: dict | None = None) -> dict:
    """Packs activos en Bease; sin valor guardado hereda el de VODKA."""
    current = cfg if isinstance(cfg, dict) else read_config()
    defaults = _vodka_pack_defaults()
    return {
        key: (current[key] if isinstance(current.get(key), bool) else defaults.get(key, False))
        for key in PACK_KEYS
    }


def ds_settings(cfg: dict | None = None) -> dict:
    """Gatillos adaptativos/háptica del mando: valor de Bease, o el del launcher-config.json de VODKA, o activado."""
    current = cfg if isinstance(cfg, dict) else read_config()
    vcfg = _read_json(os.path.join(base_dir(), "launcher-config.json"))
    launch = vcfg.get("launch") if isinstance(vcfg.get("launch"), dict) else {}
    vstrength = launch.get("dsTriggerStrength")
    strength = current.get("ds_trigger_strength")
    if strength not in DS_STRENGTHS:
        strength = vstrength if vstrength in DS_STRENGTHS else "strong"
    def pick(key: str, vkey: str) -> bool:
        if isinstance(current.get(key), bool):
            return current[key]
        return launch[vkey] if isinstance(launch.get(vkey), bool) else True
    return {
        "ds_triggers": pick("ds_triggers", "dsTriggers"),
        "ds_haptics": pick("ds_haptics", "dsHaptics"),
        "ds_trigger_strength": strength,
    }


def _sync_vodka_ds_config(base: str, ds: dict) -> None:
    """Escribe las claves ds* en el launcher-config.json de VODKA (solo si ya existe y difieren)."""
    path = os.path.join(base, "launcher-config.json")
    vcfg = _read_json(path)
    if not isinstance(vcfg, dict) or not isinstance(vcfg.get("launch"), dict):
        return
    launch = vcfg["launch"]
    want = {"dsTriggers": ds["ds_triggers"], "dsHaptics": ds["ds_haptics"],
            "dsTriggerStrength": ds["ds_trigger_strength"]}
    if all(launch.get(k) == v for k, v in want.items()):
        return
    launch.update(want)
    _write_json(path, vcfg)


def pack_entitlements(flags: dict) -> list[str]:
    return [PACK_ENTITLEMENTS[key] for key in PACK_KEYS if flags.get(key) is True]


def _clean_dir(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip().strip('"').strip()


LAUNCHER_KINDS = ("auto", "vodka", "tequila", "larp", "bogdy", "gui", "custom")
_LAUNCHER_NAMES = {
    "vodka": "VODKA",
    "tequila": "Tequila",
    "larp": "LARP",
    "bogdy": "VIctory Bogdy",
    "gui": "Launcher",
    "custom": "Launcher",
}
_GUI_LAUNCHER_RE = re.compile(r"^(vodka|tequila|larp)[-_ ]?launcher(?:[-_ ].*)?\.exe$", re.I)


def _clean_exe_name(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip().strip('"').strip()


def _safe_exe_name(name: str) -> bool:
    if not isinstance(name, str) or not name:
        return False
    low = name.lower()
    if not low.endswith(".exe") or low == ".exe":
        return False
    if any(ch in name for ch in ("/", "\\", ":", "\x00")):
        return False
    if name in (".", "..") or ".." in name or os.path.basename(name) != name:
        return False
    return True


def _root_exes(path: str) -> list[str]:
    try:
        names = os.listdir(path)
    except OSError:
        return []
    out: list[str] = []
    for n in names:
        if not isinstance(n, str) or not n.lower().endswith(".exe"):
            continue
        if os.path.isfile(os.path.join(path, n)):
            out.append(n)
    out.sort(key=lambda s: s.casefold())
    return out


def _is_gui_candidate_name(name: str) -> bool:
    low = name.casefold()
    if "launcher" not in low or not low.endswith(".exe"):
        return False
    if low.startswith("unins") or "setup" in low or "crash" in low:
        return False
    return True


def _auto_pick_exe(path: str) -> str:
    for name in ("vodka.exe", "tequila.exe", "larp.exe"):
        if os.path.isfile(os.path.join(path, name)):
            return name
    exes = _root_exes(path)
    gui = [n for n in exes if _is_gui_candidate_name(n)]
    if gui:
        return gui[0]
    if len(exes) == 1:
        return exes[0]
    return ""


def _pick_exe(path: str, cfg: dict | None = None) -> str:
    cfg = cfg if isinstance(cfg, dict) else {}
    configured = _clean_exe_name(cfg.get("launcher_exe"))
    if configured and _safe_exe_name(configured) and os.path.isfile(os.path.join(path, configured)):
        return configured
    kind = str(cfg.get("launcher_kind") or "auto").strip().lower()
    if kind not in LAUNCHER_KINDS:
        kind = "auto"
    if kind in ("vodka", "tequila", "larp"):
        cand = f"{kind}.exe"
        if os.path.isfile(os.path.join(path, cand)):
            return cand
    if kind == "bogdy" and os.path.isfile(os.path.join(path, BOGDY_LAUNCHER_EXE)):
        return BOGDY_LAUNCHER_EXE
    if kind == "gui":
        exes = _root_exes(path)
        gui = [n for n in exes if _is_gui_candidate_name(n)]
        if gui:
            return gui[0]
        if len(exes) == 1:
            return exes[0]
        return ""
    if kind == "custom":
        exes = _root_exes(path)
        noncore = [n for n in exes if n.casefold() not in ("vodka.exe", "tequila.exe", "larp.exe")]
        if len(noncore) == 1:
            return noncore[0]
        if noncore:
            return noncore[0]
        if len(exes) == 1:
            return exes[0]
        return ""
    return _auto_pick_exe(path)


BOGDY_LAUNCHER_EXE = "VIctory-Bogdy-Launcher.exe"


def _launcher_kind_from_name(exe_name: str, forced_kind: str = "auto") -> str:
    low = os.path.basename(str(exe_name or "")).casefold()
    stem = os.path.splitext(low)[0]
    if low == "vodka.exe":
        kind = "vodka"
    elif low == "tequila.exe":
        kind = "tequila"
    elif low == BOGDY_LAUNCHER_EXE.casefold():
        kind = "bogdy"
    elif "larp" in stem and "launcher" not in stem:
        kind = "larp"
    elif _GUI_LAUNCHER_RE.match(low) or stem == "launcher" or stem.startswith("launcher-"):
        kind = "gui"
    else:
        kind = "custom"
    fk = str(forced_kind or "auto").strip().lower()
    if fk in ("gui", "custom"):
        kind = fk
    return kind


def _launcher_mode(kind: str) -> str:
    if kind in ("vodka", "tequila", "larp"):
        return "cli"
    if kind in ("gui", "bogdy"):
        return "gui"
    return "custom"


def _launcher_display_name(kind: str) -> str:
    return _LAUNCHER_NAMES.get(kind, "—") if kind else "—"


def _launcher_details(path: str | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg if isinstance(cfg, dict) else {}
    base = os.path.abspath(path) if isinstance(path, str) and path else os.path.abspath(base_dir())
    out = {
        "found": False,
        "dir": base,
        "exe": "",
        "exe_path": "",
        "kind": "",
        "name": "—",
        "mode": "",
        "cli_family": False,
        "forced_kind": str(cfg.get("launcher_kind") or "auto").strip().lower() or "auto",
    }
    if not base or not os.path.isdir(base):
        return out
    exe = _pick_exe(base, cfg)
    if not exe:
        return out
    forced = str(cfg.get("launcher_kind") or "auto").strip().lower()
    kind = _launcher_kind_from_name(exe, forced)
    mode = _launcher_mode(kind)
    entry = bease_launchers.CATALOG.get(bease_launchers._identify(base)) or {}
    name = _launcher_display_name(kind)
    if entry and (entry.get("cmd") or name == "Launcher"):  # el nombre del catalogo: BEngine, Larp More Better
        name = entry["name"]
    out.update({
        "found": True,
        "exe": exe,
        "exe_path": os.path.join(base, exe),
        "kind": kind,
        "name": name,
        "mode": mode,
        "cli_family": mode == "cli",
    })
    return out


def _looks_launcher_dir(path: str, exe: object = None, cfg: dict | None = None) -> bool:
    if not isinstance(path, str) or not path or not os.path.isdir(path):
        return False
    if exe is not None and str(exe).strip():
        name = _clean_exe_name(exe)
        return bool(name) and _safe_exe_name(name) and os.path.isfile(os.path.join(path, name))
    return bool(_pick_exe(path, cfg if isinstance(cfg, dict) else {}))


def _looks_vodka_dir(path: str) -> bool:
    return _looks_launcher_dir(path, cfg=read_config())


def _looks_gta_dir(path: str) -> bool:
    return bool(path) and os.path.isdir(path) and os.path.isfile(os.path.join(path, GTA_EXE))


def base_dir() -> str:
    cfg = read_config()
    candidates: list[str] = []
    for env_key in ("BEASE_LAUNCHER_DIR", "BEASE_VODKA_DIR"):
        raw_env = os.environ.get(env_key, "")
        if raw_env:
            candidates.append(_clean_dir(raw_env))
    for key in ("launcher_dir", "vodka_dir"):
        raw_cfg = _clean_dir(cfg.get(key))
        if raw_cfg:
            candidates.append(raw_cfg)
    candidates.append(DEFAULT_VODKA)
    candidates.append(DEFAULT_BASE)
    candidates.append(os.path.join(os.path.dirname(APP_DIR), "VODKA"))
    for cand in candidates:
        if cand and os.path.isdir(cand) and _looks_launcher_dir(cand, cfg=cfg):
            return os.path.abspath(cand)
    for key in ("launcher_dir", "vodka_dir"):
        raw_cfg = _clean_dir(cfg.get(key))
        if raw_cfg:
            return os.path.abspath(raw_cfg)
    return os.path.abspath(DEFAULT_VODKA or DEFAULT_BASE)


def cmd_paths() -> dict:
    base = base_dir()
    out = {"x": os.path.join(base, LAUNCHER_X), "s": os.path.join(base, LAUNCHER_S)}
    missing = [k for k, p in out.items() if not os.path.isfile(p)]
    if missing:  # lanzadores creados por otra version de Bease con otro nombre
        try:
            found = sorted(n for n in os.listdir(base) if n.startswith("Abrir VODKA") and n.endswith(".cmd"))
        except OSError:
            found = []
        for key in missing:
            for name in found:
                if ("(Series X)" in name) == (key == "x"):
                    out[key] = os.path.join(base, name)
                    break
    return out


def log_path() -> str:
    own = bease_launchers.own_command(base_dir())
    home = own and own["env"].get("DARNER_HOME")
    if home:
        try:
            logs = [e for e in os.scandir(os.path.join(home, "logs")) if e.name.endswith("-native.log")]
        except OSError:
            logs = []
        if logs:
            return max(logs, key=lambda e: e.stat().st_mtime).path
    return os.path.join(base_dir(), LOG_NAME)


def _launcher_gta_dir() -> str:
    for key in ("x", "s"):
        try:
            text = open(cmd_paths()[key], "r", encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        m = re.search(r'set\s+"LARP_GAME_DIR=([^"]+)"', text)
        if m and _looks_gta_dir(m.group(1)):
            return m.group(1)
    return ""


def gta_dir() -> str:
    env = _clean_dir(os.environ.get("BEASE_GTA_DIR") or os.environ.get("BEASE_GAME_DIR"))
    data = read_config()
    cfg = _clean_dir(data.get("gta_dir") or data.get("game_dir"))
    for cand in (env, cfg, _launcher_gta_dir(), GTA_DEFAULT):
        if _looks_gta_dir(cand):
            return os.path.abspath(cand)
    return os.path.abspath(cfg or GTA_DEFAULT)


def _local_larp(kind: str) -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "larp", kind)


def _has_progress(data: str) -> bool:
    """Hay ajustes o alguna partida en esa carpeta de datos."""
    profile = os.path.join(data, "7952987A")
    if os.path.isfile(os.path.join(profile, "settings.ini")):
        return True
    return any(files for _dp, _dns, files in os.walk(os.path.join(profile, "saves")))


def vodka_dirs(base: str | None = None, use_env: bool = True) -> tuple[str, str]:
    """(datos, cache) que usa VODKA con el launcher de `base`, en el mismo orden que VODKA:
    variable de entorno, launcher-config.json, carpeta data/cache junto al exe (portable), LocalAppData."""
    base = base or base_dir()
    cfg = _read_json(os.path.join(base, "launcher-config.json"))
    paths = cfg.get("paths") if isinstance(cfg.get("paths"), dict) else {}
    out = []
    # una carpeta data vacia no tapa el progreso que ya esta en LocalAppData
    empty_beside = (not _has_progress(os.path.join(base, "data")) and _has_progress(_local_larp("data")))
    for kind in ("data", "cache"):
        env = _clean_dir(os.environ.get(f"LARP_{kind.upper()}_DIR")) if use_env else ""
        set_dir = _clean_dir(paths.get(f"{kind}Dir") or cfg.get(f"{kind}Dir"))
        beside = os.path.join(base, kind)
        if env and os.path.isabs(env):
            out.append(os.path.abspath(env))
        elif set_dir and os.path.isabs(set_dir) and os.path.isdir(set_dir):
            out.append(os.path.abspath(set_dir))
        elif os.path.isdir(beside) and not empty_beside:
            out.append(os.path.abspath(beside))
        else:
            out.append(_local_larp(kind))
    return out[0], out[1]


def _cmd_dir_lines(base: str) -> list[str]:
    """Lineas del .cmd que fijan datos y cache; la carpeta portable se comprueba al ejecutarlo."""
    lines = []
    for kind, path in zip(("data", "cache"), vodka_dirs(base, use_env=False)):
        var = f"LARP_{kind.upper()}_DIR"
        beside = os.path.join(base, kind)
        # solo se deja la comprobacion "if exist" si no cambia lo que Bease ha resuelto
        if _same_path(path, beside) or _same_path(path, _local_larp(kind)):
            lines.append(f'set "{var}=%LOCALAPPDATA%\\larp\\{kind}"')
            if _same_path(path, beside) or not os.path.isdir(beside):
                lines.append(f'if exist "%BASE%\\{kind}\\" set "{var}=%BASE%\\{kind}"')
        else:
            lines.append(f'set "{var}={_cmd_percent(path)}"')
    return lines


_CMD_SYNC_SIG: tuple | None = None
_CMD_DIR_MARKS = (b'set "LARP_DATA_DIR=', b'if exist "%BASE%\\data\\"', b'set "LARP_CACHE_DIR=', b'if exist "%BASE%\\cache\\"')


def _repair_cmd_dirs(force: bool = False) -> None:
    """Deja en los .cmd de Bease las mismas carpetas de datos y cache que usa Bease.

    El .cmd manda sobre la variable de entorno al lanzar: si una carpeta `data` vacia aparece junto a
    vodka.exe despues de escribirlo, el juego leia esa y Bease otra (partidas importadas que no cargan)."""
    global _CMD_SYNC_SIG
    base = base_dir()
    wanted = _cmd_dir_lines(base)
    sig = (os.path.normcase(base), tuple(wanted))
    if not force and sig == _CMD_SYNC_SIG:
        return
    paths = [p for p in cmd_paths().values() if os.path.isfile(p)]
    done = True
    for path in paths:
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
            eol = b"\r\n" if b"\r\n" in raw else b"\n"
            lines = raw.split(eol)
            first = next((i for i, ln in enumerate(lines) if ln.startswith(_CMD_DIR_MARKS[0])), None)
            if first is None:
                continue
            last = first
            while last + 1 < len(lines) and lines[last + 1].startswith(_CMD_DIR_MARKS):
                last += 1
            if not any(ln.startswith(_CMD_DIR_MARKS[2]) for ln in lines[first:last + 1]):
                continue
            encoding = "utf-8" if raw.startswith(b"@chcp 65001") else f"cp{int(ctypes.windll.kernel32.GetOEMCP())}"
            block = [ln.encode(encoding) for ln in wanted]
            if lines[first:last + 1] == block:
                continue
            if game_running():
                done = False  # un .cmd en marcha no se reescribe; se reintenta en la siguiente
                continue
            _write_bytes_atomic(path, eol.join(lines[:first] + block + lines[last + 1:]))
        except (OSError, ValueError, AttributeError, UnicodeError):
            done = False
    if done:
        _CMD_SYNC_SIG = sig


def refresh_data_dirs() -> None:
    """settings.ini, copias y partidas cuelgan de la carpeta de datos del launcher activo."""
    global SETTINGS_DIR, SETTINGS
    with _STATE_LOCK:  # no cambiar de carpeta a mitad de un guardado
        SETTINGS_DIR = os.path.join(vodka_dirs()[0], "7952987A")
        SETTINGS = os.path.join(SETTINGS_DIR, "settings.ini")
        _repair_cmd_dirs()


def other_progress() -> str:
    """Otra carpeta de datos con partidas o ajustes ademas de la que se usa, o ''."""
    used = vodka_dirs()[0]
    for other in (_local_larp("data"), os.path.join(base_dir(), "data")):
        if not _same_path(other, used) and _has_progress(other) and _has_progress(used):
            return other
    return ""


def saves_dir() -> str:
    if bease_launchers.own_command(base_dir()):  # sus partidas van con el, no con la carpeta elegida a mano
        return os.path.join(SETTINGS_DIR, "saves")
    config = read_config()
    cfg = _clean_dir(config.get("saves_dir"))
    if cfg:
        return os.path.abspath(cfg)
    local = os.environ.get("LOCALAPPDATA")
    if local and _launcher_details(None, config).get("kind") == "bogdy":
        return os.path.join(local, "VIctoryBogdy", "data", "7952987A", "saves")
    return os.path.join(SETTINGS_DIR, "saves")


def _payload_runtimes(path: str) -> list[str]:
    checks = (
        ("D3D12", os.path.isfile(os.path.join(path, "D3D12", "D3D12Core.dll"))),
        ("dlss", os.path.isfile(os.path.join(path, "dlss", "nvngx_dlss.dll"))),
        ("streamline", os.path.isdir(os.path.join(path, "streamline"))),
        ("mfg", os.path.isdir(os.path.join(path, "mfg"))),
        ("fsr", os.path.isdir(os.path.join(path, "fsr"))),
        ("SDL3.dll", os.path.isfile(os.path.join(path, "SDL3.dll"))),
    )
    return [name for name, present in checks if present]


def vodka_payload_info() -> dict:
    exe = os.path.join(VODKA_PAYLOAD_DIR, "vodka.exe")
    marker = _read_json(os.path.join(VODKA_PAYLOAD_DIR, "version.json"))
    version = str(marker.get("version") or "").strip() or None
    source = str(marker.get("source") or "").strip()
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
    official = bool(
        version == "0.8.1"
        or "oficial" in source.casefold()
        or "official" in source.casefold()
    )
    amd_ready = (
        os.path.isfile(os.path.join(VODKA_PAYLOAD_DIR, "fsr", "amd_fidelityfx_upscaler_dx12.dll"))
        and os.path.isfile(os.path.join(VODKA_PAYLOAD_DIR, "D3D12", "D3D12Core.dll"))
        and os.path.isfile(os.path.join(VODKA_PAYLOAD_DIR, "SDL3.dll"))
    )
    return {
        "available": os.path.isfile(exe),
        "dir": VODKA_PAYLOAD_DIR,
        "version": version,
        "size": size,
        "files": files,
        "official": official,
        "amd_ready": bool(amd_ready),
        "runtimes": _payload_runtimes(VODKA_PAYLOAD_DIR),
    }


def _dir_version(path: str) -> str:
    marker = _read_json(os.path.join(path, ".bease-vodka.json"))
    v = str(marker.get("version") or "").strip()
    if v:
        return v
    marker = _read_json(os.path.join(path, "version.json"))
    v = str(marker.get("version") or "").strip()
    return v or _exe_version(os.path.join(path, "vodka-launcher.exe"))


def _exe_version(path: str) -> str:
    """Version del recurso PE del exe, o ''."""
    try:
        if not os.path.isfile(path):
            return ""
        api = ctypes.windll.version
        size = api.GetFileVersionInfoSizeW(path, None)
        if not size:
            return ""
        buf = ctypes.create_string_buffer(size)
        ptr, length = ctypes.c_void_p(), ctypes.c_uint()
        if not api.GetFileVersionInfoW(path, 0, size, buf) or not api.VerQueryValueW(
                buf, "\\", ctypes.byref(ptr), ctypes.byref(length)) or length.value < 16:
            return ""
        info = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_uint32 * 4)).contents
        if info[0] != 0xFEEF04BD:
            return ""
        return f"{info[2] >> 16}.{info[2] & 0xFFFF}.{info[3] >> 16}"
    except (OSError, AttributeError, ValueError):
        return ""


def vodka_version() -> str:
    return _dir_version(base_dir())


_CAPS_CACHE: dict[str, dict] = {}
_CAP_MARKERS = {
    "stream_budget": b"--stream-budget",
    "console_profiles": b"--console",
    "overlay_bease": b"LARP_OVERLAY_STYLE",
    "amd_glass": b"LARP_AMD_GLASS_PREPASS",
    "amd_fast_fp": b"LARP_AMD_FAST_FP",
}


def _empty_capabilities() -> dict:
    return {k: False for k in _CAP_MARKERS}


def launcher_capabilities(exe_path: str | None = None) -> dict:
    if exe_path is None:
        det = _launcher_details(None, read_config())
        exe_path = det.get("exe_path") or ""
    if not exe_path or not os.path.isfile(exe_path):
        return _empty_capabilities()
    full = os.path.abspath(exe_path)
    try:
        st = os.stat(full)
        sig = (st.st_size, st.st_mtime_ns)
    except OSError:
        return _empty_capabilities()
    cached = _CAPS_CACHE.get(full)
    if isinstance(cached, dict) and cached.get("sig") == sig:
        return {k: bool(cached["caps"].get(k)) for k in _CAP_MARKERS}
    found = {k: False for k in _CAP_MARKERS}
    remaining = set(_CAP_MARKERS)
    chunk_size = 4 * 1024 * 1024
    overlap = 64
    try:
        with open(full, "rb") as fh:
            carry = b""
            while remaining:
                chunk = fh.read(chunk_size)
                if not chunk:
                    break
                buf = carry + chunk
                for key in list(remaining):
                    if _CAP_MARKERS[key] in buf:
                        found[key] = True
                        remaining.discard(key)
                carry = buf[-overlap:] if len(buf) > overlap else buf
    except OSError:
        return _empty_capabilities()
    _CAPS_CACHE[full] = {"sig": sig, "caps": dict(found)}
    return dict(found)


def launcher_info(base: str | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg if isinstance(cfg, dict) else read_config()
    base_path = os.path.abspath(base) if isinstance(base, str) and base else base_dir()
    det = _launcher_details(base_path, cfg)
    found = bool(det.get("found"))
    caps = launcher_capabilities(det.get("exe_path")) if found else _empty_capabilities()
    version = _dir_version(base_path) if base_path else ""
    try:
        # la GPU no cambia: se reutiliza la ultima deteccion para no frenar /api/state cada minuto
        cached = _HW_CACHE.get("data") or {}
        hw = cached if cached.get("gpu") else detect_hardware()  # una deteccion fallida se reintenta
    except Exception:  # noqa: BLE001
        hw = {}
    return {
        "found": found,
        "own": bool(bease_launchers.own_command(base_path)),
        "managed": bool(found and det.get("kind") == "vodka"
                        and os.path.isfile(os.path.join(base_path, ".bease-vodka.json"))),
        "dir": base_path,
        "exe": det.get("exe", "") if found else "",
        "exe_path": det.get("exe_path", "") if found else "",
        "kind": det.get("kind", "") if found else "",
        "name": det.get("name", "—") if found else "—",
        "version": version,
        "mode": det.get("mode", "") if found else "",
        "cli_family": bool(det.get("cli_family")) if found else False,
        "supports": {k: bool(caps.get(k)) for k in ("stream_budget", "console_profiles", "overlay_bease", "amd_glass")},
        "launchers": {
            "x": os.path.isfile(os.path.join(base_path, LAUNCHER_X)),
            "s": os.path.isfile(os.path.join(base_path, LAUNCHER_S)),
            "vbs": os.path.isfile(os.path.join(base_path, HIDDEN_LAUNCHER)),
        },
        "amd": _amd_block(hw),
    }


def config_info() -> dict:
    base = base_dir()
    gta = gta_dir()
    saves = saves_dir()
    cfg = read_config()
    packs = pack_flags(cfg)
    linfo = launcher_info(base, cfg)
    kind = str(cfg.get("launcher_kind") or "auto").strip().lower()
    if kind not in LAUNCHER_KINDS:
        kind = "auto"
    return {
        "vodka_dir": base,
        "launcher_dir": base,
        "launcher_exe": _clean_exe_name(cfg.get("launcher_exe")),
        "launcher_kind": kind,
        "launcher_args": str(cfg.get("launcher_args") or "") if isinstance(cfg.get("launcher_args"), str) else "",
        "vodka_found": bool(linfo.get("found")),
        "launcher": linfo,
        "launchers": {k: os.path.isfile(p) for k, p in cmd_paths().items()},
        "other_data": other_progress(),
        "vehicle_auto_center": read_auto_center(),
        "gta_dir": gta,
        "gta_found": _looks_gta_dir(gta),
        "saves_dir": saves,
        "saves_exists": os.path.isdir(saves),
        "settings_path": SETTINGS,
        "settings_exists": os.path.isfile(SETTINGS),
        "setup_done": bool(cfg.get("setup_done")),
        "pack_ultimate": packs["pack_ultimate"],
        "pack_vice": packs["pack_vice"],
        **ds_settings(cfg),
        "vodka_version": vodka_version(),
        "payload": vodka_payload_info(),
        "preset": cfg.get("preset"),
    }


def set_paths(changes: object) -> tuple[bool, str, dict]:
    if not isinstance(changes, dict) or not changes:
        return False, _t("No hay cambios.", "No changes."), config_info()
    allowed = (
        "vodka_dir", "launcher_dir", "launcher_exe", "launcher_kind", "launcher_args",
        "gta_dir", "saves_dir", "setup_done", *PACK_KEYS, *DS_KEYS,
    )
    unknown = [k for k in changes if k not in allowed]
    if unknown:
        return False, _t(f"Campo no válido: {unknown[0]}", f"Invalid field: {unknown[0]}"), config_info()
    for key in ("vodka_dir", "launcher_dir", "launcher_exe", "launcher_kind", "launcher_args",
                "gta_dir", "saves_dir"):
        if key in changes and not isinstance(changes.get(key), str):
            return False, _t(f"Valor no válido para {key}.", f"Invalid value for {key}."), config_info()
    if "setup_done" in changes and not isinstance(changes.get("setup_done"), bool):
        return False, _t("Valor no válido para setup_done.", "Invalid value for setup_done."), config_info()
    for key in (*PACK_KEYS, *DS_BOOL_KEYS):
        if key in changes and not isinstance(changes.get(key), bool):
            return False, _t(f"Valor no válido para {key}.", f"Invalid value for {key}."), config_info()
    if "ds_trigger_strength" in changes and changes.get("ds_trigger_strength") not in DS_STRENGTHS:
        return False, _t("Intensidad de gatillos no válida (weak, medium o strong).",
                         "Invalid trigger strength (weak, medium or strong)."), config_info()
    cfg = read_config()
    new_cfg = dict(cfg)
    messages: list[str] = []

    dir_present = "launcher_dir" in changes or "vodka_dir" in changes
    dir_key = "launcher_dir" if "launcher_dir" in changes else ("vodka_dir" if "vodka_dir" in changes else "")
    dir_raw = _clean_dir(changes.get(dir_key)) if dir_key else ""
    prospective = dict(new_cfg)
    if dir_raw:
        prospective["launcher_dir"] = os.path.abspath(dir_raw)
        prospective["vodka_dir"] = os.path.abspath(dir_raw)

    if "launcher_kind" in changes:
        raw_kind = str(changes.get("launcher_kind") or "").strip().lower() or "auto"
        if raw_kind not in LAUNCHER_KINDS:
            return False, _t(
                f"Tipo de launcher no válido: {raw_kind}. Usa auto, vodka, tequila, larp, gui o custom.",
                f"Invalid launcher kind: {raw_kind}. Use auto, vodka, tequila, larp, gui or custom.",
            ), config_info()
        if raw_kind == "auto":
            prospective.pop("launcher_kind", None)
            messages.append(_t("Tipo de launcher en automático.", "Launcher kind set to automatic."))
        else:
            prospective["launcher_kind"] = raw_kind
            messages.append(_t("Tipo de launcher guardado.", "Launcher kind saved."))

    if "launcher_args" in changes:
        args_raw = str(changes.get("launcher_args") or "").strip()
        if len(args_raw) > 1024 or any(ord(c) < 32 or ord(c) == 127 for c in args_raw):
            return False, _t("Argumentos del launcher no válidos.", "Invalid launcher arguments."), config_info()
        if args_raw:
            prospective["launcher_args"] = args_raw
            messages.append(_t("Argumentos del launcher guardados.", "Launcher arguments saved."))
        else:
            prospective.pop("launcher_args", None)
            messages.append(_t("Argumentos del launcher vaciados.", "Launcher arguments cleared."))

    exe_raw = _clean_exe_name(changes.get("launcher_exe")) if "launcher_exe" in changes else None
    if exe_raw is not None:
        if exe_raw:
            if not _safe_exe_name(exe_raw):
                return False, _t(
                    "Nombre de ejecutable del launcher no válido (debe ser un .exe sin rutas).",
                    "Invalid launcher executable name (must be a .exe without paths).",
                ), config_info()
            prospective["launcher_exe"] = exe_raw
            messages.append(_t("Ejecutable del launcher guardado.", "Launcher executable saved."))
        else:
            prospective.pop("launcher_exe", None)
            messages.append(_t("Ejecutable del launcher en automático.", "Launcher executable set to automatic."))

    if dir_raw:
        if not os.path.isdir(dir_raw):
            return False, _t("La carpeta del launcher no existe.", "The launcher folder does not exist."), config_info()
        target_dir = os.path.abspath(dir_raw)
        if exe_raw and not os.path.isfile(os.path.join(target_dir, exe_raw)):
            return False, _t(
                f"El ejecutable indicado no existe en la carpeta del launcher: {exe_raw}.",
                f"The specified executable does not exist in the launcher folder: {exe_raw}.",
            ), config_info()
        if "launcher_exe" not in changes:
            old_exe = _clean_exe_name(prospective.get("launcher_exe"))
            if old_exe and not os.path.isfile(os.path.join(target_dir, old_exe)):
                prospective.pop("launcher_exe", None)
        if not _looks_launcher_dir(target_dir, cfg=prospective):
            return False, _t(
                "Esa carpeta no contiene ningún launcher detectable (vodka.exe, tequila.exe, larp.exe u otro ejecutable).",
                "That folder does not contain a detectable launcher (vodka.exe, tequila.exe, larp.exe or another executable).",
            ), config_info()
        new_cfg["launcher_dir"] = target_dir
        new_cfg["vodka_dir"] = target_dir
        messages.append(_t("Carpeta del launcher guardada.", "Launcher folder saved."))
    elif dir_present:
        new_cfg.pop("launcher_dir", None)
        new_cfg.pop("vodka_dir", None)
        messages.append(_t("Carpeta del launcher en automático.", "Launcher folder set to automatic."))
    elif exe_raw:
        check_dir = base_dir()
        if not os.path.isfile(os.path.join(check_dir, exe_raw)):
            return False, _t(
                f"El ejecutable indicado no existe en la carpeta del launcher: {exe_raw}.",
                f"The specified executable does not exist in the launcher folder: {exe_raw}.",
            ), config_info()

    if "launcher_kind" in changes:
        if "launcher_kind" in prospective:
            new_cfg["launcher_kind"] = prospective["launcher_kind"]
        else:
            new_cfg.pop("launcher_kind", None)
    if "launcher_args" in changes:
        if "launcher_args" in prospective:
            new_cfg["launcher_args"] = prospective["launcher_args"]
        else:
            new_cfg.pop("launcher_args", None)
    if "launcher_exe" in changes:
        if "launcher_exe" in prospective:
            new_cfg["launcher_exe"] = prospective["launcher_exe"]
        else:
            new_cfg.pop("launcher_exe", None)
    elif dir_raw:
        if "launcher_exe" in prospective:
            new_cfg["launcher_exe"] = prospective["launcher_exe"]
        else:
            new_cfg.pop("launcher_exe", None)
        if "launcher_exe" not in changes and exe_raw is None:
            old_exe = _clean_exe_name(new_cfg.get("launcher_exe"))
            if old_exe and not os.path.isfile(os.path.join(os.path.abspath(dir_raw), old_exe)):
                new_cfg.pop("launcher_exe", None)

    if "gta_dir" in changes:
        raw = _clean_dir(changes.get("gta_dir"))
        if not raw:
            new_cfg.pop("gta_dir", None)
            messages.append(_t("Carpeta de GTA en automático.", "GTA folder set to automatic."))
        else:
            if not _looks_gta_dir(raw):
                return False, _t(f"Esa carpeta no contiene el juego ({GTA_EXE}).",
                                 f"That folder does not contain the game ({GTA_EXE})."), config_info()
            new_cfg["gta_dir"] = os.path.abspath(raw)
            messages.append(_t("Carpeta de GTA guardada.", "GTA folder saved."))
    if "saves_dir" in changes:
        raw = _clean_dir(changes.get("saves_dir"))
        if not raw:
            new_cfg.pop("saves_dir", None)
            messages.append(_t("Carpeta de partidas en automático.", "Saves folder set to automatic."))
        else:
            if not os.path.isdir(raw):
                return False, _t("La carpeta de partidas no existe.", "The saves folder does not exist."), config_info()
            new_cfg["saves_dir"] = os.path.abspath(raw)
            messages.append(_t("Carpeta de partidas guardada.", "Saves folder saved."))
    if "setup_done" in changes:
        new_cfg["setup_done"] = changes.get("setup_done") is True
        if new_cfg["setup_done"]:
            messages.append(_t("Asistente completado.", "Setup completed."))
    packs_changed = False
    for key in PACK_KEYS:
        if key in changes:
            new_cfg[key] = changes.get(key) is True
            packs_changed = True
    if packs_changed:
        messages.append(_t("Contenido extra guardado.", "Extra content saved."))
    ds_changed = False
    for key in DS_KEYS:
        if key in changes:
            new_cfg[key] = changes[key]
            ds_changed = True
    if ds_changed:
        messages.append(_t("Ajustes del mando guardados.", "Controller settings saved."))
    try:
        write_config(new_cfg)
    except OSError as exc:
        return False, _t(f"No se pudo guardar: {exc}", f"Could not save: {exc}"), config_info()
    return True, " ".join(messages) or _t("Guardado.", "Saved."), config_info()


def set_vodka_dir(path: object) -> tuple[bool, str, dict]:
    return set_paths({"launcher_dir": path})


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

# Claves extendidas reales que no estan en el catalogo F10 (126 claves de ALLOWED).
EXTRA_ALLOWED: dict[str, list[str]] = {
    "borderless": ["on", "off", "default"],
    "dlss_preset": ["k", "default"],  # Darner
    "ray_tracing": ["hardware", "default"],
    "object_detail_distance": ["0.5", "1", "default"],
    "antilag2": ["on", "off", "default"],
    "darner_mouse": ["on", "off", "default"],
    "nvapi_cvv": ["on", "off", "default"],
    "language": ["default", "es-ES", "en-US"],
    "decoration_texture_shift": ["default"],
    "vehicle_texture_limit": ["default"],
    "weapon_texture_limit": ["default"],
    "people_texture_limit": ["default"],
    "texture_distance_high_mat": ["default"],
    "texture_distance_medium_mat": ["default"],
}
FRAME_GENERATOR_EXTRA = ("mvfg", "default")
_LANGUAGE_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$")


def _is_known_setting_key(key: object) -> bool:
    return isinstance(key, str) and (key in ALLOWED or key in EXTRA_ALLOWED)


def _is_valid_setting_value(key: object, val: object) -> bool:
    if not isinstance(key, str) or not isinstance(val, str):
        return False
    if val == "" or len(val) > 64 or val != val.strip():
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in val):
        return False
    if key in ALLOWED:
        return val == "default" or val in ALLOWED[key] or (
            key == "frame_generator" and val in FRAME_GENERATOR_EXTRA)
    if key in EXTRA_ALLOWED:
        if val == "default" or val in EXTRA_ALLOWED[key]:
            return True
        return key == "language" and bool(_LANGUAGE_RE.match(val))
    return False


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


def _launcher_process_names(det: dict | None = None) -> list[str]:
    det = det if isinstance(det, dict) else _launcher_details(None, read_config())
    if not det.get("found"):
        return []
    if det.get("kind") == "bogdy":
        return ["victory-amd"]  # el juego es su motor; su ventana de launcher abierta no cuenta
    base = det.get("dir") or ""
    exe = det.get("exe") or ""
    stem = os.path.splitext(exe)[0]
    names: list[str] = []

    def add(value: str) -> None:
        val = str(value or "").strip()
        if val and val.casefold() not in [n.casefold() for n in names]:
            names.append(val)

    add(stem)
    own = bease_launchers.own_command(base)
    for name in own["processes"] if own else ():  # el juego va en otro proceso que el lanzador
        add(name)
    low = stem.casefold()
    if low in ("vodka", "tequila", "larp"):
        add(f"{low}-launcher")
    elif low.endswith("-launcher"):
        core = low[:-len("-launcher")]
        if core in ("vodka", "tequila", "larp") or os.path.isfile(os.path.join(base, core + ".exe")):
            add(core)
    return names


def _process_names() -> set[str] | None:
    """Nombres de los procesos abiertos, sin lanzar tasklist (~100 ms por llamada). None si falla."""
    try:
        from ctypes import wintypes

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
        if snap in (None, wintypes.HANDLE(-1).value):
            return None
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(entry)
            names: set[str] = set()
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                names.add(entry.szExeFile.lower())
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
            return names or None
        finally:
            k32.CloseHandle(snap)
    except Exception:  # noqa: BLE001
        return None


def game_running() -> bool:
    det = _launcher_details(None, read_config())
    stems = _launcher_process_names(det)
    running = _process_names() if stems else None
    if running is not None:
        return any(f"{stem.lower()}.exe" in running for stem in stems)
    for stem in stems:
        r = _run(["tasklist", "/FI", f"IMAGENAME eq {stem}.exe", "/NH"])
        out = (r.stdout or "").lower()
        if f"{stem.lower()}.exe" in out:
            return True
    return False


# ----------------------------------------------------------------------------- horas jugadas
def _playtime_path() -> str:
    return os.path.join(DATA_DIR, "playtime.json")


def playtime_seconds() -> int:
    v = _read_json(_playtime_path()).get("seconds")
    return int(v) if isinstance(v, (int, float)) and 0 <= v < 10 ** 9 else 0


def _game_in_session() -> bool:
    """El juego en marcha: el nucleo (vodka.exe...) o el exe del juego, no la ventana del launcher."""
    running = _process_names() or set()
    cores = {f"{s.lower()}.exe" for s in _launcher_process_names() if not s.lower().endswith("-launcher")}
    return bool(running & (cores | {GTA_EXE.lower()}))


def add_playtime(seconds: float) -> None:
    total = playtime_seconds() + int(round(seconds))
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        _write_bytes_atomic(_playtime_path(), json.dumps({"seconds": total}).encode("ascii"))
    except OSError:
        pass


def track_playtime(every: float = 15.0) -> threading.Thread:
    """Suma el tiempo de juego mientras Bease esta abierto."""
    def run():
        last = None  # instante de la ultima comprobacion con el juego abierto
        while True:
            try:
                now = time.monotonic()
                playing = _game_in_session()
                if playing and last is not None:
                    add_playtime(min(now - last, every * 2))  # una suspension del PC no cuenta
                last = now if playing else None
            except Exception:  # noqa: BLE001
                last = None
            time.sleep(every)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


# ----------------------------------------------------------------------------- bindings.ini
AUTO_CENTER_ALIASES = {"auto": "auto", "delay": "auto", "pc": "auto",
                       "0": "off", "off": "off", "false": "off", "no": "off", "never": "off",
                       "1": "on", "on": "on", "true": "on", "yes": "on", "stock": "on"}
_AUTO_CENTER_LINE = re.compile(rb"(?im)^([ \t]*VehicleAutoCenter[ \t]*=[ \t]*)([^\r\n]*)")


def bindings_files() -> list[str]:
    """bindings.ini que puede leer VODKA, el efectivo primero: el configurado en el launcher,
    el de la carpeta del juego y el de la carpeta de datos."""
    base = base_dir()
    cfg = _read_json(os.path.join(base, "launcher-config.json"))
    paths = cfg.get("paths") if isinstance(cfg.get("paths"), dict) else {}
    out: list[str] = []
    for p in (_clean_dir(os.environ.get("LARP_MNK_BINDINGS")), _clean_dir(paths.get("bindings") or cfg.get("bindings")),
              os.path.join(gta_dir(), "bindings.ini"), os.path.join(vodka_dirs(base)[0], "bindings.ini")):
        if p and os.path.isabs(p) and os.path.isfile(p) and not any(_same_path(p, o) for o in out):
            out.append(p)
    return out


def read_auto_center() -> str:
    for path in bindings_files()[:1]:
        m = _AUTO_CENTER_LINE.search(_safe_read(path, 200_000) or b"")
        if m:
            return AUTO_CENTER_ALIASES.get(m.group(2).decode("ascii", "ignore").strip().lower(), "auto")
    return "auto"


def set_auto_center(value: object) -> tuple[bool, str]:
    value = str(value or "").strip().lower()
    if value not in ("auto", "on", "off"):
        return False, _t("Valor no válido.", "Invalid value.")
    files = bindings_files()
    if not files:  # VODKA aun no lo ha creado: se parte del que trae el launcher
        template, target = os.path.join(base_dir(), "bindings.ini"), os.path.join(gta_dir(), "bindings.ini")
        if not os.path.isfile(template) or not os.path.isfile(os.path.join(gta_dir(), GTA_EXE)):
            return False, _t("No hay bindings.ini todavía: abre el juego una vez.",
                             "There is no bindings.ini yet: open the game once.")
        try:
            shutil.copy2(template, target)
        except OSError as exc:
            return False, _t(f"No se pudo crear bindings.ini: {exc}", f"Could not create bindings.ini: {exc}")
        files = [target]
    try:
        with _STATE_LOCK:
            for path in files:
                with open(path, "rb") as fh:
                    raw = fh.read()
                new, n = _AUTO_CENTER_LINE.subn(lambda m: m.group(1) + value.encode("ascii"), raw)
                if not n:
                    eol = b"\r\n" if b"\r\n" in raw else b"\n"
                    gap = b"" if not raw or raw.endswith(b"\n") else eol
                    new = raw + gap + b"VehicleAutoCenter = " + value.encode("ascii") + eol
                if new != raw:
                    if not os.path.isfile(path + ".bak-bease"):
                        shutil.copy2(path, path + ".bak-bease")
                    _write_bytes_atomic(path, new)
    except OSError as exc:
        return False, _t(f"No se pudo guardar bindings.ini: {exc}", f"Could not save bindings.ini: {exc}")
    return True, _t("Autocentrado de cámara guardado.", "Camera auto-center saved.")


def read_recent_searches() -> list[dict]:
    items = _read_json(RECENT_SEARCH_FILE).get("items")
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("tab"), str)
            and isinstance(i.get("title"), str)][:8] if isinstance(items, list) else []


def save_recent_search(data: dict) -> list[dict]:
    with _STATE_LOCK:
        items = read_recent_searches()
        tab, title = str(data.get("tab") or "")[:40], str(data.get("title") or "")[:80]
        if data.get("clear"):
            items = []
        elif tab and title:
            items = [{"tab": tab, "title": title}] + [i for i in items if (i["tab"], i["title"]) != (tab, title)]
            items = items[:8]
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            _write_bytes_atomic(RECENT_SEARCH_FILE, json.dumps({"items": items}, ensure_ascii=False).encode("utf-8"))
        except OSError:
            pass
        return items


def _optimize_protected() -> set[str]:
    """El juego y el launcher elegido (puede tener otro nombre) nunca se ofrecen para cerrar."""
    names = {GTA_EXE.lower()}
    try:
        names |= {f"{stem.lower()}.exe" for stem in _launcher_process_names()}
    except Exception:  # noqa: BLE001
        pass
    return names


def optimize_close(exe: str, force: bool = False) -> tuple[bool, str, dict]:
    res = bease_optimize.close(exe, force, _optimize_protected())
    if not res["found"]:
        return False, _t("Esa app ya no está abierta.", "That app is no longer open."), res
    if res["closed"]:
        return True, _t("App cerrada.", "App closed."), res
    if force:
        return False, _t("Windows no dejó cerrarla (puede necesitar permisos de administrador).",
                         "Windows did not allow closing it (it may need administrator rights)."), res
    return False, _t("Sigue abierta (quizá en la bandeja o pidiendo guardar). Puedes forzar el cierre.",
                     "Still open (maybe in the tray or asking to save). You can force close it."), res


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
        elif key == "theme" and isinstance(val, str):
            prefs[key] = _canon_theme(val)
        elif key == "ui_size" and val in PREFS_UI_SIZES:
            prefs[key] = val
        elif key in PREFS_LOOK and val in PREFS_LOOK[key]:
            prefs[key] = val
        elif key in PREFS_COLORS and isinstance(val, str) and _ACCENT_RE.fullmatch(val):
            prefs[key] = val
        elif key == "font_pack" and val in PREFS_FONTS:
            prefs[key] = val
        elif key == "sound_pack" and val in PREFS_SOUNDS:
            prefs[key] = val
        elif key == "ui_design" and val in UI_DESIGNS:
            prefs[key] = val
        elif key == "font_pack_solid" and val in PREFS_FONTS_SOLID:
            prefs[key] = val
        elif key == "sound_pack_solid" and val in PREFS_SOUNDS_SOLID:
            prefs[key] = val
        elif key == "lang" and val in PREFS_LANGS:
            prefs[key] = val
        elif key == "overlay_style" and val in OVERLAY_STYLES:
            prefs[key] = val
        elif key == "overlay_theme":
            prefs[key] = _canon_overlay_theme(val)
        elif key == "overlay_lang" and val in OVERLAY_LANGS:
            prefs[key] = val
        elif key == "overlay_position" and val in OVERLAY_POSITIONS:
            prefs[key] = val
        elif key == "overlay_scale":
            if not isinstance(val, bool) and isinstance(val, int) and 75 <= val <= 150:
                prefs[key] = val
        elif key == "overlay_radius":
            if not isinstance(val, bool) and isinstance(val, int) and 0 <= val <= 24:
                prefs[key] = val
    return prefs


def save_prefs(changes: object) -> tuple[bool, object]:
    if not isinstance(changes, dict) or not changes:
        return False, _t("No hay cambios de ambiente.", "No ambient changes.")
    with _STATE_LOCK:
        prefs = read_prefs()
        changed = False
        for key, val in changes.items():
            if key not in DEFAULT_PREFS:
                return False, _t(f"Opción no válida: {key}", f"Invalid option: {key}")
            default = DEFAULT_PREFS[key]
            if isinstance(default, bool):
                if not isinstance(val, bool):
                    return False, _t(f"Valor no válido para {key}.", f"Invalid value for {key}.")
            elif key == "volume":
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    return False, _t("Volumen no válido.", "Invalid volume.")
                num = float(val)
                if not math.isfinite(num):
                    return False, _t("Volumen no válido.", "Invalid volume.")
                val = round(max(0.0, min(1.0, num)), 2)
            elif key == "theme":
                if val not in PREFS_THEMES:
                    return False, _t("Tema no válido.", "Invalid theme.")
            elif key in PREFS_LOOK:
                if val not in PREFS_LOOK[key]:
                    return False, _t("Opción de apariencia no válida.", "Invalid appearance option.")
            elif key in PREFS_COLORS:
                if not isinstance(val, str) or (val and not _ACCENT_RE.fullmatch(val)):
                    return False, _t("Color no válido.", "Invalid colour.")
            elif key == "ui_size":
                if val not in PREFS_UI_SIZES:
                    return False, _t("Tamaño no válido.", "Invalid size.")
            elif key == "font_pack":
                if val not in PREFS_FONTS:
                    return False, _t("Paquete de fuentes no válido.", "Invalid font pack.")
            elif key == "sound_pack":
                if val not in PREFS_SOUNDS:
                    return False, _t("Paquete de sonidos no válido.", "Invalid sound pack.")
            elif key == "ui_design":
                if val not in UI_DESIGNS:
                    return False, _t("Diseño no válido.", "Invalid design.")
            elif key == "font_pack_solid":
                if val not in PREFS_FONTS_SOLID:
                    return False, _t("Paquete de fuentes no válido.", "Invalid font pack.")
            elif key == "sound_pack_solid":
                if val not in PREFS_SOUNDS_SOLID:
                    return False, _t("Paquete de sonidos no válido.", "Invalid sound pack.")
            elif key == "lang":
                if val not in PREFS_LANGS:
                    return False, _t("Idioma no válido.", "Invalid language.")
            elif key == "overlay_style":
                if val not in OVERLAY_STYLES:
                    return False, _t("Estilo de overlay no válido.", "Invalid overlay style.")
            elif key == "overlay_theme":
                if val not in OVERLAY_THEMES:
                    return False, _t("Tema de overlay no válido.", "Invalid overlay theme.")
            elif key == "overlay_lang":
                if val not in OVERLAY_LANGS:
                    return False, _t("Idioma de overlay no válido.", "Invalid overlay language.")
            elif key == "overlay_position":
                if val not in OVERLAY_POSITIONS:
                    return False, _t("Posición de overlay no válida.", "Invalid overlay position.")
            elif key == "overlay_scale":
                if isinstance(val, bool) or not isinstance(val, int) or val < 75 or val > 150:
                    return False, _t("Escala de overlay no válida (75-150).", "Invalid overlay scale (75-150).")
            elif key == "overlay_radius":
                if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > 24:
                    return False, _t("Radio de overlay no válido (0-24).", "Invalid overlay radius (0-24).")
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
                return False, _t(f"No se pudieron guardar las preferencias: {exc}",
                                 f"Could not save preferences: {exc}")
    return True, prefs


def _ui_design() -> str:
    return read_prefs()["ui_design"]


def _page_file() -> str:
    """HTML del diseño elegido; si falta solid.html se sirve el de siempre."""
    if _ui_design() == "solid" and os.path.isfile(os.path.join(WEB_DIR, "solid.html")):
        return "solid.html"
    return "index.html"


def _page_names() -> dict[str, str]:
    """Cómo llaman a cada página el diseño y el idioma activos, para los avisos."""
    prefs = read_prefs()
    lang = 1 if prefs["lang"] == "en" else 0
    return {page: names[lang] for page, names in PAGE_NAMES[prefs["ui_design"]].items()}


# ----------------------------------------------------------------------------- arranque (HTML inyectado)
_BOOT_BODY_MARKER = b'<body class="christmas-on booting">'
_BOOT_BODY_MARKER_SOLID = b'<body class="booting">'


def _boot_body_class(prefs: dict, solid: bool = False) -> str:
    theme = _canon_theme(prefs.get("theme", "light-blue"))
    classes = [f"theme-{theme}"]
    if not solid:
        if prefs.get("christmas"):
            classes.append("christmas-on")
        if prefs.get("snow") is False:
            classes.append("snow-off")
    key, fonts = ("font_pack_solid", PREFS_FONTS_SOLID) if solid else ("font_pack", PREFS_FONTS)
    font = prefs.get(key)
    if font not in fonts:
        font = DEFAULT_PREFS[key]
    classes.append(f"font-{font}")
    classes.append("booting")
    return " ".join(classes)


def _accent_css(hex_colour: str, dark: bool, solid: bool) -> str:
    """Las variables del color propio; mismo cálculo que accentVars() en web/app.js."""
    rgb = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]

    def mix(to: int, k: float) -> str:  # int(x + .5) redondea como Math.round
        return "#" + "".join(f"{int(c + (to - c) * k + 0.5):02x}" for c in rgb)

    triple = ", ".join(map(str, rgb))
    if solid:
        lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
        pairs = (("--accent", hex_colour), ("--accent-hi", mix(255, .35) if dark else mix(0, .22)),
                 ("--accent-ink", "#0b0d10" if lum > 135 else "#ffffff"), ("--accent-edge", mix(0, .38)),
                 ("--accent-rgb", triple))
    else:
        deep = mix(255, .45) if dark else mix(0, .3)
        soft = mix(16, .75) if dark else mix(255, .88)
        pairs = (("--blue", hex_colour), ("--blue-bright", mix(255, .3)), ("--blue-deep", deep),
                 ("--blue-ink", mix(255, .7) if dark else mix(0, .55)), ("--blue-soft", soft), ("--accent-rgb", triple),
                 ("--edge-accent", mix(0, .52)), ("--gold-1", deep), ("--gold-2", hex_colour), ("--gold-3", mix(255, .3)),
                 ("--gold-4", soft), ("--gold-grad", f"linear-gradient(100deg, {deep} 0%, {hex_colour} 28%, "
                                                     f"{mix(255, .3)} 48%, {hex_colour} 72%, {deep} 100%)"))
    return ";".join(f"{k}:{v}" for k, v in pairs)


def _png_rgba(data: bytes):
    """PNG RGBA de 8 bits sin entrelazar (el formato de los iconos de web/assets) -> (ancho, alto, pixeles)."""
    pos, idat, width, height = 8, b"", 0, 0
    while pos < len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + size]
        pos += 12 + size
        if kind == b"IHDR":
            width, height = int.from_bytes(body[:4], "big"), int.from_bytes(body[4:8], "big")
            if body[8:13] != b"\x08\x06\x00\x00\x00":
                raise ValueError("formato de icono no soportado")
        elif kind == b"IDAT":
            idat += body
    raw, stride = zlib.decompress(idat), width * 4
    out, prev = bytearray(), bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        mode, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = row[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            if mode == 1:
                row[i] = (row[i] + a) & 255
            elif mode == 2:
                row[i] = (row[i] + b) & 255
            elif mode == 3:
                row[i] = (row[i] + (a + b) // 2) & 255
            elif mode == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += row
        prev = row
    return width, height, out


@functools.lru_cache(maxsize=24)
def themed_icon(family: str, colour: str) -> bytes:
    """El icono azul de la app teñido con el color propio (#rrggbb); los blancos se quedan blancos."""
    with open(os.path.join(WEB_DIR, "assets", family + "-blue.png"), "rb") as fh:
        width, height, pixels = _png_rgba(fh.read())
    hue, light, sat = colorsys.rgb_to_hls(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    base_light, base_sat = 0.6, 0.91  # el azul de los iconos de partida
    light = min(max(light, 0.18), 0.82)  # con blanco o negro el dibujo no se vería
    done = {}
    for i in range(0, len(pixels), 4):
        key = bytes(pixels[i:i + 3])
        new = done.get(key)
        if new is None:
            _h, l, s = colorsys.rgb_to_hls(key[0] / 255, key[1] / 255, key[2] / 255)
            l2 = l * light / base_light if l <= base_light else light + (l - base_light) * (1 - light) / (1 - base_light)
            rgb = colorsys.hls_to_rgb(hue, min(max(l2, 0.0), 1.0), min(s * sat / base_sat, 1.0))
            new = done[key] = bytes(int(v * 255 + 0.5) for v in rgb) if s > 0.05 else key
        pixels[i:i + 3] = new
    stride = width * 4
    rows = b"".join(b"\x00" + bytes(pixels[y * stride:(y + 1) * stride]) for y in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")

    head = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x06\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def _shrink(pixels: bytes, width: int, height: int, size: int) -> list:
    """Reduce por promedio de área (con alfa premultiplicado) a size x size; filas RGBA de arriba abajo."""
    rows = []
    for y in range(size):
        y0, y1 = y * height // size, max((y + 1) * height // size, y * height // size + 1)
        row = bytearray()
        for x in range(size):
            x0, x1 = x * width // size, max((x + 1) * width // size, x * width // size + 1)
            red = green = blue = alpha = 0
            for sy in range(y0, y1):
                for i in range((sy * width + x0) * 4, (sy * width + x1) * 4, 4):
                    a = pixels[i + 3]
                    red, green, blue, alpha = red + pixels[i] * a, green + pixels[i + 1] * a, blue + pixels[i + 2] * a, alpha + a
            count = (y1 - y0) * (x1 - x0)
            row += bytes((red // alpha, green // alpha, blue // alpha, alpha // count)) if alpha else b"\x00\x00\x00\x00"
        rows.append(bytes(row))
    return rows


def themed_ico(family: str, colour: str) -> str:
    """ICO (entradas BMP) del icono teñido, para la barra de tareas; devuelve su ruta en DATA_DIR."""
    path = os.path.join(DATA_DIR, "icons", f"{family}-{colour[1:]}.ico")
    if os.path.isfile(path):
        return path
    width, height, pixels = _png_rgba(themed_icon(family, colour))
    images = []
    for size in (16, 20, 24, 32, 40, 48, 64):
        bgra = bytearray()
        for row in reversed(_shrink(pixels, width, height, size)):
            line = bytearray(row)
            line[0::4], line[2::4] = row[2::4], row[0::4]
            bgra += line
        head = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        images.append((size, head + bytes(bgra) + bytes((size + 31) // 32 * 4 * size)))  # máscara AND vacía
    offset = 6 + 16 * len(images)
    out = struct.pack("<HHH", 0, 1, len(images))
    for size, blob in images:
        out += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    out += b"".join(blob for _size, blob in images)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as fh:
        fh.write(out)
    os.replace(path + ".tmp", path)
    return path


# ----------------------------------------------------------------------------- foto de fondo
WALLPAPER_FILE = os.path.join(DATA_DIR, "wallpaper.img")
WALLPAPER_MAX = 25 * 1024 * 1024


def _image_type(head: bytes) -> str:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return "image/webp"
    return ""


def set_wallpaper_photo(path: object) -> tuple[bool, str]:
    """Copia la foto elegida junto a los datos de Bease; se comprueba que sea una imagen."""
    src = _clean_dir(path)
    try:
        if not src or not os.path.isfile(src):
            return False, _t("No se encontró la foto.", "The photo was not found.")
        if os.path.getsize(src) > WALLPAPER_MAX:
            return False, _t("La foto pesa más de 25 MB.", "The photo is larger than 25 MB.")
        with open(src, "rb") as fh:
            data = fh.read(WALLPAPER_MAX)
        if not _image_type(data[:16]):
            return False, _t("Elige una imagen PNG, JPG, WEBP o GIF.", "Choose a PNG, JPG, WEBP or GIF image.")
        os.makedirs(DATA_DIR, exist_ok=True)
        _write_bytes_atomic(WALLPAPER_FILE, data)
    except OSError as exc:
        return False, _t(f"No se pudo usar la foto: {exc}", f"Could not use the photo: {exc}")
    return True, _t("Foto puesta de fondo.", "Photo set as background.")


def inject_boot_html(html: bytes) -> bytes:
    """Inyecta tema/acento guardados en la respuesta de index.html o solid.html (nunca en el archivo fisico).

    El marcador de <body> dice qué diseño es la página. Si falta o algo falla, devuelve el HTML original
    sin romper la respuesta.
    """
    try:
        prefs = read_prefs()
        theme = _canon_theme(prefs.get("theme", "light-blue"))
        accent = "pink" if theme.endswith("-pink") else "green" if theme.endswith("-green") else "blue"
        solid = _BOOT_BODY_MARKER_SOLID in html
        marker = _BOOT_BODY_MARKER_SOLID if solid else _BOOT_BODY_MARKER
        if marker not in html:
            return html
        # apariencia propia ya en el HTML: si llegara después, se vería el cambio de color al abrir
        look = {k: prefs.get(k, DEFAULT_PREFS[k]) for k in ("accent", "btn_shape", "btn_style", "anim", "anim_style", "win_fx", "wallpaper",
                                                   "wall_c1", "wall_c2", "wall_c3", "wall_bg", "wall_mouse", "wall_click", "wall_speed", "wall_amount")}
        classes = _boot_body_class(prefs, solid)
        # Liquid Glass y la mayoría de fondos animados son solo de Solid
        shape = "default" if look["btn_shape"] == "liquid" and not solid else look["btn_shape"]
        wall = look["wallpaper"] if solid or look["wallpaper"] in SNOW_WALLS else "default"
        if shape != "default":
            classes += " btn-shape-" + shape
        if look["btn_style"] != "default":
            classes += " btn-style-" + look["btn_style"]
        attrs = ""
        if _ACCENT_RE.fullmatch(look["accent"] or ""):
            attrs = ' style="' + _accent_css(look["accent"], theme.startswith("dark"), solid) + '"'
        boot = json.dumps(dict(look, theme=theme), separators=(",", ":"))
        kept = json.dumps(ui_store(), separators=(",", ":"))  # texto libre: se escapa para el atributo
        stored = kept.replace("&", "&amp;").replace("'", "&#39;").replace("<", "&lt;")
        body = ('<body class="' + classes + '"' + attrs + " data-boot-look='" + boot + "' data-ui-store='" + stored + "'>").encode("utf-8")
        out = html.replace(marker, body)
        root_attrs = (f' data-anim-style="{look["anim_style"]}" data-win-fx="{look["win_fx"]}"'
                      f' data-wall="{wall}"')
        if look["anim"] != "full":
            root_attrs = f' class="anim-{look["anim"]}"' + root_attrs
        out = out.replace(b'<html lang="es"', ('<html lang="es"' + root_attrs).encode("utf-8"), 1)
        default_image, family = (b"assets/anvil-green.png", "anvil") if solid else (b"assets/bease.png", "bease")
        image = f"assets/{family}-{accent}.png"
        if _ACCENT_RE.fullmatch(look["accent"] or ""):
            image = f"assets/icon.png?f={family}&amp;c={look['accent'][1:]}"
        out = out.replace(default_image, image.encode("utf-8"))
        return out
    except Exception:  # noqa: BLE001
        return html


# ----------------------------------------------------------------------------- settings
# ----------------------------------------------------------------------------- launcher propio basado en Darner
# Darner renombro claves de settings.ini (darner-game/src/settings.rs, RENAMED_KEYS): (nombre de Bease, nombre de Darner).
_DARNER_RENAMED = {
    "draw_scale": "draw_distance", "lod_scale": "object_detail_distance",
    "tex_lod_scale_global": "texture_distance_all", "tex_lod_scale_mat_high": "texture_distance_high_mat",
    "tex_lod_scale_mat_med": "texture_distance_medium_mat", "tex_lod_scale_mat_low": "texture_distance_low_mat",
    "tex_lod_scale_buildings": "texture_distance_buildings", "tex_lod_scale_objects": "texture_distance_objects",
    "tex_lod_scale_hd": "texture_distance_hd_models", "tex_lod_scale_orphan_hd": "texture_distance_lone_hd",
    "tex_lod_scale_lod": "texture_distance_distant", "tex_lod_scale_slod1": "texture_distance_far_1",
    "tex_lod_scale_slod2": "texture_distance_far_2", "tex_lod_scale_slod3": "texture_distance_far_3",
    "tex_lod_scale_slod4": "texture_distance_far_4", "max_tex_upgrades_per_frame": "texture_upgrades_a_frame",
    "decoration_resolution_shift": "decoration_texture_shift", "manual_mip_bias": "texture_level_bias",
    "ped_max_texture_quality": "people_texture_limit", "ped_prop_max_texture_quality": "people_props_texture_limit",
    "vehicle_max_texture_quality": "vehicle_texture_limit", "weapon_max_texture_quality": "weapon_texture_limit",
}
_DARNER_OLD = {new: old for old, new in _DARNER_RENAMED.items()}
_DARNER_NO_KEYS = ("rain_fix", "perf_alerts", "hdr_peak_brightness", "hdr_black_level", "hdr_brightness", "hdr_paper_white",
                   "left_stick_sensitivity", "left_stick_curve", "right_stick_sensitivity", "right_stick_curve")
_DARNER_NO_CHOICES = (("upscaler", "xess"), ("frame_generator", "xess"), ("frame_generator", "mvfg"),
                      ("neural_rendering_scale", "25%"))


def _file_key(key: str) -> str:
    """El nombre con el que se escribe la clave en el settings.ini del launcher activo."""
    return _DARNER_RENAMED.get(key, key) if bease_launchers.own_command(base_dir()) else key


def online_console() -> str:
    """Consola para entrar a una sala: el launcher propio respeta la elegida; los demas, Series X."""
    if bease_launchers.own_command(base_dir()) and str(read_config().get("console")) != "x":
        return "s"
    return "x"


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
            if bease_launchers.own_command(base_dir()):  # los dos nombres valen; manda la ultima linea
                k = k.strip()
                other = _DARNER_RENAMED.get(k) or _DARNER_OLD.get(k)
                if other:
                    out[other] = v.strip()
    return out


def save_settings(changes: object) -> tuple[bool, str, list[str]]:
    if game_running():
        return False, _t("Cierra el juego antes de editar los ajustes.",
                         "Close the game before editing the settings."), []
    if not isinstance(changes, dict) or not changes:
        return False, _t("No hay cambios que guardar.", "There are no changes to save."), []
    clean: dict[str, str] = {}
    for k, v in changes.items():
        if not _is_known_setting_key(k):
            return False, _t(f"Ajuste no permitido: {k}", f"Setting not allowed: {k}"), []
        if not _is_valid_setting_value(k, v):
            shown = "" if isinstance(v, str) else repr(v)
            return False, _t(f"Valor no válido para {k}: {shown}", f"Invalid value for {k}: {shown}"), []
        clean[k] = v
    clean = {_file_key(k): v for k, v in clean.items()}
    with _STATE_LOCK:
        if not os.path.isfile(SETTINGS):
            # antes de la primera partida aun no existe; las claves que falten usan el valor del juego
            try:
                os.makedirs(SETTINGS_DIR, exist_ok=True)
                open(SETTINGS, "x", encoding="utf-8").close()
            except OSError:
                return False, _t("No se pudo crear settings.ini.", "Could not create settings.ini."), []
        try:
            lines = _read_lines_strict(SETTINGS)
        except UnicodeDecodeError:
            return False, _t("settings.ini no usa UTF-8 válido; no se modificó.",
                             "settings.ini is not valid UTF-8; it was not modified."), []
        except OSError as exc:
            return False, _t(f"No se pudo leer settings.ini: {exc}", f"Could not read settings.ini: {exc}"), []
        current = read_settings()
        positions: dict[str, list[int]] = {}
        for i, ln in enumerate(lines):
            m = re.match(r"^(\s*)([A-Za-z0-9_]+)(\s*)=(.*)$", ln)
            if m:
                positions.setdefault(_file_key(m.group(2)), []).append(i)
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
            return True, _t("Sin cambios.", "No changes."), []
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
            return False, _t(f"No se pudo guardar settings.ini: {exc}", f"Could not save settings.ini: {exc}"), []
    if len(changed) == 1:
        return True, _t(f"Guardado ({len(changed)} cambio). Backup creado; se aplica al relanzar VODKA.",
                        f"Saved ({len(changed)} change). Backup created; applied when VODKA is relaunched."), changed
    return True, _t(f"Guardado ({len(changed)} cambios). Backup creado; se aplica al relanzar VODKA.",
                    f"Saved ({len(changed)} changes). Backup created; applied when VODKA is relaunched."), changed


# ----------------------------------------------------------------------------- raw settings (config libre)
_RAW_LINE = re.compile(r"^\s*([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$")


def read_raw_settings() -> dict:
    if not os.path.isfile(SETTINGS):
        return {"ok": False, "error": _t("No se encontró settings.ini.", "settings.ini was not found.")}
    try:
        with open(SETTINGS, "r", encoding="utf-8", errors="replace", newline="") as fh:
            text = fh.read()
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo leer settings.ini: {exc}",
                                        f"Could not read settings.ini: {exc}")}
    return {"ok": True, "text": text.replace("\r\n", "\n"), "path": SETTINGS}


def save_raw_settings(text: object, create: bool = False) -> dict:
    if game_running():
        return {"ok": False, "error": _t("Cierra VODKA antes de editar settings.ini.",
                                         "Close VODKA before editing settings.ini.")}
    if not isinstance(text, str):
        return {"ok": False, "error": _t("Texto no válido.", "Invalid text.")}
    if "\x00" in text:
        return {"ok": False, "error": _t("El texto contiene caracteres no válidos.",
                                         "The text contains invalid characters.")}
    if len(text) > 250_000:
        return {"ok": False, "error": _t("El texto es demasiado grande.", "The text is too large.")}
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
            return {"ok": False, "error": _t(
                f"Línea {i}: formato no válido (se esperaba clave = valor).",
                f"Line {i}: invalid format (expected key = value).")}
        key, val = m.group(1), m.group(2)
        if key in seen:
            return {"ok": False, "error": _t(
                f"Línea {i}: la clave '{key}' ya aparecía en la línea {seen[key]}.",
                f"Line {i}: key '{key}' already appeared on line {seen[key]}.")}
        seen[key] = i
        if _is_known_setting_key(key):
            known += 1
            if not _is_valid_setting_value(key, val):
                warnings.append(_t(
                    f"Línea {i}: «{key} = {val}» no es un valor habitual del F10 (VODKA podría ignorarlo).",
                    f"Line {i}: «{key} = {val}» is not a common F10 value (VODKA may ignore it)."))
        else:
            warnings.append(_t(
                f"Línea {i}: clave desconocida «{key}» (VODKA la ignorará).",
                f"Line {i}: unknown key «{key}» (VODKA will ignore it)."))
    if known == 0:
        return {"ok": False, "error": _t("No hay ninguna clave conocida de VODKA; no se guardó nada.",
                                         "There are no known VODKA keys; nothing was saved.")}
    exists = os.path.isfile(SETTINGS)
    if not exists and not create:
        return {"ok": False, "error": _t("No se encontró settings.ini.", "settings.ini was not found.")}
    try:
        with _STATE_LOCK:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            if exists:
                with open(SETTINGS, "r", encoding="utf-8", errors="strict", newline="") as fh:
                    fh.read()
                shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            _write_lines(SETTINGS, lines)
    except UnicodeDecodeError:
        return {"ok": False, "error": _t("settings.ini no usa UTF-8 válido; no se modificó.",
                                         "settings.ini is not valid UTF-8; it was not modified.")}
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo guardar settings.ini: {exc}",
                                         f"Could not save settings.ini: {exc}")}
    n = len(warnings)
    es_msg = "settings.ini guardado con copia de seguridad" + (f" ({n} aviso{'s' if n != 1 else ''})." if n else ".")
    en_msg = "settings.ini saved with a backup" + (f" ({n} warning{'s' if n != 1 else ''})." if n else ".")
    return {"ok": True, "message": _t(es_msg, en_msg), "warnings": warnings, "text": "\n".join(lines) + "\n"}


# ----------------------------------------------------------------------------- buscador de settings.ini
_FIND_LOCK = threading.Lock()
_FIND_JOB: dict = {"id": 0, "running": False, "stop": False, "found": [], "scanned": 0, "phase": "",
                   "elapsed": 0.0, "truncated": False}
FIND_BUDGET_S = 75.0
_FIND_SKIP_DIRS = {"windows", "$recycle.bin", "system volume information", "node_modules", ".git", "windowsapps",
                   "winsxs", "$windows.~bt", "$windows.~ws", "recovery", "msocache", "config.msi", "$sysreset",
                   "programdata\\microsoft", "temp", "tmp", "inetcache", "packages"}


def settings_look_like_vodka(text: str) -> tuple[bool, int, int]:
    """(¿parece de VODKA?, claves conocidas, claves totales). Compara con las opciones del menú F10."""
    keys = list(_parse_settings_text(text))
    known = sum(1 for k in keys if k in ALLOWED)
    return (known >= 2 and known * 2 >= len(keys)), known, len(keys)


def _inspect_settings_candidate(path: str) -> dict | None:
    try:
        st = os.stat(path)
        if st.st_size < 20 or st.st_size > MIGRATE_MAX_BYTES:
            return None
        with open(path, "rb") as fh:
            text = fh.read(MIGRATE_MAX_BYTES + 1).decode("utf-8-sig", errors="strict")
    except (OSError, UnicodeDecodeError):
        return None
    ok, known, total = settings_look_like_vodka(text)
    if not ok:
        return None
    vals = _parse_settings_text(text)
    return {"path": path, "folder": os.path.dirname(path), "name": os.path.basename(path),
            "mtime": st.st_mtime, "bytes": int(st.st_size), "known": known, "total": total,
            "upscaler": vals.get("upscaler") or vals.get("upscaler_mode") or "",
            "frame_generator": vals.get("frame_generator") or vals.get("frame_generation") or "",
            "current": _same_path(path, SETTINGS)}


def _find_roots() -> tuple[list[str], list[str]]:
    """(carpetas probables, unidades fijas)."""
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA", "")
    roots = []
    try:
        base = base_dir()
        roots += [base, os.path.join(base, "data"), vodka_dirs(base)[0]]
    except Exception:  # noqa: BLE001
        pass
    roots += [_local_larp("data"), os.path.join(local, "Programs"), os.path.join(os.environ.get("APPDATA", ""), "MioLauncherVI"),
              DATA_DIR, os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), os.path.join(home, "Documents"), r"C:\GAMES"]
    seen, out = set(), []
    for r in roots:
        if r and os.path.isdir(r) and os.path.normcase(os.path.abspath(r)) not in seen:
            seen.add(os.path.normcase(os.path.abspath(r)))
            out.append(os.path.abspath(r))
    drives = []
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            letter = chr(65 + i) + ":\\"
            if mask & (1 << i) and ctypes.windll.kernel32.GetDriveTypeW(letter) == 3:
                drives.append(letter)
    except Exception:  # noqa: BLE001
        drives = [os.path.abspath(os.sep)]
    return out, drives


def _find_walk(root: str, max_depth: int, job_id: int, visited: set, deadline: float) -> None:
    stack = [(root, 0)]
    while stack:
        cur, depth = stack.pop()
        with _FIND_LOCK:
            if _FIND_JOB["id"] != job_id or _FIND_JOB["stop"]:
                return
        if time.time() > deadline:
            with _FIND_LOCK:
                _FIND_JOB["truncated"] = True
            return
        key = os.path.normcase(cur)
        if key in visited:
            continue
        visited.add(key)
        try:
            entries = list(os.scandir(cur))
        except OSError:
            continue
        with _FIND_LOCK:
            _FIND_JOB["scanned"] += 1
        for e in entries:
            try:
                if e.is_symlink():
                    continue
                if e.is_dir(follow_symlinks=False):
                    low = e.name.lower()
                    if depth + 1 <= max_depth and low not in _FIND_SKIP_DIRS and not (e.stat(follow_symlinks=False).st_file_attributes & 0x400):
                        stack.append((e.path, depth + 1))
                elif e.is_file(follow_symlinks=False) and _is_settings_name(e.name):
                    item = _inspect_settings_candidate(e.path)
                    if item is not None:
                        with _FIND_LOCK:
                            if _FIND_JOB["id"] == job_id and not any(_same_path(item["path"], f["path"]) for f in _FIND_JOB["found"]):
                                _FIND_JOB["found"].append(item)
            except (OSError, AttributeError):
                continue


def _find_worker(job_id: int) -> None:
    start = time.time()
    deadline = start + FIND_BUDGET_S
    visited: set = set()
    try:
        roots, drives = _find_roots()
        with _FIND_LOCK:
            _FIND_JOB["phase"] = "quick"
        for r in roots:
            _find_walk(r, 7, job_id, visited, deadline)
        with _FIND_LOCK:
            _FIND_JOB["phase"] = "system"
        for d in drives:
            _find_walk(d, 9, job_id, visited, deadline)
    except Exception:  # noqa: BLE001
        pass
    finally:
        with _FIND_LOCK:
            if _FIND_JOB["id"] == job_id:
                _FIND_JOB["running"] = False
                _FIND_JOB["phase"] = "done"
                _FIND_JOB["elapsed"] = round(time.time() - start, 1)


def find_settings_start() -> dict:
    with _FIND_LOCK:
        if _FIND_JOB["running"]:
            return {"ok": True, **_find_snapshot_locked()}
        _FIND_JOB.update(id=_FIND_JOB["id"] + 1, running=True, stop=False, found=[], scanned=0, phase="quick",
                         elapsed=0.0, truncated=False)
        jid = _FIND_JOB["id"]
    threading.Thread(target=_find_worker, args=(jid,), name="bease-find-settings", daemon=True).start()
    return find_settings_status()


def _find_snapshot_locked() -> dict:
    found = sorted(_FIND_JOB["found"], key=lambda f: (f["current"], -f["mtime"]))
    return {"running": _FIND_JOB["running"], "phase": _FIND_JOB["phase"], "scanned": _FIND_JOB["scanned"],
            "truncated": _FIND_JOB["truncated"], "elapsed": _FIND_JOB["elapsed"], "found": [dict(f) for f in found]}


def find_settings_status() -> dict:
    with _FIND_LOCK:
        return {"ok": True, **_find_snapshot_locked()}


def find_settings_stop() -> dict:
    with _FIND_LOCK:
        _FIND_JOB["stop"] = True
    return {"ok": True}


def import_settings_file(path: object) -> dict:
    """Carga un settings.ini elegido por el usuario (con las mismas comprobaciones que el editor)."""
    src = _clean_dir(path)
    if src and not os.path.isfile(src):
        return {"ok": False, "error": _t(f"No se encontró el archivo: {src}", f"File not found: {src}")}
    if not src or not src.lower().endswith(".ini"):
        return {"ok": False, "error": _t("Elige un archivo settings.ini.", "Choose a settings.ini file.")}
    try:
        if os.path.getsize(src) > 1_000_000:
            return {"ok": False, "error": _t("El archivo es demasiado grande.", "The file is too large.")}
        with open(src, "r", encoding="utf-8-sig", errors="strict", newline="") as fh:
            text = fh.read()
    except UnicodeDecodeError:
        return {"ok": False, "error": _t("El archivo no es texto UTF-8.", "The file is not UTF-8 text.")}
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo leer el archivo: {exc}", f"Could not read the file: {exc}")}
    looks, known, total = settings_look_like_vodka(text)
    if not looks:
        return {"ok": False, "error": _t(
            "Ese archivo no parece un settings.ini de VODKA (puede ser de otro juego o programa). Usa «Buscar automáticamente».",
            "That file does not look like a VODKA settings.ini (it may belong to another game or program). Use “Find automatically”.")}
    if bease_launchers.own_command(base_dir()) and os.path.isfile(SETTINGS):
        values = {}
        for ln in text.splitlines():
            m = _RAW_LINE.match(ln)
            if m and _is_valid_setting_value(m.group(1), m.group(2)):
                values[m.group(1)] = m.group(2)
        ok, applied, backup, error = _write_migrated_settings(values)
        if not ok:
            return {"ok": False, "error": error}
        return {"ok": True, "backup": backup, "path": SETTINGS,
                "message": _t(f"{applied} ajustes copiados; los propios de BEngine se conservan.",
                              f"{applied} settings copied; BEngine's own ones are kept.")}
    return save_raw_settings(text, create=True)


# ----------------------------------------------------------------------------- custom configs
def custom_configs_path() -> str:
    return os.path.join(DATA_DIR, "custom_configs.json")


def _custom_now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _normalize_custom_config(item: object) -> dict | None:
    if not isinstance(item, dict):
        return None
    cid = item.get("id")
    name = item.get("name")
    settings = item.get("settings")
    if not isinstance(cid, str) or not cid or not isinstance(name, str) or not name:
        return None
    if not isinstance(settings, dict):
        return None
    clean_settings = {
        k: v for k, v in settings.items()
        if isinstance(k, str) and isinstance(v, str)
    }
    created = item.get("created_at") if isinstance(item.get("created_at"), str) else ""
    updated = item.get("updated_at") if isinstance(item.get("updated_at"), str) else ""
    return {
        "id": cid,
        "name": name,
        "created_at": created,
        "updated_at": updated,
        "settings": clean_settings,
    }


def _load_custom_configs() -> list[dict]:
    path = custom_configs_path()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:  # noqa: BLE001
        return []
    if not isinstance(data, dict):
        return []
    items = data.get("configs")
    if not isinstance(items, list):
        return []
    out: list[dict] = []
    for item in items:
        cfg = _normalize_custom_config(item)
        if cfg is not None:
            out.append(cfg)
    return out


def _public_custom_config(cfg: dict) -> dict:
    return {
        "id": cfg["id"],
        "name": cfg["name"],
        "created_at": cfg["created_at"],
        "updated_at": cfg["updated_at"],
        "count": len(cfg["settings"]),
        "settings": dict(cfg["settings"]),
    }


def custom_configs_list() -> list[dict]:
    try:
        return [_public_custom_config(cfg) for cfg in _load_custom_configs()]
    except Exception:  # noqa: BLE001
        return []


def _save_custom_configs(configs: list[dict]) -> str:
    """Guarda la lista completa bajo _STATE_LOCK; backup si el archivo ya existia."""
    with _STATE_LOCK:
        path = custom_configs_path()
        backup = ""
        if os.path.isfile(path):
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = _unique_path(os.path.join(DATA_DIR, f"custom_configs.json.bak-bease-{stamp}"))
            shutil.copy2(path, backup)
        _write_json(path, {"version": 1, "configs": configs})
        return backup


def _validate_custom_config_name(name: object, configs: list[dict],
                                 exclude_id: str | None = None) -> tuple[str, str]:
    raw = name if isinstance(name, str) else ""
    clean = raw.strip()
    if not clean:
        return "", _t("El nombre no puede estar vacío.", "The name cannot be empty.")
    if len(clean) > 60:
        return "", _t("El nombre es demasiado largo (máximo 60 caracteres).",
                      "The name is too long (maximum 60 characters).")
    if any(ord(c) < 32 or ord(c) == 127 for c in clean):
        return "", _t("El nombre contiene caracteres no válidos.",
                      "The name contains invalid characters.")
    folded = clean.casefold()
    for cfg in configs:
        if exclude_id is not None and cfg.get("id") == exclude_id:
            continue
        if str(cfg.get("name", "")).casefold() == folded:
            return "", _t("Ya existe una configuración con ese nombre.",
                          "A configuration with that name already exists.")
    return clean, ""


def _new_custom_config_id(configs: list[dict]) -> str:
    used = {cfg.get("id") for cfg in configs}
    while True:
        cid = uuid.uuid4().hex[:12]
        if cid not in used:
            return cid


def _require_custom_config_id(data: dict) -> tuple[str, str]:
    cid = data.get("id")
    if not isinstance(cid, str) or not cid.strip():
        return "", _t("Falta el identificador de la configuración.",
                      "Configuration id is required.")
    return cid, ""


# orden de bloques, widgets y notas: en disco, porque el puerto (y con el localStorage) cambia en cada arranque
LAYOUT_MAX = 64_000


def ui_layout() -> dict:
    try:
        data = _read_json(os.path.join(DATA_DIR, "ui_layout.json"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_ui_layout(data: object) -> bool:
    if not isinstance(data, dict) or len(json.dumps(data)) > LAYOUT_MAX:
        return False
    with _STATE_LOCK:
        _write_json(os.path.join(DATA_DIR, "ui_layout.json"), data)
    return True


# ajustes del cursor propio (web/cursor.js); en disco por lo mismo que el orden de bloques
def cursor_prefs() -> dict:
    try:
        data = _read_json(os.path.join(DATA_DIR, "cursor.json"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_cursor_prefs(data: object) -> bool:
    if not isinstance(data, dict) or len(json.dumps(data)) > 8_000:
        return False
    with _STATE_LOCK:
        _write_json(os.path.join(DATA_DIR, "cursor.json"), data)
    return True


# copia en disco del localStorage de la interfaz (web/store.js)
def ui_store() -> dict:
    try:
        data = _read_json(os.path.join(DATA_DIR, "ui_store.json"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, str)}


def save_ui_store(changes: object) -> bool:
    if not isinstance(changes, dict):
        return False
    with _STATE_LOCK:
        data = ui_store()
        for key, value in changes.items():
            if not key.startswith("bease") or len(key) > 80:
                return False
            if value is None:
                data.pop(key, None)
            elif isinstance(value, str) and len(value) <= 4_000:
                data[key] = value
            else:
                return False
        if len(data) > 60 or len(json.dumps(data)) > 32_000:
            return False
        _write_json(os.path.join(DATA_DIR, "ui_store.json"), data)
    return True


def windows_action(data: object) -> dict:
    """Experimental: aplica o restaura el cursor y el color en Windows."""
    data = data if isinstance(data, dict) else {}
    action = data.get("action")
    try:
        if action == "cursor_apply":
            bease_windows.apply_cursor(DATA_DIR, data.get("arrow"), data.get("hand"), _png_rgba, data.get("base", 32))
        elif action == "cursor_restore":
            bease_windows.restore_cursor(DATA_DIR)
        elif action == "colour_apply":
            bease_windows.apply_colour(DATA_DIR, data.get("colour"))
        elif action == "colour_restore":
            bease_windows.restore_colour(DATA_DIR)
        else:
            return {"ok": False}
    except (OSError, ValueError, KeyError, TypeError, zlib.error) as exc:
        return {"ok": False, "message": str(exc)}
    return {"ok": True}


def _custom_active_path() -> str:
    return os.path.join(DATA_DIR, "custom_config_active.json")


def _note_custom_active(cid: str) -> None:
    try:
        # la foto de settings.ini al cargar o guardar el perfil: de ahí sale «qué has cambiado»
        _write_json(_custom_active_path(), {"id": cid, "snapshot": read_settings(), "path": SETTINGS})
    except OSError:
        pass


def custom_configs_active() -> dict:
    """El perfil que coincide con settings.ini; si el ultimo aplicado ya no coincide, va como modificado."""
    with _STATE_LOCK:
        configs = _load_custom_configs()
        current = read_settings()
        try:
            note = _read_json(_custom_active_path())
            last, snapshot = note.get("id"), note.get("snapshot")
            if note.get("path", SETTINGS) != SETTINGS:  # otra instalación: esa foto no es de este settings.ini
                last, snapshot = "", None
        except (OSError, ValueError, AttributeError):
            last, snapshot = "", None

    def matches(cfg):
        wanted = [(k, v) for k, v in cfg.get("settings", {}).items() if _is_valid_setting_value(k, v)]
        return bool(wanted) and all(current.get(k, "default") == v for k, v in wanted)

    used = next((c for c in configs if c["id"] == last), None)
    changes = _custom_changes(used, snapshot, current) if used is not None else []
    if used is not None and not changes and matches(used):
        return {"id": last, "modified": False}
    touched = {c["key"] for c in changes}  # otro perfil solo toma el relevo si recoge todo lo cambiado
    same = next((c for c in configs
                 if c is not used and matches(c) and touched <= set(c.get("settings", {}))), None)
    if same is not None:
        return {"id": same["id"], "modified": False}
    if used is None:
        return {"id": "", "modified": False}
    return {"id": last, "modified": True, "changes": changes}


def _custom_changes(cfg: dict, snapshot: object, current: dict) -> list[dict]:
    """Lo que ha cambiado en settings.ini desde que se cargó el perfil. Sin foto (perfiles cargados
    con una versión anterior) se compara con lo que guarda el perfil."""
    if isinstance(snapshot, dict):
        before = {k: v for k, v in snapshot.items() if isinstance(v, str)}
        keys = sorted(set(before) | set(current))
    else:
        before = {k: v for k, v in cfg.get("settings", {}).items() if _is_valid_setting_value(k, v)}
        keys = sorted(before)
    return [{"key": k, "before": before.get(k, "default"), "after": current.get(k, "default")}
            for k in keys if before.get(k, "default") != current.get(k, "default")]


# Larp More Better (y los motores basados en él) no lee settings.ini sino lmb.toml: cada perfil guarda
# aparte una copia del suyo. Va en su propio archivo para que custom_configs.json no cambie de formato.
def _engine_toml() -> str:
    """El lmb.toml del launcher activo si es un motor Larp, o ''."""
    base = base_dir()
    path = os.path.join(base, "lmb.toml")
    return path if bease_launchers.is_larp(base) and os.path.isfile(path) else ""


def _engine_copy_path(cid: str) -> str:
    return os.path.join(DATA_DIR, "profile-engine", cid + ".toml")


def _keep_engine_copy(cid: str) -> None:
    source = _engine_toml()
    if not source:
        return
    try:
        os.makedirs(os.path.dirname(_engine_copy_path(cid)), exist_ok=True)
        with open(source, "rb") as fh:
            _write_bytes_atomic(_engine_copy_path(cid), fh.read())
    except OSError:
        pass


# [raw_block]: ajustes del juego que el motor saca de [graphics.game] al guardar desde su menú.
_GRAPHICS_TABLES = ("graphics", "display", "raw_block")


def _split_graphics(text: str) -> tuple[str, str]:
    """(el resto, las tablas de gráficos: [graphics], [graphics.*], [display] y [raw_block])."""
    rest: list[str] = []
    graphics: list[str] = []
    into = rest
    for line in text.splitlines():
        header = re.match(r"\s*\[\[?\s*([^\]]+?)\s*\]", line)
        if header:
            table = header.group(1)
            into = graphics if table in _GRAPHICS_TABLES or table.startswith("graphics.") else rest
        into.append(line)
    return "\n".join(rest).strip("\n"), "\n".join(graphics).strip("\n")


def _apply_engine_copy(cid: str) -> bool | None:
    """Pone en lmb.toml los gráficos guardados con el perfil. None si no hay nada que poner; False si no se pudo."""
    target = _engine_toml()
    saved = _engine_copy_path(cid)
    if not target or not os.path.isfile(saved):
        return None
    try:
        import tomllib
        with open(target, "r", encoding="utf-8") as fh:
            current = fh.read()
        with open(saved, "r", encoding="utf-8") as fh:
            wanted = fh.read()
        rest = _split_graphics(current)[0]
        block = _split_graphics(wanted)[1]
        merged = "\n\n".join(part for part in (rest, block) if part) + "\n"
        # Solo se escribe si el resultado tiene justo los gráficos del perfil y el resto como estaba.
        now, new, mine = tomllib.loads(current), tomllib.loads(merged), tomllib.loads(wanted)
        for table in set(now) | set(new) | set(mine):
            source = mine if table in _GRAPHICS_TABLES else now
            if new.get(table) != source.get(table):
                return False
        if merged != current:
            _write_bytes_atomic(target + ".bak-bease", current.encode("utf-8"))
            _write_bytes_atomic(target, merged.encode("utf-8"))
        return True
    except (OSError, ValueError):
        return False


def custom_configs_action(data: object) -> tuple[int, dict]:
    if not isinstance(data, dict):
        data = {}
    action = data.get("action")
    if action not in ("create", "overwrite", "rename", "delete", "apply"):
        return 400, {"ok": False, "error": _t("Acción no válida.", "Invalid action.")}

    if action == "create":
        with _STATE_LOCK:
            configs = _load_custom_configs()
            name, err = _validate_custom_config_name(data.get("name"), configs)
            if err:
                return 400, {"ok": False, "error": err}
            if not os.path.isfile(SETTINGS):
                return 400, {"ok": False, "error": _t(
                    "No hay ajustes válidos en settings.ini para guardar.",
                    "There are no valid settings in settings.ini to save.")}
            current = read_settings()
            valid = {k: v for k, v in current.items() if _is_valid_setting_value(k, v)}
            if not valid:
                return 400, {"ok": False, "error": _t(
                    "No hay ajustes válidos en settings.ini para guardar.",
                    "There are no valid settings in settings.ini to save.")}
            now = _custom_now()
            cfg = {
                "id": _new_custom_config_id(configs),
                "name": name,
                "created_at": now,
                "updated_at": now,
                "settings": valid,
            }
            configs.append(cfg)
            _save_custom_configs(configs)
            _keep_engine_copy(cfg["id"])
            _note_custom_active(cfg["id"])
            public = _public_custom_config(cfg)
            return 200, {
                "ok": True,
                "config": public,
                "configs": [_public_custom_config(item) for item in configs],
                "message": _t("Configuración guardada.", "Configuration saved."),
            }

    if action == "overwrite":  # guarda los ajustes actuales encima de un perfil que ya existe
        cid, err = _require_custom_config_id(data)
        if err:
            return 400, {"ok": False, "error": err}
        with _STATE_LOCK:
            configs = _load_custom_configs()
            cfg = next((item for item in configs if item.get("id") == cid), None)
            if cfg is None:
                return 404, {"ok": False, "error": _t("No se encontró la configuración.",
                                                      "Configuration not found.")}
            current = read_settings() if os.path.isfile(SETTINGS) else {}
            valid = {k: v for k, v in current.items() if _is_valid_setting_value(k, v)}
            if not valid:
                return 400, {"ok": False, "error": _t(
                    "No hay ajustes válidos en settings.ini para guardar.",
                    "There are no valid settings in settings.ini to save.")}
            cfg["settings"] = valid
            cfg["updated_at"] = _custom_now()
            _save_custom_configs(configs)
            _keep_engine_copy(cid)
            _note_custom_active(cid)
            return 200, {
                "ok": True,
                "config": _public_custom_config(cfg),
                "configs": [_public_custom_config(item) for item in configs],
                "active": {"id": cid, "modified": False},
                "message": _t("Perfil sobrescrito con los ajustes actuales.", "Profile overwritten with the current settings."),
            }

    if action == "rename":
        cid, err = _require_custom_config_id(data)
        if err:
            return 400, {"ok": False, "error": err}
        with _STATE_LOCK:
            configs = _load_custom_configs()
            cfg = next((item for item in configs if item.get("id") == cid), None)
            if cfg is None:
                return 404, {"ok": False, "error": _t("No se encontró la configuración.",
                                                      "Configuration not found.")}
            name, err = _validate_custom_config_name(data.get("name"), configs, exclude_id=cid)
            if err:
                return 400, {"ok": False, "error": err}
            cfg["name"] = name
            cfg["updated_at"] = _custom_now()
            _save_custom_configs(configs)
            return 200, {
                "ok": True,
                "config": _public_custom_config(cfg),
                "configs": [_public_custom_config(item) for item in configs],
                "message": _t("Configuración renombrada.", "Configuration renamed."),
            }

    if action == "delete":
        cid, err = _require_custom_config_id(data)
        if err:
            return 400, {"ok": False, "error": err}
        with _STATE_LOCK:
            configs = _load_custom_configs()
            idx = next((i for i, item in enumerate(configs) if item.get("id") == cid), -1)
            if idx < 0:
                return 404, {"ok": False, "error": _t("No se encontró la configuración.",
                                                      "Configuration not found.")}
            configs.pop(idx)
            _save_custom_configs(configs)
            try:
                os.remove(_engine_copy_path(cid))
            except OSError:
                pass
            return 200, {
                "ok": True,
                "deleted_id": cid,
                "configs": [_public_custom_config(item) for item in configs],
                "message": _t("Configuración eliminada.", "Configuration deleted."),
            }

    # apply
    cid, err = _require_custom_config_id(data)
    if err:
        return 400, {"ok": False, "error": err}
    with _STATE_LOCK:
        configs = _load_custom_configs()
        cfg = next((item for item in configs if item.get("id") == cid), None)
        if cfg is None:
            return 404, {"ok": False, "error": _t("No se encontró la configuración.",
                                                  "Configuration not found.")}
        if game_running():
            return 409, {"ok": False, "error": _t(
                "Cierra VODKA antes de aplicar una configuración.",
                "Close VODKA before applying a configuration.")}
        valid: dict[str, str] = {}
        omitted: list[dict] = []
        for key, val in cfg.get("settings", {}).items():
            if isinstance(key, str) and _is_valid_setting_value(key, val):
                valid[key] = val
            else:
                omitted.append({"key": key, "value": val, "reason": _skip_reason(key, val)})
        if not valid:
            return 400, {"ok": False, "error": _t(
                "La configuración no tiene ajustes válidos para aplicar.",
                "The configuration has no valid settings to apply.")}
        ok, msg, changed = save_settings(valid)
        if not ok:
            return 400, {"ok": False, "error": msg}
        engine = _apply_engine_copy(cid)
        if engine is False:
            return 400, {"ok": False, "error": _t("No se pudieron aplicar los ajustes del motor (lmb.toml).",
                                                  "The engine settings (lmb.toml) could not be applied.")}
        if engine:
            msg = _t("Perfil aplicado, con los ajustes del motor.", "Profile applied, with the engine settings.")
        _note_custom_active(cid)
        return 200, {
            "ok": True,
            "applied": len(changed),
            "total": len(valid),
            "changed": changed,
            "omitted": omitted,
            "message": msg,
            "settings": read_settings(),
            "configs": [_public_custom_config(item) for item in configs],
        }


# ----------------------------------------------------------------------------- stream budget
def _is_cmd_comment(line: str) -> bool:
    s = line.lstrip()
    if s.startswith("::"):
        return True
    return bool(re.match(r"@?rem(?:\s|$)", s.lower()))


def _cmd_launcher_lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def read_stream_budget() -> int | None:
    det = _launcher_details(None, read_config())
    if not det.get("found") or det.get("mode") != "cli":
        return None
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


def _ensure_cli_launchers() -> None:
    """Crea los .cmd que falten junto a un vodka.exe que ya existe (no toca los que haya)."""
    base = base_dir()
    gta = gta_dir()
    if not os.path.isfile(os.path.join(base, "vodka.exe")) or _check_launcher_paths(base, gta):
        return
    try:
        wanted = {
            HIDDEN_LAUNCHER: _encode_vbs_text(_hidden_launcher_vbs()),
            LAUNCHER_X: _encode_cmd_text(_launcher_text("x", base, gta, exe_name="vodka.exe", mode="cli")),
            LAUNCHER_S: _encode_cmd_text(_launcher_text("s", base, gta, exe_name="vodka.exe", mode="cli")),
        }
        for name, data in wanted.items():
            target = os.path.join(base, name)
            if not os.path.exists(target):
                _write_bytes_atomic(target, data)
    except (OSError, ValueError):
        return


def set_stream_budget(value: object) -> tuple[bool, str]:
    det = _launcher_details(None, read_config())
    if not det.get("found") or det.get("mode") != "cli":
        return False, _t(
            "El stream budget solo está disponible para lanzadores CLI (VODKA/Tequila/LARP).",
            "Stream budget is only available for CLI launchers (VODKA/Tequila/LARP).",
        )
    if game_running():
        return False, _t("Cierra el juego antes de editar el stream budget.",
                         "Close the game before editing the stream budget.")
    if isinstance(value, bool):
        return False, _t("Valor no válido.", "Invalid value.")
    if isinstance(value, int):
        budget = value
    elif isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        budget = int(value.strip())
    else:
        return False, _t("Valor no válido.", "Invalid value.")
    if not (1024 <= budget <= 8192):
        return False, _t("El stream budget debe estar entre 1024 y 8192 MB.",
                         "The stream budget must be between 1024 and 8192 MB.")
    with _STATE_LOCK:
        path = cmd_paths()["x"]
        if not os.path.isfile(path):
            _ensure_cli_launchers()
        if not os.path.isfile(path):
            return False, _t("No se encontró el lanzador de Series X.",
                             "The Series X launcher was not found.")
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
            if raw.startswith(b"@chcp 65001"):
                encoding = "utf-8"
            else:
                encoding = f"cp{int(ctypes.windll.kernel32.GetOEMCP())}"
            text = raw.decode(encoding, "replace")
        except OSError as exc:
            return False, _t(f"No se pudo leer el lanzador: {exc}", f"Could not read the launcher: {exc}")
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
            return False, _t("No se encontró --stream-budget en el lanzador.",
                             "--stream-budget was not found in the launcher.")
        old = read_stream_budget()
        if old == budget:
            return True, _t("Sin cambios.", "No changes.")
        bak = _unique_path(path + ".bak-bease-" + _dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
        try:
            shutil.copy2(path, bak)
            _write_bytes_atomic(path, "".join(new_lines).encode(encoding, "replace"))
        except OSError as exc:
            return False, _t(f"No se pudo guardar el lanzador: {exc}", f"Could not save the launcher: {exc}")
    return True, _t(f"Stream budget actualizado a {budget} MB.",
                    f"Stream budget updated to {budget} MB.")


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
        return False, _t("Cierra el juego antes de restaurar una copia.",
                         "Close the game before restoring a backup.")
    if not isinstance(name, str) or not name.startswith("settings.ini.bak") or "/" in name or "\\" in name or ".." in name:
        return False, _t("Copia no válida.", "Invalid backup.")
    src = os.path.join(SETTINGS_DIR, name)
    if not os.path.isfile(src):
        return False, _t("La copia ya no existe.", "The backup no longer exists.")
    with _STATE_LOCK:
        if not os.path.isfile(SETTINGS):
            return False, _t("No se encontró settings.ini para respaldar antes de restaurar.",
                             "settings.ini was not found to back up before restoring.")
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
            return False, _t(f"No se pudo restaurar la copia: {exc}", f"Could not restore the backup: {exc}")
    return True, _t(f"Copia restaurada: {name}. Se aplica al relanzar VODKA.",
                    f"Backup restored: {name}. Applied when VODKA is relaunched.")


# ----------------------------------------------------------------------------- game control
def overlay_state(prefs: object = None) -> dict:
    p = prefs if isinstance(prefs, dict) else read_prefs()
    out = {k: p.get(k, DEFAULT_PREFS[k]) for k in OVERLAY_PREF_KEYS}
    out["overlay_theme"] = _canon_overlay_theme(out.get("overlay_theme"))
    return out


def overlay_env(prefs: object = None) -> dict:
    """Variables LARP_OVERLAY_* para VODKA. Overlay de Bease (overlay 2) retirado: siempre clasico."""
    p = prefs if isinstance(prefs, dict) else read_prefs()
    app_theme = _canon_theme(p.get("theme"), "light-blue")
    style = "classic"
    if style == "classic":
        return {
            "LARP_OVERLAY_STYLE": "classic",
            "LARP_OVERLAY_THEME": "bease-dark" if app_theme.startswith("dark-") else "bease",
        }
    otheme = _canon_overlay_theme(p.get("overlay_theme", "auto"))
    theme = app_theme if otheme == "auto" else otheme
    olang = p.get("overlay_lang", "auto")
    if olang == "auto" or olang not in OVERLAY_LANGS:
        olang = p.get("lang", "es")
        if olang not in PREFS_LANGS:
            olang = "es"

    def _int_in(value: object, lo: int, hi: int, default: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            return default
        return max(lo, min(hi, value))

    scale = _int_in(p.get("overlay_scale", 100), 75, 150, 100)
    radius = _int_in(p.get("overlay_radius", 18), 0, 24, 18)
    position = p.get("overlay_position", "center")
    if position not in OVERLAY_POSITIONS:
        position = "center"
    logo = p.get("overlay_logo", True)
    shadow = p.get("overlay_shadow", True)
    return {
        "LARP_OVERLAY_STYLE": "bease",
        "LARP_OVERLAY_THEME": theme,
        "LARP_OVERLAY_ACCENT": "auto",
        "LARP_OVERLAY_LANG": olang,
        "LARP_OVERLAY_SCALE": str(scale),
        "LARP_OVERLAY_POSITION": position,
        "LARP_OVERLAY_LOGO": "1" if logo is True else "0",
        "LARP_OVERLAY_RADIUS": str(radius),
        "LARP_OVERLAY_SHADOW": "1" if shadow is True else "0",
    }


def _parse_launcher_args(raw: object) -> list[str]:
    if not isinstance(raw, str):
        return []
    text = raw.strip()
    if not text:
        return []
    args: list[str] = []
    buf: list[str] = []
    quote = ""
    for ch in text:
        if quote:
            if ch == quote:
                quote = ""
            else:
                buf.append(ch)
        elif ch in ('"', "'"):
            quote = ch
        elif ch.isspace():
            if buf:
                args.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        args.append("".join(buf))
    return args


# Perfil PS5 Pro de VODKA 0.8.1 (launcher/src/graphics-presets.ts, adaptado de tequila, GPL-3.0):
# no es otra consola, es Series X más estos ajustes en settings.ini.
PS5_PRO_DETAIL: dict[str, str] = dict(p.split("=") for p in (
    "bvh_quality=ultra rt_directional_shadows=low rt_lod_light_shadows=on rt_dynamic_shadows=on "
    "global_illumination_quality=high reflection_quality=high mirror_quality=high directional_shadow_quality=high "
    "local_shadow_quality=high shadow_soft_shadows=high directional_screen_space_shadow_quality=2 "
    "lighting_quality=high particle_quality=high subsurface_scatter_quality=high tessellation=high "
    "texture_quality=high volumetrics_quality=medium water_quality=high async_compute_enabled=on "
    "damage_models_enabled=on decal_quality=high decoration_resolution_shift=0 deepsurface_quality=high "
    "fur_display_quality=high hair_gpu_memory_budget=high hair_simulation_quality=high "
    "texture_streaming_quality=medium ped_max_texture_quality=high ped_prop_max_texture_quality=high "
    "pom_quality=high shadow_alpha_shadow_quality=high shadow_alpha_tinted_shadows=on shadow_grass_shadows=high "
    "shadow_long_shadows=on shadow_particle_shadows=on tree_tessellation_enabled=off "
    "vehicle_max_texture_quality=ultra vehicle_hd_count=2 volumetrics_lighting_quality=medium "
    "volumetrics_raymarch_resolution_unclamped=on water_lighting_quality=high water_simulation_quality=high "
    "water_surface_wave_sim_quality=high weapon_max_texture_quality=medium map_msaa=on vrs_enabled=on "
    "timecycle_quality=medium"
).split())


def ps5_pro_active(current: dict[str, str] | None = None) -> bool:
    cur = read_settings() if current is None else current
    return sum(cur.get(k) == v for k, v in PS5_PRO_DETAIL.items()) * 2 > len(PS5_PRO_DETAIL)


def set_console_detail(console: str, nvidia: bool) -> tuple[bool, str]:
    """Pone los ajustes de PS5 Pro, o los quita al volver a Series X/S si estaban puestos."""
    current = read_settings()
    if console == "ps5":
        changes = dict(PS5_PRO_DETAIL, ray_reconstruction="on" if nvidia else "default",
                       reflex="boost" if nvidia else "default")
        if not os.path.isfile(SETTINGS):
            try:
                os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
                _write_bytes_atomic(SETTINGS, b"[picture]\n\n[untested]\n")
            except OSError as exc:
                return False, _t(f"No se pudo crear settings.ini: {exc}", f"Could not create settings.ini: {exc}")
    elif ps5_pro_active(current):
        changes = {k: "default" for k in PS5_PRO_DETAIL}
        changes["ray_reconstruction"] = "default"
        changes["reflex"] = "on" if nvidia and current.get("upscaler", "dlss") in ("dlss", "default") else "default"
    else:
        return True, ""
    ok, msg, _changed = save_settings(changes)
    return ok, msg


def _build_launch_env(det: dict, console: str, base: str, gta: str) -> dict:
    env = os.environ.copy()
    env.update({
        "LARP_GAME_DIR": gta,
        "LARP_DATA_DIR": vodka_dirs(base)[0],
        "LARP_CACHE_DIR": vodka_dirs(base)[1],
        "LARP_RESOLUTION": "1920x1080",
        "LARP_FRAME_RATE": "60",
        "LARP_COMPACT_TEXTURES": "0",
        "LARP_KEPT_MIPS_MB": "64",
        "LARP_WEATHER_FIX": "1",
        "LARP_RAIN_FIX": "1",
        "LARP_LOG_FILE": os.path.join(base, LOG_NAME),
    })
    owned = pack_entitlements(pack_flags())
    if owned:
        env["LARP_OWNED"] = ",".join(owned)
    else:
        env.pop("LARP_OWNED", None)
    try:
        hw = detect_hardware()
    except Exception:  # noqa: BLE001
        hw = {}
    is_amd = str(hw.get("gpu_vendor") or "").strip().upper() == "AMD"
    ds = ds_settings()
    env.update({
        "LARP_DS_TRIGGERS": "1" if ds["ds_triggers"] else "0",
        "LARP_DS_HAPTICS": "1" if ds["ds_haptics"] else "0",
        "LARP_DS_TRIGGER_STRENGTH": ds["ds_trigger_strength"],
    })
    caps = launcher_capabilities(det.get("exe_path"))
    if is_amd:
        fsr = os.path.join(base, "fsr")
        if os.path.isdir(fsr):
            env["LARP_FSR_PATH"] = fsr
        else:
            env.pop("LARP_FSR_PATH", None)
        if caps.get("amd_glass"):
            env["LARP_AMD_GLASS_PREPASS"] = "0"
        else:
            env.pop("LARP_AMD_GLASS_PREPASS", None)
        if str(hw.get("rdna") or "") == "rdna4":
            env["LARP_AMD_FAST_FP"] = "0"
        else:
            env.pop("LARP_AMD_FAST_FP", None)
        for key in ("LARP_DLSS_PATH", "LARP_STREAMLINE_DIR", "LARP_MFG_UNLOCKER"):
            env.pop(key, None)
    else:
        env.update({
            "LARP_DLSS_PATH": os.path.join(base, "dlss"),
            "LARP_STREAMLINE_DIR": os.path.join(base, "streamline"),
            "LARP_MFG_UNLOCKER": os.path.join(base, "mfg", "MFGUnlocker.dll"),
            "LARP_FSR_PATH": os.path.join(base, "fsr"),
        })
    if caps.get("overlay_bease"):
        env.update(overlay_env(read_prefs()))
    return env


def _read_lmb_toml(root: str) -> dict:
    """lmb.toml de Larp More Better ({} si falta o no se lee)."""
    try:
        import tomllib
        with open(os.path.join(root, "lmb.toml"), "rb") as fh:
            obj = tomllib.load(fh)
        return obj if isinstance(obj, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _has_files(path: str) -> bool:
    return any(files for _d, _n, files in os.walk(path))


def _larp_save_sources(root: str) -> list[str]:
    """Carpetas data (con 7952987A dentro) de las que traer partidas: las de los VODKA conocidos y la de LocalAppData."""
    found: list[str] = []
    reg = bease_launchers._registry(sys.modules[__name__])
    for key in ("larp-mb", "vodka", "vodka-beta", "vodka-rdna"):
        folder = reg.get(key)
        if isinstance(folder, str) and os.path.isdir(folder):
            try:
                found.append(vodka_dirs(folder)[0])
            except Exception:  # noqa: BLE001
                pass
    found.append(_local_larp("data"))
    out: list[str] = []
    for data in found:
        if data and os.path.normcase(os.path.abspath(data)) != os.path.normcase(os.path.abspath(os.path.join(root, "data"))) \
                and data not in out:
            out.append(data)
    return out


def _import_larp_saves(root: str) -> str:
    """Si la carpeta data del motor no tiene partidas, trae saves y storage (juntos, como pide Larp) de VODKA. Nunca pisa."""
    dst = os.path.join(root, "data", "7952987A")
    if _has_files(os.path.join(dst, "saves")):
        return ""
    for data in _larp_save_sources(root):
        src = os.path.join(data, "7952987A")
        if not _has_files(os.path.join(src, "saves")):
            continue
        try:
            shutil.copytree(os.path.join(src, "saves"), os.path.join(dst, "saves"), dirs_exist_ok=True)
            if os.path.isdir(os.path.join(src, "storage")) and not _has_files(os.path.join(dst, "storage")):
                shutil.copytree(os.path.join(src, "storage"), os.path.join(dst, "storage"), dirs_exist_ok=True)
        except OSError as exc:
            return _t(f" No se pudieron importar tus partidas: {exc}.", f" Could not import your saves: {exc}.")
        return _t(f" Partidas importadas de {data}.", f" Saves imported from {data}.")
    return ""


def _launch_larp_direct(console: str) -> tuple[bool, str]:
    """Larp More Better: arranca el motor (bin/larp.exe) sin abrir larp-launcher.exe, con su lmb.toml y su data/.

    Argumentos y variables copiados de launch.rs (args_v07) y frontier.rs (v07_env) de larp-more-better v0.8.1.
    """
    root = base_dir()
    name = bease_launchers.CATALOG[bease_launchers._identify(root) or "larp-mb"]["name"]
    if game_running():
        return False, _t(f"{name} ya está abierto.", f"{name} is already running.")
    engine = os.path.join(root, "bin", "larp.exe")
    gta = gta_dir()
    title = os.path.join(gta, GTA_EXE) if gta else ""
    if not os.path.isfile(engine):
        return False, _t(f"No se encontró bin\\larp.exe en {root}.", f"bin\\larp.exe was not found in {root}.")
    if not os.path.isfile(title):
        return False, _t(f"No se encontró {GTA_EXE} en {gta}. Revisa la carpeta de GTA en Ajustes.",
                         f"{GTA_EXE} was not found in {gta}. Check the GTA folder in Settings.")
    imported = _import_larp_saves(root)
    cfg_path = os.path.join(root, "lmb.toml")
    toml = _read_lmb_toml(root)
    graphics = toml.get("graphics") if isinstance(toml.get("graphics"), dict) else {}
    meta = toml.get("meta") if isinstance(toml.get("meta"), dict) else {}
    overrides = toml.get("overrides") if isinstance(toml.get("overrides"), dict) else {}
    args = [engine, "run", title, "--execute", "--console", "series-s" if console == "s" else "series-x"]
    if os.path.isfile(cfg_path):
        os.makedirs(os.path.join(root, "logs"), exist_ok=True)
        args += ["--config", cfg_path, "--progress-file", os.path.join(root, "logs", "prewarm-progress.json")]
    for flag, key in (("--stream-budget", "stream_budget"), ("--card-budget", "card_budget")):
        value = graphics.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value > 0:
            args += [flag, str(value)]
    args.append("--")
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("LARP_") and k.upper() not in ("VISE_XINPUT_NO_BOOTSTRAP", "VISE_DISABLE_BOOTSTRAP")}
    cache = str(meta.get("cache_dir") or "").strip()
    local = os.environ.get("LOCALAPPDATA") or ""
    if not cache and local:
        cache = os.path.join(local, "larp-more-better", "cache-v07")
    if cache:
        env["LARP_CACHE_DIR"] = cache
    env["LARP_DATA_DIR"] = os.path.join(root, "data")
    for key, value in overrides.items():
        name = str(key).strip().upper()
        if not name:
            continue
        if str(value) == "":
            env.pop(name, None)
        else:
            env[name] = str(value)
    try:
        logs = os.path.join(root, "logs")
        os.makedirs(logs, exist_ok=True)
        out = open(os.path.join(logs, "play.log"), "ab")
    except OSError:
        out = subprocess.DEVNULL
    try:
        subprocess.Popen(args, cwd=root, env=env, creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        return False, _t(f"No se pudo lanzar: {exc}", f"Could not launch: {exc}")
    finally:
        if out is not subprocess.DEVNULL:
            out.close()
    note = "" if os.path.isfile(cfg_path) else _t(
        " Aún no hay lmb.toml: arranca con los ajustes del motor por defecto.",
        " There is no lmb.toml yet: it starts with the engine's default settings.")
    return True, _t(f"Lanzando el motor de {name} ({'Series S' if console == 's' else 'Series X'}).{note}{imported}",
                    f"Launching the {name} engine ({'Series S' if console == 's' else 'Series X'}).{note}{imported}")


def sync_menu() -> None:
    """El menu del juego con el color y los sonidos de Bease. Con el juego abierto no: el menu reescribe su archivo."""
    try:
        if not game_running():
            bease_menusync.drop_old_room_request(menyoo_stuff_dir())
            bease_menusync.apply(menyoo_stuff_dir(), DATA_DIR, read_prefs())
    except Exception:  # noqa: BLE001 - nunca puede impedir que el juego arranque
        pass


# Lo pone Bease.py: trae la ventana al frente cuando se cierra el juego que se lanzo desde aqui.
ON_GAME_CLOSED = None
_RETURN_WATCH = 0


def watch_return(wait_start: float = 1800.0, every: float = 0.5) -> threading.Thread:
    """Espera a que el juego arranque y despues se cierre; entonces avisa a la ventana."""
    global _RETURN_WATCH
    _RETURN_WATCH += 1
    mine = _RETURN_WATCH

    def run():
        deadline = time.monotonic() + wait_start
        seen, gone = False, 0
        while mine == _RETURN_WATCH:
            try:
                if _game_in_session():
                    seen, gone = True, 0
                elif seen:
                    gone += 1
                    if gone >= 3:  # un reinicio del motor no cuenta como cierre
                        if ON_GAME_CLOSED is not None:
                            ON_GAME_CLOSED()
                        return
                elif time.monotonic() > deadline:
                    return
            except Exception:  # noqa: BLE001
                return
            time.sleep(every)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def close_game_fast() -> None:
    """Cierre desde el mando: se pide salir, a los 1,5 s se fuerza lo que siga vivo y vuelve el launcher."""
    global _RETURN_WATCH
    _RETURN_WATCH += 1  # el aviso lo da esta función; que el vigilante no lo repita
    det = _launcher_details(None, read_config())
    names = {f"{stem.lower()}.exe" for stem in _launcher_process_names(det)}
    if det.get("kind") != "bogdy":
        names.add(GTA_EXE.lower())

    def alive():
        return names & (_process_names() or set())

    for name in alive():
        _run(["taskkill", "/IM", name])
    end = time.monotonic() + 1.5
    while alive() and time.monotonic() < end:
        time.sleep(0.1)
    for name in alive():
        _run(["taskkill", "/F", "/IM", name])
    if ON_GAME_CLOSED is not None:
        ON_GAME_CLOSED()


def watch_pad_exit(open_game=None) -> threading.Thread:
    """L1+R1+L2+R2 cinco segundos: cierra el juego y vuelve, o lo abre desde el launcher."""
    return bease_padexit.watch(_game_in_session, close_game_fast, DATA_DIR, read_prefs, open_game)


def launch_game(console: object = "x", cheats: bool | None = None, mod: str = "") -> tuple[bool, str]:
    ok, msg = _launch_game(console, cheats, mod)
    if ok and ON_GAME_CLOSED is not None:
        watch_return()
    return ok, msg


def _launch_own(entry: dict, console: str, mod: str, cheats: bool | None = None) -> tuple[bool, str]:
    """Launcher de launchers-local.json con orden propia: sin los ajustes de arranque de VODKA."""
    global LAUNCH_CHEATS
    name = entry["name"]
    if mod or console not in ("x", "s"):
        return False, _t(f"{name} solo arranca el juego normal, en Series X o Series S.",
                         f"{name} only starts the normal game, on Series X or Series S.")
    if game_running():
        return False, _t(f"{name} ya está abierto.", f"{name} is already running.")
    game = os.path.join(gta_dir(), GTA_EXE)
    if not os.path.isfile(game):
        return False, _t(f"No se encontró {GTA_EXE} en {gta_dir()}.", f"{GTA_EXE} was not found in {gta_dir()}.")
    values = {"{game}": game, "{console}": "series-s" if console == "s" else "series-x"}
    cmd = [values.get(part, part) for part in entry["cmd"]]
    if not os.path.isfile(cmd[0]):
        return False, _t(f"No se encontró {cmd[0]}.", f"{cmd[0]} was not found.")
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("DARNER_", "LARP_", "BENGINE_", "VISE_", "COROQ_"))}
    env.update({k: values.get(v, v) for k, v in entry["env"].items()})
    owned = pack_entitlements(pack_flags())
    if owned:
        env["DARNER_DLC_OWNED"] = ",".join(owned)
    ds = ds_settings()
    env.update({"DARNER_DS_TRIGGERS": "1" if ds["ds_triggers"] else "0",
                "DARNER_DS_HAPTICS": "1" if ds["ds_haptics"] else "0",
                "DARNER_DS_TRIGGER_STRENGTH": ds["ds_trigger_strength"]})
    if cheats is not None and os.path.isfile(menyoo_dll_path()):  # la variante con o sin trucos que toca
        ok, msg = menyoo_enforce(cheats is True)
        if not ok:
            return False, msg
    mods = entry["env"].get("DARNER_MODS_DIR")
    if mods and os.path.isdir(os.path.join(mods, "menyooStuff")):  # tema y sonidos de Bease en su menu
        try:
            stuff = os.path.join(mods, "menyooStuff")
            bease_menusync.drop_old_room_request(stuff)
            bease_menusync.apply(stuff, DATA_DIR, read_prefs())
        except Exception:  # noqa: BLE001
            pass  # sin el tema se juega igual
    try:
        if entry["env"].get("LOCALAPPDATA"):
            os.makedirs(env["LOCALAPPDATA"], exist_ok=True)
        with open(os.path.join(base_dir(), "bease-local.log"), "wb") as out:
            process = subprocess.Popen(cmd, cwd=entry["cwd"] or os.path.dirname(cmd[0]), env=env,
                                       creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                                       stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT)
        try:
            process.stdin.write(entry["stdin"].encode())
            process.stdin.close()
        except OSError:
            pass  # ya se cerro: el registro dice por que
    except Exception as exc:  # noqa: BLE001
        return False, _t(f"No se pudo lanzar: {exc}", f"Could not launch: {exc}")
    LAUNCH_CHEATS = cheats
    if cheats is not None:
        watch_session()
    watch_return()
    label = "Series S" if console == "s" else "Series X"
    return True, _t(f"Lanzando {name} ({label})...", f"Launching {name} ({label})...")


def _launch_game(console: object = "x", cheats: bool | None = None, mod: str = "") -> tuple[bool, str]:
    console = str(console if console is not None and str(console).strip() else "x").strip().lower()
    if console not in ("x", "s", "ps5"):
        return False, _t("Perfil no válido.", "Invalid profile.")
    own = bease_launchers.own_command(base_dir())
    if own:
        return _launch_own(own, console, mod, cheats)
    if mod != "americasm" and bease_launchers.is_larp(base_dir()):
        if not game_running():
            ok, msg = cheat_lock(False)
            if not ok:
                return False, msg
        sync_menu()
        return _launch_larp_direct(console)
    # El vigilante tarda unos segundos en restaurar: antes de decidir nada se devuelve lo apartado.
    if not game_running():
        ok, msg = cheat_lock(False)
        if not ok:
            return False, msg
    americasm = mod == "americasm"
    if americasm:
        if game_running():
            return False, _t("Cierra el juego antes de entrar con AmericasM.",
                             "Close the game before starting AmericasM.")
        if not bease_americasm.installed_version(DATA_DIR):
            return False, _t("Instala AmericasM primero.", "Install AmericasM first.")
        summary = online_summary()
        if summary.get("room") or summary.get("pending_join"):
            return False, _t("Sal de la sala de Menyoo antes de jugar con AmericasM.",
                             "Leave the Menyoo room before playing AmericasM.")
        cheats = False
    elif not game_running():
        if cheats is None and _online is not None:
            cheats = _online.current_cheats()  # «Jugar» con una sala abierta o pendiente
        ok, msg = menyoo_enforce(cheats is True)
        if not ok:
            return False, msg
    ok, msg = bease_launchers.ensure_runtimes(sys.modules[__name__])
    if not ok:
        return False, msg
    cfg = read_config()
    base = base_dir()
    det = _launcher_details(base, cfg)
    kind_cfg = str(cfg.get("launcher_kind") or "auto").strip().lower()
    if det.get("found"):
        display = str(det.get("name") or "Launcher")
    else:
        expected = _clean_exe_name(cfg.get("launcher_exe"))
        if not expected:
            expected = f"{kind_cfg}.exe" if kind_cfg in ("vodka", "tequila", "larp") else "vodka.exe"
        where = _page_names()["launcher_folder"]
        return False, _t(
            f"No se encontró {expected} en {base}. Revisa la carpeta del launcher en {where}.",
            f"{expected} was not found in {base}. Check the launcher folder in {where}.",
        )
    if game_running():
        return False, _t(f"{display} ya está abierto.", f"{display} is already running.")
    try:
        osum = online_summary()
    except Exception:  # noqa: BLE001
        osum = {}
    if bool(osum.get("room")) or bool(osum.get("pending_join")):
        ok, msg = menyoo_require()
        if not ok:
            return False, msg
    gta = gta_dir()
    game_exe = os.path.join(gta, GTA_EXE)
    if not os.path.isfile(game_exe):
        return False, _t(f"No se encontró {GTA_EXE} en {gta}. Revisa la carpeta de GTA en Ajustes.",
                         f"{GTA_EXE} was not found in {gta}. Check the GTA folder in Settings.")
    if "%" in base or "%" in gta:
        return False, _t("Las rutas con '%' no son compatibles con el lanzador; usa carpetas sin '%'.",
                         "Paths containing '%' are not supported by the launcher; use folders without '%'.")
    profile = "series-s" if console == "s" else "series-x"
    budget = 3200 if console == "s" else 2600
    exe_path = det["exe_path"]
    if det.get("kind") == "bogdy":  # si su launcher no ve el motor, intenta descargarlo y agota la espera
        bease_launchers._seed_bogdy(sys.modules[__name__])
        bease_console.watch()
    if det.get("mode") == "cli":
        cmd = [exe_path, "run", game_exe, "--execute", "--console", profile,
               "--stream-budget", str(budget)]
    else:
        cmd = [exe_path] + _parse_launcher_args(cfg.get("launcher_args"))
    env = _build_launch_env(det, console, base, gta)
    try:
        _sync_vodka_ds_config(base, ds_settings(cfg))
    except Exception:  # noqa: BLE001
        pass
    try:
        if _frame_warp_wanted():
            ensure_latewarp()
    except Exception:  # noqa: BLE001
        pass
    # Sin cheats se apartan los mods solo en una sala (o con AmericasM). En solitario el botón gobierna
    # el menú de Menyoo y los demás mods (radio, casas...) se cargan igual.
    no_mods = False
    if cheats is False:
        summary = online_summary()
        no_mods = americasm or bool(summary.get("room") or summary.get("pending_join"))
    if no_mods:
        env.pop("LARP_MODS_DIR", None)
    for gate in bease_americasm.ENV_GATES:
        env.pop(gate, None)
    for key in ("AMERICASM_IDENTITY_KEY", "LARP_MP_IDENTITY_KEY"):
        env.pop(key, None)
    # Con AmericasM también se aparta Menyoo: dos multijugadores a la vez no están probados juntos.
    ok, msg = cheat_lock(no_mods, extra=[menyoo_dll_path(), *(os.path.join(mods_dir(), n) for n in bease_americasm.FILES)]
                         if americasm else [])
    if not ok:
        return False, msg
    sync_menu()
    if americasm:
        try:
            bease_americasm.place(DATA_DIR, mods_dir())
        except OSError as exc:
            cheat_lock(False)
            return False, _t(f"No se pudo copiar AmericasM: {exc}", f"Could not copy AmericasM: {exc}")
        env["AMERICASM_MP"] = "1"
        # El mod se niega a escribir en la carpeta de datos de la historia (aislamiento SP): su clave
        # de identidad va en una carpeta propia de Bease. Variable tomada del propio americasm.asi.
        try:
            store = bease_americasm._store(DATA_DIR)
            os.makedirs(store, exist_ok=True)
            env["AMERICASM_IDENTITY_KEY"] = os.path.join(store, "identity.key")
        except OSError:
            pass
    try:
        hw = detect_hardware()
    except Exception:  # noqa: BLE001
        hw = {}
    ok, msg = set_console_detail(console, str(hw.get("gpu_vendor") or "").strip().upper() == "NVIDIA")
    if not ok:
        cheat_lock(False)
        return False, msg
    try:
        cfg["console"] = console
        write_config(cfg)
    except OSError:
        pass
    try:
        _repair_cmd_dirs(force=True)
    except Exception:  # noqa: BLE001
        pass
    global LAUNCH_CHEATS
    LAUNCH_CHEATS = "americasm" if americasm else cheats
    try:
        subprocess.Popen(cmd, cwd=base, env=env,
                         creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        cheat_lock(False)
        LAUNCH_CHEATS = None
        return False, _t(f"No se pudo lanzar: {exc}", f"Could not launch: {exc}")
    if cheats is not None:
        watch_session()
    label = {"x": "Series X", "s": "Series S", "ps5": "PS5 Pro"}[console]
    shown = display.upper()
    if console == "ps5" and 0 < float(hw.get("vram_gb") or 0) < 11.5:
        return True, _t(f"Lanzando {shown} (PS5 Pro). Aviso: pide 12 GB de VRAM.",
                        f"Launching {shown} (PS5 Pro). Warning: it needs 12 GB of VRAM.")
    return True, _t(f"Lanzando {shown} ({label})...", f"Launching {shown} ({label})...")


def stop_game() -> tuple[bool, str]:
    """Cierra el launcher y el juego: primero con educacion, y lo que siga vivo se termina a la fuerza."""
    det = _launcher_details(None, read_config())
    names = _launcher_process_names(det)
    if not names:
        return True, _t("No había ningún juego abierto.", "The game was not running.")
    display = str(det.get("name") or "Launcher")
    if det.get("kind") != "bogdy":
        names.append(os.path.splitext(GTA_EXE)[0])  # el juego es un proceso aparte del launcher
    safe_names = []
    for stem in names:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "", stem) or stem
        if safe.casefold() not in [n.casefold() for n in safe_names]:
            safe_names.append(safe)
    arr = ",".join("'" + n.replace("'", "''") + "'" for n in safe_names)
    ps = (
        f"$n = @({arr}); "
        "$p = @(Get-Process -Name $n -ErrorAction SilentlyContinue); "
        "if(-not $p){ 'notrunning'; exit } "
        "$p | ForEach-Object { try { $_.CloseMainWindow() | Out-Null } catch {} }; "
        "$end = (Get-Date).AddSeconds(4); "
        "while((Get-Date) -lt $end -and (Get-Process -Name $n -ErrorAction SilentlyContinue)){ Start-Sleep -Milliseconds 200 }; "
        "$left = @(Get-Process -Name $n -ErrorAction SilentlyContinue); "
        "if(-not $left){ 'closed'; exit } "
        "$left | ForEach-Object { try { Stop-Process -Id $_.Id -Force -ErrorAction Stop } catch {} }; "
        "Start-Sleep -Milliseconds 700; "
        "if(Get-Process -Name $n -ErrorAction SilentlyContinue){ 'failed' } else { 'killed' }"
    )
    r = _run(["powershell", "-NoProfile", "-Command", ps], timeout=30)
    res = (r.stdout or "").strip().lower().splitlines()[-1:] or [""]
    res = res[0]
    if res == "closed":
        return True, _t(f"{display} se ha cerrado.", f"{display} was closed.")
    if res == "killed":
        return True, _t(f"{display} no respondía y se ha terminado el proceso.",
                        f"{display} was not responding and its process was terminated.")
    if res == "notrunning":
        return True, _t(f"{display} no estaba abierto.", f"{display} was not running.")
    return False, _t("No se pudo detener el juego (puede que necesite permisos de administrador).",
                     "Could not stop the game (it may need administrator rights).")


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


_CALM = {"neural_rendering": "off", "ray_reconstruction": "off", "frame_generation": "off", "frame_warp": "off"}
_ISSUE_RECOMMENDED = {
    "dlss_streamline": {"frame_generation": "off", "frame_warp": "off"},
    "gpu_pipeline": {"async_compute_enabled": "off", "transfer_queues_enabled": "off"},
    "hitches": {"upscaler_mode": "performance", "rt_local_shadows": "low", "rt_directional_shadows": "low",
                "rt_dynamic_shadows": "off", "volumetrics_lighting_quality": "low", "reflection_quality": "low"},
    "vram_pressure": {"texture_detail": "2 levels down", "frame_generation": "off", "neural_rendering": "off",
                      "ray_reconstruction": "off"},
    "crash": _CALM,
    "stall": {**_CALM, "rt_dynamic_shadows": "off"},
}


def apply_issue_fix(issue_id: object) -> tuple[bool, str, list[str]]:
    """Aplica el ajuste recomendado de un problema detectado (nunca los valores que mande la web)."""
    issue = next((i for i in read_log().get("issues") or [] if i.get("id") == str(issue_id)), None)
    if issue is None:
        return False, _t("Ese problema ya no aparece en el registro.", "That issue is no longer in the log."), []
    keys = issue.get("keys") or []
    if keys:
        if game_running():
            return False, _t("Cierra el juego antes de editar los ajustes.",
                             "Close the game before editing the settings."), []
        with _STATE_LOCK:
            if not os.path.isfile(SETTINGS):
                return False, _t("No se encontró settings.ini.", "settings.ini was not found."), []
            try:
                lines = _read_lines_strict(SETTINGS)
                names = "|".join(re.escape(k) for k in keys)
                kept = [ln for ln in lines if not re.match(rf"^\s*(?:{names})\s*=", ln)]
                if len(kept) == len(lines):
                    return True, _t("Esas claves ya no están.", "Those keys are already gone."), []
                shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
                _write_lines(SETTINGS, kept)
            except (OSError, UnicodeError) as exc:
                return False, str(exc), []
        return True, _t("Claves desconocidas quitadas (con copia).", "Unknown keys removed (with backup)."), list(keys)
    if not issue.get("recommended"):
        return False, _t("Este problema no tiene ajuste automático.", "This issue has no automatic setting."), []
    return save_settings(issue["recommended"])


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
        page = _page_names()
        fx.append({"text": _t(f"Revisa {page['graphics']} y {page['advanced']}.",
                              f"Check {page['graphics']} and {page['advanced']}."),
                   "action": "settings"})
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
        "recommended": _preset_settings(_ISSUE_RECOMMENDED.get(str(issue_id), {})),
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
    page = _page_names()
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
            "settings_unknown_keys", "warn",
            _t("Claves desconocidas en settings.ini", "Unknown keys in settings.ini"),
            _t(f"{len(settings_hits)} l\u00edneas de settings.ini con claves que VODKA ignora: {key_txt}.",
               f"{len(settings_hits)} line(s) in settings.ini with keys that VODKA ignores: {key_txt}."),
            len(settings_hits), [h[0] for h in settings_hits[-_ISSUE_EXAMPLES_MAX:]],
            [{"text": _t(f"Quita o corrige esas claves en {page['advanced']}",
                         f"Remove or fix those keys in {page['advanced']}"), "action": "raw"}],
        )
        buckets["settings_unknown_keys"]["keys"] = keys
    if dlss_hits:
        buckets["dlss_streamline"] = _make_issue(
            "dlss_streamline", "warn",
            _t("Avisos de DLSS / Streamline", "DLSS / Streamline warnings"),
            _t(f"{len(dlss_hits)} avisos de Streamline/DLSS en la \u00faltima sesi\u00f3n (backbuffer o generaci\u00f3n de fotogramas).",
               f"{len(dlss_hits)} Streamline/DLSS warnings in the last session (backbuffer or frame generation)."),
            len(dlss_hits), dlss_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": _t(f"Ajusta DLSS y la generaci\u00f3n de fotogramas en {page['graphics']}, o prueba sin FG",
                         f"Adjust DLSS and frame generation in {page['graphics']}, or try without FG"),
              "action": "settings"},
             {"text": _t(f"Revisa las claves de DLSS/Streamline en {page['advanced']}",
                         f"Check the DLSS/Streamline keys in {page['advanced']}"), "action": "raw"}],
        )
    if gpu_hits:
        buckets["gpu_pipeline"] = _make_issue(
            "gpu_pipeline", "warn",
            _t("Avisos de pipeline gr\u00e1fico", "Graphics pipeline warnings"),
            _t(f"{len(gpu_hits)} avisos de pipeline/descriptores (root signature, host view heap u over-budget).",
               f"{len(gpu_hits)} pipeline/descriptor warnings (root signature, host view heap or over-budget)."),
            len(gpu_hits), gpu_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": _t(f"Revisa {page['graphics']} y {page['advanced']}, y reinicia VODKA",
                         f"Check {page['graphics']} and {page['advanced']}, then restart VODKA"), "action": "settings"},
             {"text": _t(f"Comprueba que no haya claves raras en {page['advanced']}",
                         f"Make sure there are no strange keys in {page['advanced']}"), "action": "raw"}],
        )
    if shader_hits:
        buckets["shader_policy"] = _make_issue(
            "shader_policy", "warn",
            _t("Shaders o DLL rechazados por el host", "Shaders or DLLs rejected by the host"),
            _t(f"{len(shader_hits)} avisos de shaders o DLL rechazados por la pol\u00edtica del host.",
               f"{len(shader_hits)} warnings about shaders or DLLs rejected by the host policy."),
            len(shader_hits), shader_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": _t(f"Revisa la carpeta shader-replace y {page['advanced']}",
                         f"Check the shader-replace folder and {page['advanced']}"), "action": "raw"},
             {"text": _t("Revisa los mods instalados si el aviso viene de una DLL",
                         "Check the installed mods if the warning comes from a DLL"), "action": "mods"}],
        )
    fps_val = info.get("fps") if isinstance(info, dict) else None
    fps_low = isinstance(fps_val, (int, float)) and not isinstance(fps_val, bool) and float(fps_val) < 30.0
    if hitch_lines or fps_low or fps_low_lines:
        parts: list[str] = []
        en_parts: list[str] = []
        if hitch_lines:
            parts.append(f"{len(hitch_lines)} tirones (hitch: frame interval)")
            en_parts.append(f"{len(hitch_lines)} hitches (hitch: frame interval)")
        if fps_low:
            parts.append(f"FPS medio bajo ({float(fps_val):g} fps)")
            en_parts.append(f"Low average FPS ({float(fps_val):g} fps)")
        elif fps_low_lines:
            parts.append("FPS por debajo de 30")
            en_parts.append("FPS below 30")
        count = len(hitch_lines) or len(fps_low_lines) or 1
        ex_lines = (hitch_lines + fps_low_lines)[-_ISSUE_EXAMPLES_MAX:]
        buckets["hitches"] = _make_issue(
            "hitches", "warn", _t("Tirones o FPS bajos", "Hitches or low FPS"),
            _t("; ".join(parts) + " en la \u00faltima sesi\u00f3n.",
               "; ".join(en_parts) + " in the last session."),
            count, ex_lines,
            [{"text": _t(f"Baja el preset o la calidad en {page['graphics']}",
                         f"Lower the preset or quality in {page['graphics']}"), "action": "settings"}],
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
                "vram_pressure", "warn",
                _t("Presi\u00f3n de memoria de v\u00eddeo (VRAM)", "Video memory pressure (VRAM)"),
                _t("La \u00faltima tarjeta de memoria indica presi\u00f3n de VRAM: ",
                   "The latest memory card shows VRAM pressure: ")
                + ", ".join(f"{k}={v}" for k, v in vals) + ".",
                max(v for _k, v in vals), [card_line] if card_line else [],
                [{"text": _t(f"Baja texturas, resoluci\u00f3n o generaci\u00f3n de fotogramas en {page['graphics']}",
                             f"Lower textures, resolution or frame generation in {page['graphics']}"),
                  "action": "settings"}],
            )
    if dualsense_hits:
        buckets["dualsense_haptics"] = _make_issue(
            "dualsense_haptics", "warn",
            _t("DualSense sin h\u00e1pticas por USB", "DualSense without haptics over USB"),
            _t(f"{len(dualsense_hits)} avisos: no se encontr\u00f3 el endpoint de audio del DualSense.",
               f"{len(dualsense_hits)} warnings: the DualSense audio endpoint was not found."),
            len(dualsense_hits), dualsense_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": _t("Conecta el mando DualSense por USB", "Connect the DualSense controller over USB"),
              "action": ""}],
        )
    if error_hits:
        buckets["generic_errors"] = _make_issue(
            "generic_errors", "bad", _t("Errores en la \u00faltima sesi\u00f3n", "Errors in the last session"),
            _t(f"{len(error_hits)} l\u00edneas ERROR no clasificadas en la \u00faltima sesi\u00f3n.",
               f"{len(error_hits)} unclassified ERROR lines in the last session."),
            len(error_hits), error_hits[-_ISSUE_EXAMPLES_MAX:],
            [{"text": _t("Exporta los logs para revisarlos", "Export the logs to review them"), "action": "logs"},
             {"text": _t(f"Revisa {page['the_graphics']} en busca de valores raros",
                         f"Check {page['the_graphics']} for strange values"), "action": "settings"}],
        )

    # crashes.log: mismo directorio que SETTINGS; solo si es de esta sesion (o no hay log).
    try:
        crash_path = os.path.join(os.path.dirname(SETTINGS), "crashes.log")
        crash_lines, crash_mtime = _read_tail_lines(crash_path)
        if crash_lines and crash_mtime is not None and (log_mtime is None or crash_mtime >= log_mtime):
            hits = [ln for ln in crash_lines if "unhandled exception" in ln.lower()]
            if hits:
                buckets["crash"] = _make_issue(
                    "crash", "bad", _t("Cierre inesperado (crash)", "Unexpected shutdown (crash)"),
                    _t(f"{len(hits)} excepci\u00f3n(es) no controlada(s) en crashes.log de la \u00faltima sesi\u00f3n.",
                       f"{len(hits)} unhandled exception(s) in crashes.log from the last session."),
                    len(hits), hits[-_ISSUE_EXAMPLES_MAX:],
                    [{"text": _t(f"Restaura una copia de seguridad de settings.ini en {page['backups']}",
                                 f"Restore a settings.ini backup in {page['backups']}"), "action": "backups"},
                     {"text": _t("Exporta los logs para revisarlos", "Export the logs to review them"),
                      "action": "logs"}],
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
                    "stall", "bad", _t("Cuelgue (stall) detectado", "Hang (stall) detected"),
                    _t(f"{len(hits)} marcas de stall en stalls.log de la \u00faltima sesi\u00f3n.",
                       f"{len(hits)} stall markers in stalls.log from the last session."),
                    len(hits), hits[-_ISSUE_EXAMPLES_MAX:],
                    [{"text": _t(f"Baja los ajustes en {page['graphics']}", f"Lower the settings in {page['graphics']}"),
                      "action": "settings"},
                     {"text": _t(f"Restaura una copia de seguridad en {page['backups']}",
                                 f"Restore a backup in {page['backups']}"), "action": "backups"}],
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
                    "summary": _clip240(_t(f"{len(bad)} problema(s) grave(s) detectado(s) en crashes.log.",
                                           f"{len(bad)} serious issue(s) detected in crashes.log."))}
        if warns:
            return {"status": "warn",
                    "summary": _clip240(_t(f"{len(warns)} aviso(s) detectado(s).",
                                           f"{len(warns)} warning(s) detected."))}
        return {"status": "ok",
                "summary": _t("Sin datos de sesi\u00f3n todav\u00eda.", "No session data yet.")}
    if bad or errors:
        nb, nw = len(bad), len(warns)
        if nb:
            es_summary = (f"{nb} problema{'s' if nb != 1 else ''} grave{'s' if nb != 1 else ''} y "
                          f"{nw} aviso{'s' if nw != 1 else ''} en la \u00faltima sesi\u00f3n.")
            en_summary = (f"{nb} serious issue{'s' if nb != 1 else ''} and "
                          f"{nw} warning{'s' if nw != 1 else ''} in the last session.")
            summary = _t(es_summary, en_summary)
        else:
            es_summary = (f"{nw} aviso{'s' if nw != 1 else ''} y errores en la \u00faltima sesi\u00f3n.")
            en_summary = (f"{nw} warning{'s' if nw != 1 else ''} and errors in the last session.")
            summary = _t(es_summary, en_summary)
        return {"status": "bad", "summary": _clip240(summary)}
    if warns or hitches or warnings:
        n = len(warns)
        if n:
            es_summary = f"{n} aviso{'s' if n != 1 else ''} en la \u00faltima sesi\u00f3n."
            en_summary = f"{n} warning{'s' if n != 1 else ''} in the last session."
            summary = _t(es_summary, en_summary)
        else:
            summary = _t("Sin problemas graves; hay avisos en la \u00faltima sesi\u00f3n.",
                         "No serious issues; there are warnings in the last session.")
        return {"status": "warn", "summary": _clip240(summary)}
    return {"status": "ok", "summary": _t("Sin problemas detectados en la \u00faltima sesi\u00f3n.",
                                          "No issues detected in the last session.")}


def read_log(max_bytes: int = 380_000) -> dict:
    info: dict = {
        "exists": False, "mtime": None, "fps": None, "ms_frame": None, "fps_history": [],
        "card": None, "dlss": None, "water": None, "frame_gen": None, "errors": [],
        "warnings": 0, "hitches": 0, "updated": None,
        "issues": [], "diagnosis": {"status": "ok",
                                    "summary": _t("Sin datos de sesi\u00f3n todav\u00eda.", "No session data yet.")},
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
        info["diagnosis"] = {"status": "ok",
                             "summary": _t("Sin datos de sesión todavía.", "No session data yet.")}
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


def sixm_summary() -> dict:
    if _sixm is None:
        return {"available": False, "error": _SIXM_IMPORT_ERROR}
    try:
        res = _sixm.quick_summary()
        res["available"] = True
        return res
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": str(exc)}


def sixm_dispatch(method: str, path: str, data: dict | None = None) -> tuple[int, dict]:
    if _sixm is None:
        return 503, {"ok": False, "error": "sixm_unavailable", "message": _SIXM_IMPORT_ERROR}
    try:
        return _sixm.dispatch(method, path, data or {})
    except Exception as exc:  # noqa: BLE001
        return 500, {"ok": False, "error": "sixm_error", "message": str(exc)}


def modwebs_dispatch(method: str, path: str, query: dict | None = None,
                     data: dict | None = None) -> tuple[int, dict]:
    if _modsweb is None:
        return 500, {
            "ok": False, "error": "internal",
            "message": _t("El modulo de webs de mods no esta disponible.",
                          "The mod websites module is not available."),
        }
    try:
        return _modsweb.dispatch(method, path, query or {}, data or {})
    except Exception:  # noqa: BLE001
        return 500, {
            "ok": False, "error": "internal",
            "message": _t("No se pudo procesar la solicitud de mods.",
                          "Could not process the mods request."),
        }


def state() -> dict:
    running = game_running()
    cfg = read_config()
    return {
        "ok": True,
        "game_running": running,
        "playtime_s": playtime_seconds(),
        "last_console": read_config().get("console") or "",
        "settings": read_settings(),
        "stream_budget": read_stream_budget(),
        "allowed": ALLOWED,
        "log": read_log(),
        "console_default": "x",
        "paths": {"base": base_dir(), "settings": SETTINGS, "log": log_path()},
        "launcher": launcher_info(),
        "vodka_found": _looks_vodka_dir(base_dir()),
        "version": read_version(),
        "vodka_version": vodka_version(),
        "setup_done": bool(cfg.get("setup_done")),
        "packs": pack_flags(cfg),
        "preset": cfg.get("preset"),
        "theme": read_prefs().get("theme", "light-blue"),
        "lang": read_prefs().get("lang", "es"),
        "overlay": overlay_state(read_prefs()),
        "online": online_summary(),
        "sixm": sixm_summary(),
        "menyoo": menyoo_status(),
        "custom_configs": custom_configs_list(),
        "custom_active": custom_configs_active(),
    }


# ----------------------------------------------------------------------------- updates / changelog
VERSION_FILE = os.path.join(APP_DIR, "VERSION")
CHANGELOG_FILE = os.path.join(APP_DIR, "changelog.json")
CHANGELOG_EN_FILE = os.path.join(APP_DIR, "changelog_en.json")
UPDATE_CONFIG_FILE = os.path.join(APP_DIR, "update_config.json")
DEFAULT_MANIFEST_URL = "https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json"


def read_version() -> str:
    try:
        with open(VERSION_FILE, "r", encoding="utf-8") as fh:
            return fh.read().strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _read_changelog_list(path: str) -> list:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except Exception:  # noqa: BLE001
        return []


def read_local_changelog() -> list:
    if _ui_lang() == "en":
        en = _read_changelog_list(CHANGELOG_EN_FILE)
        if en:
            return en
    return _read_changelog_list(CHANGELOG_FILE)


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
            return {"ok": False, "error": _t("La URL debe empezar por http:// o https://",
                                             "The URL must start with http:// or https://")}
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
            return {**base, "ok": False,
                    "error": _t("El manifiesto no contiene 'version'.",
                                "The manifest does not contain 'version'.")}
        latest = str(data.get("version", "")).strip()
        base["latest"] = latest
        base["behind"] = _version_tuple(latest) > _version_tuple(current)
        lang_en = _ui_lang() == "en"
        notes_en = data.get("notes_en")
        if lang_en and isinstance(notes_en, str) and notes_en.strip():
            base["notes"] = notes_en
        else:
            base["notes"] = str(data.get("notes", "") or "")
        base["download_url"] = data.get("download_url") or None
        base["bease"] = {"current": current, "latest": latest, "behind": base["behind"],
                         "notes": base["notes"], "download_url": base["download_url"]}
        changelog_en = data.get("changelog_en")
        if lang_en and isinstance(changelog_en, list) and changelog_en:
            base["changelog"] = changelog_en
        elif isinstance(data.get("changelog"), list) and data["changelog"]:
            base["changelog"] = data["changelog"]
        v = data.get("vodka") if isinstance(data.get("vodka"), dict) else {}
        if v.get("version"):
            vl = str(v.get("version")).strip()
            v_notes_en = v.get("notes_en")
            if lang_en and isinstance(v_notes_en, str) and v_notes_en.strip():
                v_notes = v_notes_en
            else:
                v_notes = str(v.get("notes", "") or "")
            base["vodka"] = {
                "current": vcur, "latest": vl, "behind": _version_tuple(vl) > _version_tuple(vcur),
                "notes": v_notes, "download_url": v.get("download_url") or None,
            }
        return base
    except Exception as exc:  # noqa: BLE001
        return {**base, "ok": False, "error": str(exc)}


# ----------------------------------------------------------------------------- exportar logs
EXPORT_DIR = (os.path.join(BEASE_HOME, "exportaciones") if BEASE_HOME
              else os.path.join(os.path.expanduser("~"), "Documents", "Bease exportaciones"))


def _safe_read(path: str, limit: int = 8_000_000) -> bytes | None:
    try:
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as fh:
            return fh.read(limit)
    except OSError:
        return None


_LOG_SKIP = {"edge-profile", "ebwebview", "webview2", "bogdy-cache", "cache", "shader-replace", "streamline", "dlss",
             "d3d12", "fsr", "mfg", "python", "vendor", "web", "node_modules", "exportaciones"}
_LOG_SECRET = re.compile(rb"(?i)((?:token|password|passwd|secret|authorization|bearer|identity[_ ]?key)[\"'=: ]+)[^\s\"',;]{4,}")


def _log_roots() -> list[tuple[str, str, int]]:
    """(carpeta del zip, carpeta del PC, niveles)."""
    local, roaming = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    bease = os.path.join(local, "Bease")
    roots = []
    launchers = os.path.join(bease, "launchers")
    try:
        roots += [("launchers/" + e.name, e.path, 5) for e in os.scandir(launchers) if e.is_dir()]
    except OSError:
        pass
    for lid, path in bease_launchers._registry(sys.modules[__name__]).items():
        roots.append(("launchers/" + re.sub(r"[^A-Za-z0-9_-]", "_", str(lid)), str(path), 5))
    roots += [("launcher-actual", base_dir(), 5), ("larp", os.path.join(local, "larp"), 5),
              ("bogdy", os.path.join(local, "VIctoryBogdy"), 5), ("bease", bease, 3), ("bease-datos", DATA_DIR, 4),
              ("vodka-rdna", os.path.join(roaming, "app.vglalala.vodka-rdna"), 4)]
    gta = gta_dir()
    if gta:
        roots.append(("juego", gta, 2))
    own = bease_launchers.own_command(base_dir())
    if own and own["env"].get("DARNER_HOME"):
        roots.append(("bengine", own["env"]["DARNER_HOME"], 3))
    return [r for r in roots if r[1] and os.path.isdir(r[1])]


def _is_log(name: str) -> bool:
    low = name.lower()
    return low.endswith((".log", ".jsonl", ".launch.json")) or (low.endswith(".txt") and "log" in low) or low == "history.json"


def _all_logs(per_root: int = 20, per_file: int = 1_500_000, total: int = 40_000_000) -> list[tuple[str, bytes]]:
    """Los registros mas recientes de cada sitio. Sin volcados de memoria y con las claves tapadas."""
    out, seen, used = [], set(), 0
    for label, top, depth in _log_roots():
        found, queue = [], [(top, 1)]
        while queue and len(seen) < 4000:
            path, level = queue.pop(0)
            try:
                entries = list(os.scandir(path))
            except OSError:
                continue
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False):
                        # los launchers ya tienen su propia carpeta en el zip
                        if level < depth and e.name.lower() not in _LOG_SKIP and not (label == "bease" and e.name == "launchers"):
                            queue.append((e.path, level + 1))
                    elif _is_log(e.name) and os.path.normcase(os.path.abspath(e.path)) not in seen:
                        seen.add(os.path.normcase(os.path.abspath(e.path)))
                        found.append((e.stat().st_mtime, e.path))
                except OSError:
                    pass
        for _mtime, path in sorted(found, reverse=True)[:per_root]:
            try:
                with open(path, "rb") as fh:
                    size = fh.seek(0, os.SEEK_END)
                    fh.seek(max(0, size - per_file))  # de un registro largo interesa el final
                    data = _LOG_SECRET.sub(rb"\1[oculto]", fh.read())
            except OSError:
                continue
            if used + len(data) > total:
                continue
            used += len(data)
            out.append(("logs/%s/%s" % (label, os.path.relpath(path, top).replace(os.sep, "/")), data))
    bogdy = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VIctoryBogdy", "launcher", "config.json")
    data = _safe_read(bogdy, 200_000)
    if data is not None:
        out.append(("config/bogdy-launcher.json", data))
    return out


def _windows_crashes() -> str:
    """Lo que Windows anoto de los cierres del juego y los launchers en los ultimos 7 dias."""
    ps = (
        "$ErrorActionPreference='SilentlyContinue';"
        "Get-WinEvent -FilterHashtable @{LogName='Application';Id=1000,1001,1002;StartTime=(Get-Date).AddDays(-7)} -MaxEvents 400 |"
        "Where-Object { $_.Message -match 'victory|bogdy|game_scarlett|vodka|larp|tequila|bease|menyoo|sixm' } |"
        "Select-Object -First 25 | ForEach-Object { '--- ' + $_.TimeCreated.ToString('s') + ' id ' + $_.Id; $_.Message }"
    )
    return (_run(["powershell", "-NoProfile", "-Command", ps], timeout=40).stdout or "").strip()


_BOGDY_CACHE_LOCK = threading.Lock()
_PIPELINE_LIST = os.path.join("pipelines", "created-pipelines.bin")


def _bogdy_cache_dir(private: str) -> str:
    """La cache que usa Bogdy, con la misma regla que su launcher (cachesize.rs)."""
    try:
        with open(os.path.join(private, "launcher-cache-dir.txt"), encoding="utf-8") as fh:
            own = fh.read().strip()
    except (OSError, UnicodeDecodeError):
        own = ""
    if os.path.isabs(own) and os.path.basename(own) == "bogdy-cache" and os.path.isdir(os.path.dirname(own)):
        return own
    current, earlier = os.path.join(private, "bogdy-cache"), os.path.join(private, "larp-cache")
    return earlier if not os.path.isdir(current) and os.path.isdir(earlier) else current


def _is_link(path: str) -> bool:
    try:
        return bool(os.lstat(path).st_file_attributes & 0x400)
    except OSError:
        return False


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _drop_old_cache(path: str, keep: str) -> None:
    """Quita una copia anterior. Antes salva en keep la lista de pipelines si la suya es mayor."""
    try:
        if _is_link(path):  # enlace o union: se quita sin entrar
            os.rmdir(path)
            return
        mine, kept = os.path.join(path, _PIPELINE_LIST), os.path.join(keep, _PIPELINE_LIST)
        if _size(mine) > _size(kept):
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            os.replace(mine, kept)
        shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass  # queda para la proxima limpieza


def clear_bogdy_cache() -> dict:
    """Aparta la cache de pipelines de VIctory Bogdy; el juego crea otra al arrancar. Guarda solo la ultima copia."""
    local = os.environ.get("LOCALAPPDATA", "")
    nothing = {"ok": True, "cleared": False,
               "message": _t("No hay caché de Bogdy que limpiar.", "There is no Bogdy cache to clean.")}
    if not local:
        return nothing
    with _BOGDY_CACHE_LOCK:
        cache = _bogdy_cache_dir(os.path.join(local, "VIctoryBogdy"))
        if not os.path.isdir(cache):
            return nothing
        if any(name == bease_console.ENGINE for _pid, _ppid, name in bease_console.processes()):
            return {"ok": False, "error": _t("Cierra VIctory Bogdy antes de limpiar la caché.",
                                             "Close VIctory Bogdy before cleaning the cache.")}
        linked = _is_link(cache)
        if linked:  # llevada a otro disco con un enlace: se aparta lo de dentro y el enlace sigue valiendo
            cache = os.path.realpath(cache)
        old = cache + "-vieja"
        trash = f"{old}-{time.time_ns()}"
        try:
            if os.path.lexists(old):
                os.rename(old, trash)
            os.rename(cache, old)
        except OSError:
            if os.path.lexists(trash) and not os.path.lexists(old):
                os.rename(trash, old)
            return {"ok": False, "error": _t(
                "No se pudo apartar la caché. Cierra el juego y el launcher de Bogdy y prueba otra vez.",
                "Could not move the cache. Close the game and the Bogdy launcher and try again.")}
        if linked:
            try:
                os.mkdir(cache)
            except OSError:
                pass
        parent, prefix = os.path.dirname(old), os.path.basename(old) + "-"
        try:
            leftovers = [e.path for e in os.scandir(parent)
                         if e.name.startswith(prefix) and e.name[len(prefix):].isdigit()]
        except OSError:
            leftovers = []
        for path in leftovers:
            _drop_old_cache(path, old)
    return {"ok": True, "cleared": True, "message": _t(
        "Caché de Bogdy limpiada. El próximo arranque tardará más.",
        "Bogdy cache cleaned. The next start will take longer.")}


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
            for arc, data in _all_logs():
                add_bytes(arc, data)
            add_text("sistema/cierres-windows.txt",
                     _windows_crashes() or _t("Windows no tiene cierres anotados de estos programas.",
                                              "Windows has no crashes recorded for these programs."))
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
            add_text("sistema/resumen-sistema.txt",
                     _t("Bease · resumen del sistema\n\n", "Bease · system summary\n\n")
                     + ((r.stdout or "").strip()
                        or _t("(sin datos del sistema)", "(no system data)")) + "\n")
            export_stamp = _dt.datetime.now().strftime('%d/%m/%Y %H:%M:%S')
            add_text("LEEME.txt",
                     _t("Exportación de logs de Bease\n", "Bease log export\n")
                     + _t(f"Generada: {export_stamp}\n\n", f"Generated: {export_stamp}\n\n")
                     + _t("Contenido:\n", "Contents:\n")
                     + _t("- logs/: registros de todos los launchers, del juego, de Menyoo y de Bease.\n"
                          "- sistema/cierres-windows.txt: cierres que Windows anotó.\n"
                          "- config/: settings.ini, launcher-config.json y lanzadores .cmd.\n"
                          "- bease/: preferencias, config de actualizaciones, versión y estado analizado.\n"
                          "- sistema/: resumen de hardware y sistema operativo.\n",
                          "- logs/: logs from every launcher, the game, Menyoo and Bease.\n"
                          "- sistema/cierres-windows.txt: crashes recorded by Windows.\n"
                          "- config/: settings.ini, launcher-config.json and .cmd launchers.\n"
                          "- bease/: preferences, update config, version and analyzed state.\n"
                          "- sistema/: hardware and operating system summary.\n"))
        return {"ok": True, "path": zip_path, "name": os.path.basename(zip_path), "dir": EXPORT_DIR,
                "size": os.path.getsize(zip_path), "files": files}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": _t(f"No se pudo exportar: {exc}",
                                        f"Could not export: {exc}")}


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
                "message": _t(f"Configuraci\u00f3n exportada: {name}", f"Configuration exported: {name}")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": _t(f"No se pudo exportar la configuraci\u00f3n: {exc}",
                                        f"Could not export the configuration: {exc}")}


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
_MIGRATE_OWN_REASON_EN = "This is Bease's current configuration."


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
            return False, _t("El archivo no existe o no es un archivo regular.",
                             "The file does not exist or is not a regular file.")
    except OSError:
        return False, _t("No se pudo leer el archivo.", "Could not read the file.")
    if _same_path(path, SETTINGS):
        return False, _t(_MIGRATE_OWN_REASON, _MIGRATE_OWN_REASON_EN)
    if size > MIGRATE_MAX_BYTES:
        return False, _t("El archivo supera 2 MiB.", "The file exceeds 2 MiB.")
    try:
        with open(path, "rb") as fh:
            data = fh.read(MIGRATE_MAX_BYTES + 1)
        if len(data) > MIGRATE_MAX_BYTES:
            return False, _t("El archivo supera 2 MiB.", "The file exceeds 2 MiB.")
        data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return False, _t("El archivo no es UTF-8 válido.", "The file is not valid UTF-8.")
    except OSError:
        return False, _t("No se pudo leer el archivo.", "Could not read the file.")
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
    if not _is_known_setting_key(key):
        return _t("Clave desconocida en el catálogo de Bease.",
                  "Unknown key in the Bease catalog.")
    return _t("Valor no permitido en Bease.", "Value not allowed in Bease.")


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
        entry["reason"] = _t("No se pudo leer el archivo.", "Could not read the file.")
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
                if not _is_valid_setting_value(key, val):
                    skipped.append({"key": key, "value": val, "reason": _skip_reason(key, val)})
            if skipped:
                entry["skipped"] = skipped
        except (OSError, UnicodeDecodeError):
            entry["importable"] = False
            entry["reason"] = _t("No se pudo leer el archivo como texto UTF-8.",
                                 "Could not read the file as UTF-8 text.")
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
        seen: list[str] = [SETTINGS]
        for root, tag in ((vodka_dirs(base)[0], ""), (os.path.join(base, "data"), " (portable)"),
                          (_local_larp("data"), " (LocalAppData)")):
            try:
                names = sorted(os.listdir(root), key=str.lower)
            except OSError:
                continue
            for name in names:
                p = os.path.join(root, name, "settings.ini")
                if _is_reparse_or_link(os.path.dirname(p)) or _is_reparse_or_link(p) or not os.path.isfile(p):
                    continue
                if any(_same_path(p, other) for other in seen):
                    continue
                seen.append(p)
                vodka_profiles.append(_migrate_profile_entry(p, name + tag, "vodka", meta_v))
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
        return {"ok": False, "error": _t("Indica una ruta de carpeta absoluta y válida.",
                                         "Provide a valid absolute folder path.")}
    try:
        if not os.path.isdir(raw):
            return {"ok": False, "error": _t("La carpeta indicada no existe.",
                                             "The specified folder does not exist.")}
        root_abs = os.path.abspath(raw)
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo leer la carpeta: {exc}",
                                         f"Could not read the folder: {exc}")}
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
    elif all((not e.get("importable"))
             and e.get("reason") in (_MIGRATE_OWN_REASON, _MIGRATE_OWN_REASON_EN)
             for e in entries):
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
            return False, 0, "", _t("settings.ini no usa UTF-8 válido; no se modificó.",
                                    "settings.ini is not valid UTF-8; it was not modified.")
        except OSError as exc:
            return False, 0, "", _t(f"No se pudo leer settings.ini: {exc}",
                                    f"Could not read settings.ini: {exc}")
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
        values = {_file_key(k): v for k, v in values.items()}
        if bease_launchers.own_command(base_dir()):
            positions = {}
            for i, ln in enumerate(lines):
                m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=", ln)
                if m:
                    positions.setdefault(_file_key(m.group(1)), []).append(i)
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
            return False, 0, "", _t(f"No se pudo guardar settings.ini: {exc}",
                                    f"Could not save settings.ini: {exc}")
    return True, applied, backup_path, ""


def migrate_config(data: dict) -> tuple[int, dict]:
    """Vista previa o aplicacion de la configuracion importada (solo escribe en SETTINGS)."""
    if not isinstance(data, dict):
        return 400, {"ok": False, "error": _t("Solicitud no válida.", "Invalid request.")}
    if not os.path.isfile(SETTINGS):
        return 400, {"ok": False, "error": _t("No se encontró settings.ini de Bease.",
                                              "Bease settings.ini was not found.")}
    apply = bool(data.get("apply"))
    source_id = ""
    profile_name = ""
    target_path = ""
    raw_path = data.get("path")
    if isinstance(raw_path, str) and _clean_dir(raw_path):
        p = _clean_dir(raw_path)
        if not os.path.isabs(p):
            return 400, {"ok": False, "error": _t("La ruta debe ser absoluta.",
                                                  "The path must be absolute.")}
        if not p.lower().endswith(".ini"):
            return 400, {"ok": False, "error": _t("El archivo debe ser un .ini.",
                                                  "The file must be a .ini.")}
        if not os.path.isfile(p):
            return 400, {"ok": False, "error": _t("El archivo indicado no existe.",
                                                  "The specified file does not exist.")}
        if _same_path(p, SETTINGS):
            return 400, {"ok": False, "error": _t(_MIGRATE_OWN_REASON, _MIGRATE_OWN_REASON_EN)}
        try:
            if os.stat(p).st_size > MIGRATE_MAX_BYTES:
                return 400, {"ok": False, "error": _t("El archivo supera 2 MiB.",
                                                      "The file exceeds 2 MiB.")}
            with open(p, "r", encoding="utf-8", errors="strict") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            return 400, {"ok": False, "error": _t("El archivo no es UTF-8 válido.",
                                                  "The file is not valid UTF-8.")}
        except OSError as exc:
            return 400, {"ok": False, "error": _t(f"No se pudo leer el archivo: {exc}",
                                                  f"Could not read the file: {exc}")}
        target_path = os.path.abspath(p)
        profile_name = os.path.splitext(os.path.basename(target_path))[0]
        source_id = "custom"
    else:
        src = data.get("source")
        src = src.strip().lower() if isinstance(src, str) else ""
        if src not in ("miolauncher", "vodka"):
            return 400, {"ok": False,
                         "error": _t("Indica una fuente válida (miolauncher o vodka) o una ruta.",
                                     "Provide a valid source (miolauncher or vodka) or a path.")}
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
                return 400, {"ok": False, "error": _t("Ese perfil no existe en la fuente indicada.",
                                                      "That profile does not exist in the specified source.")}
            return 400, {"ok": False,
                         "error": _t("No se encontraron configuraciones en la fuente indicada.",
                                     "No configurations were found in the specified source.")}
        if not chosen.get("importable"):
            reason = chosen.get("reason") or _t("no disponible.", "not available.")
            return 400, {"ok": False,
                         "error": _t(f"No se puede importar ese perfil: {reason}",
                                     f"That profile cannot be imported: {reason}")}
        target_path = str(chosen.get("path") or "")
        profile_name = str(chosen.get("profile") or profile)
        source_id = src
        try:
            with open(target_path, "r", encoding="utf-8", errors="strict") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            return 400, {"ok": False, "error": _t(f"No se pudo leer el archivo de configuración: {exc}",
                                                  f"Could not read the configuration file: {exc}")}

    if apply and game_running():
        return 409, {"ok": False, "error": _t("Cierra VODKA antes de migrar la configuración.",
                                              "Close VODKA before migrating the configuration.")}

    cur = read_settings()
    changes: list[dict] = []
    skipped_preview: list[dict] = []
    skipped_apply: list[dict] = []
    apply_values: dict[str, str] = {}
    same_count = 0
    for key, val in _parse_settings_text(text).items():
        if _is_known_setting_key(key):
            current = cur.get(key, "")
            if _is_valid_setting_value(key, val):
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
        es_msg = (f"Configuración migrada: {applied} ajuste{'s' if applied != 1 else ''} "
                  f"aplicado{'s' if applied != 1 else ''}.")
        en_msg = (f"Configuration migrated: {applied} setting{'s' if applied != 1 else ''} "
                  f"applied.")
        if skipped_apply:
            es_msg += (f" {len(skipped_apply)} clave{'s' if len(skipped_apply) != 1 else ''} "
                       f"omitida{'s' if len(skipped_apply) != 1 else ''}.")
            en_msg += (f" {len(skipped_apply)} key{'s' if len(skipped_apply) != 1 else ''} "
                       f"skipped.")
        msg = _t(es_msg, en_msg)
    else:
        msg = _t("Sin cambios: los ajustes ya coinciden con la configuración de Bease.",
                 "No changes: the settings already match Bease's configuration.")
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
    threading.Thread(target=_hotpatch_background, daemon=True).start()
    return data


def feedback_prompt() -> dict:
    data = read_feedback()
    answered = data.get("answered") in ("yes", "no")
    show = (not answered) and (not data.get("pending")) and data.get("launches") in PROMPT_LAUNCHES
    return {"ok": True, "show": show, "launches": data.get("launches", 0), "answered": answered}


def submit_feedback(vote: object) -> dict:
    vote = str(vote or "").strip().lower()
    if vote not in ("yes", "no"):
        return {"ok": False, "error": _t("Voto no válido.", "Invalid vote.")}
    with _FEEDBACK_LOCK:
        data = read_feedback()
        if data.get("answered") in ("yes", "no"):
            return {"ok": True, "already": True, "counted": False,
                    "message": _t("Gracias, ya habías votado.", "Thanks, you already voted.")}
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
    msg = _t("¡Gracias por tu voto!" if counted else "¡Gracias! Tu voto se enviará cuando haya conexión.",
             "Thanks for your vote!" if counted else "Thanks! Your vote will be sent when there is a connection.")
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


_HW_LOCK = threading.Lock()


def detect_hardware(force: bool = False) -> dict:
    with _HW_LOCK:  # la precarga del arranque y /api/state no lanzan PowerShell dos veces
        return _detect_hardware(force)


def _detect_hardware(force: bool) -> dict:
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
    rdna = ""
    if vendor == "AMD":
        m_rx = re.search(r"\bRX\s*([679])\d{3}\b", up)
        if m_rx:
            rdna = {"6": "rdna2", "7": "rdna3", "9": "rdna4"}.get(m_rx.group(1), "")
    amd_supported = bool(vendor == "AMD" and rdna in ("rdna2", "rdna3", "rdna4") and vram_gb >= 8.0)
    amd_experimental = vendor == "AMD"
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
        "rdna": rdna,
        "amd_supported": amd_supported,
        "amd_experimental": amd_experimental,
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


_AMD_RECOMMENDED = {
    "upscaler": "fsr",
    "upscaler_mode": "balanced",
    "frame_generator": "fsr",
    "frame_generation": "off",
    "reflex": "off",
    "frame_warp": "off",
    "neural_rendering": "off",
    "ray_reconstruction": "off",
    "glass_prepass": "off",
}


def _amd_block(hw: dict | None = None) -> dict:
    hw = hw if isinstance(hw, dict) else {}
    vendor = str(hw.get("gpu_vendor") or "Otro")
    rdna = str(hw.get("rdna") or "")
    try:
        vram = float(hw.get("vram_gb") or 0.0)
    except (TypeError, ValueError):
        vram = 0.0
    min_vram = vram >= 8.0
    if vendor == "AMD":
        supported = bool(hw.get("amd_supported"))
        experimental = True
        if supported:
            notes = [
                _t("Soporte AMD experimental (RDNA2+)", "Experimental AMD support (RDNA2+)"),
                _t("Empieza con FSR y frame generation off", "Start with FSR and frame generation off"),
                _t("El cristal del coche puede desactivarse (LARP_AMD_GLASS_PREPASS=0)",
                   "Car glass may be disabled (LARP_AMD_GLASS_PREPASS=0)"),
            ]
        else:
            notes = [
                _t("VODKA requiere Radeon RX 6000+ y 8 GB de VRAM",
                   "VODKA requires Radeon RX 6000+ and 8 GB VRAM"),
                _t("Soporte AMD experimental (RDNA2+)", "Experimental AMD support (RDNA2+)"),
            ]
    elif vendor == "NVIDIA":
        supported = True
        experimental = False
        notes = []
    else:
        supported = False
        experimental = False
        notes = []
    return {
        "vendor": vendor,
        "rdna": rdna,
        "supported": supported,
        "experimental": experimental,
        "min_vram_ok": bool(min_vram),
        "recommended": dict(_AMD_RECOMMENDED),
        "notes": notes,
    }


def _verdict(fps: float) -> str:
    if fps >= 58:
        return _t("60 fps (tope)", "60 fps (cap)")
    if fps >= 48:
        return _t("Muy fluido", "Very smooth")
    if fps >= 36:
        return _t("Fluido", "Smooth")
    if fps >= 26:
        return _t("Jugable", "Playable")
    if fps >= 18:
        return _t("Justo", "Borderline")
    return _t("Limitado", "Limited")


def hardware_report(force: bool = False) -> dict:
    hw = detect_hardware(force)
    score = float(hw.get("gpu_score") or 0)
    cf = _cpu_factor(int(hw.get("cores") or 0))
    rf = _ram_factor(float(hw.get("ram_gb") or 0))
    estimates = []
    own = bease_launchers.own_command(base_dir())  # las cifras se midieron con VODKA
    for pid, preset in ({} if own else PRESETS).items():
        base = float(preset["base_fps"])
        fg = float(preset["fg_factor"])
        vf = _vram_factor(float(hw.get("vram_gb") or 0), pid)
        for res, label, res_factor in RESOLUTIONS:
            base_fps = base * (score / 100.0) * res_factor * vf * cf * rf
            presented = min(FRAME_CAP, base_fps * fg)
            disp = _preset_display(pid, preset)
            estimates.append({
                "preset": pid,
                "preset_name": disp["name"],
                "badge": disp["badge"],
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
        "amd": _amd_block(hw),
        "note": _t(
            "Estimación orientativa según tu GPU, VRAM, CPU y RAM. Los fps son con el factor de Frame Generation de cada modo (tope de 60 fps); la fluidez real depende del juego y del streaming de texturas.",
            "Rough estimate based on your GPU, VRAM, CPU and RAM. The FPS numbers include each mode's Frame Generation factor (capped at 60 fps); actual smoothness depends on the game and texture streaming."),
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

# Perfil Ultra rendimiento: config basica del usuario (DLSS Performance + FG 3x, todo en low/minimo,
# GI en high) con recorte extra de VRAM: texturas 2 niveles menos, mips agresivos y stream budget 2000.
PERF_SETTINGS: dict[str, str] = {
    "frame_rate": "30",
    "upscaler": "dlss",
    "upscaler_mode": "performance",
    "upscaler_sharpener": "rcas",
    "upscaler_sharpening": "0.8",
    "frame_generator": "dlss",
    "frame_generation": "3x",
    "reflex": "boost",
    "frame_warp": "on",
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
    "damage_models_enabled": "on",
    "decoration_resolution_shift": "3",
    "global_illumination_quality": "high",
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
    "draw_scale": "20%",
    "crowd_density": "40%",
    "traffic_density": "40%",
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
    "vignette": "off",
    "aim_vignette": "off",
    "heat_haze": "off",
    "dark_edges": "off",
    "lens_flares_screen_res_div_exponent": "4",
    "tex_lod_scale_global": "1",
    "tex_lod_scale_mat_high": "0.125",
    "tex_lod_scale_mat_med": "0.125",
    "max_tex_upgrades_per_frame": "1",
    "desired_fps": "60",
    "tex_lod_scale_mat_low": "0.25",
    "tex_lod_scale_buildings": "0.25",
    "tex_lod_scale_objects": "0.25",
    "tex_lod_scale_hd": "0.25",
    "tex_lod_scale_orphan_hd": "0.25",
    "tex_lod_scale_lod": "1",
    "tex_lod_scale_slod1": "1",
    "tex_lod_scale_slod2": "2",
    "tex_lod_scale_slod3": "4",
    "tex_lod_scale_slod4": "8",
    "manual_mip_bias": "1",
    "sharpen_intensity": "0.5",
}


def _preset_settings(raw: dict[str, str]) -> dict[str, str]:
    """Solo claves y valores que Bease puede escribir en settings.ini."""
    return {k: v for k, v in raw.items() if isinstance(k, str) and _is_valid_setting_value(k, v)}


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
        "console": "series-s", "stream_budget": 2000,
        "summary": "Ultra rendimiento: DLSS Performance, FG 3x, todo al mínimo menos la GI (alta), texturas comprimidas al máximo y stream budget 2000 para usar mucha menos VRAM. Para PCs con 16 GB de RAM y 6 GB de VRAM.",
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


_PRESETS_EN: dict[str, dict[str, str]] = {
    "x": {
        "name": "Series X (recommended)", "badge": "Series X",
        "summary": "GI ultra, volumetrics ultra without limit, DLSS Balanced + FG 3x + Reflex boost + Frame Warp, 60 fps, textures 1 level down. Stable on Series X.",
        "hint": "",
    },
    "s": {
        "name": "Series S (the one used)", "badge": "Series S",
        "summary": "High GI, medium reflections, low volumetrics, DLSS Quality + FG 3x, 60 fps, full textures. Lighter for modest PCs.",
        "hint": "",
    },
    "x_opt": {
        "name": "Series X optimized", "badge": "X optimized",
        "summary": "Optimized Series X: same quality as X with FG 4x, city density and traffic at 75%, grass LOD 0.75 and VRS. More headroom in the city.",
        "hint": "8 GB or more GPU; designed for Series X (stream budget 2600).",
    },
    "x_ultra": {
        "name": "Series X ultra quality", "badge": "X ultra quality",
        "summary": "Series X ultra quality: DLSS 5 (Neural Rendering at 75%) with native DLSS (DLAA), FG and Frame Warp off, textures 2 levels down. Quality/showcase mode.",
        "hint": "DLSS 5 (Neural Rendering): compatible NVIDIA RTX GPU, driver 610.88 or later and DLSS 5 DLL; 8 GB VRAM (12 GB recommended).",
    },
    "perf": {
        "name": "Ultra performance", "badge": "Ultra performance",
        "summary": "Ultra performance: DLSS Performance, FG 3x, everything at minimum except GI (high), textures compressed to the maximum and stream budget 2000 for much lower VRAM use. For PCs with 16 GB RAM and 6 GB VRAM.",
        "hint": "16 GB RAM and 6 GB VRAM; DLSS Performance and quality at minimum.",
    },
    "s_stock": {
        "name": "Series S stock", "badge": "Series S stock",
        "summary": "Series S stock: settings.ini without overrides; restores the game's stock values.",
        "hint": "Stock values, without overrides.",
    },
}


def _preset_display(pid: str, p: dict) -> dict[str, str]:
    en = _PRESETS_EN.get(pid)
    if _ui_lang() == "en" and en and not p.get("own"):
        return en
    return {"name": p["name"], "badge": p["badge"], "summary": p["summary"],
            "hint": p.get("hint", "")}


def _amd_x_ultra_message() -> str:
    return _t(
        "El perfil Series X ultra calidad usa DLSS 5 (Neural Rendering) y requiere NVIDIA RTX.",
        "The Series X ultra quality profile uses DLSS 5 (Neural Rendering) and requires NVIDIA RTX.",
    )


def _presets() -> dict:
    """PRESETS, con los modos propios del launcher local elegido (launchers-local.json, "presets")."""
    own = bease_launchers.own_command(base_dir())
    if not own or not own.get("presets"):
        return PRESETS
    out = {}
    for pid, mine in own["presets"].items():
        if pid in PRESETS:
            out[pid] = {**PRESETS[pid], "summary": str(mine.get("summary") or PRESETS[pid]["summary"]), "hint": "",
                        "settings": _preset_settings(mine["settings"]), "stock": False, "own": True}
    out["s_stock"] = PRESETS["s_stock"]
    return out


def preset_list() -> list[dict]:
    cur = read_settings()
    has = os.path.isfile(SETTINGS)
    try:
        is_amd = str(detect_hardware().get("gpu_vendor") or "").strip().upper() == "AMD"
    except Exception:  # noqa: BLE001
        is_amd = False
    out = []
    for p in _presets().values():
        stock = bool(p.get("stock"))
        if stock:
            matches = bool(has and not cur)
            differences = 0 if matches else len(cur)
        else:
            diff = [k for k, v in p["settings"].items() if str(cur.get(k, "")) != v]
            matches = bool(has and not diff)
            differences = len(diff)
        disp = _preset_display(p["id"], p)
        if is_amd:
            if p["id"] == "x_ultra":
                amd = {"compatible": False, "reason": _amd_x_ultra_message()}
            else:
                amd = {
                    "compatible": True,
                    "reason": _t("Adaptado a AMD: FSR y frame generation off.",
                                 "Adapted for AMD: FSR and frame generation off."),
                }
        else:
            amd = {"compatible": True, "reason": ""}
        out.append({
            "id": p["id"], "name": disp["name"], "badge": disp["badge"], "family": p["family"],
            "console": p["console"], "stream_budget": p["stream_budget"],
            "summary": disp["summary"], "hint": disp["hint"], "stock": stock,
            "matches": matches, "differences": differences,
            "settings": {} if stock else p["settings"],
            "amd": amd,
        })
    return out


def _apply_stock_preset(pid: str, p: dict) -> tuple[bool, str]:
    if game_running():
        return False, _t("Cierra el juego antes de editar los ajustes.",
                         "Close the game before editing the settings.")
    removed = 0
    with _STATE_LOCK:
        try:
            removed = len(read_settings())
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            if os.path.isfile(SETTINGS):
                shutil.copy2(SETTINGS, os.path.join(SETTINGS_DIR, _backup_name()))
            keep: list[str] = []
            if bease_launchers.own_command(base_dir()) and os.path.isfile(SETTINGS):  # arranque y mando no son graficos
                keep = [ln for ln in _read_lines(SETTINGS) if ln.strip().startswith(("skip_", "bind_", "macro_"))]
            text = "\n".join(["[picture]", *[ln.strip() for ln in keep], "", "[untested]", ""])
            _write_bytes_atomic(SETTINGS, text.encode("utf-8"))
        except OSError as exc:
            return False, _t(f"No se pudo guardar settings.ini: {exc}",
                             f"Could not save settings.ini: {exc}")
    try:
        cfg = read_config()
        if cfg.get("preset") != pid:
            cfg["preset"] = pid
            write_config(cfg)
    except OSError:
        pass
    if removed:
        disp_name = _preset_display(pid, p)["name"]
        return True, _t(
            f"Perfil {p['name']} aplicado: ajustes de serie sin overrides ({removed} claves quitadas). Backup creado. Reinicia VODKA para verlo.",
            f"Profile {disp_name} applied: stock settings without overrides ({removed} keys removed). Backup created. Restart VODKA to see it.")
    return True, _t("Ya tenías los ajustes de serie.", "You already had the stock settings.")


def _apply_preset_ex(pid: object) -> tuple[bool, str, dict]:
    pid = str(pid or "").lower()
    p = _presets().get(pid)
    if not p:
        return False, _t("Perfil no válido.", "Invalid profile."), {"adapted_for_amd": False}
    try:
        hw = detect_hardware()
        is_amd = str(hw.get("gpu_vendor") or "").strip().upper() == "AMD"
        vram = float(hw.get("vram_gb") or 0.0)
    except Exception:  # noqa: BLE001
        is_amd, vram = False, 0.0
    if is_amd and pid == "x_ultra":
        return False, _amd_x_ultra_message(), {"adapted_for_amd": False}
    if p.get("stock"):
        ok, msg = _apply_stock_preset(pid, p)
        return ok, msg, {"adapted_for_amd": False}
    settings = dict(p["settings"])
    adapted = False
    if is_amd:
        adapted = True
        if settings.get("upscaler") == "dlss":
            settings["upscaler"] = "fsr"
        if settings.get("frame_generator") == "dlss":
            settings["frame_generator"] = "fsr"
        for key in ("frame_generation", "reflex", "frame_warp", "neural_rendering", "ray_reconstruction"):
            settings[key] = "off"
        if "nvapi_cvv" in EXTRA_ALLOWED or "nvapi_cvv" in ALLOWED:
            settings["nvapi_cvv"] = "off"
        settings["upscaler_sharpener"] = "rcas"
    # DLSS 5 ocupa unos 3,5 GB aparte del juego: en 8 GB o menos, VODKA lo pausa.
    low_vram = 0 < vram <= 8.5 and settings.get("neural_rendering") == "on"
    if low_vram:
        settings["upscaler_mode"] = "performance"
        settings["neural_rendering_scale"] = "25%"
    if not game_running() and not os.path.isfile(SETTINGS):
        try:
            with _STATE_LOCK:
                os.makedirs(SETTINGS_DIR, exist_ok=True)
                _write_bytes_atomic(SETTINGS, b"[picture]\n\n[untested]\n")
        except OSError as exc:
            return False, _t(f"No se pudo guardar settings.ini: {exc}",
                             f"Could not save settings.ini: {exc}"), {"adapted_for_amd": adapted}
    ok, msg, changed = save_settings(settings)
    if not ok:
        return False, msg, {"adapted_for_amd": adapted}
    try:
        cfg = read_config()
        if cfg.get("preset") != pid:
            cfg["preset"] = pid
            write_config(cfg)
    except OSError:
        pass
    disp_name = _preset_display(pid, p)["name"]
    if low_vram:
        return True, _t(
            f"Perfil {p['name']} aplicado en modo 8 GB o menos (DLSS 5 al 25% y DLSS Performance). Puede seguir pausándose por memoria; cierra lo demás. Reinicia VODKA para verlo.",
            f"Profile {disp_name} applied in 8 GB or less mode (DLSS 5 at 25% and DLSS Performance). It may still pause for lack of memory; close other apps. Restart VODKA to see it.",
        ), {"adapted_for_amd": False}
    if adapted:
        if changed:
            return True, _t(
                f"Perfil {p['name']} aplicado adaptado a AMD ({len(changed)} cambios): FSR, frame generation off y sin efectos NVIDIA. Reinicia VODKA para verlo.",
                f"Profile {disp_name} applied adapted for AMD ({len(changed)} changes): FSR, frame generation off and no NVIDIA effects. Restart VODKA to see it.",
            ), {"adapted_for_amd": True}
        return True, _t(
            f"Ya tenías el perfil {p['name']} adaptado a AMD (FSR y frame generation off).",
            f"You already had the {disp_name} profile adapted for AMD (FSR and frame generation off).",
        ), {"adapted_for_amd": True}
    if changed:
        return True, _t(
            f"Perfil {p['name']} aplicado ({len(changed)} cambios). Reinicia VODKA para verlo.",
            f"Profile {disp_name} applied ({len(changed)} changes). Restart VODKA to see it.",
        ), {"adapted_for_amd": False}
    return True, _t(
        f"Ya tenias el perfil {p['name']}.",
        f"You already had the {disp_name} profile.",
    ), {"adapted_for_amd": False}


def apply_preset(pid: object) -> tuple[bool, str]:
    ok, msg, _meta = _apply_preset_ex(pid)
    return ok, msg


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
        return {"ok": False, "error": _t("Cierra VODKA antes de exportar las partidas.",
                                         "Close VODKA before exporting the saves.")}
    d = saves_dir()
    files, _size, _newest = _saves_stats(d) if os.path.isdir(d) else (0, 0, None)
    if not files:
        return {"ok": False, "error": _t("No hay partidas guardadas en esa carpeta.",
                                         "There are no saved games in that folder.")}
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
            return {"ok": False, "error": _t(f"No se pudo exportar: {exc}",
                                            f"Could not export: {exc}")}
    return {
        "ok": True, "path": dest, "name": os.path.basename(dest), "files": written,
        "size": os.path.getsize(dest),
        "message": _t(f"{written} archivos exportados. Se aplican al importar o copiar el ZIP.",
                      f"{written} files exported. They apply when importing or copying the ZIP."),
    }


def _check_zip_names(names: list[str]) -> str:
    for n in names:
        parts = n.split("/")
        if n.startswith("/") or "\\" in n or ":" in parts[0] or any(p == ".." for p in parts):
            return _t("El ZIP contiene rutas no seguras.", "The ZIP contains unsafe paths.")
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
        return _t("El ZIP no es válido.", "The ZIP is not valid.")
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
        return _t(f"No se pudo leer el ZIP (dañado o cifrado): {exc}",
                  f"Could not read the ZIP (corrupted or encrypted): {exc}")
    return ""


_SAVE_ROOT_RE = re.compile(r"^0009\d{12}$")
_SAVES_MAX_BYTES = 4_000_000_000
_SAVES_MAX_FILES = 5000


def import_saves(source: object) -> dict:
    """Importa partidas desde un ZIP, una carpeta o archivos sueltos."""
    if game_running():
        return {"ok": False, "error": _t("Cierra VODKA antes de importar partidas.",
                                         "Close VODKA before importing saves.")}
    raw = source if isinstance(source, list) else [source]
    paths = [p for p in (_clean_dir(x) for x in raw) if p]
    if not paths:
        return {"ok": False, "error": _t("Indica un ZIP, una carpeta o archivos de partida.",
                                         "Provide a ZIP, a folder or save files.")}
    if len(paths) == 1 and paths[0].lower().endswith(".zip") and os.path.isfile(paths[0]):
        return _import_saves_zip(paths[0])
    return _import_saves_loose(paths)


def _save_rel(path: str) -> str:
    """Ruta desde la carpeta 0009... que contiene el archivo; vacia si no cuelga de ninguna."""
    parts = os.path.abspath(path).replace("\\", "/").split("/")
    for i in range(len(parts) - 2, -1, -1):
        if _SAVE_ROOT_RE.match(parts[i]):
            return "/".join(parts[i:])
    return ""


def _import_saves_loose(paths: list[str]) -> dict:
    d = saves_dir()
    inside = os.path.normcase(os.path.realpath(d))
    found: dict[str, tuple[str, str, bool]] = {}
    seen = skipped = size = 0
    if len(paths) > 1 and any(p.lower().endswith(".zip") for p in paths):
        return {"ok": False, "error": _t("Elige un solo ZIP cada vez, sin otros archivos.",
                                         "Pick a single ZIP at a time, with no other files.")}

    def unreadable(exc: OSError):
        raise exc

    for p in paths:
        if os.path.isdir(p):
            try:
                files = [os.path.join(dp, fn) for dp, _dns, fns in os.walk(p, onerror=unreadable) for fn in fns]
            except OSError as exc:
                return {"ok": False, "error": _t(f"No se pudo leer la carpeta: {exc}",
                                                 f"Could not read the folder: {exc}")}
        elif os.path.isfile(p):
            files = (p,)
        else:
            return {"ok": False, "error": _t(f"No existe: {p}", f"Not found: {p}")}
        for full in files:
            seen += 1
            if seen > _SAVES_MAX_FILES:
                return {"ok": False, "error": _t("Hay demasiados archivos: elige solo la carpeta de las partidas.",
                                                 "Too many files: pick only the saves folder.")}
            rel = _save_rel(full)
            if not rel:
                skipped += 1
                continue
            real = os.path.normcase(os.path.realpath(full))
            # Archivos ya dentro de la carpeta de partidas (mal colocados, anidados o con fechas viejas):
            # se vuelven a escribir en su sitio canonico, igual que si vinieran de fuera.
            in_place = real == inside or real.startswith(inside + os.sep)
            key = rel.lower()
            if key in found:
                prev_full, _prev_rel, prev_in = found[key]
                if prev_full == full:
                    continue
                if prev_in == in_place:
                    return {"ok": False, "error": _t("Hay varias copias del mismo archivo de partida: elige una sola carpeta.",
                                                     "There are several copies of the same save file: pick a single folder.")}
                if in_place:
                    continue  # ya hay una copia de fuera: manda esa
                # la copia anterior estaba dentro y esta viene de fuera: se sustituye (sin contar su tamaño dos veces)
                try:
                    size -= os.path.getsize(prev_full)
                except OSError:
                    pass
            try:
                size += os.path.getsize(full)
            except OSError as exc:
                return {"ok": False, "error": _t(f"No se pudo leer: {exc}", f"Could not read: {exc}")}
            if size > _SAVES_MAX_BYTES:
                return {"ok": False, "error": _t("Es demasiado grande para partidas guardadas.",
                                                 "Too large for saved games.")}
            found[key] = (full, rel, in_place)
    if not found:
        return {"ok": False, "error": _t(
            "No parecen partidas del juego: deben estar dentro de su carpeta 0009... (los .rar o .7z, descomprimelos antes).",
            "These do not look like game saves: they must be inside their 0009... folder (extract .rar or .7z first).")}
    targets = [(functools.partial(open, full, "rb"), rel) for full, rel, _inp in found.values()]
    res = _write_saves(d, targets, paths[0], skipped)
    if res.get("ok"):
        moved = _tidy_inplace_saves(d, [(full, rel) for full, rel, inp in found.values() if inp])
        if moved:
            res["message"] += _t(f" {moved} archivos mal colocados dentro de la carpeta se han recolocado.",
                                 f" {moved} misplaced files inside the folder were moved to the right place.")
    return res


def _tidy_inplace_saves(d: str, items: list[tuple[str, str]]) -> int:
    """Quita las copias mal colocadas que ya estaban dentro de `d` y que _write_saves acaba de escribir en su sitio."""
    moved = 0
    parents: set[str] = set()
    for full, rel in items:
        want = os.path.join(d, *rel.split("/"))
        if os.path.normcase(os.path.realpath(full)) == os.path.normcase(os.path.realpath(want)):
            continue
        try:
            if os.path.isfile(want):
                os.remove(full)
                parents.add(os.path.dirname(full))
                moved += 1
        except OSError:
            pass
    root = os.path.normcase(os.path.realpath(d))
    for p in sorted(parents, key=len, reverse=True):
        while os.path.normcase(os.path.realpath(p)) != root and os.path.normcase(os.path.realpath(p)).startswith(root + os.sep):
            try:
                os.rmdir(p)  # solo si queda vacia
            except OSError:
                break
            p = os.path.dirname(p)
    return moved


def _write_saves(d: str, targets: list, source: str, skipped: int = 0) -> dict:
    """Copia de seguridad de las partidas actuales y despues escribe ``targets``."""
    backup_path = None
    replaced = 0
    try:
        os.makedirs(d, exist_ok=True)
        existing, _s, _n = _saves_stats(d)
        if existing:
            bkdir = os.path.join(DATA_DIR, "saves-backups")
            os.makedirs(bkdir, exist_ok=True)
            stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
            backup_path = os.path.join(bkdir, f"partidas-backup-{stamp}.zip")
            with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zb:
                _zip_folder(zb, d, "saves")
        if bease_launchers.own_command(base_dir()) and backup_path:
            targets = [(o, r) for o, r in targets if "SettingsProfileSettings" not in r]  # sus ajustes se quedan
            slots = {"/".join(parts[:3]) for parts in (r.split("/") for _o, r in targets)
                     if len(parts) > 4 and re.match(r"^v\d+$", parts[3])}
            aside = backup_path[:-4] + "-apartadas"
            for slot in sorted(slots):
                old = os.path.join(d, *slot.split("/"))
                if os.path.isdir(old):
                    shutil.move(old, os.path.join(aside, *slot.split("/")))
        # primero se copia todo a temporales: si algo falla al leer, las partidas no cambian
        staged: list[tuple[str, str]] = []
        try:
            for opener, rel in targets:
                out = os.path.join(d, *rel.split("/"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                staged.append((out + ".bease-tmp", out))
                with opener() as fin, open(out + ".bease-tmp", "wb") as fout:
                    shutil.copyfileobj(fin, fout)
            for tmp, out in staged:
                try:
                    if os.path.isfile(out) and not os.access(out, os.W_OK):
                        os.chmod(out, stat.S_IWRITE)  # una partida de solo lectura bloquearia el reemplazo
                except OSError:
                    pass
                os.replace(tmp, out)
                replaced += 1
        finally:
            for tmp, _out in staged:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
    except _ZIP_READ_ERRORS as exc:
        es_err, en_err = f"No se pudo importar: {exc}.", f"Could not import: {exc}."
        if not replaced:
            es_err += " Tus partidas no se han modificado."
            en_err += " Your saves were not changed."
        elif backup_path:
            es_err += f" Quedaron a medias; la copia anterior esta en {backup_path}"
            en_err += f" They were partially written; the previous copy is at {backup_path}"
        return {"ok": False, "error": _t(es_err, en_err), "backup": backup_path}
    es_msg = f"{len(targets)} archivos importados en la carpeta de partidas."
    en_msg = f"{len(targets)} files imported into the saves folder."
    es_msg += f" Carpeta: {d}."
    en_msg += f" Folder: {d}."
    try:
        if _launcher_details(None, read_config()).get("kind") != "bogdy":
            want = os.path.join(vodka_dirs(base_dir())[0], "7952987A", "saves")
            if os.path.normcase(os.path.realpath(d)) != os.path.normcase(os.path.realpath(want)):
                es_msg += f" OJO: el juego lee las partidas de {want}, no de esta carpeta."
                en_msg += f" WARNING: the game reads saves from {want}, not from this folder."
    except Exception:  # noqa: BLE001
        pass
    if backup_path:
        es_msg += " Se guardo una copia de las partidas anteriores."
        en_msg += " A copy of the previous saves was kept."
    if skipped:
        es_msg += f" {skipped} archivos ignorados por no ser de partida."
        en_msg += f" {skipped} non-save files were ignored."
    return {"ok": True, "message": _t(es_msg, en_msg), "files": len(targets),
            "backup": backup_path, "path": source}


def _import_saves_zip(src: str) -> dict:
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": _t(f"No se pudo abrir el ZIP: {exc}",
                                         f"Could not open the ZIP: {exc}")}
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            return {"ok": False, "error": _t("El ZIP esta vacio.", "The ZIP is empty.")}
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 4_000_000_000,
                            _t("El ZIP es demasiado grande para partidas guardadas.",
                               "The ZIP is too large for saved games."))
        if err:
            return {"ok": False, "error": err}
        strip = "saves/" if all(n.startswith("saves/") for n in names) else ""
        rels = [(n[len(strip):] if strip else n).strip("/") for n in names]
        if any((not r) or len(r.split("/")) < 2 or not re.match(r"^0009\d{12}$", r.split("/")[0]) for r in rels):
            return {"ok": False, "error": _t(
                "El ZIP no parece de partidas guardadas del juego (se esperan carpetas 0009.../...).",
                "The ZIP does not look like saved games for the game (folders 0009.../... expected).")}
        d = saves_dir()
        targets: list[tuple[zipfile.ZipInfo, str]] = []
        for i, n in zip(infos, names):
            rel = (n[len(strip):] if strip else n).strip("/")
            if not rel:
                continue
            out = os.path.abspath(os.path.join(d, *rel.split("/")))
            if not (out == d or out.startswith(d + os.sep)):
                return {"ok": False, "error": _t("El ZIP contiene rutas no seguras.",
                                                 "The ZIP contains unsafe paths.")}
            targets.append((i, rel))
        if not targets:
            return {"ok": False, "error": _t("El ZIP no contiene archivos de partida.",
                                             "The ZIP does not contain any save files.")}
        return _write_saves(d, [(functools.partial(zf.open, i), rel) for i, rel in targets], src)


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


_MENYOO_HASH_CACHE: dict = {}

# Revision del Menyoo (arreglos de sincronizacion): los DLL no viajan en la actualizacion de Bease
# (el repo no lleva .dll), asi que se bajan de una Release de GitHub y se comprueban por SHA-256.
HOTPATCH_FILE = os.path.join(MENYOO_DIR, "hotpatch.json")
HOTPATCH_DIR = os.path.join(DATA_DIR, "menyoo-hotpatch")
_HOTPATCH_URL_PREFIX = "https://github.com/hgsx-frame/BEASE/releases/download/"
_HOTPATCH_MAX_BYTES = 64 * 1024 * 1024
_HOTPATCH_LOCK = threading.Lock()


def _hotpatch_manifest() -> dict | None:
    """hotpatch.json validado: {"locked": {...}, "cheats": {...}} o None si falta o no es valido."""
    try:
        hp = _read_json(HOTPATCH_FILE)
        if not isinstance(hp, dict) or not re.fullmatch(r"4(\.\d+)+", str(hp.get("base_version"))):
            return None
        files = hp.get("files")
        out: dict = {}
        for kind in ("locked", "cheats"):
            e = files.get(kind) if isinstance(files, dict) else None
            if not isinstance(e, dict):
                return None
            sha = str(e.get("sha256") or "").lower()
            size = int(e.get("size") or 0)
            url = str(e.get("url") or "")
            if (not re.fullmatch(r"[0-9a-f]{64}", sha) or not 0 < size <= _HOTPATCH_MAX_BYTES
                    or not url.startswith(_HOTPATCH_URL_PREFIX) or not re.fullmatch(r"https://[\w./%+-]+", url)):
                return None
            out[kind] = {"sha256": sha, "size": size, "url": url}
        return out
    except Exception:  # noqa: BLE001
        return None


def _hotpatch_payload() -> dict | None:
    """Paquete completo (DLL original + menyooStuff) de la revision, para instalaciones antiguas."""
    try:
        e = _read_json(HOTPATCH_FILE).get("payload")
        if not isinstance(e, dict):
            return None
        out = {"version": str(e.get("version") or ""), "sha256": str(e.get("sha256") or "").lower(),
               "dll_sha256": str(e.get("dll_sha256") or "").lower(), "size": int(e.get("size") or 0),
               "url": str(e.get("url") or "")}
        if (not re.fullmatch(r"4(\.\d+)+", out["version"]) or not re.fullmatch(r"[0-9a-f]{64}", out["sha256"])
                or not re.fullmatch(r"[0-9a-f]{64}", out["dll_sha256"]) or not 0 < out["size"] <= 200 * 1024 * 1024
                or not out["url"].startswith(_HOTPATCH_URL_PREFIX) or not re.fullmatch(r"https://[\w./%+-]+", out["url"])):
            return None
        return out
    except Exception:  # noqa: BLE001
        return None


def _hotpatch_path(entry: dict) -> str:
    return os.path.join(HOTPATCH_DIR, entry["sha256"] + ".dll")


def _hotpatch_ready(entry: dict) -> str | None:
    """Ruta del DLL ya bajado si existe y coincide con tamano y SHA-256; si no, None."""
    path = _hotpatch_path(entry)
    try:
        if os.path.isfile(path) and os.path.getsize(path) == entry["size"] and _file_sha256(path) == entry["sha256"]:
            return path
    except OSError:
        pass
    return None


def _hotpatch_fetch(entry: dict, dest: str, timeout: float) -> bool:
    """Baja entry["url"] a dest comprobando tamano y SHA-256; no deja nada a medias."""
    part = dest + ".part"
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        req = urllib.request.Request(entry["url"], headers={"User-Agent": "Bease"})
        digest = hashlib.sha256()
        got = 0
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(part, "wb") as fh:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                got += len(chunk)
                if got > entry["size"]:
                    raise ValueError("size")
                digest.update(chunk)
                fh.write(chunk)
        if got != entry["size"] or digest.hexdigest() != entry["sha256"]:
            raise ValueError("hash")
        os.replace(part, dest)
        return True
    except Exception:  # noqa: BLE001
        try:
            os.remove(part)
        except OSError:
            pass
        return False


def menyoo_hotpatch_sync(timeout: float = 60.0) -> bool:
    """Baja los DLL de la revision que falten. True si los dos quedan listos y verificados."""
    hp = _hotpatch_manifest()
    if not hp:
        return False
    with _HOTPATCH_LOCK:
        for entry in hp.values():
            if _hotpatch_ready(entry):
                continue
            part = _hotpatch_path(entry) + ".part"
            try:
                os.makedirs(HOTPATCH_DIR, exist_ok=True)
                req = urllib.request.Request(entry["url"], headers={"User-Agent": "Bease"})
                digest = hashlib.sha256()
                got = 0
                with urllib.request.urlopen(req, timeout=timeout) as resp, open(part, "wb") as fh:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        got += len(chunk)
                        if got > entry["size"]:
                            raise ValueError("size")
                        digest.update(chunk)
                        fh.write(chunk)
                if got != entry["size"] or digest.hexdigest() != entry["sha256"]:
                    raise ValueError("hash")
                os.replace(part, _hotpatch_path(entry))
            except Exception:  # noqa: BLE001
                try:
                    os.remove(part)
                except OSError:
                    pass
                return False
    return True


def _hotpatch_background() -> None:
    try:
        if os.path.isfile(menyoo_dll_path()):
            menyoo_hotpatch_sync(60.0)
    except Exception:  # noqa: BLE001
        pass


def _menyoo_is_bease(path: str) -> bool:
    """True si el DLL es el de Bease (sin trucos), no otro Menyoo."""
    try:
        st = os.stat(path)
        key = (path, st.st_size, st.st_mtime_ns)
        if key not in _MENYOO_HASH_CACHE:
            _MENYOO_HASH_CACHE[key] = _file_sha256(path)
        manifest = _read_json(MENYOO_MANIFEST)
        known = {str(manifest.get(k) or "").lower() for k in ("dll_sha256", "cheats_dll_sha256")}
        hp = _hotpatch_manifest()
        if hp:
            known |= {e["sha256"] for e in hp.values()}
        pay = _hotpatch_payload()
        if pay:
            known.add(pay["dll_sha256"])
        have = _MENYOO_HASH_CACHE[key]
        if have in known - {""}:
            return True
        # una revision anterior de Bease: su DLL sigue descargado aqui, con su hash de nombre
        old = os.path.join(HOTPATCH_DIR, have + ".dll")
        return os.path.isfile(old) and _file_sha256(old) == have
    except Exception:  # noqa: BLE001
        return False


def _note_variant(sha: str, cheats: bool) -> None:
    """Recuerda que version quedo puesta, para que actualizar no quite los cheats."""
    try:
        _write_json(os.path.join(DATA_DIR, "menyoo_variant.json"), {"sha256": sha, "cheats": cheats})
    except OSError:
        pass


def menyoo_enforce(cheats: bool = False) -> tuple[bool, str]:
    """Antes de jugar: el Menyoo del juego es el de Bease, sin trucos o completo segun la sala."""
    dll = menyoo_dll_path()
    if not os.path.isfile(dll):
        if cheats:
            return False, _t("Instala Menyoo DX12 en mods antes de jugar con cheats.",
                             "Install Menyoo DX12 in mods before playing with cheats.")
        return True, ""
    if not _menyoo_is_bease(dll):
        res = install_menyoo()
        if not res.get("ok"):
            return False, str(res.get("message") or res.get("error"))
    hp = _hotpatch_manifest()
    if hp:
        entry = hp["cheats" if cheats else "locked"]
        path = _hotpatch_ready(entry) or (menyoo_hotpatch_sync(40.0) and _hotpatch_ready(entry))
        if path:
            try:
                if _file_sha256(dll) == entry["sha256"]:
                    _note_variant(entry["sha256"], cheats)
                    return True, ""
                with open(path, "rb") as fh:
                    data = fh.read()
                if hashlib.sha256(data).hexdigest() == entry["sha256"]:
                    with open(dll + ".tmp", "wb") as fh:
                        fh.write(data)
                    os.replace(dll + ".tmp", dll)
                    _note_variant(entry["sha256"], cheats)
                    return True, ""
            except OSError:
                pass  # si falla, sigue con el DLL incluido en Bease
    try:
        manifest = _read_json(MENYOO_MANIFEST)
        want = str(manifest.get("cheats_dll_sha256" if cheats else "dll_sha256") or "").lower()
        if not want or _file_sha256(dll) == want:
            return (True, "") if want else (False, _t("Falta el Menyoo con cheats en Bease.",
                                                      "The Menyoo with cheats is missing from Bease."))
        if cheats:
            with open(os.path.join(MENYOO_DIR, "MenyooDX12-cheats.dll"), "rb") as fh:
                data = fh.read()
        else:
            with zipfile.ZipFile(MENYOO_PAYLOAD) as zf:
                data = zf.read("MenyooDX12.dll")
        if hashlib.sha256(data).hexdigest() != want:
            raise ValueError("hash")
        with open(dll + ".tmp", "wb") as fh:
            fh.write(data)
        os.replace(dll + ".tmp", dll)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        return False, _t(f"No se pudo preparar Menyoo: {exc}", f"Could not prepare Menyoo: {exc}")
    return True, ""


CHEAT_LOCK_SUFFIX = ".beaselock"
# Nombres que Windows carga solos junto al exe (inyectores proxy).
_PROXY_DLLS = {f"{n}.dll" for n in ("dxgi", "d3d12", "version", "winmm", "dinput8", "xinput1_3", "xinput1_4",
                                   "xinput9_1_0", "dsound", "winhttp", "wininet")}


def _cheat_lock_file() -> str:
    return os.path.join(DATA_DIR, "cheat_lock.json")


def _injectables() -> list[str]:
    """Todo lo que podria meter trucos en el juego, salvo el Menyoo de Bease."""
    found: list[str] = []

    def scan(folder, match):
        try:
            for entry in os.scandir(folder):
                if entry.is_file() and match(entry.name.lower()):
                    found.append(os.path.abspath(entry.path))
        except OSError:
            pass

    for folder in {os.path.normcase(os.path.join(base_dir(), "mods")): os.path.join(base_dir(), "mods"),
                   os.path.normcase(mods_dir()): mods_dir()}.values():
        scan(folder, lambda n: n.endswith((".dll", ".asi")) and n != MENYOO_DLL.lower()
             and n not in ("americasm.asi", "americasm.dll"))  # el que instala su propio launcher
    for folder in (base_dir(), gta_dir()):
        scan(folder, lambda n: n in _PROXY_DLLS)
    scan(os.path.join(menyoo_stuff_dir(), "plugins"), lambda n: n.endswith((".dll", ".asi")))
    return list(dict.fromkeys(found))


_CHEAT_MUTEX = threading.RLock()


def cheat_lock(locked: bool, extra: list[str] | None = None) -> tuple[bool, str]:
    with _CHEAT_MUTEX:
        return _cheat_lock(locked, extra or [])


def _cheat_lock(locked: bool, extra: list[str]) -> tuple[bool, str]:
    """locked=True aparta lo inyectable (renombrando); False devuelve lo apartado."""
    store = _cheat_lock_file()
    try:
        held = [p for p in (_read_json(store).get("files") or []) if isinstance(p, str)]
    except Exception:  # noqa: BLE001
        held = []
    try:
        if not locked:
            bease_americasm.remove(DATA_DIR)
            left = []
            for path in held:
                try:
                    if os.path.isfile(path + CHEAT_LOCK_SUFFIX):
                        if os.path.exists(path):
                            left.append(path)  # hay otro puesto: la copia apartada se sigue recordando
                        else:
                            os.replace(path + CHEAT_LOCK_SUFFIX, path)
                except OSError:
                    left.append(path)
            if held:
                _write_cheat_lock(left)
            return True, ""
        bease_americasm.remove(DATA_DIR)  # nuestra copia anterior no es un mod del usuario
        targets = list(dict.fromkeys(_injectables() + [p for p in extra if os.path.isfile(p)]))
        # primero se anota: si algo falla a medias, se puede devolver
        _write_cheat_lock(list(dict.fromkeys(held + targets)))
        for path in targets:
            aside = path + CHEAT_LOCK_SUFFIX
            if os.path.exists(aside):
                # nunca pisar una copia apartada antes
                bkdir = os.path.join(DATA_DIR, "mods-backups")
                os.makedirs(bkdir, exist_ok=True)
                stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                shutil.move(aside, os.path.join(bkdir, f"{os.path.basename(path)}.{stamp}.bak"))
            os.replace(path, aside)
    except OSError as exc:
        if locked:
            cheat_lock(False)
        return False, _t(f"Sala sin cheats: no se pudo apartar un mod ({exc}).",
                         f"No-cheats room: could not set a mod aside ({exc}).")
    return True, ""


def _write_cheat_lock(files: list[str]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = _cheat_lock_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"files": files}, fh, ensure_ascii=False)
    os.replace(tmp, _cheat_lock_file())


# Modo del ultimo arranque hecho por Bease: True/False en sala, None fuera de linea.
LAUNCH_CHEATS: bool | None = None
_SESSION_WATCH = 0


def watch_session(wait_start: float = 180.0, every: float = 5.0, alive=None) -> threading.Thread:
    """Espera a que se cierre el juego y devuelve lo apartado."""
    global _SESSION_WATCH
    _SESSION_WATCH += 1
    mine = _SESSION_WATCH

    def run():
        global LAUNCH_CHEATS
        deadline = time.monotonic() + wait_start
        seen, gone = False, 0
        while mine == _SESSION_WATCH:
            if game_running() or (alive is not None and alive()):
                seen, gone = True, 0
            elif seen or time.monotonic() > deadline:
                gone += 1
                if gone >= 3:
                    break
            time.sleep(every)
        if mine == _SESSION_WATCH:
            cheat_lock(False)
            LAUNCH_CHEATS = None

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def _am_run(cmd: list[str], env: dict) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=base_dir(), env=env,
                              creationflags=CREATE_NO_WINDOW, errors="replace", stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        return subprocess.CompletedProcess(cmd, 1, "", str(exc))


def _am_hub_running() -> bool:
    return "americasm.exe" in (_process_names() or set())


def americasm_installed() -> str:
    """Versión instalada: el instalador oficial bajado y su launcher puesto junto al host."""
    if not os.path.isfile(bease_americasm.launcher_exe(base_dir())):
        return ""
    return bease_americasm.setup_version(DATA_DIR)


def americasm_install(force: bool = False) -> tuple[bool, str]:
    if bease_launchers.own_command(base_dir()):
        return False, _t("AmericasM todavía no va con BEngine.", "AmericasM does not work with BEngine yet.")
    """Descarga el instalador oficial y lo ejecuta sobre la carpeta de VODKA (`--target`)."""
    if game_running() or _am_hub_running():
        return False, _t("Cierra el juego y el panel de AmericasM antes de instalar.",
                         "Close the game and the AmericasM panel before installing.")
    target = base_dir()
    if not os.path.isfile(os.path.join(target, "vodka.exe")) and not _launcher_details(target, read_config()).get("found"):
        return False, _t(f"No se encontró el launcher en {target}.", f"The launcher was not found in {target}.")
    try:
        version = bease_americasm.download_setup(DATA_DIR)
    except Exception as exc:  # noqa: BLE001
        if getattr(exc, "code", None) == 451:
            return False, _t("AmericasM ya no se puede descargar: GitHub bloqueó su repositorio (aviso legal, HTTP 451). "
                             "Si ya lo tenías instalado, sigue funcionando; solo falla instalar o actualizar.",
                             "AmericasM can no longer be downloaded: GitHub blocked its repository (legal notice, HTTP 451). "
                             "If it was already installed it keeps working; only installing or updating fails.")
        return False, _t(f"No se pudo descargar AmericasM: {exc}", f"Could not download AmericasM: {exc}")
    try:
        gta = gta_dir()
        if gta and os.path.isfile(os.path.join(gta, GTA_EXE)):
            bease_americasm.write_game_dir(target, gta)
    except OSError:
        pass
    ok, tail = bease_americasm.run_setup(DATA_DIR, target, force, _am_run)
    if not ok:
        return False, _t(f"AmericasM {version} se descargó pero su instalador no terminó bien: {tail or 'sin mensaje'}",
                         f"AmericasM {version} was downloaded but its installer did not finish: {tail or 'no message'}")
    return True, _t(f"AmericasM {version} instalado.", f"AmericasM {version} installed.")


def americasm_play() -> tuple[bool, str]:
    if bease_launchers.own_command(base_dir()):
        return False, _t("AmericasM todavía no va con BEngine.", "AmericasM does not work with BEngine yet.")
    """Abre el launcher oficial de AmericasM (su panel de servidores); él lanza el juego."""
    if game_running() or _am_hub_running():
        return False, _t("Cierra el juego y el panel de AmericasM antes de volver a abrirlo.",
                         "Close the game and the AmericasM panel before opening it again.")
    summary = online_summary()
    if summary.get("room") or summary.get("pending_join"):
        return False, _t("Sal de la sala de Menyoo antes de jugar con AmericasM.",
                         "Leave the Menyoo room before playing AmericasM.")
    if not americasm_installed():
        ok, msg = americasm_install()
        if not ok:
            return False, msg
    ok, msg = bease_launchers.ensure_runtimes(sys.modules[__name__])
    if not ok:
        return False, msg
    target = base_dir()
    if "%" in target:
        return False, _t("Las rutas con '%' no son compatibles; usa carpetas sin '%'.",
                         "Paths containing '%' are not supported; use folders without '%'.")
    # Menyoo y el resto de mods inyectables se apartan mientras dure la sesión.
    ok, msg = cheat_lock(True, extra=[menyoo_dll_path()])
    if not ok:
        return False, msg
    global LAUNCH_CHEATS
    LAUNCH_CHEATS = "americasm"
    try:
        subprocess.Popen([bease_americasm.launcher_exe(target), "--hub", "--target", target], cwd=target,
                         env={**os.environ, **bease_americasm.QUIET_ENV},
                         creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        cheat_lock(False)
        LAUNCH_CHEATS = None
        return False, _t(f"No se pudo abrir AmericasM: {exc}", f"Could not open AmericasM: {exc}")
    watch_session(wait_start=3600.0, alive=_am_hub_running)
    return True, _t("Abriendo el panel de AmericasM. Elige un servidor y pulsa Join.",
                    "Opening the AmericasM panel. Pick a server and press Join.")


MENYOO_CAP_KEYS = ("npc_sync_cap", "veh_sync_cap")
MENYOO_CAP_MAX = 64  # rango 0..64 según la documentación de Menyoo Online


def _menyoo_ini_path() -> str:
    return os.path.join(menyoo_stuff_dir(), "menyooConfig.ini")


def menyoo_caps_get() -> dict:
    """Límites de peds y vehículos sincronizados de [coop] en menyooConfig.ini (None = sin definir)."""
    caps = {k: None for k in MENYOO_CAP_KEYS}
    try:
        with open(_menyoo_ini_path(), "rb") as fh:
            text = fh.read().decode("utf-8", "replace")
    except OSError:
        return {"ok": True, "exists": False, "running": game_running(), "max": MENYOO_CAP_MAX, **caps}
    section = ""
    for line in text.splitlines():
        st = line.lstrip("\ufeff").strip()
        if st.startswith("["):
            section = st.strip("[]").lower()
        elif section == "coop" and "=" in st:
            key, _, val = st.partition("=")
            key = key.strip().lower()
            if key in caps and val.strip().isdigit():
                caps[key] = min(int(val.strip()), MENYOO_CAP_MAX)
    return {"ok": True, "exists": True, "running": game_running(), "max": MENYOO_CAP_MAX, **caps}


def menyoo_caps_set(data: dict) -> tuple[int, dict]:
    new = {}
    for key in MENYOO_CAP_KEYS:
        val = data.get(key)
        if isinstance(val, bool) or not isinstance(val, int) or not 0 <= val <= MENYOO_CAP_MAX:
            return 400, {"ok": False, "error": "bad_value", "message": _t(
                f"Pon un número entero entre 0 y {MENYOO_CAP_MAX}.", f"Enter a whole number from 0 to {MENYOO_CAP_MAX}.")}
        new[key] = val
    if game_running():
        return 409, {"ok": False, "error": "game_running", "message": _t(
            "Cierra el juego antes de cambiar los límites: Menyoo reescribe su archivo al cerrarse.",
            "Close the game before changing the limits: Menyoo rewrites its file on exit.")}
    path = _menyoo_ini_path()
    if not os.path.isdir(os.path.dirname(path)):
        return 404, {"ok": False, "error": "menyoo_missing", "message": _t(
            "No se encuentra la carpeta de Menyoo. Instálalo primero.", "Menyoo folder not found. Install it first.")}
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8")
    except FileNotFoundError:
        text = ""
    except (OSError, UnicodeError) as exc:
        return 500, {"ok": False, "error": "read_failed", "message": str(exc)}
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl) if text else []
    section, at, done = "", None, set()
    for i, line in enumerate(lines):
        st = line.lstrip("\ufeff").strip()
        if st.startswith("["):
            section = st.strip("[]").lower()
            if section == "coop":
                at = i + 1
        elif section == "coop" and "=" in st:
            key = st.split("=")[0].strip().lower()
            if key in new:
                lines[i] = f"{key} = {new[key]}"
                done.add(key)
    missing = [f"{k} = {new[k]}" for k in MENYOO_CAP_KEYS if k not in done]
    if missing:
        if at is None:
            lines += ["[coop]"] + missing
        else:
            lines[at:at] = missing
    if os.path.isfile(path):
        try:
            shutil.copy2(path, path + ".bease-bak")
        except OSError:
            pass
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as fh:
            fh.write(nl.join(lines).encode("utf-8"))
        os.replace(tmp, path)
    except OSError as exc:
        return 500, {"ok": False, "error": "write_failed", "message": str(exc)}
    return 200, {**menyoo_caps_get(), "message": _t("Límites guardados.", "Limits saved.")}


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
        installed = bool(dll_present and stuff_present and _menyoo_is_bease(dll))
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
        return False, _t("Menyoo DX12 está desactivado en mods. Actívalo o reinstálalo para jugar online.",
                         "Menyoo DX12 is disabled in mods. Enable or reinstall it to play online.")
    return False, _t("Menyoo DX12 es obligatorio para jugar online. Instálalo en mods desde Bease.",
                     "Menyoo DX12 is required to play online. Install it in mods from Bease.")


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


def install_menyoo(override: dict | None = None) -> dict:
    """override = {"path", "version", "dll_sha256", "sha256", "size"}: paquete bajado de la Release."""
    if game_running():
        return {"ok": False, "error": "game_running",
                "message": _t("Cierra VODKA antes de instalar Menyoo DX12.",
                              "Close VODKA before installing Menyoo DX12.")}
    pay_path = override["path"] if override else MENYOO_PAYLOAD
    pay_version = override["version"] if override else MENYOO_VERSION
    if not os.path.isfile(pay_path) or not (override or os.path.isfile(MENYOO_MANIFEST)):
        return {"ok": False, "error": "payload_missing",
                "message": _t("No se encontró el paquete de Menyoo incluido en Bease.",
                              "The Menyoo package bundled with Bease was not found.")}
    corrupt = {"ok": False, "error": "payload_corrupt",
               "message": _t("El paquete de Menyoo incluido en Bease está dañado.",
                             "The Menyoo package bundled with Bease is corrupted.")}
    try:
        manifest = ({"dll_sha256": override["dll_sha256"], "payload_sha256": override["sha256"],
                     "payload_size": override["size"]} if override else _read_json(MENYOO_MANIFEST))
        want_dll_sha = str(manifest.get("dll_sha256") or "").lower()
        want_zip_sha = str(manifest.get("payload_sha256") or "").lower()
        want_size = int(manifest.get("payload_size") or 0)
        if (not re.fullmatch(r"[0-9a-f]{64}", want_dll_sha)
                or not re.fullmatch(r"[0-9a-f]{64}", want_zip_sha) or want_size <= 0):
            return corrupt
    except Exception:  # noqa: BLE001
        return corrupt
    try:
        if os.path.getsize(pay_path) != want_size or _file_sha256(pay_path) != want_zip_sha:
            return corrupt
    except OSError:
        return corrupt
    try:
        zf = zipfile.ZipFile(pay_path)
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
            if os.path.isfile(dll_path) and not _menyoo_is_bease(dll_path):
                bkdir = os.path.join(DATA_DIR, "mods-backups")
                os.makedirs(bkdir, exist_ok=True)
                shutil.copy2(dll_path, os.path.join(bkdir, "MenyooDX12.dll.%s.bak" % _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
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
                        "message": _t(f"No se pudo instalar Menyoo: {exc}",
                                      f"Could not install Menyoo: {exc}")}
            return corrupt
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "install_failed",
                    "message": _t(f"No se pudo instalar Menyoo: {exc}",
                                  f"Could not install Menyoo: {exc}")}
    return {
        "ok": True,
        "message": _t(f"Menyoo DX12 {pay_version} instalado en mods. Cierra y vuelve a abrir VODKA para cargarlo.",
                      f"Menyoo DX12 {pay_version} installed in mods. Close and reopen VODKA to load it."),
        "dll": dll_path,
        "stuff_dir": stuff_dir,
        "files_copied": copied,
        "files_skipped": skipped,
        "version": pay_version,
        "menyoo": menyoo_status(),
        "mods": mods_info(),
    }


def menyoo_update() -> dict:
    """Boton «Actualizar Menyoo»: baja la revision de la Release y deja instalado el DLL nuevo."""
    if game_running():
        return {"ok": False, "error": "game_running",
                "message": _t("Cierra VODKA antes de actualizar Menyoo.", "Close VODKA before updating Menyoo.")}
    hp = _hotpatch_manifest()
    if not hp:
        return {"ok": False, "error": "no_update",
                "message": _t("Esta versión de Bease no trae información de actualización de Menyoo. Actualiza Bease primero.",
                              "This Bease version has no Menyoo update info. Update Bease first.")}
    dll = menyoo_dll_path()
    try:
        cur = _file_sha256(dll) if os.path.isfile(dll) else ""
        manifest = _read_json(MENYOO_MANIFEST)
    except (OSError, ValueError):
        cur, manifest = "", {}
    was_cheats = cur in {hp["cheats"]["sha256"], str(manifest.get("cheats_dll_sha256") or "").lower()} - {""}
    try:
        noted = _read_json(os.path.join(DATA_DIR, "menyoo_variant.json"))
        was_cheats = was_cheats or (noted.get("sha256") == cur and noted.get("cheats") is True)
    except (OSError, ValueError, AttributeError):
        pass
    if not menyoo_hotpatch_sync(180.0):
        return {"ok": False, "error": "download_failed",
                "message": _t("No se pudo descargar Menyoo. Revisa tu conexión y vuelve a intentarlo.",
                              "Could not download Menyoo. Check your connection and try again.")}
    pay = _hotpatch_payload()
    try:
        with open(os.path.join(menyoo_stuff_dir(), "version.txt"), "r", encoding="utf-8", errors="replace") as fh:
            have = fh.read(64).strip().lstrip("vV. ")
    except OSError:
        have = ""
    if pay and (not os.path.isfile(dll) or not _menyoo_is_bease(dll) or have != pay["version"]):
        path = os.path.join(HOTPATCH_DIR, "payload-" + pay["sha256"] + ".zip")
        ready = False
        try:
            ready = os.path.isfile(path) and os.path.getsize(path) == pay["size"] and _file_sha256(path) == pay["sha256"]
        except OSError:
            ready = False
        if not ready and not _hotpatch_fetch(pay, path, 600.0):
            return {"ok": False, "error": "download_failed",
                    "message": _t("No se pudo descargar el paquete de Menyoo. Vuelve a intentarlo.",
                                  "Could not download the Menyoo package. Try again.")}
        res = install_menyoo({"path": path, "version": pay["version"], "dll_sha256": pay["dll_sha256"],
                              "sha256": pay["sha256"], "size": pay["size"]})
        if not res.get("ok"):
            return res
    ok, msg = menyoo_enforce(was_cheats)
    if not ok:
        return {"ok": False, "error": "enforce_failed", "message": msg}
    return {"ok": True,
            "message": _t(f"Menyoo actualizado a la revisión {_read_json(HOTPATCH_FILE).get('rev', '?')}. Abre VODKA para usarlo.",
                          f"Menyoo updated to revision {_read_json(HOTPATCH_FILE).get('rev', '?')}. Open VODKA to use it."),
            "menyoo": menyoo_status(), "mods": mods_info()}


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
    _group_mods(out)
    return out


_MOD_DOC_NAMES = {"readme", "leeme", "install", "uninstall", "update", "changelog"}
_MOD_DOC_EXT = (".txt", ".md", ".bat", ".sh")
_MOD_PACK_DIRS = {"licenses", "mods"}
_MOD_NOTICE_NAMES = ("license", "notice", "third-party", "readme")
# DLL de carga genéricas: su nombre no identifica a un mod.
_MOD_PROXY_STEMS = {"version", "dxgi", "dinput8", "d3d9", "d3d11", "d3d12", "winmm", "dsound", "xinput1_4"}


def _mod_stem(name: str) -> str:
    """vi_radio.asi.v0.3.2.bak -> vi_radio."""
    return name.split(".", 1)[0]


def _mod_root_of(name: str, roots: dict[str, str]) -> str:
    """Plugin cuyo nombre encabeza este archivo (vi_radio_state, Kerosene-LICENSE)."""
    stem = _mod_stem(name).lower()
    for key in sorted(roots, key=len, reverse=True):
        if stem == key:
            return key
        if key not in _MOD_PROXY_STEMS and stem.startswith((key + "_", key + "-")):
            return key
    return ""


def _mod_mentions(path: str, roots: dict[str, str]) -> dict[str, int]:
    try:
        with open(path, "rb") as fh:
            text = fh.read(2_000_000).decode("utf-8", errors="ignore").lower()
    except OSError:
        return {}
    hits = {k: len(re.findall(r"(?<![a-z0-9_])" + re.escape(k) + r"(?![a-z0-9_])", text))
            for k in roots if k not in _MOD_PROXY_STEMS}
    return {k: n for k, n in hits.items() if n}


def _group_mods(items: list[dict]) -> None:
    """Marca cada entrada con el mod al que pertenece (group / group_name).

    El grupo se puede borrar entero, así que ante la duda una entrada queda sola.
    """
    roots: dict[str, str] = {}
    for m in items:
        if m["kind"] == "plugin":
            stem = _mod_stem(m["display"])
            if len(stem) >= 3:
                roots.setdefault(stem.lower(), stem)
    owner: dict[int, str] = {}
    for m in items:
        # una carpeta solo entra por nombre exacto (Kerosene), nunca por prefijo
        if m["kind"] == "folder":
            owner[id(m)] = m["name"].lower() if m["name"].lower() in roots else ""
        else:
            owner[id(m)] = _mod_root_of(m["name"], roots)
    packages: dict[str, int] = {}
    for m in items:
        low = m["name"].lower()
        if owner[id(m)] or m["kind"] == "folder":
            continue
        if low.endswith(".log"):
            hits = _mod_mentions(m["path"], roots)
            if len(hits) == 1:  # el registro de un solo mod
                owner[id(m)] = next(iter(hits))
        elif low.endswith(_MOD_DOC_EXT) and _mod_stem(low) in _MOD_DOC_NAMES:
            hits = _mod_mentions(m["path"], roots)
            if hits:
                best = max(hits, key=hits.get)
                owner[id(m)] = best
                packages[best] = packages.get(best, 0) + 1
    # carpetas del propio paquete (licenses, mods): solo si todo lo de dentro es de mods conocidos
    for m in items:
        if not packages or owner[id(m)] or m["kind"] != "folder" or m["name"].lower() not in _MOD_PACK_DIRS:
            continue
        try:
            inside = os.listdir(m["path"])
        except OSError:
            continue
        if inside and all(_mod_root_of(n, roots) or n.lower().startswith(_MOD_NOTICE_NAMES) for n in inside):
            owner[id(m)] = max(packages, key=packages.get)
    for m in items:
        key = owner[id(m)]
        m["group"] = key or m["name"].lower()
        m["group_name"] = roots.get(key) or m["display"]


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
        return False, _t("Cierra VODKA antes de activar o desactivar mods.",
                         "Close VODKA before enabling or disabling mods.")
    d = mods_dir()
    raw = name if isinstance(name, str) else ""
    clean = os.path.basename(raw)
    if not clean or clean != raw:
        return False, _t("Mod no valido.", "Invalid mod.")
    p = os.path.join(d, clean)
    if not os.path.isfile(p):
        return False, _t("Ese mod ya no existe.", "That mod no longer exists.")
    low = clean.lower()
    try:
        if low.endswith(".disabled"):
            target = clean[: -len(".disabled")]
            if not target.lower().endswith((".asi", ".dll")):
                return False, _t("Solo se pueden activar plugins .asi o .dll.",
                                 "Only .asi or .dll plugins can be enabled.")
            q = os.path.join(d, target)
            if os.path.exists(q):
                return False, _t("Ya existe un archivo activo con ese nombre.",
                                 "An active file with that name already exists.")
            os.rename(p, q)
            return True, _t(f"{target} activado. Se carga al abrir VODKA.",
                            f"{target} enabled. It will load when VODKA opens.")
        if low.endswith((".asi", ".dll")):
            q = p + ".disabled"
            if os.path.exists(q):
                return False, _t("Ya existe una version desactivada de ese mod.",
                                 "A disabled version of that mod already exists.")
            os.rename(p, q)
            return True, _t(f"{clean} desactivado. VODKA ya no lo cargara.",
                            f"{clean} disabled. VODKA will no longer load it.")
    except OSError as exc:
        return False, _t(f"No se pudo renombrar: {exc}", f"Could not rename: {exc}")
    return False, _t("Ese archivo no es un plugin .asi o .dll.",
                     "That file is not an .asi or .dll plugin.")


def _all_mods_file() -> str:
    return os.path.join(DATA_DIR, "mods-all-off.json")


def set_all_mods(enabled: object) -> tuple[bool, str]:
    """Desactiva todos los plugins, o vuelve a activar los que desactivo este interruptor."""
    if game_running():
        return False, _t("Cierra VODKA antes de activar o desactivar mods.",
                         "Close VODKA before enabling or disabling mods.")
    if not isinstance(enabled, bool):
        return False, _t("Mod no valido.", "Invalid mod.")
    # devuelve antes lo que el bloqueo de cheats tenga apartado, o reapareceria activo despues
    ok, msg = cheat_lock(False)
    if not ok:
        return False, msg
    d = mods_dir()
    saved = _read_json(_all_mods_file())
    remembered = [n for n in saved.get("names") or [] if isinstance(n, str)] if saved.get("dir") == d else []
    plugins = [m for m in _mod_entries() if m.get("toggle")]
    off = {m["display"].lower(): m["name"] for m in plugins if not m["enabled"]}
    if enabled:
        # si no queda ninguno de los que apago el interruptor, se activan todos
        wanted = [off[n.lower()] for n in remembered if n.lower() in off] or list(off.values())
    else:
        wanted = [m["name"] for m in plugins if m["enabled"]]
    failed: list[str] = []
    done: list[str] = []
    for name in wanted:
        stale = os.path.join(d, name + ".disabled")
        if not enabled and os.path.isfile(stale):
            # copia desactivada antigua (mod reinstalado): se guarda aparte para poder apagar el nuevo
            try:
                bkdir = os.path.join(DATA_DIR, "mods-backups")
                os.makedirs(bkdir, exist_ok=True)
                stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                shutil.move(stale, os.path.join(bkdir, f"{name}.disabled.{stamp}.bak"))
            except OSError:
                pass
        ok, _msg = toggle_mod(name)
        if ok:
            done.append(name)
        else:
            failed.append(name)
    keep = [] if enabled else sorted(set(remembered) | set(done), key=str.lower)
    if enabled:
        keep = [n for n in remembered if n + ".disabled" in failed]
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(_all_mods_file(), "w", encoding="utf-8") as fh:
            json.dump({"dir": d, "names": keep}, fh)
    except OSError as exc:
        return False, _t(f"No se pudo guardar la lista de mods: {exc}", f"Could not save the mod list: {exc}")
    if failed:
        return False, _t(f"No se pudieron cambiar: {', '.join(failed[:4])}.",
                         f"Could not change: {', '.join(failed[:4])}.")
    if enabled:
        return True, _t(f"{len(done)} mods activados.", f"{len(done)} mods enabled.")
    return True, _t(f"{len(done)} mods desactivados.", f"{len(done)} mods disabled.")


def install_mod_zip(zip_path: object) -> dict:
    if game_running():
        return {"ok": False, "error": _t("Cierra VODKA antes de instalar mods.",
                                         "Close VODKA before installing mods.")}
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src) or not src.lower().endswith(".zip"):
        return {"ok": False, "error": _t("Indica la ruta de un archivo .zip valido.",
                                         "Provide the path to a valid .zip file.")}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": _t(f"No se pudo abrir el ZIP: {exc}",
                                         f"Could not open the ZIP: {exc}")}
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            return {"ok": False, "error": _t("El ZIP esta vacio.", "The ZIP is empty.")}
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 3_000_000_000,
                            _t("El ZIP es demasiado grande.", "The ZIP is too large."))
        if err:
            return {"ok": False, "error": err}
        d = mods_dir()
        rels = [n.strip("/") for n in names if n.strip("/")]
        wrap = None
        if any("/" not in r for r in rels):
            # El ZIP suelta archivos sueltos en la raiz: se agrupan en una
            # subcarpeta con el nombre del mod para que salgan como un solo
            # mod en la lista, no como archivos desperdigados.
            wrap = _safe_mod_relpath(os.path.splitext(os.path.basename(src))[0]) or "mod"
            if os.path.isfile(os.path.join(d, wrap)):
                n = 2
                while os.path.exists(os.path.join(d, f"{wrap} ({n})")):
                    n += 1
                wrap = f"{wrap} ({n})"
        try:
            os.makedirs(d, exist_ok=True)
            written = 0
            for i, n in zip(infos, names):
                rel = n.strip("/")
                if not rel:
                    continue
                if wrap:
                    rel = wrap + "/" + rel
                out = os.path.abspath(os.path.join(d, *rel.split("/")))
                if not out.startswith(d + os.sep):
                    return {"ok": False, "error": _t("El ZIP contiene rutas no seguras.",
                                                     "The ZIP contains unsafe paths.")}
                os.makedirs(os.path.dirname(out), exist_ok=True)
                with zf.open(i) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
                written += 1
        except _ZIP_READ_ERRORS as exc:
            return {"ok": False, "error": _t(f"No se pudo instalar: {exc}",
                                             f"Could not install: {exc}")}
    plugins = [n.strip("/") for n in names if n.lower().endswith((".asi", ".dll")) and "/" not in n.strip("/")]
    es_msg = f"{written} archivos instalados en la carpeta de mods."
    en_msg = f"{written} files installed into the mods folder."
    if plugins:
        es_msg += f" Plugins: {', '.join(plugins[:4])}."
        en_msg += f" Plugins: {', '.join(plugins[:4])}."
    elif any(n.lower().endswith((".asi", ".dll")) for n in names):
        es_msg += " Los plugins vienen en subcarpetas: comprueba que VODKA los cargue."
        en_msg += " The plugins are in subfolders: check that VODKA loads them."
    es_msg += " Se aplican al abrir VODKA."
    en_msg += " They apply when VODKA opens."
    msg = _t(es_msg, en_msg)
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
        return {"ok": False, "error": _t("No se permiten enlaces simbólicos como mod.",
                                         "Symbolic links are not allowed as a mod.")}
    base = os.path.basename(src)
    safe = _safe_mod_relpath(base)
    if not safe or "/" in safe or safe != base:
        return {"ok": False, "error": _t("El nombre del archivo no es válido para instalar como mod.",
                                         "The file name is not valid to install as a mod.")}
    root = os.path.abspath(mods_dir())
    dest = os.path.abspath(os.path.join(root, safe))
    if not _path_within(dest, root) or os.path.normcase(dest) == os.path.normcase(root):
        return {"ok": False, "error": _t("Ruta de destino no segura.", "Unsafe destination path.")}
    if os.path.isdir(dest):
        return {"ok": False, "error": _t(
            f"Ya existe una carpeta con el nombre {safe} en la carpeta de mods.",
            f"A folder named {safe} already exists in the mods folder.")}
    if os.path.lexists(dest) and _is_reparse_or_link(dest):
        return {"ok": False, "error": _t(f"El destino {safe} es un enlace simbólico.",
                                         f"The destination {safe} is a symbolic link.")}
    try:
        os.makedirs(root, exist_ok=True)
        shutil.copyfile(src, dest)
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo instalar el mod: {exc}",
                                         f"Could not install the mod: {exc}")}
    low = safe.lower()
    plugins = [safe] if low.endswith((".asi", ".dll")) else []
    es_msg = f"{safe} instalado en la carpeta de mods."
    en_msg = f"{safe} installed into the mods folder."
    if plugins:
        es_msg += " Se aplica al abrir VODKA."
        en_msg += " It applies when VODKA opens."
    entry = {"ok": True, "mode": "file", "message": _t(es_msg, en_msg), "files": 1, "plugins": plugins}
    entry.update(mods_info())
    return entry


def _install_mod_folder(src: str) -> dict:
    src_abs = os.path.abspath(src)
    if _is_reparse_or_link(src_abs):
        return {"ok": False, "error": _t("No se permiten enlaces simbólicos como origen del mod.",
                                         "Symbolic links are not allowed as the mod source.")}
    root = os.path.abspath(mods_dir())
    if _path_within(src_abs, root):
        return {"ok": False, "error": _t(
            "La carpeta de origen no puede estar dentro de la carpeta de mods.",
            "The source folder cannot be inside the mods folder.")}
    if _path_within(root, src_abs):
        return {"ok": False, "error": _t(
            "La carpeta de origen no puede contener la carpeta de mods.",
            "The source folder cannot contain the mods folder.")}
    entries: list[tuple[str, str, int]] = []
    total = 0
    try:
        stack: list[tuple[str, str]] = [(src_abs, "")]
        while stack:
            cur_abs, rel_dir = stack.pop()
            try:
                names = sorted(os.listdir(cur_abs), key=str.lower)
            except OSError as exc:
                return {"ok": False, "error": _t(f"No se pudo leer la carpeta de origen: {exc}",
                                                 f"Could not read the source folder: {exc}")}
            subdirs: list[tuple[str, str]] = []
            for name in names:
                p = os.path.join(cur_abs, name)
                rel = f"{rel_dir}/{name}" if rel_dir else name
                if _is_reparse_or_link(p):
                    return {"ok": False,
                            "error": _t(f"La carpeta contiene enlaces simbólicos o accesos no permitidos: {rel}",
                                        f"The folder contains symbolic links or disallowed shortcuts: {rel}")}
                try:
                    st = os.stat(p)
                except OSError as exc:
                    return {"ok": False, "error": _t(f"No se pudo leer {rel}: {exc}",
                                                     f"Could not read {rel}: {exc}")}
                if stat.S_ISDIR(st.st_mode):
                    subdirs.append((p, rel))
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue
                safe = _safe_mod_relpath(rel)
                if not safe or safe != rel:
                    return {"ok": False,
                            "error": _t(f"La carpeta contiene un nombre de archivo no seguro: {name}",
                                        f"The folder contains an unsafe file name: {name}")}
                size = int(st.st_size)
                entries.append((p, safe, size))
                total += size
                if len(entries) > MOD_INSTALL_MAX_FILES:
                    return {"ok": False,
                            "error": _t(f"La carpeta supera el máximo de {MOD_INSTALL_MAX_FILES} archivos.",
                                        f"The folder exceeds the maximum of {MOD_INSTALL_MAX_FILES} files.")}
                if total > MOD_INSTALL_MAX_BYTES:
                    return {"ok": False, "error": _t("La carpeta supera el tamaño máximo de 3 GB.",
                                                     "The folder exceeds the maximum size of 3 GB.")}
            for sub in reversed(subdirs):
                stack.append(sub)
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo leer la carpeta de origen: {exc}",
                                         f"Could not read the source folder: {exc}")}
    if not entries:
        return {"ok": False, "error": _t("La carpeta está vacía o no contiene archivos.",
                                         "The folder is empty or contains no files.")}
    written = 0
    try:
        os.makedirs(root, exist_ok=True)
        for sp, rel, _sz in entries:
            out = os.path.abspath(os.path.join(root, *rel.split("/")))
            if not _path_within(out, root) or os.path.normcase(out) == os.path.normcase(root):
                return {"ok": False, "error": _t("Ruta no segura en la carpeta.",
                                                 "Unsafe path in the folder.")}
            if os.path.isdir(out):
                return {"ok": False,
                        "error": _t(f"Ya existe una carpeta llamada '{os.path.basename(out)}' en la carpeta de mods.",
                                    f"A folder named '{os.path.basename(out)}' already exists in the mods folder.")}
            if os.path.lexists(out) and _is_reparse_or_link(out):
                return {"ok": False, "error": _t(f"El destino '{rel}' es un enlace simbólico.",
                                                 f"The destination '{rel}' is a symbolic link.")}
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(sp, out)
            written += 1
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo instalar la carpeta: {exc}",
                                         f"Could not install the folder: {exc}")}
    rels = [rel for _sp, rel, _sz in entries]
    plugins = [rel for rel in rels if rel.lower().endswith((".asi", ".dll")) and "/" not in rel]
    es_msg = f"{written} archivos instalados en la carpeta de mods."
    en_msg = f"{written} files installed into the mods folder."
    if plugins:
        es_msg += f" Plugins: {', '.join(plugins[:4])}."
        en_msg += f" Plugins: {', '.join(plugins[:4])}."
    elif any(rel.lower().endswith((".asi", ".dll")) for rel in rels):
        es_msg += " Los plugins vienen en subcarpetas: comprueba que VODKA los cargue."
        en_msg += " The plugins are in subfolders: check that VODKA loads them."
    es_msg += " Se aplican al abrir VODKA."
    en_msg += " They apply when VODKA opens."
    entry = {"ok": True, "mode": "folder", "message": _t(es_msg, en_msg), "files": written, "plugins": plugins}
    entry.update(mods_info())
    return entry


def install_mod_source(path: object) -> dict:
    """Instala un mod desde ZIP, archivo suelto (.asi/.dll/.ini/.lua...) o carpeta."""
    if game_running():
        return {"ok": False, "error": _t("Cierra VODKA antes de instalar mods.",
                                         "Close VODKA before installing mods.")}
    src = _clean_dir(path)
    if not src or "\x00" in src:
        return {"ok": False, "error": _t("Indica la ruta de un archivo o carpeta de mod válida.",
                                         "Provide the path to a valid mod file or folder.")}
    if not os.path.exists(src):
        if src.lower().endswith(".zip"):
            return {"ok": False, "error": _t("Indica la ruta de un archivo .zip valido.",
                                             "Provide the path to a valid .zip file.")}
        return {"ok": False, "error": _t("La ruta indicada no existe.",
                                         "The specified path does not exist.")}
    if os.path.isfile(src):
        if src.lower().endswith(".zip"):
            return install_mod_zip(src)
        return _install_mod_file(src)
    if os.path.isdir(src):
        return _install_mod_folder(src)
    return {"ok": False, "error": _t("Tipo de ruta no compatible: elige un archivo o una carpeta.",
                                     "Unsupported path type: choose a file or a folder.")}


def delete_mod(name: object) -> dict:
    if game_running():
        return {"ok": False, "error": _t("Cierra VODKA antes de borrar mods.",
                                         "Close VODKA before deleting mods.")}
    d = mods_dir()
    raw = name if isinstance(name, str) else ""
    clean = os.path.basename(raw)
    if not clean or clean != raw or clean in (".", ".."):
        return {"ok": False, "error": _t("Mod no valido.", "Invalid mod.")}
    p = os.path.join(d, clean)
    if not os.path.exists(p):
        return {"ok": False, "error": _t("Ese mod ya no existe.", "That mod no longer exists.")}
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
        return {"ok": False, "error": _t(f"No se pudo borrar: {exc}", f"Could not delete: {exc}")}
    return {"ok": True,
            "message": _t(f"{clean} borrado. Copia guardada en {dest}",
                          f"{clean} deleted. Copy saved to {dest}"),
            "backup": dest, **mods_info()}


# ----------------------------------------------------------------------------- VODKA incluido (instalacion todo de una)
def _cmd_percent(value: str) -> str:
    """Escapa % literales en valores de set "..." de un .cmd (cmd expande %VAR%)."""
    return value.replace("%", "%%")


def _launcher_text(console: str, base: str, gta: str, exe_name: str = "vodka.exe", mode: str = "cli") -> str:
    c = str(console if console is not None and str(console).strip() else "x").strip().lower()
    if c not in ("x", "s"):
        raise ValueError(_t("Perfil de consola no válido.", "Invalid console profile."))
    is_x = c == "x"
    budget = 2600 if is_x else 3200
    profile = "series-x" if is_x else "series-s"
    b = _cmd_percent(base)
    g = _cmd_percent(gta)
    e = _cmd_percent(str(exe_name or "vodka.exe"))
    invoke = f'wscript.exe //nologo //B "%~dp0{HIDDEN_LAUNCHER}" "%BASE%\\{e}"'
    if str(mode or "cli").strip().lower() == "cli":
        invoke += f' run "%LARP_GAME_DIR%\\game_scarlett_master.exe" --execute --console {profile} --stream-budget {budget}'
    lines = [
        "@echo off",
        "setlocal",
        f'set "BASE={b}"',
        f'set "LARP_GAME_DIR={g}"',
        *_cmd_dir_lines(base),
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
        "rem arreglos oficiales de clima dinamico y lluvia",
        'set "LARP_WEATHER_FIX=1"',
        'set "LARP_RAIN_FIX=1"',
        "rem log de la ultima sesion",
        'set "LARP_LOG_FILE=%BASE%\\vodka-ultima-sesion.log"',
        "rem el tema del overlay (Bease claro u oscuro) lo pone Bease al lanzar",
        'cd /d "%BASE%"',
        invoke,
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
    """Codifica .cmd en la pagina OEM que usa cmd.exe al leer lotes; si no cabe, UTF-8 con chcp."""
    try:
        cp = f"cp{int(ctypes.windll.kernel32.GetOEMCP())}"
        return text.encode(cp, "strict")
    except UnicodeEncodeError:
        return ("@chcp 65001 >nul\r\n" + text).encode("utf-8")
    except (LookupError, OSError, AttributeError, ValueError) as exc:
        raise ValueError(
            _t("La ruta contiene caracteres que no se pueden representar en la codificación OEM de cmd.exe: ",
               "The path contains characters that cannot be represented in cmd.exe's OEM encoding: ")
            + f"{exc}"
        ) from exc


def _encode_vbs_text(text: str) -> bytes:
    """Codifica .vbs en la pagina ANSI del sistema (mbcs) que usa WSH (strict)."""
    try:
        return text.encode("mbcs", "strict")
    except (UnicodeEncodeError, LookupError) as exc:
        raise ValueError(
            _t("La ruta contiene caracteres que no se pueden representar en la codificación ANSI de Windows: ",
               "The path contains characters that cannot be represented in Windows ANSI encoding: ")
            + f"{exc}"
        ) from exc


def _check_launcher_paths(base: str, gta: str) -> str:
    if "%" in base or "%" in gta:
        return _t(
            "Las rutas con '%' no son compatibles con el lanzador oculto de VBScript "
            "(WshShell.Run expande variables de entorno). Usa carpetas sin '%'.",
            "Paths containing '%' are not supported by the hidden VBScript launcher "
            "(WshShell.Run expands environment variables). Use folders without '%'.")
    return ""


def vodka_install_status() -> dict:
    info = vodka_payload_info()
    base = base_dir()
    linfo = launcher_info(base)
    return {
        "ok": True,
        "payload": info,
        "target": base,
        "foreign": bease_launchers.foreign_name(base),
        "installed_version": vodka_version(),
        "game_running": game_running(),
        "gta_dir": gta_dir(),
        "launcher": linfo,
        "amd": linfo.get("amd") or _amd_block({}),
        "launchers": {
            **{k: os.path.isfile(p) for k, p in cmd_paths().items()},
            "vbs": os.path.isfile(os.path.join(base, HIDDEN_LAUNCHER)),
        },
    }


def install_vodka(dest: object = None) -> tuple[bool, str, dict]:
    return False, bease_launchers.removed_msg(sys.modules[__name__], "VODKA"), vodka_install_status()


# ----------------------------------------------------------------------------- actualizaciones (Bease y VODKA)
UPDATES_DIR = os.path.join(DATA_DIR, "updates")


def _manifest_raw() -> tuple[dict | None, str]:
    url = read_update_config().get("manifest_url", "")
    if not url:
        return None, _t("No hay manifiesto configurado.", "No manifest is configured.")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + read_version(), "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(512_000).decode("utf-8", errors="replace")
        data = json.loads(raw)
        if not isinstance(data, dict) or "version" not in data:
            return None, _t("El manifiesto no contiene 'version'.",
                            "The manifest does not contain 'version'.")
        return data, ""
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


LATEWARP_NAME = "nvngx_latewarp.dll"
# Fuente y hash tomados del launcher de VODKA 0.8.1 (entrada "dlss-latewarp", NVIDIA Reflex 2 Frame Warp 310.7).
# El nombre del archivo dentro de la release se asume igual al de la DLL.
LATEWARP_URL = "https://github.com/skuza-oss/vodka-runtimes/releases/download/latewarp-310.7/" + LATEWARP_NAME
LATEWARP_SHA256 = "4cd075c1602458f731480db39c8c84965fb15c36e77c5ecc3304a6c199a893d2"
LATEWARP_MAX_BYTES = 8_000_000


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def latewarp_installed(base: str | None = None) -> bool:
    path = os.path.join(base or base_dir(), "dlss", LATEWARP_NAME)
    try:
        return os.path.isfile(path) and _sha256_file(path) == LATEWARP_SHA256
    except OSError:
        return False


def ensure_latewarp() -> tuple[bool, str]:
    """Descarga nvngx_latewarp.dll (Frame Warp) a <launcher>/dlss si falta, verificando el SHA256 antes de colocarla."""
    base = base_dir()
    dest_dir = os.path.join(base, "dlss")
    dest = os.path.join(dest_dir, LATEWARP_NAME)
    if latewarp_installed(base):
        return True, ""
    if not os.path.isdir(base):
        return False, _t("No se encontró la carpeta del launcher.", "The launcher folder was not found.")
    part = dest + ".part"
    try:
        os.makedirs(dest_dir, exist_ok=True)
        req = urllib.request.Request(LATEWARP_URL, headers={"User-Agent": "Bease/" + read_version()})
        h = hashlib.sha256()
        total = 0
        with urllib.request.urlopen(req, timeout=60) as resp, open(part, "wb") as fh:
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                total += len(chunk)
                if total > LATEWARP_MAX_BYTES:
                    raise ValueError(_t("archivo demasiado grande", "file too large"))
                h.update(chunk)
                fh.write(chunk)
        if h.hexdigest() != LATEWARP_SHA256:
            raise ValueError(_t("el hash no coincide con el esperado; no se instaló",
                                "the hash does not match the expected one; not installed"))
        os.replace(part, dest)
        return True, _t("Frame Warp: descargada nvngx_latewarp.dll.", "Frame Warp: downloaded nvngx_latewarp.dll.")
    except Exception as exc:  # noqa: BLE001
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        return False, _t(f"Frame Warp: no se pudo descargar nvngx_latewarp.dll ({exc}).",
                         f"Frame Warp: could not download nvngx_latewarp.dll ({exc}).")


def _frame_warp_wanted() -> bool:
    try:
        hw = detect_hardware()
    except Exception:  # noqa: BLE001
        hw = {}
    if str(hw.get("gpu_vendor") or "").strip().upper() == "AMD":
        return False
    return str(read_settings().get("frame_warp") or "").strip().lower() == "on"


def _download_zip(url: str, name: str) -> tuple[bool, str, str]:
    if not re.match(r"^https?://", url or "", re.I):
        return False, "", _t("URL de descarga no valida.", "Invalid download URL.")
    try:
        os.makedirs(UPDATES_DIR, exist_ok=True)
    except OSError as exc:
        return False, "", _t(f"No se pudo crear la carpeta de descargas: {exc}",
                             f"Could not create the downloads folder: {exc}")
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
                    raise ValueError(_t("archivo demasiado grande", "file too large"))
                fh.write(chunk)
        os.replace(part, dest)
        return True, dest, ""
    except Exception as exc:  # noqa: BLE001
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        return False, "", _t(f"No se pudo descargar: {exc}", f"Could not download: {exc}")


def update_download(target: object, url: object = None) -> dict:
    target = str(target or "bease").lower()
    if target == "vodka":
        return {"ok": False, "error": bease_launchers.removed_msg(sys.modules[__name__], "VODKA")}
    dl = str(url or "").strip()
    manifest = None
    if not dl:
        manifest, err = _manifest_raw()
        if manifest is None:
            return {"ok": False, "error": err or _t("No se pudo leer el manifiesto.",
                                                    "Could not read the manifest.")}
        if target == "vodka":
            v = manifest.get("vodka") if isinstance(manifest.get("vodka"), dict) else {}
            dl = str(v.get("download_url") or "")
        else:
            dl = str(manifest.get("download_url") or "")
    if not dl:
        if target == "vodka":
            err = _t("El manifiesto no tiene enlace de descarga para VODKA.",
                     "The manifest has no download link for VODKA.")
        else:
            err = _t("El manifiesto no tiene enlace de descarga para Bease.",
                     "The manifest has no download link for Bease.")
        return {"ok": False, "error": err}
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
    return {"ok": False, "error": bease_launchers.removed_msg(sys.modules[__name__], "VODKA")}


def apply_bease_update(zip_path: object) -> dict:
    """Prepara la actualizacion de Bease: extrae el ZIP y lanza un script que
    sustituye los archivos en cuanto se cierre Bease y lo vuelve a abrir."""
    src = _clean_dir(zip_path)
    if not src or not os.path.isfile(src):
        return {"ok": False, "error": _t("Indica la ruta del ZIP de Bease.",
                                         "Provide the path to the Bease ZIP.")}
    try:
        zf = zipfile.ZipFile(src)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": _t(f"No se pudo abrir el ZIP: {exc}",
                                         f"Could not open the ZIP: {exc}")}
    stage = os.path.join(DATA_DIR, "update", "staging")
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        names = [i.filename.replace("\\", "/") for i in infos]
        err = _check_zip_names(names)
        if err:
            return {"ok": False, "error": err}
        err = _zip_validate(zf, infos, 6_000_000_000,
                            _t("El ZIP es demasiado grande.", "The ZIP is too large."))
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
            return {"ok": False, "error": _t("Ese ZIP no parece una version de Bease (falta Bease.py).",
                                             "That ZIP does not look like a Bease version (Bease.py is missing).")}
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
            return {"ok": False, "error": _t(f"No se pudo extraer la actualizacion: {exc}",
                                             f"Could not extract the update: {exc}")}
    try:
        new_version = open(os.path.join(stage, "VERSION"), "r", encoding="utf-8").read().strip()
    except OSError:
        new_version = "?"
    script = os.path.join(DATA_DIR, "update", "aplicar-actualizacion.cmd")
    pid = os.getpid()
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        "setlocal",
        f'set "STAGE={stage}"',
        f'set "DEST={APP_DIR}"',
        f"title " + _t(f"Bease - actualizando a {new_version}",
                       f"Bease - updating to {new_version}"),
        "echo " + _t(f"Actualizando Bease a {new_version}... No cierres esta ventana.",
                     f"Updating Bease to {new_version}... Do not close this window."),
        ":wait",
        # rutas completas: con las herramientas de Git en el PATH, «find» es otro programa y no esperaba al cierre
        f'"%SystemRoot%\\System32\\tasklist.exe" /FI "PID eq {pid}" 2>nul | "%SystemRoot%\\System32\\find.exe" "{pid}" >nul',
        "if not errorlevel 1 (",
        "  \"%SystemRoot%\\System32\\ping.exe\" -n 2 127.0.0.1 >nul",
        "  goto wait",
        ")",
        'robocopy "%STAGE%" "%DEST%" /E /R:2 /W:1 /XD "%STAGE%\\vodka" >"%~dp0robocopy.log"',
        "if errorlevel 8 (",
        "  echo " + _t("No se pudo copiar la actualizacion. Abre Bease a mano.",
                       "Could not copy the update. Open Bease manually."),
        "  call :reopen",
        "  exit /b 1",
        ")",
        "call :reopen",
        "exit /b 0",
        # sin pasar por «start archivo.cmd»: deja una consola abierta y falla con & o parentesis en la ruta
        ":reopen",
        'if exist "%DEST%\\python\\Bease.exe" (start "" "%DEST%\\python\\Bease.exe" "%DEST%\\Bease.py" & exit /b)',
        'start "" /D "%DEST%" cmd /c ".\\Abrir Bease.cmd"',
        "exit /b",
    ]
    try:
        with open(script, "w", encoding="utf-8", newline="\r\n") as fh:
            fh.write("\n".join(lines) + "\n")
        # /s con comillas dobles: rutas con espacios, parentesis o & no rompen la linea
        subprocess.Popen('cmd.exe /d /s /c ""%s""' % script, cwd=os.path.dirname(script),
                         creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError as exc:
        return {"ok": False, "error": _t(f"No se pudo lanzar la actualizacion: {exc}",
                                         f"Could not launch the update: {exc}")}
    return {"ok": True,
            "message": _t(f"Bease se actualizara a {new_version} y se reiniciara en unos segundos.",
                          f"Bease will update to {new_version} and restart in a few seconds."),
            "version": new_version}


# ----------------------------------------------------------------------------- http
_MIME = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json; charset=utf-8",
    ".woff2": "font/woff2", ".mp3": "audio/mpeg", ".wav": "audio/wav",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "Bease/0.7"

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
            return False, 403, _t("Servidor no válido.", "Invalid server.")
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
            return False, 403, _t("Host no permitido.", "Host not allowed.")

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
            return False, 403, _t("Origen no permitido.", "Origin not allowed.")
        referer = self.headers.get("Referer")
        if referer is not None and (not referer.strip() or not same_origin(referer)):
            return False, 403, _t("Origen no permitido.", "Origin not allowed.")
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ctype != "application/json":
            return False, 415, _t("Content-Type debe ser application/json.",
                                  "Content-Type must be application/json.")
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
        refresh_data_dirs()
        path = urlparse(self.path).path
        try:
            if path == "/api/wallpaper":
                try:
                    with open(WALLPAPER_FILE, "rb") as fh:
                        photo = fh.read(WALLPAPER_MAX)
                except OSError:
                    photo = b""
                kind = _image_type(photo[:16])
                if not kind:
                    self._json(404, {"ok": False})
                    return
                self._send(200, photo, kind)
                return
            if path == "/api/menyoo/caps":
                self._json(200, menyoo_caps_get())
                return
            if path == "/api/settings/find":
                self._json(200, find_settings_status())
                return
            if path.startswith("/api/online/"):
                code, obj = online_dispatch("GET", path)
                self._json(code, obj)
                return
            if path.startswith("/api/modwebs/"):
                code, obj = modwebs_dispatch("GET", path, parse_qs(urlparse(self.path).query), {})
                self._json(code, obj)
                return
            if path.startswith("/api/sixm/"):
                code, obj = sixm_dispatch("GET", path)
                self._json(code, obj)
                return
            if path == "/assets/icon.png":
                query = parse_qs(urlparse(self.path).query)
                family, colour = query.get("f", [""])[0], "#" + query.get("c", [""])[0]
                if family not in ("bease", "anvil") or not _ACCENT_RE.fullmatch(colour):
                    self._json(404, {"ok": False})
                    return
                data = themed_icon(family, colour)
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "max-age=3600")
                self.end_headers()
                self.wfile.write(data)
                return
            if path == "/api/state":
                self._json(200, state())
                return
            if path == "/api/optimize/scan":
                self._json(200, {"ok": True, "apps": bease_optimize.scan(_optimize_protected())})
                return
            if path == "/api/backups":
                self._json(200, {"ok": True, "backups": list_backups()})
                return
            if path == "/api/updates":
                self._json(200, {"ok": True, "version": read_version(), "changelog": read_local_changelog(), "config": read_update_config()})
                return
            if path == "/api/catalog":
                settings, allowed = CATALOG, ALLOWED
                if bease_launchers.own_command(base_dir()):
                    settings = [{**s, "choices": [c for c in s["choices"] if (s["key"], c) not in _DARNER_NO_CHOICES]}
                                for s in CATALOG if s["key"] not in _DARNER_NO_KEYS]
                    allowed = {s["key"]: list(s["choices"]) for s in settings}
                self._json(200, {"ok": True, "settings": settings, "allowed": allowed})
                return
            if path == "/api/windows":
                self._json(200, bease_windows.status(DATA_DIR))
                return
            if path == "/api/cursor":
                self._json(200, {"ok": True, "cursor": cursor_prefs()})
                return
            if path == "/api/layout":
                self._json(200, {"ok": True, "layout": ui_layout()})
                return
            if path == "/api/custom_configs":
                self._json(200, {"ok": True, "configs": custom_configs_list(), "active": custom_configs_active()})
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
            if path == "/api/search/recent":
                self._json(200, {"ok": True, "items": read_recent_searches()})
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
            if path == "/api/americasm":
                self._json(200, {"version": americasm_installed()})
                return
            if path == "/api/launchers":
                self._json(200, bease_launchers.catalog(sys.modules[__name__]))
                return
            if path in ("/api/vodka/status", "/api/launcher/status"):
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
        if rel == "index.html":
            rel = _page_file()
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
                body = fh.read()
            if rel in ("index.html", "solid.html"):
                body = inject_boot_html(body)
            self._send(200, body, ctype)
        except OSError:
            self._send(500, b"error", "text/plain")

    def do_POST(self):  # noqa: N802
        refresh_data_dirs()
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
            if path.startswith("/api/sixm/"):
                code, obj = sixm_dispatch("POST", path, data)
                self._json(code, obj)
                return
            if path == "/api/launch":
                cheats_in = data.get("cheats")
                cheats = bool(cheats_in) if isinstance(cheats_in, bool) else None
                ok, msg = launch_game(data.get("console", "x"), cheats=cheats)
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "game_running": game_running()})
            elif path == "/api/wallpaper":
                ok, msg = set_wallpaper_photo(data.get("path"))
                self._json(200, {"ok": ok, "message": msg})
            elif path == "/api/americasm":
                action = data.get("action")
                if action in ("install", "update"):
                    ok, msg = americasm_install()
                elif action == "reinstall":
                    ok, msg = americasm_install(force=True)
                elif action == "play":
                    ok, msg = americasm_play()
                else:
                    ok, msg = False, _t("Acción no válida.", "Invalid action.")
                self._json(200, {"ok": ok, "message": msg, "version": americasm_installed()})
            elif path == "/api/stop":
                ok, msg = stop_game()
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "game_running": game_running()})
            elif path == "/api/optimize/close":
                ok, msg, res = optimize_close(data.get("exe"), data.get("force") is True)
                self._json(200, {"ok": ok, "message": msg, **res})
            elif path == "/api/issues/fix":
                ok, msg, changed = apply_issue_fix(data.get("id"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "changed": changed})
            elif path == "/api/settings":
                ok, msg, changed = save_settings(data.get("changes"))
                if ok and "frame_warp" in (data.get("changes") or {}) and _frame_warp_wanted():
                    lw_ok, lw_msg = ensure_latewarp()
                    if lw_msg:
                        msg = f"{msg} {lw_msg}"
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "changed": changed, "settings": read_settings()})
            elif path == "/api/windows":
                res = windows_action(data)
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/uistore":
                ok = save_ui_store(data.get("changes") if isinstance(data, dict) else None)
                self._json(200 if ok else 400, {"ok": ok})
            elif path == "/api/cursor":
                ok = save_cursor_prefs(data.get("cursor") if isinstance(data, dict) else None)
                self._json(200 if ok else 400, {"ok": ok})
            elif path == "/api/layout":
                ok = save_ui_layout(data.get("layout") if isinstance(data, dict) else None)
                self._json(200 if ok else 400, {"ok": ok})
            elif path == "/api/custom_configs":
                code, obj = custom_configs_action(data)
                if code == 200:
                    obj["active"] = custom_configs_active()
                self._json(code, obj)
            elif path == "/api/settings/raw":
                res = save_raw_settings(data.get("text"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/settings/find/start":
                self._json(200, find_settings_start())
            elif path == "/api/settings/find/stop":
                self._json(200, find_settings_stop())
            elif path == "/api/settings/import":
                res = import_settings_file(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/bindings/autocenter":
                ok, msg = set_auto_center(data.get("value"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "value": read_auto_center()})
            elif path == "/api/stream_budget":
                ok, msg = set_stream_budget(data.get("value"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "stream_budget": read_stream_budget()})
            elif path == "/api/restore":
                ok, msg = restore_backup(data.get("name", ""))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, "settings": read_settings()})
            elif path == "/api/menu_sync/sounds":
                ok = bease_menusync.save_sounds(DATA_DIR, data)
                if ok:
                    sync_menu()
                self._json(200 if ok else 400, {"ok": ok})
            elif path == "/api/prefs":
                ok, res = save_prefs(data.get("changes") if "changes" in data else data)
                if ok:
                    sync_menu()
                    self._json(200, {"ok": True, "prefs": res})
                else:
                    self._json(400, {"ok": False, "error": res})
            elif path == "/api/update/config":
                raw_url = data.get("manifest_url")
                url = raw_url.strip() if isinstance(raw_url, str) else ""
                if not isinstance(raw_url, str) or not re.match(r"^https?://\S+$", url, re.I):
                    self._json(400, {"ok": False, "error": _t(
                        "Falta manifest_url o no es una URL http(s) válida.",
                        "manifest_url is missing or is not a valid http(s) URL.")})
                else:
                    cfg = read_update_config()
                    cfg["manifest_url"] = url
                    write_update_config(cfg)
                    self._json(200, {"ok": True, "config": cfg})
            elif path == "/api/bogdy/clear_cache":
                res = clear_bogdy_cache()
                self._json(200 if res.get("ok") else 409, res)
            elif path == "/api/export_logs":
                res = export_logs()
                self._json(200 if res.get("ok") else 500, res)
            elif path == "/api/menyoo/caps":
                code, res = menyoo_caps_set(data)
                self._json(code, res)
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
                ok, msg, meta = _apply_preset_ex(data.get("preset"))
                if ok and _frame_warp_wanted():
                    lw_ok, lw_msg = ensure_latewarp()
                    if lw_msg:
                        msg = f"{msg} {lw_msg}"
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **meta, "presets": preset_list(), "settings": read_settings()})
            elif path == "/api/saves/export":
                res = export_saves()
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/saves/import":
                res = import_saves(data.get("paths") or data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/saves/open":
                ok = open_in_explorer(saves_dir())
                self._json(200, {"ok": ok, "dir": saves_dir(),
                                 "message": "" if ok else _t("La carpeta de partidas no existe todavia.",
                                                             "The saves folder does not exist yet.")})
            elif path == "/api/mods/toggle":
                ok, msg = toggle_mod(data.get("name"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **mods_info()})
            elif path == "/api/mods/all":
                ok, msg = set_all_mods(data.get("enabled"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg, **mods_info()})
            elif path == "/api/mods/install":
                res = install_mod_source(data.get("path"))
                self._json(200 if res.get("ok") else 400, res)
            elif path == "/api/mods/menyoo/update":
                res = menyoo_update()
                self._json(200 if res.get("ok") else (409 if res.get("error") == "game_running" else 400), res)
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
                self._json(200, {"ok": ok, "dir": mods_dir(),
                                 "message": "" if ok else _t("No se pudo abrir la carpeta de mods.",
                                                             "Could not open the mods folder.")})
            elif path in ("/api/launchers/install", "/api/launchers/select", "/api/launchers/remove"):
                srv = sys.modules[__name__]
                if path.endswith("/install"):
                    ok, msg = bease_launchers.install(srv, data.get("id"), data.get("dest"))
                elif path.endswith("/select"):
                    ok, msg = bease_launchers.select(srv, data.get("id"))
                else:
                    ok, msg = bease_launchers.remove(srv, data.get("id"))
                self._json(200 if ok else 400, {"ok": ok, "message": msg})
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
            elif path == "/api/console":
                console = str(data.get("console") or "")
                if console in ("x", "s", "ps5"):
                    with _STATE_LOCK:
                        cfg = read_config()
                        cfg["console"] = console
                        write_config(cfg)
                self._json(200, {"ok": console in ("x", "s", "ps5")})
            elif path == "/api/search/recent":
                self._json(200, {"ok": True, "items": save_recent_search(data)})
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
