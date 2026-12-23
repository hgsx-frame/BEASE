"""El menu del juego (Menyoo) usa el color y los sonidos de la interfaz de Bease.

Los colores van a menyooConfig.ini y a bease_theme.ini (la version sin trucos solo lee este ultimo).
Los sonidos los genera la propia interfaz; el menu carga Sounds/<nombre>.wav si existe.
"""
import base64
import binascii
import hashlib
import json
import os
import shutil
import threading
import time

CUES = ("focus_in", "nav_up_down", "nav_left_right", "select", "back", "text_arrive", "error")
DESIGNS = ("snow", "solid")
MAX_WAV = 400_000
_MANIFEST = "bease_sync.json"
_ORIGINALS = "antes-de-bease"
_BEFORE = "bease_sync_antes.json"  # colores y volumen que habia antes de sincronizar
_LOCK = threading.Lock()

# (color principal, color claro) por diseno y tema, los mismos que style.css y solid.css
_SNOW = {
    "light-blue": ((31, 102, 255), (87, 160, 255)), "light-pink": ((200, 30, 134), (239, 98, 178)),
    "light-green": ((63, 115, 0), (125, 196, 30)), "dark-blue": ((31, 102, 255), (87, 160, 255)),
    "dark-pink": ((236, 79, 178), (247, 140, 207)), "dark-green": ((125, 196, 30), (166, 224, 82)),
}
_SOLID = {
    "light-blue": ((31, 102, 255), (87, 160, 255)), "light-pink": ((196, 37, 124), (232, 92, 168)),
    "light-green": ((77, 130, 0), (124, 181, 24)), "dark-blue": ((59, 130, 246), (132, 180, 255)),
    "dark-pink": ((217, 70, 143), (245, 154, 198)), "dark-green": ((124, 181, 24), (159, 214, 58)),
}


def colours(design: str, theme: str, accent: str = "") -> dict:
    table = _SOLID if design == "solid" else _SNOW
    main, light = table.get(theme) or table["light-blue"]
    if len(accent) == 7 and accent[0] == "#":  # color propio elegido en Ajustes
        try:
            main = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
            light = tuple(round(c + (255 - c) * 0.3) for c in main)
        except ValueError:
            pass
    luma = 0.299 * main[0] + 0.587 * main[1] + 0.114 * main[2]
    ink = (15, 23, 42) if luma > 135 else (255, 255, 255)
    parts = {"titlebox": (main, 250), "accent": (light, 255), "selectionhi": (main, 245),
             "selectedtext": (ink, 255), "optionbreaks": (light, 245)}
    out = {}
    for name, (rgb, alpha) in parts.items():
        for channel, value in zip("RGBA", (*rgb, alpha)):
            out[f"{name}_{channel}"] = str(value)
    return out


def set_ini(text: str, section: str, values: dict) -> str:
    """Pone las claves de una seccion sin tocar el resto del archivo."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl) if text else []
    current, left, end = "", dict(values), None
    for i, line in enumerate(lines):
        stripped = line.lstrip("\ufeff").strip()
        if stripped.startswith("["):
            current = stripped.strip("[]").lower()
        if current == section.lower():
            if stripped:
                end = i + 1
            key = stripped.split("=")[0].strip()
            if "=" in stripped and key in left:
                lines[i] = f"{key} = {left.pop(key)}"
    if left:
        added = [f"{k} = {v}" for k, v in left.items()]
        if end is None:
            lines += [f"[{section}]", *added]
        else:
            lines[end:end] = added
    return nl.join(lines).rstrip(nl) + nl


def get_ini(text: str, section: str, keys) -> dict:
    current, out = "", {}
    for line in text.splitlines():
        stripped = line.lstrip("\ufeff").strip()
        if stripped.startswith("["):
            current = stripped.strip("[]").lower()
        elif current == section.lower() and "=" in stripped:
            key, _, value = stripped.partition("=")
            if key.strip() in keys:
                out[key.strip()] = value.strip()
    return out


def _write(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def _read(path: str) -> bytes | None:
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def save_sounds(data_dir: str, payload: object) -> bool:
    """Guarda los sonidos que ha generado la interfaz para su diseno."""
    if not isinstance(payload, dict) or payload.get("design") not in DESIGNS:
        return False
    files = payload.get("files")
    if not isinstance(files, dict) or set(files) != set(CUES):
        return False
    decoded = {}
    for cue in CUES:
        try:
            raw = base64.b64decode(files[cue], validate=True)
        except (TypeError, ValueError, binascii.Error):
            return False
        if not (44 < len(raw) <= MAX_WAV) or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            return False
        decoded[cue] = raw
    folder = os.path.join(data_dir, "menu-sound", payload["design"])
    with _LOCK:
        os.makedirs(folder, exist_ok=True)
        for cue, raw in decoded.items():
            _write(os.path.join(folder, cue + ".wav"), raw)
    return True


def _put_sounds(source: str, sounds: str) -> None:
    """Copia nuestros sonidos; si habia uno del usuario con ese nombre, se guarda aparte."""
    manifest_path = os.path.join(sounds, _MANIFEST)
    try:
        ours = json.loads(_read(manifest_path) or b"{}")
    except ValueError:
        ours = {}
    for cue in CUES:
        data = _read(os.path.join(source, cue + ".wav"))
        if data is None:
            continue
        os.makedirs(sounds, exist_ok=True)
        target = os.path.join(sounds, cue + ".wav")
        old = _read(target)
        if old is not None and hashlib.sha256(old).hexdigest() != ours.get(cue):
            backup = os.path.join(sounds, _ORIGINALS)
            os.makedirs(backup, exist_ok=True)
            kept = os.path.join(backup, cue + ".wav")
            if not os.path.exists(kept):
                shutil.copy2(target, kept)
            elif _read(kept) != old:  # otro archivo tuyo distinto: tambien se guarda
                shutil.copy2(target, os.path.join(backup, f"{cue}-{hashlib.sha256(old).hexdigest()[:8]}.wav"))
        ours[cue] = hashlib.sha256(data).hexdigest()
        _write(target, data)
        _write(manifest_path, json.dumps(ours).encode("utf-8"))


def _remove_sounds(sounds: str) -> None:
    manifest_path = os.path.join(sounds, _MANIFEST)
    try:
        ours = json.loads(_read(manifest_path) or b"")
    except ValueError:
        return
    for cue in CUES:
        target = os.path.join(sounds, cue + ".wav")
        data = _read(target)
        if data is not None and hashlib.sha256(data).hexdigest() == ours.get(cue):
            os.remove(target)
        backup = os.path.join(sounds, _ORIGINALS, cue + ".wav")
        if os.path.isfile(backup) and not os.path.exists(target):
            os.replace(backup, target)
    os.remove(manifest_path)


def drop_old_room_request(stuff: str, max_age: int = 600) -> None:
    """Una peticion de relay o de un servidor propio que el juego no llego a leer no debe activarse despues."""
    path = os.path.join(stuff, "auto_join.json")
    try:
        request = json.loads(_read(path) or b"")
        own = str(request.get("address") or "").startswith("127.0.0.1:")
        if (request.get("mode") == "host_relay" or own) and time.time() - os.path.getmtime(path) > max_age:
            os.remove(path)
    except (OSError, ValueError, AttributeError):
        pass


def apply(stuff: str, data_dir: str, prefs: dict) -> bool:
    """Deja el menu como la interfaz. No hace nada si el menu no esta instalado."""
    if not stuff or not os.path.isdir(stuff):
        return False
    design = "solid" if prefs.get("ui_design") == "solid" else "snow"
    ini = os.path.join(stuff, "menyooConfig.ini")
    theme_file = os.path.join(stuff, "bease_theme.ini")
    sounds = os.path.join(stuff, "Sounds")
    with _LOCK:
        try:
            raw = _read(ini)
            text = (raw or b"").decode("utf-8")
            if not prefs.get("menu_sync", True):
                if os.path.isfile(theme_file):  # solo si antes habiamos sincronizado
                    os.remove(theme_file)
                    try:
                        before = json.loads(_read(os.path.join(stuff, _BEFORE)) or b"{}")
                    except ValueError:
                        before = {}
                    look = {**colours("snow", "light-blue"), **(before.get("colours") or {})}
                    text = set_ini(text, "colours", look)
                    if before.get("audio"):
                        text = set_ini(text, "audio", before["audio"])
                    _write(ini, text.encode("utf-8"))
                    try:
                        os.remove(os.path.join(stuff, _BEFORE))
                    except OSError:
                        pass
                _remove_sounds(sounds)
                return True
            look = colours(design, str(prefs.get("theme") or ""), str(prefs.get("accent") or ""))
            if not os.path.isfile(theme_file) and not os.path.isfile(os.path.join(stuff, _BEFORE)):
                before = {"colours": get_ini(text, "colours", look), "audio": get_ini(text, "audio", ("enabled", "volume"))}
                _write(os.path.join(stuff, _BEFORE), json.dumps(before).encode("utf-8"))
            text = set_ini(text, "colours", look)
            text = set_ini(text, "audio", {"enabled": "true" if prefs.get("sounds", True) else "false",
                                           "volume": str(round(float(prefs.get("volume", 0.7)) * 100))})
            _write(ini, text.encode("utf-8"))
            _write(theme_file, set_ini("", "colours", look).encode("utf-8"))
            marker = os.path.join(stuff, "bease_theme.marker")
            if not os.path.exists(marker):  # sin marca, el menu con trucos repondria el tema azul
                _write(marker, b"1")
            _put_sounds(os.path.join(data_dir, "menu-sound", design), sounds)
        except (OSError, ValueError, UnicodeError):
            return False  # el menu arranca igual, con lo que tuviera
    return True
