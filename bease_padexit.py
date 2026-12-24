"""Abrir o cerrar el juego con el mando: L1+R1+L2+R2 (LB+RB+LT+RT) mantenidos 5 segundos.

La Gamepad API de la interfaz solo responde con Bease en primer plano; jugando hay que leer el mando
desde aquí: XInput para Xbox y winmm para DualSense / DualShock (fabricante Sony, 054C).
"""
import ctypes
import math
import os
import struct
import threading
import time
import wave
from ctypes import wintypes

HOLD = 5.0
_SONY = 0x054C
_SONY_MASK = 0x00F0      # botones 5-8 del mando: L1, R1, L2, R2
_XI_SHOULDERS = 0x0300   # LB + RB
_XI_TRIGGER = 80         # de 0 a 255


class _XPad(ctypes.Structure):
    _fields_ = [("packet", wintypes.DWORD), ("buttons", wintypes.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class _JoyCaps(ctypes.Structure):
    _fields_ = [("mid", wintypes.WORD), ("pid", wintypes.WORD), ("name", wintypes.WCHAR * 32),
                ("numbers", ctypes.c_uint * 19), ("reg", wintypes.WCHAR * 32), ("vxd", wintypes.WCHAR * 260)]


class _JoyInfo(ctypes.Structure):
    _fields_ = [(n, wintypes.DWORD) for n in ("size", "flags", "x", "y", "z", "r", "u", "v",
                                              "buttons", "number", "pov", "res1", "res2")]


def xinput_chord(buttons: int, lt: int, rt: int) -> bool:
    return buttons & _XI_SHOULDERS == _XI_SHOULDERS and lt >= _XI_TRIGGER and rt >= _XI_TRIGGER


def sony_chord(buttons: int) -> bool:
    return buttons & _SONY_MASK == _SONY_MASK


def strength(progress: float) -> float:
    """Fuerza de la vibración: ya fuerte al empezar y al máximo al final."""
    return 0.55 + 0.45 * max(0.0, min(1.0, progress))


class DualSense:
    """Vibración de un DualSense por USB: informe HID de salida 0x02 con solo los bits de los motores,
    así no toca gatillos ni luces. Por Bluetooth el informe es otro y aquí no vibra."""

    _IDS = ("vid_054c&pid_0ce6", "vid_054c&pid_0df2")  # DualSense y DualSense Edge

    def __init__(self):
        self.handles: list[tuple[int, int]] = []

    def _open(self):
        class Guid(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        class Caps(ctypes.Structure):
            _fields_ = [("usage", wintypes.USHORT), ("page", wintypes.USHORT), ("input", wintypes.USHORT),
                        ("output", wintypes.USHORT), ("rest", wintypes.USHORT * 28)]

        hid, cfg = ctypes.WinDLL("hid"), ctypes.WinDLL("cfgmgr32")
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        hid.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
        hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
        hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        guid = Guid()
        hid.HidD_GetHidGuid(ctypes.byref(guid))
        size = wintypes.ULONG()
        if cfg.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0) or not size.value:
            return
        buffer = ctypes.create_unicode_buffer(size.value)
        if cfg.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, buffer, size, 0):
            return
        for path in ctypes.wstring_at(buffer, size.value).split("\0"):
            if not any(i in path.lower() for i in self._IDS):
                continue
            handle = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0, None)  # lectura/escritura compartida
            if handle in (None, wintypes.HANDLE(-1).value):
                continue
            data, caps = ctypes.c_void_p(), Caps()
            if hid.HidD_GetPreparsedData(handle, ctypes.byref(data)):
                hid.HidP_GetCaps(data, ctypes.byref(caps))
                hid.HidD_FreePreparsedData(data)
            if caps.output in (48, 63, 64):  # USB
                self.handles.append((handle, caps.output))
            else:
                k32.CloseHandle(ctypes.c_void_p(handle))

    @staticmethod
    def report(level: float, size: int) -> bytes:
        motor = max(0, min(255, int(level * 255)))
        data = bytearray(size)
        data[0], data[1] = 0x02, 0x03  # vibración compatible activada
        data[3] = data[4] = motor      # motor derecho e izquierdo
        return bytes(data)

    def set(self, level: float) -> bool:
        if not self.handles:
            if not level:
                return False
            self._open()
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD,
                                  ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        sent, written = False, wintypes.DWORD()
        for handle, size in self.handles:
            data = self.report(level, size)
            sent = bool(k32.WriteFile(handle, data, len(data), ctypes.byref(written), None)) or sent
        if not level or not sent:  # se cierra al terminar: el mando puede desenchufarse entre usos
            for handle, _size in self.handles:
                k32.CloseHandle(handle)
            self.handles = []
        return sent


class Pads:
    """Lee los mandos conectados. Los huecos vacíos solo se vuelven a mirar cada 2 s."""

    def __init__(self):
        self.xinput = None
        for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                self.xinput = ctypes.WinDLL(name)
                break
            except OSError:
                pass
        self.winmm = ctypes.WinDLL("winmm")
        self.xslots: list[int] = []
        self.sony: list[int] = []
        self.scanned = 0.0
        self.dualsense = DualSense()
        self.shaking = False

    def rumble(self, level: float) -> None:
        if not level and not self.shaking:
            return
        self.shaking = bool(level)
        motor = ctypes.c_ushort(max(0, min(65535, int(level * 65535))))
        speeds = (ctypes.c_ushort * 2)(motor.value, motor.value)
        for i in self.xslots:
            self.xinput.XInputSetState(i, ctypes.byref(speeds))
        try:
            self.dualsense.set(level)
        except OSError:
            pass

    def scan(self):
        self.scanned = time.monotonic()
        state = _XPad()
        self.xslots = [i for i in range(4) if self.xinput and self.xinput.XInputGetState(i, ctypes.byref(state)) == 0]
        caps = _JoyCaps()
        self.sony = [i for i in range(16)
                     if self.winmm.joyGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0 and caps.mid == _SONY]

    def chord(self) -> bool:
        if time.monotonic() - self.scanned > 2.0:
            self.scan()
        state = _XPad()
        for i in self.xslots:
            if self.xinput.XInputGetState(i, ctypes.byref(state)) == 0 and xinput_chord(state.buttons, state.lt, state.rt):
                return True
        info = _JoyInfo()
        info.size, info.flags = ctypes.sizeof(info), 0x80  # JOY_RETURNBUTTONS
        return any(self.winmm.joyGetPosEx(i, ctypes.byref(info)) == 0 and sony_chord(info.buttons) for i in self.sony)


def tick_gap(progress: float) -> float:
    """Segundos entre un sonido y el siguiente: de medio segundo a 60 ms según se llena la cuenta."""
    return max(0.06, 0.55 * (0.11 ** max(0.0, min(1.0, progress))))


class Hold:
    """La cuenta atrás, sin mando ni sonido de verdad para poder probarla."""

    def __init__(self, cue, close, seconds: float = HOLD, rumble=lambda level: None):
        self.cue, self.close, self.seconds, self.rumble = cue, close, seconds, rumble
        self.since = None
        self.next_tick = 0.0
        self.ticks = 0
        self.done = False

    def update(self, pressed: bool, now: float):
        if not pressed:
            self.rumble(0.0)
            if self.since is not None and not self.done:
                self.cue("back")  # soltado antes de tiempo
            self.since, self.done = None, False
            return
        if self.done:
            return  # hasta que no se suelte no vuelve a contar
        if self.since is None:
            self.since, self.next_tick, self.ticks = now, now, 0
        held = now - self.since
        if held >= self.seconds:
            self.done = True
            self.rumble(0.0)
            self.cue("select")
            self.close()
            return
        self.rumble(strength(held / self.seconds))
        if now >= self.next_tick:
            self.cue("nav_up_down" if self.ticks % 2 else "nav_left_right")
            self.ticks += 1
            self.next_tick = now + tick_gap(held / self.seconds)


def _blip(path: str) -> None:
    """Un toque corto para cuando la interfaz aún no ha guardado sus sonidos."""
    rate = 22050
    frames = b"".join(struct.pack("<h", int(9000 * math.sin(i * 2 * math.pi * 880 / rate) * (1 - i / 900)))
                      for i in range(900))
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(frames)


def cue_player(data_dir: str, read_prefs):
    """Suena el sonido del menú del diseño en uso, el mismo que oyes en Bease."""
    def play(name: str):
        try:
            import winsound
            prefs = read_prefs()
            if prefs.get("sounds") is False:
                return
            design = "solid" if prefs.get("ui_design") == "solid" else "snow"
            path = os.path.join(data_dir, "menu-sound", design, name + ".wav")
            if not os.path.isfile(path):
                path = os.path.join(data_dir, "pad-blip.wav")
                if not os.path.isfile(path):
                    _blip(path)
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:  # noqa: BLE001 - el sonido nunca debe impedir el cierre
            pass
    return play


def own_window_focused() -> bool:
    """La ventana de delante es de este proceso: con Bease detrás, el atajo no abre nada."""
    user32 = ctypes.WinDLL("user32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value == os.getpid()


class Toggle:
    """Con el juego abierto el atajo lo cierra; en el launcher lo abre. Tras cumplirse (o al abrir o
    cerrar el juego) hay que soltar los botones antes de que vuelva a contar."""

    def __init__(self, cue, close_game, open_game=None, rumble=lambda level: None, seconds: float = HOLD):
        self.close_game, self.open_game = close_game, open_game
        self.hold = Hold(cue, self._fire, seconds, rumble)
        self.playing = False
        self.action = None

    def _fire(self):
        if self.action:
            self.action()

    def update(self, chord: bool, playing: bool, focused: bool, now: float):
        action = self.close_game if playing else (self.open_game if focused else None)
        if chord and self.hold.since is not None and playing != self.playing:
            self.hold.done = True  # el juego se ha abierto o cerrado a mitad: hay que soltar
        self.playing = playing
        if chord and self.hold.done:
            self.hold.rumble(0.0)
            return
        if self.hold.since is None:
            self.action = action
        self.hold.update(chord and action is not None, now)


def watch(in_game, close_game, data_dir: str, read_prefs, open_game=None) -> threading.Thread:
    """Vigila el atajo: con el juego abierto y, si hay cómo abrirlo, con Bease en primer plano."""
    def run():
        pads = Pads()
        toggle = Toggle(cue_player(data_dir, read_prefs), close_game, open_game, rumble=pads.rumble)
        playing, checked = False, 0.0
        while True:
            try:
                now = time.monotonic()
                if now - checked > 1.0:
                    playing, checked = in_game(), now
                pressed = pads.chord()
                toggle.update(pressed, playing, open_game is not None and own_window_focused(), now)
                time.sleep(0.02 if pressed else 0.1)
            except Exception:  # noqa: BLE001
                try:
                    pads.rumble(0.0)  # que no se quede vibrando
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(2.0)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread
