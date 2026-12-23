"""Experimental: llevar el cursor y el color de Bease a Windows, con copia de lo anterior para restaurarlo.

Solo toca HKCU. La copia se hace antes del primer cambio y no se sobrescribe hasta restaurar.
BEASE_WINDOWS_ROOT desvía todo a una clave de pruebas y no avisa a Windows.
"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
import shutil
import struct
import threading
import winreg

_LOCK = threading.Lock()
_CURSORS = r"Control Panel\Cursors"
_DESKTOP = r"Control Panel\Desktop"
_ACCENT = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
_DWM = r"Software\Microsoft\Windows\DWM"
_CURSOR_VALUES = [(_CURSORS, "Arrow"), (_CURSORS, "Hand"), (_CURSORS, ""), (_CURSORS, "Scheme Source"),
                  (_CURSORS, "CursorBaseSize")]
_COLOUR_VALUES = [(_ACCENT, "AccentColorMenu"), (_ACCENT, "StartColorMenu"), (_ACCENT, "AccentPalette"),
                  (_DWM, "AccentColor"), (_DWM, "ColorizationColor"), (_DWM, "ColorizationAfterglow"),
                  (_DESKTOP, "AutoColorization")]
_SIZES = (32, 48, 64, 80, 96)


def _sandbox() -> str:
    return os.environ.get("BEASE_WINDOWS_ROOT", "").strip("\\")


def _key(path: str) -> str:
    root = _sandbox()
    return root + "\\" + path if root else path


def _read(path: str, name: str):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _key(path)) as key:
            value, kind = winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None
    if isinstance(value, bytes):
        return {"kind": kind, "hex": value.hex()}
    return {"kind": kind, "value": value}


def _write(path: str, name: str, value, kind: int) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _key(path), 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, kind, value)


def _delete(path: str, name: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _key(path), 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass


def _backup_path(data_dir: str) -> str:
    return os.path.join(data_dir, "windows_backup.json")


def _load(data_dir: str) -> dict:
    try:
        with open(_backup_path(data_dir), encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("copia de Windows ilegible")
    return data


def _save(data_dir: str, data: dict) -> None:
    os.makedirs(data_dir, exist_ok=True)
    path = _backup_path(data_dir)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(path + ".tmp", path)


def _backup(data_dir: str, part: str, values: list) -> None:
    data = _load(data_dir)
    saved = data.setdefault(part, [])
    known = {(path, name) for path, name, _old in saved}
    # la copia es la de ANTES de Bease: no se pisa; solo se añade lo que una versión anterior no guardaba
    new = [[path, name, _read(path, name)] for path, name in values if (path, name) not in known]
    if new:
        saved.extend(new)
        _save(data_dir, data)


def _restore(data_dir: str, part: str, allowed: list) -> bool:
    data = _load(data_dir)
    if part not in data:
        return False
    for path, name, old in data[part]:
        if (path, name) not in allowed:
            continue
        if old is None:
            _delete(path, name)
        else:
            _write(path, name, bytes.fromhex(old["hex"]) if "hex" in old else old["value"], old["kind"])
    del data[part]
    _save(data_dir, data)
    return True


def _set_cursor_size(size: int) -> None:
    if not _sandbox():  # 0x2029: lo mismo que el control deslizante de tamaño del puntero de Windows
        ctypes.windll.user32.SystemParametersInfoW(0x2029, 0, ctypes.c_void_p(size), 0x01)


def _notify_cursors() -> None:
    if not _sandbox():
        ctypes.windll.user32.SystemParametersInfoW(0x0057, 0, None, 0)  # SPI_SETCURSORS


def _notify_colour() -> None:
    if not _sandbox():
        done = ctypes.c_size_t()
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, ctypes.c_wchar_p("ImmersiveColorSet"),
                                                 0x0002, 300, ctypes.byref(done))


def status(data_dir: str) -> dict:
    with _LOCK:
        data = _load(data_dir)
    return {"ok": True, "cursor": "cursor" in data, "colour": "colour" in data}


def _cur_file(images: list, decode) -> bytes:
    """images: [{size, x, y, png}] del lienzo de la interfaz -> archivo .cur con entradas BMP."""
    if not isinstance(images, list) or not 1 <= len(images) <= len(_SIZES):
        raise ValueError("imágenes del cursor")
    entries = []
    for image in images:
        size, hot_x, hot_y = int(image["size"]), int(image["x"]), int(image["y"])
        raw = base64.b64decode(str(image["png"]), validate=True)
        if size not in _SIZES or not 0 <= hot_x < size or not 0 <= hot_y < size or len(raw) > 200_000:
            raise ValueError("imagen del cursor")
        if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[16:24] != struct.pack(">II", size, size):
            raise ValueError("imagen del cursor")
        width, height, pixels = decode(raw)
        bgra = bytearray()
        for y in range(height - 1, -1, -1):
            row = pixels[y * width * 4:(y + 1) * width * 4]
            line = bytearray(row)
            line[0::4], line[2::4] = row[2::4], row[0::4]
            bgra += line
        head = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        entries.append((size, hot_x, hot_y, head + bytes(bgra) + bytes((size + 31) // 32 * 4 * size)))
    offset = 6 + 16 * len(entries)
    out = struct.pack("<HHH", 0, 2, len(entries))
    for size, hot_x, hot_y, blob in entries:
        out += struct.pack("<BBBBHHII", size, size, 0, 0, hot_x, hot_y, len(blob), offset)
        offset += len(blob)
    return out + b"".join(entry[3] for entry in entries)


def apply_cursor(data_dir: str, arrow: list, hand: list, decode, base: int = 32) -> None:
    if base not in (32, 48, 64, 80, 96):
        raise ValueError("tamaño del cursor")
    files = {"Arrow": _cur_file(arrow, decode), "Hand": _cur_file(hand, decode)}
    with _LOCK:
        # nombre por contenido: Windows recarga seguro y el anterior sigue ahí hasta que se cambia el registro
        folder = os.path.join(data_dir, "wincursor")
        os.makedirs(folder, exist_ok=True)
        paths = {}
        for name, blob in files.items():
            paths[name] = os.path.join(folder, f"{name}-{hashlib.sha256(blob).hexdigest()[:12]}.cur")
            with open(paths[name], "wb") as fh:
                fh.write(blob)
        _backup(data_dir, "cursor", _CURSOR_VALUES)
        for name, path in paths.items():
            _write(_CURSORS, name, path, winreg.REG_EXPAND_SZ)
        _write(_CURSORS, "CursorBaseSize", base, winreg.REG_DWORD)
        _set_cursor_size(base)
        _notify_cursors()
        keep = {os.path.basename(p) for p in paths.values()}
        for old in os.listdir(folder):
            if old.endswith(".cur") and old not in keep:
                os.remove(os.path.join(folder, old))


def restore_cursor(data_dir: str) -> bool:
    with _LOCK:
        old = next((o for _p, n, o in _load(data_dir).get("cursor", []) if n == "CursorBaseSize"), None)
        done = _restore(data_dir, "cursor", _CURSOR_VALUES)
        if done:
            _set_cursor_size(int(old["value"]) if old else 32)
            _notify_cursors()
            shutil.rmtree(os.path.join(data_dir, "wincursor"), ignore_errors=True)
    return done


def apply_colour(data_dir: str, colour: str) -> None:
    if not re.fullmatch(r"#[0-9a-f]{6}", colour or ""):
        raise ValueError("color")
    rgb = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]

    def mix(to: int, k: float) -> list:
        return [int(c + (to - c) * k + 0.5) for c in rgb]

    def abgr(value: list) -> int:
        return 0xFF000000 | value[2] << 16 | value[1] << 8 | value[0]

    shades = [mix(255, .6), mix(255, .4), mix(255, .2), rgb, mix(0, .2), mix(0, .4), mix(0, .6), rgb]
    palette = b"".join(bytes(shade) + b"\xff" for shade in shades)
    dwm = 0xC4000000 | rgb[0] << 16 | rgb[1] << 8 | rgb[2]
    with _LOCK:
        _backup(data_dir, "colour", _COLOUR_VALUES)
        _write(_ACCENT, "AccentColorMenu", abgr(rgb), winreg.REG_DWORD)
        _write(_ACCENT, "StartColorMenu", abgr(mix(0, .2)), winreg.REG_DWORD)
        _write(_ACCENT, "AccentPalette", palette, winreg.REG_BINARY)
        _write(_DWM, "AccentColor", abgr(rgb), winreg.REG_DWORD)
        _write(_DWM, "ColorizationColor", dwm, winreg.REG_DWORD)
        _write(_DWM, "ColorizationAfterglow", dwm, winreg.REG_DWORD)
        _write(_DESKTOP, "AutoColorization", 0, winreg.REG_DWORD)  # si no, el fondo de pantalla lo cambia
        _notify_colour()


def restore_colour(data_dir: str) -> bool:
    with _LOCK:
        done = _restore(data_dir, "colour", _COLOUR_VALUES)
        if done:
            _notify_colour()
    return done
