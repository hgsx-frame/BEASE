"""Esconde la consola que abre el launcher de VIctory Bogdy para arrancar el juego.

Cerrar esa ventana cierra el juego. Se esconde cuando el motor ya corre y vuelve a salir si el motor
termina y la consola sigue abierta (su script se queda esperando una tecla para enseñar el error).
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

LAUNCHER = "victory-bogdy-launcher.exe"
ENGINE = "victory-amd.exe"
SHELLS = ("powershell.exe", "pwsh.exe", "cmd.exe")
# GetAncestor(h, 3): con Windows Terminal la ventana visible es la duena de la consola, no la consola.
# Se ejecuta en un proceso aparte: engancharse a una consola ajena cambia los manejadores del que lo hace.
_HELPER = ("import ctypes,sys;from ctypes import wintypes as w;k=ctypes.WinDLL('kernel32');u=ctypes.WinDLL('user32');"
           "k.GetConsoleWindow.restype=w.HWND;u.ShowWindow.argtypes=[w.HWND,ctypes.c_int];"
           "u.GetAncestor.argtypes=[w.HWND,ctypes.c_uint];u.GetAncestor.restype=w.HWND;k.FreeConsole();"
           "ok=k.AttachConsole(int(sys.argv[1]));h=k.GetConsoleWindow() if ok else None;"
           "h and u.ShowWindow(u.GetAncestor(h,3),int(sys.argv[2]));sys.exit(0 if h else 1)")
_lock = threading.Lock()
_running = False
_until = 0.0


class _Entry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


def processes() -> list[tuple[int, int, str]]:
    """(pid, pid del padre, nombre en minusculas)."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Entry)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    out, entry = [], _Entry()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        ok = k.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            out.append((entry.th32ProcessID, entry.th32ParentProcessID, entry.szExeFile.lower()))
            ok = k.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    return out


def step(procs: list[tuple[int, int, str]], shells: dict[int, bool]) -> list[tuple[int, bool]]:
    """Actualiza shells {pid: escondida} y devuelve que hay que cambiar: (pid, esconder)."""
    names = {pid: name for pid, _ppid, name in procs}
    launchers = {pid for pid, name in names.items() if name == LAUNCHER}
    for pid, ppid, name in procs:
        if name in SHELLS and ppid in launchers:
            shells.setdefault(pid, False)
    children: dict[int, list[int]] = {}
    for pid, ppid, _name in procs:
        children.setdefault(ppid, []).append(pid)
    changes = []
    for shell in list(shells):
        if shell not in names:
            del shells[shell]
            continue
        queue, seen, playing = [shell], set(), False
        while queue:
            pid = queue.pop()
            if pid in seen:
                continue
            seen.add(pid)
            playing = playing or names.get(pid) == ENGINE
            queue.extend(children.get(pid, []))
        if playing != shells[shell]:
            changes.append((shell, playing))
    return changes


def set_console(pid: int, visible: bool) -> bool:
    try:
        return subprocess.run([sys.executable, "-I", "-c", _HELPER, str(pid), "5" if visible else "0"],
                              creationflags=0x08000000, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=15).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _run(log) -> None:
    global _running
    shells: dict[int, bool] = {}
    try:
        while True:
            procs = processes()
            for pid, hide in step(procs, shells):
                if set_console(pid, not hide):
                    shells[pid] = hide
                    log("consola de VIctory Bogdy " + ("escondida" if hide else "visible"))
            busy = shells or any(name in (LAUNCHER, ENGINE) for _p, _pp, name in procs)
            with _lock:
                if not busy and time.monotonic() > _until:
                    _running = False
                    return
            time.sleep(1.0)
    except Exception as exc:  # noqa: BLE001  (sin esto la consola solo se ve, como antes)
        log("consola de VIctory Bogdy: " + repr(exc))
        with _lock:
            _running = False


def watch(log=lambda _m: None) -> None:
    """Vigila desde que se abre el launcher hasta que se cierran el y el juego."""
    global _running, _until
    if os.name != "nt":
        return
    with _lock:
        _until = time.monotonic() + 120.0
        if _running:
            return
        _running = True
    threading.Thread(target=_run, args=(log,), name="bease-bogdy-console", daemon=True).start()
