"""Bease - «Optimizar»: apps abiertas que no hacen falta para jugar, con cierre una a una.

Solo se puede cerrar lo que sale en el escaneo: nunca procesos de Windows, drivers, antivirus,
Bease, el launcher ni el juego. «Cerrar» pide la salida como la X de la ventana; «Forzar cierre»
termina el proceso y lo decide el usuario.
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

_MB = 1024 * 1024
_MIN_OTHER_MB = 150  # apps sin catalogar: solo si tienen ventana y gastan de verdad

# exe (minusculas) -> (nombre visible, tipo)
KNOWN = {
    "chrome.exe": ("Google Chrome", "browser"), "msedge.exe": ("Microsoft Edge", "browser"),
    "firefox.exe": ("Firefox", "browser"), "brave.exe": ("Brave", "browser"),
    "opera.exe": ("Opera", "browser"), "vivaldi.exe": ("Vivaldi", "browser"),
    "discord.exe": ("Discord", "chat"), "ms-teams.exe": ("Microsoft Teams", "chat"),
    "teams.exe": ("Microsoft Teams", "chat"), "slack.exe": ("Slack", "chat"),
    "zoom.exe": ("Zoom", "chat"), "skype.exe": ("Skype", "chat"),
    "telegram.exe": ("Telegram", "chat"), "whatsapp.exe": ("WhatsApp", "chat"),
    "whatsapp.root.exe": ("WhatsApp", "chat"),
    "spotify.exe": ("Spotify", "media"),
    "steam.exe": ("Steam", "store"), "epicgameslauncher.exe": ("Epic Games", "store"),
    "eadesktop.exe": ("EA app", "store"), "upc.exe": ("Ubisoft Connect", "store"),
    "battle.net.exe": ("Battle.net", "store"), "galaxyclient.exe": ("GOG Galaxy", "store"),
    "riotclientservices.exe": ("Riot Client", "store"),
    "onedrive.exe": ("OneDrive", "sync"), "dropbox.exe": ("Dropbox", "sync"),
    "googledrivefs.exe": ("Google Drive", "sync"),
    "obs64.exe": ("OBS Studio", "capture"), "medal.exe": ("Medal", "capture"),
    "overwolf.exe": ("Overwolf", "capture"), "outplayed.exe": ("Outplayed", "capture"),
    "rtss.exe": ("RivaTuner (overlay)", "overlay"),
    "wallpaper32.exe": ("Wallpaper Engine", "extra"), "wallpaper64.exe": ("Wallpaper Engine", "extra"),
    "lively.exe": ("Lively Wallpaper", "extra"), "widgets.exe": ("Widgets de Windows", "extra"),
    "phoneexperiencehost.exe": ("Enlace móvil", "extra"),
    "creative cloud.exe": ("Adobe Creative Cloud", "extra"), "ccxprocess.exe": ("Adobe (segundo plano)", "extra"),
    "qbittorrent.exe": ("qBittorrent", "download"), "utorrent.exe": ("uTorrent", "download"),
}

# nunca se ofrecen, aunque tengan ventana y gasten memoria
PROTECTED = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe",
    "winlogon.exe", "svchost.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe", "audiodg.exe",
    "sihost.exe", "ctfmon.exe", "taskhostw.exe", "runtimebroker.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "searchhost.exe", "applicationframehost.exe",
    "textinputhost.exe", "systemsettings.exe", "conhost.exe", "taskmgr.exe", "msmpeng.exe",
    "securityhealthsystray.exe", "msedgewebview2.exe", "bease.exe", "python.exe", "pythonw.exe",
    "vodka.exe", "vodka-launcher.exe", "tequila.exe", "tequila-launcher.exe", "larp.exe",
    "larp-launcher.exe", "nvcontainer.exe", "nvidia overlay.exe", "amdrsserv.exe",
    "radeonsoftware.exe", "sixm.exe",
    # consolas e intérpretes: cerrar por nombre mataría también scripts de Bease/SixM
    "powershell.exe", "pwsh.exe", "cmd.exe", "windowsterminal.exe", "openconsole.exe", "bash.exe",
    "node.exe", "java.exe", "javaw.exe", "py.exe", "ssh.exe", "wsl.exe",
    # editores, máquinas virtuales e instaladores: cortarlos puede perder trabajo o romper cosas
    "code.exe", "cursor.exe", "devenv.exe", "rider64.exe", "idea64.exe", "pycharm64.exe",
    "vmware.exe", "vmware-vmx.exe", "virtualbox.exe", "virtualboxvm.exe", "vmmem", "vmmemwsl",
    "msiexec.exe", "trustedinstaller.exe", "tiworker.exe", "winget.exe",
}
# mismo criterio por patrón: SixM, instaladores y VPN tienen muchos nombres distintos
PROTECTED_PARTS = ("sixm", "setup", "install", "unins", "update", "vpn", "wireguard", "tailscale",
                   "zerotier", "hamachi", "warp-svc", "cloudflare warp", "antivirus")


def _blocked(exe: str, blocked: set[str]) -> bool:
    return exe in blocked or any(part in exe for part in PROTECTED_PARTS)


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


class _MEMCOUNTERS(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_QUERY_LIMITED, _TERMINATE, _WM_CLOSE = 0x1000, 0x0001, 0x0010


def _libs():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                               ctypes.POINTER(wintypes.DWORD)]
    k32.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MEMCOUNTERS), wintypes.DWORD]
    u32.EnumWindows.argtypes = [_WNDENUMPROC, wintypes.LPARAM]
    u32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u32.IsWindowVisible.argtypes = u32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    return k32, u32


def _session(k32, pid: int) -> int:
    sid = wintypes.DWORD()
    return sid.value if k32.ProcessIdToSessionId(pid, ctypes.byref(sid)) else -1


def _processes() -> list[tuple[int, str]]:
    """(pid, exe) de la sesion del usuario, sin el propio Bease."""
    k32, _ = _libs()
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    if snap in (None, wintypes.HANDLE(-1).value):
        return []
    out: list[tuple[int, str]] = []
    mine = _session(k32, os.getpid())
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            pid = entry.th32ProcessID
            if pid > 4 and pid != os.getpid() and _session(k32, pid) == mine:
                out.append((pid, entry.szExeFile))
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return out


def _memory(pid: int) -> int:
    k32, _ = _libs()
    handle = k32.OpenProcess(_QUERY_LIMITED, False, pid)
    if not handle:
        return 0
    try:
        counters = _MEMCOUNTERS()
        counters.cb = ctypes.sizeof(counters)
        ok = k32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        return int(counters.WorkingSetSize) if ok else 0
    finally:
        k32.CloseHandle(handle)


def _windows() -> dict[int, list[int]]:
    """pid -> ventanas visibles con titulo."""
    _, u32 = _libs()
    found: dict[int, list[int]] = {}

    def visit(hwnd, _lparam):
        if u32.IsWindowVisible(hwnd) and u32.GetWindowTextLengthW(hwnd):
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            found.setdefault(pid.value, []).append(hwnd)
        return True

    u32.EnumWindows(_WNDENUMPROC(visit), 0)
    return found


def scan(protected: set[str] | None = None) -> list[dict]:
    blocked = PROTECTED | {p.lower() for p in (protected or set())}
    windows = _windows()
    apps: dict[str, dict] = {}
    for pid, exe in _processes():
        key = exe.lower()
        if key not in KNOWN and _blocked(key, blocked) or key in blocked:
            continue
        app = apps.setdefault(key, {"exe": key, "pids": [], "bytes": 0, "window": False})
        app["pids"].append(pid)
        app["bytes"] += _memory(pid)
        app["window"] = app["window"] or pid in windows
    out = []
    for key, app in apps.items():
        mb = app["bytes"] // _MB
        name, kind = KNOWN.get(key, (None, "other"))
        if name is None:
            if not app["window"] or mb < _MIN_OTHER_MB:
                continue
            name = key[:-4] if key.endswith(".exe") else key
        out.append({"exe": key, "name": name, "kind": kind, "mb": mb,
                    "processes": len(app["pids"]), "window": app["window"]})
    return sorted(out, key=lambda a: (a["kind"] == "other", -a["mb"]))


def _image_name(k32, handle) -> str:
    size = wintypes.DWORD(32768)
    buf = ctypes.create_unicode_buffer(size.value)
    if not k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
        return ""
    return os.path.basename(buf.value).lower()


def close(exe: str, force: bool = False, protected: set[str] | None = None, wait: float = 4.0) -> dict:
    """Cierra una app del escaneo. Devuelve {found, closed, window}."""
    key = str(exe or "").lower()
    if key not in {a["exe"] for a in scan(protected)}:
        return {"found": False, "closed": False, "window": False}
    k32, u32 = _libs()
    pids = [pid for pid, name in _processes() if name.lower() == key]
    if force:
        for pid in pids:
            handle = k32.OpenProcess(_TERMINATE | _QUERY_LIMITED, False, pid)
            if not handle:
                continue
            try:
                if _image_name(k32, handle) == key:  # el pid puede haberse reutilizado
                    k32.TerminateProcess(handle, 1)
            finally:
                k32.CloseHandle(handle)
    else:
        windows = _windows()
        for pid in pids:
            for hwnd in windows.get(pid, []):
                u32.PostMessageW(hwnd, _WM_CLOSE, 0, 0)
    end = time.monotonic() + wait
    while True:
        alive = [pid for pid, name in _processes() if name.lower() == key]
        if not alive or time.monotonic() >= end:
            break
        time.sleep(0.25)
    windows = _windows() if alive else {}
    return {"found": True, "closed": not alive, "window": any(pid in windows for pid in alive)}
