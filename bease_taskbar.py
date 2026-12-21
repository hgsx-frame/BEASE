"""Anclar a la barra de tareas: sin esto Windows ancla python\\Bease.exe sin argumentos y no abre nada.

Se le dice a la ventana con qué comando, nombre e icono debe crearse el anclado.
"""
from __future__ import annotations

import ctypes
import os
import sys
import uuid
from ctypes import wintypes

APP_ID = "Bease.SnowEdition.1"  # el mismo que en los accesos directos del instalador
_FMTID = uuid.UUID("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
_IID_STORE = uuid.UUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
_PID_COMMAND, _PID_ICON, _PID_NAME, _PID_ID = 2, 3, 4, 5
_VT_LPWSTR = 31


class _GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]

    @classmethod
    def of(cls, value: uuid.UUID):
        return cls((ctypes.c_ubyte * 16)(*value.bytes_le))


class _KEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", wintypes.USHORT), ("r1", wintypes.USHORT), ("r2", wintypes.USHORT),
                ("r3", wintypes.USHORT), ("ptr", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


def relaunch_command(script: str) -> str:
    """Bease.exe del instalador si existe; en una copia suelta, el Python incluido con Bease.py."""
    stub = os.environ.get("BEASE_EXE", "")
    if os.path.isfile(stub):
        return '"%s"' % stub
    return '"%s" "%s"' % (sys.executable, os.path.abspath(script))


def _method(store, index, *argtypes):
    vtable = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtable[index])


def _store(hwnd: int):
    shell32 = ctypes.windll.shell32
    shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.POINTER(_GUID),
                                                    ctypes.POINTER(ctypes.c_void_p)]
    shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long
    store = ctypes.c_void_p()
    hr = shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(_GUID.of(_IID_STORE)), ctypes.byref(store))
    if hr < 0 or not store:
        raise OSError("SHGetPropertyStoreForWindow 0x%08x" % (hr & 0xFFFFFFFF))
    return store


def apply(hwnd: int, script: str, icon: str, name: str = "Bease") -> None:
    values = [(_PID_COMMAND, relaunch_command(script)), (_PID_NAME, name)]
    if os.path.isfile(icon):
        values.append((_PID_ICON, icon + ",0"))
    values.append((_PID_ID, APP_ID))  # el id va al final: es el que hace efectivos los demás
    store = _store(hwnd)
    try:
        set_value = _method(store, 6, ctypes.POINTER(_KEY), ctypes.POINTER(_PROPVARIANT))
        for pid, text in values:
            buf = ctypes.create_unicode_buffer(text)
            var = _PROPVARIANT(vt=_VT_LPWSTR, ptr=ctypes.cast(buf, ctypes.c_void_p))
            hr = set_value(store, ctypes.byref(_KEY(_GUID.of(_FMTID), pid)), ctypes.byref(var))
            if hr < 0:
                raise OSError("SetValue %d 0x%08x" % (pid, hr & 0xFFFFFFFF))
        _method(store, 7)(store)
    finally:
        _method(store, 2)(store)


def read(hwnd: int) -> dict[int, str]:
    """Lo que la ventana tiene puesto (para comprobarlo)."""
    store = _store(hwnd)
    out = {}
    try:
        get_value = _method(store, 5, ctypes.POINTER(_KEY), ctypes.POINTER(_PROPVARIANT))
        for pid in (_PID_COMMAND, _PID_ICON, _PID_NAME, _PID_ID):
            var = _PROPVARIANT()
            if get_value(store, ctypes.byref(_KEY(_GUID.of(_FMTID), pid)), ctypes.byref(var)) >= 0 \
                    and var.vt == _VT_LPWSTR:
                out[pid] = ctypes.wstring_at(var.ptr)
                ctypes.windll.ole32.PropVariantClear(ctypes.byref(var))
    finally:
        _method(store, 2)(store)
    return out
