"""Bease - ventana nativa sin marco (WebView2 via pywebview) con respaldo Edge --app.

La barra de titulo es la nuestra (HTML). Arrastrar/minimizar/maximizar/cerrar y redimensionar
desde los bordes se resuelven con la API nativa de Win32 a traves de pywebview.
"""
from __future__ import annotations

import re
import ctypes
from ctypes import wintypes
import datetime as _dt
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor")
if os.path.isdir(VENDOR) and VENDOR not in sys.path:
    sys.path.insert(0, VENDOR)

# Flags de WebView2: menos red/caché/procesos sin desactivar la GPU. Si el usuario ya
# define la variable, se respeta su valor.
WEBVIEW2_ARGS = (
    "--disable-background-networking --disable-component-update --disable-sync "
    "--disable-default-apps --disable-extensions --disable-breakpad --no-first-run "
    "--disable-domain-reliability --disable-client-side-phishing-detection "
    "--disable-features=msEdgeTranslate,msSmartScreenProtection,msEdgeFluentOverlayScrollbar "
    "--renderer-process-limit=1 --disk-cache-size=52428800 --js-flags=--max-old-space-size=128"
)
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", WEBVIEW2_ARGS)

import bease_taskbar
import bease_server as srv  # noqa: E402

ICON_FILE = os.path.join(HERE, "assets", "bease.ico")
ICON_FILES = {
    "blue": os.path.join(HERE, "assets", "bease-blue.ico"),
    "pink": os.path.join(HERE, "assets", "bease-pink.ico"),
    "green": os.path.join(HERE, "assets", "bease-green.ico"),
}
# Solid Edition: el yunque sustituye al copo de Snow.
SOLID_ICON_FILES = {
    "blue": os.path.join(HERE, "assets", "anvil-blue.ico"),
    "pink": os.path.join(HERE, "assets", "anvil-pink.ico"),
    "green": os.path.join(HERE, "assets", "anvil-green.ico"),
}
ICON_ACCENTS = ("blue", "pink", "green")
LOG_FILE = os.path.join(srv.DATA_DIR, "bease.log")
APP_TITLE = "Bease · VODKA Control 0.7"


def theme_accent(theme) -> str:
    """Acento de icono para un tema de Bease: *-pink -> pink, *-green -> green, resto blue."""
    name = str(theme or "").strip().lower()
    if name.endswith("-pink"):
        return "pink"
    if name.endswith("-green"):
        return "green"
    return "blue"


def icon_accent(value) -> str:
    """Normaliza un acento o un tema al acento de ICON_FILES (desconocido -> blue)."""
    name = str(value or "").strip().lower()
    if name in ICON_FILES or re.fullmatch(r"#[0-9a-f]{6}", name):  # #rrggbb: color propio
        return name
    return theme_accent(name)


def solid_design() -> bool:
    return srv.read_prefs().get("ui_design") == "solid"


def window_background() -> str:
    """Color de la ventana antes de que pinte la página: el de siempre en Snow, el fondo del tema en Solid."""
    prefs = srv.read_prefs()
    if prefs.get("ui_design") != "solid":
        return "#eaf2ff"
    return "#f3f4f6" if str(prefs.get("theme", "")).startswith("light-") else "#0e0f11"


def icon_path_for(accent) -> str:
    """Ruta del ICO del acento según el diseño (copo o yunque); si el archivo falta, cae a assets\\bease.ico."""
    solid = solid_design()
    accent = icon_accent(accent)
    if accent.startswith("#"):
        try:
            return srv.themed_ico("anvil" if solid else "bease", accent)
        except Exception as exc:  # noqa: BLE001
            log("icono con color propio: " + repr(exc))
            accent = theme_accent(srv.read_prefs().get("theme", "light-blue"))
    files = SOLID_ICON_FILES if solid else ICON_FILES
    path = files.get(accent, "")
    if path and os.path.isfile(path):
        return path
    return ICON_FILE


def log(msg: str) -> None:
    try:
        os.makedirs(srv.DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(_dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S ") + msg.rstrip() + "\n")
    except OSError:
        pass


_ICON_HANDLES: list[int] = []


def apply_window_icon(form, hwnd: int, accent: str = "blue") -> bool:
    """Icono propio para la barra de tareas y Alt+Tab (Form.Icon + WM_SETICON con tamanos reales).

    Usa el ICO del acento pedido (blue/pink/green) y cae a assets\\bease.ico si falta.
    """
    ok = False
    accent = icon_accent(accent)
    path = icon_path_for(accent)
    try:
        from System.Drawing import Icon
        if os.path.isfile(path):
            form.Icon = Icon(path)
            form.ShowIcon = True
            ok = True
    except Exception as exc:  # noqa: BLE001
        log("form.Icon error: " + repr(exc))
    if not os.path.isfile(path):
        return ok
    try:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.LoadImageW.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SendMessageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        u.GetSystemMetrics.restype = ctypes.c_int
        u.GetSystemMetrics.argtypes = [ctypes.c_int]
        WM_SETICON, IMAGE_ICON, LR_LOADFROMFILE = 0x0080, 1, 0x0010
        big = (int(u.GetSystemMetrics(11)) or 32, int(u.GetSystemMetrics(12)) or 32)
        small = (int(u.GetSystemMetrics(49)) or 16, int(u.GetSystemMetrics(50)) or 16)
        for which, (cx, cy) in ((1, big), (0, small), (2, small)):  # ICON_BIG, ICON_SMALL, ICON_SMALL2
            h = u.LoadImageW(None, path, IMAGE_ICON, cx, cy, LR_LOADFROMFILE)
            if h:
                u.SendMessageW(hwnd, WM_SETICON, which, h)
                _ICON_HANDLES.append(int(h))
                ok = True
        log(f"icono aplicado acento={accent} ruta={path} ({big[0]}x{big[1]} / {small[0]}x{small[1]})")
    except Exception as exc:  # noqa: BLE001
        log("WM_SETICON error: " + repr(exc))
    return ok


def single_instance() -> bool:
    mutex = os.environ.get("BEASE_MUTEX_NAME") or "Local\\BeaseAppMutex_1"
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW(None, False, mutex)
    return k32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


# ----------------------------------------------------------------------------- fallback Edge
def find_browser() -> str | None:
    candidates = [
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), r"Google\Chrome\Application\chrome.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), r"Google\Chrome\Application\chrome.exe"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def run_edge_fallback(port: int) -> None:
    browser = find_browser()
    if not browser:
        try:
            ctypes.windll.user32.MessageBoxW(0, srv._t("No se encontró WebView2, Edge ni Chrome para dibujar la interfaz de Bease.", "WebView2, Edge or Chrome was not found to draw the Bease interface."), "Bease", 0x10)
        except Exception:  # noqa: BLE001
            pass
        return
    profile_dir = os.path.join(srv.DATA_DIR, "edge-profile")
    os.makedirs(profile_dir, exist_ok=True)
    flags = [
        f"--app=http://127.0.0.1:{port}/",
        f"--user-data-dir={profile_dir}",
        "--window-size=1270,850",
        "--window-position=90,40",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
        "--disable-component-update",
        "--disable-sync",
        "--no-service-autorun",
        "--hide-crash-restore-bubble",
        "--disable-features=Translate,msEdgeSplitScreen,msEdgeFirstRunExperience",
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
    ]
    proc = subprocess.Popen([browser, *flags], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    srv.EDGE_PROC = proc
    log("ventana de respaldo Edge/Chrome lanzada (sin barra personalizada)")
    try:
        while proc.poll() is None:
            if srv.SHUTDOWN_FLAG.is_set():
                break
            time.sleep(0.2)
        if proc.poll() is None:
            srv._run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], timeout=10)
    except KeyboardInterrupt:
        pass


UI_SCALES = {"small": 0.85, "normal": 1.0, "large": 1.15}
MIN_ZOOM = 0.7
_BASE_SIZE: list = []  # tamano de la ventana al abrirse, antes de escalar
# preset: tamano elegido en Estilo · free: estirada a mano · max: area de trabajo · full: pantalla entera
_WINDOW: dict = {"mode": "preset", "size": None, "back": None}


def window_scale(wanted: float, width: int, height: int, area_width: int, area_height: int) -> float:
    """Escala pedida, recortada a lo que cabe en el area de trabajo."""
    if width <= 0 or height <= 0:
        return 1.0
    return min(wanted, area_width / width, area_height / height)


def window_zoom(mode: str, wanted: float, width: int, height: int, base_width: int, base_height: int) -> float:
    """Zoom de la interfaz para una ventana de width x height; lo que sobra de ancho o alto lo llena el diseno."""
    if base_width <= 0 or base_height <= 0:
        return 1.0
    fit = min(width / base_width, height / base_height)
    if mode in ("max", "full"):
        fit *= wanted
    return max(MIN_ZOOM, fit)


def resize_rect(edge: str, rect: tuple, dx: int, dy: int, min_width: int, min_height: int) -> tuple:
    """Nuevo (x, y, ancho, alto) al arrastrar un borde o esquina; el lado contrario no se mueve."""
    x, y, width, height = rect
    if "right" in edge:
        width = max(min_width, width + dx)
    if "left" in edge:
        new = max(min_width, width - dx)
        x, width = x + width - new, new
    if "bottom" in edge:
        height = max(min_height, height + dy)
    if "top" in edge:
        new = max(min_height, height - dy)
        y, height = y + height - new, new
    return x, y, width, height


def _window_file() -> str:
    return os.path.join(srv.DATA_DIR, "window.json")


def load_window_state() -> None:
    try:
        with open(_window_file(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        mode = data.get("mode")
        size = data.get("size")
        if mode in ("preset", "free", "max", "full"):
            _WINDOW["mode"] = mode
        if isinstance(size, list) and len(size) == 2 and all(isinstance(v, int) and 200 <= v <= 20000 for v in size):
            _WINDOW["size"] = size
        if _WINDOW["mode"] == "free" and not _WINDOW["size"]:
            _WINDOW["mode"] = "preset"
    except (OSError, ValueError, AttributeError):
        pass


def save_window_state() -> None:
    try:
        os.makedirs(srv.DATA_DIR, exist_ok=True)
        with open(_window_file(), "w", encoding="utf-8") as fh:
            json.dump({"mode": _WINDOW["mode"], "size": _WINDOW["size"]}, fh)
    except OSError as exc:
        log("no se pudo guardar el tamano de la ventana: " + repr(exc))


def resize_allowed() -> bool:
    """Estirar, maximizar y F11 solo si se ha activado en Estilo."""
    return srv.read_prefs().get("ui_resize") is True


def fit_to_screen(form) -> None:
    """Coloca la ventana segun el modo y ajusta el zoom. Se puede llamar las veces que haga falta."""
    from System.Drawing import Point, Size
    from System.Windows.Forms import Screen

    if not _BASE_SIZE:
        _BASE_SIZE.extend((form.Width, form.Height))
        load_window_state()
    base_width, base_height = _BASE_SIZE
    screen = Screen.FromControl(form)
    area = screen.WorkingArea
    wanted = UI_SCALES.get(srv.read_prefs().get("ui_size"), 1.0)
    mode = _WINDOW["mode"] if resize_allowed() else "preset"
    form.MinimumSize = Size(0, 0)
    if mode in ("max", "full"):
        target = screen.Bounds if mode == "full" else area
        if (form.Left, form.Top, form.Width, form.Height) != (target.X, target.Y, target.Width, target.Height):
            form.Location = Point(target.X, target.Y)
            form.Size = Size(target.Width, target.Height)
    else:
        if mode == "free":
            width, height = min(_WINDOW["size"][0], area.Width), min(_WINDOW["size"][1], area.Height)
        else:
            scale = window_scale(wanted, base_width, base_height, area.Width, area.Height)
            width, height = int(base_width * scale), int(base_height * scale)
        if (width, height) != (form.Width, form.Height):
            form.Size = Size(width, height)
            form.Location = Point(area.X + (area.Width - width) // 2, area.Y + (area.Height - height) // 2)
    zoom = window_zoom(mode, wanted, form.Width, form.Height, base_width, base_height)
    if mode == "preset":
        zoom = window_scale(wanted, base_width, base_height, area.Width, area.Height)
    form.webview.ZoomFactor = zoom


# ----------------------------------------------------------------------------- nativa (pywebview)
def apply_window_background(form, color: str) -> None:
    """Fondo de la ventana y de WebView2 ya creadas (cambian con el diseño y, en Solid, con el tema)."""
    from System.Drawing import ColorTranslator
    value = ColorTranslator.FromHtml(color)
    form.BackColor = value
    form.webview.DefaultBackgroundColor = value


def fade_alpha(t: float, start: float, end: float, hold: float) -> float:
    """Opacidad en el instante t (0..1): quieta hasta `hold` y despues suave hasta `end`."""
    p = min(1.0, max(0.0, (t - hold) / (1.0 - hold)))
    return start + (end - start) * p * p * (3.0 - 2.0 * p)


_FADE = {"gen": 0}


def fade_window(form, end: float, seconds: float, hold: float = 0.0) -> None:
    """Funde la ventana entera, fondo incluido, desde su opacidad actual hasta `end` sin bloquear."""
    from System import Action
    _FADE["gen"] += 1
    gen = _FADE["gen"]

    def ui(fn):
        if form.InvokeRequired:
            form.Invoke(Action(fn))
        else:
            fn()

    def run():
        try:
            start = [1.0]
            ui(lambda: start.__setitem__(0, float(form.Opacity)))
            begin = time.monotonic()
            while gen == _FADE["gen"]:  # un fundido nuevo sustituye al anterior
                t = 1.0 if seconds <= 0 else min(1.0, (time.monotonic() - begin) / seconds)
                alpha = fade_alpha(t, start[0], end, hold)
                ui(lambda: setattr(form, "Opacity", alpha))
                if t >= 1.0:
                    break
                time.sleep(0.012)
        except Exception as exc:  # noqa: BLE001  (la ventana ya no existe)
            log("fundido de ventana: " + repr(exc))

    threading.Thread(target=run, daemon=True).start()


def run_native(port: int) -> None:
    import webview

    user32 = ctypes.windll.user32
    WM_NCLBUTTONDOWN = 0xA1
    HTCAPTION = 2
    HT = {"left": 10, "right": 11, "top": 12, "topleft": 13, "topright": 14,
          "bottom": 15, "bottomleft": 16, "bottomright": 17}
    EDGES = tuple(HT)
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bease.SnowEdition.1")
    except Exception:  # noqa: BLE001
        pass

    class Api:
        """Puente JS -> host de ventana."""

        def _window(self):
            wins = webview.windows
            if wins:
                return wins[0]
            return None

        def _invoke(self, fn) -> bool:
            """Ejecuta fn(form, hwnd) en el hilo de UI de WinForms."""
            from System import Action
            win = self._window()
            if win is None or win.native is None:
                return False
            form = win.native

            def runner():
                fn(form, int(form.Handle.ToInt32()))

            if form.InvokeRequired:
                form.Invoke(Action(runner))
            else:
                runner()
            return True

        def window_state(self):
            return _WINDOW["mode"]

        def _set_mode(self, mode: str, at_cursor=None) -> str:
            if mode in ("max", "full") and not resize_allowed():
                return _WINDOW["mode"]

            def go(form, hwnd):
                from System.Drawing import Point, Size
                if mode in ("max", "full") and _WINDOW["mode"] not in ("max", "full"):
                    _WINDOW["back"] = (_WINDOW["mode"], form.Left, form.Top, form.Width, form.Height)
                back = _WINDOW["back"]
                if mode == "restore":
                    _WINDOW["mode"] = back[0] if back else ("free" if _WINDOW["size"] else "preset")
                    if back:
                        x, y, width, height = back[1:]
                        if at_cursor:  # arrastrando la barra: la ventana queda bajo el raton
                            x, y = at_cursor[0] - width // 2, at_cursor[1] - 20
                        form.Size = Size(width, height)
                        form.Location = Point(x, y)
                else:
                    _WINDOW["mode"] = mode
                fit_to_screen(form)
                save_window_state()

            try:
                self._invoke(go)
            except Exception as exc:  # noqa: BLE001
                log("cambio de ventana: " + repr(exc))
            return _WINDOW["mode"]

        # -- arrastrar / redimensionar
        def start_drag(self):
            try:
                if _WINDOW["mode"] in ("max", "full"):
                    point = wintypes.POINT()
                    user32.GetCursorPos(ctypes.byref(point))
                    self._set_mode("restore", (point.x, point.y))

                def go(form, hwnd):
                    user32.ReleaseCapture()
                    user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
                self._invoke(go)
            except Exception as exc:  # noqa: BLE001
                log("start_drag error: " + repr(exc))
            return _WINDOW["mode"]

        def start_resize(self, edge):
            """Sigue al raton mientras el boton siga pulsado (la ventana no tiene marco de Windows)."""
            if edge not in EDGES or _WINDOW["mode"] in ("max", "full") or not _BASE_SIZE or not resize_allowed():
                return _WINDOW["mode"]
            try:
                button = 0x02 if user32.GetSystemMetrics(23) else 0x01  # botones intercambiados
                start = wintypes.POINT()
                user32.GetCursorPos(ctypes.byref(start))
                rect: list = []
                self._invoke(lambda form, hwnd: rect.extend((form.Left, form.Top, form.Width, form.Height)))
                last = None
                point = wintypes.POINT()
                while user32.GetAsyncKeyState(button) & 0x8000 and not srv.SHUTDOWN_FLAG.is_set():
                    user32.GetCursorPos(ctypes.byref(point))
                    delta = (point.x - start.x, point.y - start.y)
                    if delta != last and (last is not None or delta != (0, 0)):
                        self._resize_to(resize_rect(edge, tuple(rect), delta[0], delta[1],
                                                    int(_BASE_SIZE[0] * MIN_ZOOM), int(_BASE_SIZE[1] * MIN_ZOOM)))
                        last = delta
                    time.sleep(0.016)
                if last is not None:
                    save_window_state()
            except Exception as exc:  # noqa: BLE001
                log("start_resize error: " + repr(exc))
            return _WINDOW["mode"]

        def _resize_to(self, rect):
            def go(form, hwnd):
                from System.Drawing import Point, Size
                x, y, width, height = rect
                _WINDOW["mode"], _WINDOW["size"] = "free", [width, height]
                form.Location = Point(x, y)
                form.Size = Size(width, height)
                form.webview.ZoomFactor = window_zoom("free", 1.0, width, height, *_BASE_SIZE)
            self._invoke(go)

        # -- fundido de la ventana entera (la pagina solo anima lo de dentro)
        def fade_close(self, ms=520, hold=0.0):
            win = self._window()
            if win is None or win.native is None:
                return False
            seconds = min(2.0, max(0.0, float(ms) / 1000.0))
            fade_window(win.native, 0.0, seconds, min(0.8, max(0.0, float(hold))))
            gen = _FADE["gen"]

            def undo():  # si al final no se cierra, la ventana vuelve a verse
                if gen == _FADE["gen"] and not srv.SHUTDOWN_FLAG.is_set():
                    fade_window(win.native, 1.0, 0.2)

            timer = threading.Timer(seconds + 2.5, undo)
            timer.daemon = True
            timer.start()
            return True

        def fade_open(self, ms=260):
            win = self._window()
            if win is None or win.native is None:
                return False
            fade_window(win.native, 1.0, min(2.0, max(0.0, float(ms) / 1000.0)))
            return True

        # -- botones de ventana
        def minimize(self):
            try:
                win = self._window()
                if win is not None:
                    win.minimize()
                return True
            except Exception:  # noqa: BLE001
                return False

        def toggle_maximize(self):
            return self._set_mode("restore" if _WINDOW["mode"] in ("max", "full") else "max")

        def toggle_fullscreen(self):
            return self._set_mode("restore" if _WINDOW["mode"] == "full" else "full")

        def apply_ui_size(self):
            """Elegir un tamano vuelve a la ventana normal con ese tamano."""
            _WINDOW["mode"], _WINDOW["size"] = "preset", None
            return self._set_mode("preset") == "preset"

        def is_maximized(self):
            try:
                win = self._window()
                return bool(user32.IsZoomed(int(win.native.Handle.ToInt32())))
            except Exception:  # noqa: BLE001
                return False

        def close(self):
            srv.SHUTDOWN_FLAG.set()
            try:
                win = self._window()
                if win is not None:
                    win.destroy()
            except Exception:  # noqa: BLE001
                pass
            return True

        def ping(self):
            return True

        # -- icono de ventana/barra de tareas sincronizado con el tema
        def set_theme_icon(self, accent="blue"):
            """Aplica el ICO del acento (blue/pink/green) en el hilo de UI; desconocido -> blue."""
            name = icon_accent(accent)
            state = {"ok": False}

            def go(form, hwnd):
                state["ok"] = bool(apply_window_icon(form, hwnd, name))
                try:  # al cambiar de diseño, que la recarga no parpadee con el color anterior
                    apply_window_background(form, window_background())
                except Exception as exc:  # noqa: BLE001
                    log("window background: " + repr(exc))

            try:
                invoked = bool(self._invoke(go))
            except Exception as exc:  # noqa: BLE001
                log("set_theme_icon error: " + repr(exc))
                return False
            if not invoked:
                return False
            return bool(state["ok"])

        # -- diálogos nativos de archivo/carpeta (con vuelta a la entrada de texto si fallan)
        def _pick(self, folder: bool, start="", title="", kinds: str = "zip", multiple: bool = False):
            try:
                import webview as _wv
                win = self._window()
                if win is None or not hasattr(win, "create_file_dialog"):
                    return None
                if folder:
                    kind = getattr(_wv, "FOLDER_DIALOG", None)
                    if kind is None:
                        kind = getattr(getattr(_wv, "FileDialog", None), "FOLDER", 20)
                    args = {}
                else:
                    kind = getattr(_wv, "OPEN_DIALOG", None)
                    if kind is None:
                        kind = getattr(getattr(_wv, "FileDialog", None), "OPEN", 10)
                    k = str(kinds or "zip").lower()
                    if k == "image":
                        args = {"file_types": (srv._t("Imágenes (*.png;*.jpg;*.jpeg;*.webp;*.gif)", "Images (*.png;*.jpg;*.jpeg;*.webp;*.gif)"),)}
                    elif k == "ini":
                        args = {"file_types": (srv._t("Ajustes INI (*.ini)", "INI settings (*.ini)"), srv._t("Todos los archivos (*.*)", "All files (*.*)"))}
                    elif k == "archive":
                        args = {"file_types": (srv._t("ZIP o mods (*.zip;*.asi;*.dll)", "ZIP or mods (*.zip;*.asi;*.dll)"), srv._t("Todos los archivos (*.*)", "All files (*.*)"))}
                    elif k in ("all", "saves"):
                        args = {"file_types": (srv._t("Todos los archivos (*.*)", "All files (*.*)"),)}
                    else:
                        args = {"file_types": (srv._t("Archivos ZIP (*.zip)", "ZIP files (*.zip)"), srv._t("Todos los archivos (*.*)", "All files (*.*)"))}
                d = ""
                try:
                    cand = srv._clean_dir(start)
                    if cand and os.path.isdir(cand):
                        d = cand
                    elif cand and os.path.isfile(os.path.dirname(cand)):
                        d = os.path.dirname(cand)
                except Exception:  # noqa: BLE001
                    d = ""
                res = win.create_file_dialog(kind, directory=d, allow_multiple=multiple, **args)
                if not res:
                    return None
                if multiple:
                    return [str(r) for r in res] if isinstance(res, (list, tuple)) else [str(res)]
                first = res[0] if isinstance(res, (list, tuple)) else res
                return str(first) if first else None
            except Exception as exc:  # noqa: BLE001
                log("picker error: " + repr(exc))
                return None

        def pick_folder(self, start="", title=""):
            return self._pick(True, start, title)

        def pick_file(self, start="", title="", kinds="zip"):
            return self._pick(False, start, title, kinds)


    api = Api()
    url = f"http://127.0.0.1:{port}/?host=1"
    win = webview.create_window(
        APP_TITLE, url, js_api=api, frameless=True, easy_drag=False,
        width=1270, height=850, background_color=window_background(),
        resizable=False, shadow=True, text_select=True, zoomable=False,
    )
    srv.WINDOW = win

    def bring_back():
        """El juego se ha cerrado: la ventana vuelve delante y con el foco, lista para el mando."""
        try:
            from System import Action
            form = win.native

            def go():
                hwnd = int(form.Handle.ToInt32())
                user32 = ctypes.windll.user32
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE: vuelve tal como estaba
                form.Show()
                # Windows no deja robar el foco desde segundo plano salvo tras una pulsacion: un toque de Alt
                user32.keybd_event(0x12, 0, 0, 0)
                user32.keybd_event(0x12, 0, 2, 0)
                user32.SetForegroundWindow(hwnd)
                form.TopMost = True
                form.TopMost = False
                form.Activate()
                form.webview.Focus()

            if form.InvokeRequired:
                form.Invoke(Action(go))
            else:
                go()
        except Exception as exc:  # noqa: BLE001
            log("volver al cerrar el juego: " + repr(exc))

    def play_from_pad():
        """El atajo del mando en el launcher: lo mismo que darle a Jugar."""
        try:
            win.evaluate_js("window.BeasePlay && window.BeasePlay()")
        except Exception as exc:  # noqa: BLE001
            log("abrir el juego con el mando: " + repr(exc))

    srv.ON_GAME_CLOSED = bring_back
    srv.watch_pad_exit(play_from_pad)

    def on_shown(*_args):
        try:
            from System import Action
            from System.Windows.Forms import Screen
            form = win.native
            prefs = srv.read_prefs()
            accent = prefs.get("accent") or theme_accent(prefs.get("theme", "light-blue"))

            def go():
                # La ventana sin marco debe maximizarse al area de trabajo (no tapar la barra de tareas)
                try:
                    form.MaximizedBounds = Screen.FromControl(form).WorkingArea
                except Exception:  # noqa: BLE001
                    pass
                apply_window_icon(form, int(form.Handle.ToInt32()), accent)
                try:
                    apply_window_background(form, window_background())
                except Exception as exc:  # noqa: BLE001
                    log("fondo de ventana: " + repr(exc))
                try:
                    fit_to_screen(form)
                except Exception as exc:  # noqa: BLE001
                    log("ajuste a pantalla: " + repr(exc))
                try:
                    bease_taskbar.APP_ID = "Bease.SolidEdition.1" if solid_design() else "Bease.SnowEdition.1"
                    bease_taskbar.apply(int(form.Handle.ToInt32()), os.path.abspath(__file__), icon_path_for(accent))
                except Exception as exc:  # noqa: BLE001
                    log("anclado a la barra de tareas: " + repr(exc))

            if form.InvokeRequired:
                form.Invoke(Action(go))
            else:
                go()
        except Exception as exc:  # noqa: BLE001
            log("on_shown error: " + repr(exc))

    def hide_until_ready(*_args):
        """La ventana aparece fundiendose cuando la pagina esta lista, no como un rectangulo gris."""
        try:
            if srv.read_prefs().get("anim") == "off":
                return
            form = win.native
            form.Opacity = 0.01
            gen = _FADE["gen"]

            def late():  # si la pagina no avisa, se ensena igual
                if gen == _FADE["gen"]:
                    fade_window(form, 1.0, 0.25)

            timer = threading.Timer(2.5, late)
            timer.daemon = True
            timer.start()
        except Exception as exc:  # noqa: BLE001
            log("fundido de apertura: " + repr(exc))

    try:
        win.events.before_show += hide_until_ready
    except Exception as exc:  # noqa: BLE001
        log("sin fundido de apertura: " + repr(exc))

    try:
        win.events.shown += on_shown
        win.events.loaded += on_shown  # también al recargar: cambiar de diseño reaplica icono y fondo
    except Exception as exc:  # noqa: BLE001
        log("no se pudieron enganchar eventos: " + repr(exc))

    log("iniciando pywebview (WebView2)…")
    webview.start(private_mode=False, storage_path=os.path.join(srv.DATA_DIR, "webview"),
                  gui="edgechromium", debug=False)
    log("pywebview terminado")


# ----------------------------------------------------------------------------- main
def register_discord_protocol() -> None:
    """Para que "Unirse" en Discord abra Bease si esta cerrado. Solo desde Bease.exe."""
    exe = os.environ.get("BEASE_EXE", "")
    if not os.path.isfile(exe) or os.environ.get("BEASE_NO_PROTOCOL") == "1":
        return
    try:
        import winreg

        import bease_online
        key = "Software\\Classes\\discord-" + bease_online.DEFAULT_CLIENT_ID
        for sub, name, value in (("", "", "URL:Bease"), ("", "URL Protocol", ""),
                                 ("\\DefaultIcon", "", exe), ("\\shell\\open\\command", "", '"%s"' % exe)):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + sub) as k:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
    except Exception:  # noqa: BLE001
        pass


def main() -> int:
    if not single_instance():
        return 0
    register_discord_protocol()
    try:
        srv.register_launch()
    except Exception:  # noqa: BLE001
        pass
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
    srv.HTTPD = httpd
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    # detectar la GPU tarda ~1,5 s: se hace mientras se abre la ventana
    threading.Thread(target=srv.detect_hardware, daemon=True).start()
    srv.watch_session(wait_start=0)  # devuelve mods apartados si Bease se cerro a media partida
    srv.track_playtime()
    try:
        import bease_toast
        bease_toast.prefs_source = srv.read_prefs  # icono de la tarjeta según diseño y tema
        bease_toast.watch(lambda: [os.path.join(d, "bease_toasts.jsonl") for d in
                                   (srv.menyoo_stuff_dir(),
                                    os.path.join(srv.gta_dir(), "menyooStuff"))])
    except Exception as exc:  # noqa: BLE001
        print("toast:", exc)
    log(f"Bease v{srv.read_version()} arrancando en http://127.0.0.1:{port}")
    try:
        import webview  # noqa: F401
        native = True
    except Exception as exc:  # noqa: BLE001
        log("pywebview no disponible: " + repr(exc))
        native = False
    try:
        if native:
            try:
                from webview.platforms import winforms
                if winforms.renderer != "edgechromium":
                    raise RuntimeError("falta WebView2 Runtime")
                run_native(port)
            except Exception:  # noqa: BLE001
                log("ERROR en ventana nativa:\n" + traceback.format_exc())
                srv.SHUTDOWN_FLAG.clear()
                run_edge_fallback(port)
        else:
            run_edge_fallback(port)
    finally:
        srv.SHUTDOWN_FLAG.set()
        try:
            httpd.shutdown()
        except Exception:  # noqa: BLE001
            pass
        try:
            httpd.server_close()
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
