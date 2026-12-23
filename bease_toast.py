"""Notificaciones de Bease: tarjetas abajo a la derecha, encima de todo (también del juego
en pantalla completa sin bordes), sin robar el foco ni recibir clics.

Se dibujan con GDI+ sobre una ventana con alfa por píxel (bordes suaves y sombra real).
watch() sigue además el archivo donde Menyoo deja los avisos del servidor."""
from __future__ import annotations

import ctypes
import json
import math
import os
import queue
import threading
import time
from ctypes import wintypes as w

# Medidas en puntos a 100 %; PAD es el hueco para la sombra.
WIDTH, HEIGHT, PAD, GAP, MARGIN = 380, 96, 20, 0, 4
SECONDS, MAX_VISIBLE, ENTER, LEAVE = 6.0, 4, 0.28, 0.25

_queue: "queue.Queue[tuple[str, str, str, str | None]]" = queue.Queue()
_lock = threading.Lock()
_thread: threading.Thread | None = None
_watcher: threading.Thread | None = None

_COLORS = {"info": (0x57, 0xA0, 0xFF), "ok": (0x3D, 0xDC, 0x97), "bad": (0xFF, 0x6B, 0x6B)}

# Solid Edition: (fondo del tema, tinta) y silueta 0..1 del yunque, las mismas que tools/make_anvil_icons.py.
_ANVIL_COLORS = {"blue": (0xFF3B82F6, 0xFFFFFFFF), "pink": (0xFFD9468F, 0xFFFFFFFF), "green": (0xFF7CB518, 0xFF0C1500)}
_ANVIL = (
    (0.085, 0.335), (0.165, 0.300), (0.255, 0.280), (0.350, 0.270), (0.895, 0.270), (0.895, 0.420),
    (0.760, 0.440), (0.680, 0.485), (0.645, 0.545), (0.660, 0.615), (0.760, 0.650), (0.800, 0.690),
    (0.800, 0.775), (0.230, 0.775), (0.230, 0.690), (0.270, 0.650), (0.375, 0.615), (0.390, 0.545),
    (0.355, 0.485), (0.270, 0.450), (0.170, 0.395),
)

# Bease.py lo conecta a bease_server.read_prefs: diseño y tema con los que dibujar el icono.
prefs_source = None


def enabled() -> bool:
    return os.name == "nt" and os.environ.get("BEASE_NO_TOASTS") != "1"


def anvil_accent() -> str | None:
    """Color del yunque si el diseño es Solid; None = copo de Snow (también si no hay preferencias)."""
    if prefs_source is None:
        return None
    try:
        prefs = prefs_source()
        if prefs.get("ui_design") != "solid":
            return None
        theme = str(prefs.get("theme", ""))
    except Exception:  # noqa: BLE001 - un aviso nunca debe fallar por el icono
        return None
    return "pink" if theme.endswith("-pink") else "green" if theme.endswith("-green") else "blue"


def show(title: str, body: str = "", kind: str = "info") -> bool:
    """Encola una notificación. Nunca lanza: devuelve False si no se pueden mostrar."""
    global _thread
    title = " ".join(str(title or "").split())[:80]
    body = " ".join(str(body or "").split())[:200]
    if not enabled() or not (title or body):
        return False
    _queue.put((title, body, kind if kind in _COLORS else "info", anvil_accent()))
    with _lock:
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_run, name="bease-toast", daemon=True)
            _thread.start()
    return True


def read_new(path: str, offset: int) -> tuple[list[tuple[str, str]], int]:
    """Líneas JSON completas añadidas desde offset -> ([(título, texto)], nuevo offset)."""
    try:
        size = os.path.getsize(path)
        if size < offset:
            offset = 0  # el mod lo recortó
        if size == offset:
            return [], offset
        with open(path, "rb") as fh:
            fh.seek(offset)
            chunk = fh.read(64 * 1024)
    except OSError:
        return [], offset
    end = chunk.rfind(b"\n") + 1
    out = []
    for raw in chunk[:end].splitlines():
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
            title = str(obj.get("subtitle") or obj.get("sender") or "Bease")
            body = str(obj.get("body") or "")
        except (ValueError, AttributeError):
            continue
        out.append((title, body))
    return out, offset + end


def watch(paths_fn) -> None:
    """Muestra lo que el mod escriba en los archivos que devuelva paths_fn() (solo lo nuevo)."""
    global _watcher

    def loop():
        offsets: dict[str, int] = {}
        first = True
        while True:
            try:
                for path in dict.fromkeys(os.path.normcase(p) for p in paths_fn()):
                    if path not in offsets:
                        # al arrancar se salta lo antiguo; un archivo que aparece después es nuevo
                        offsets[path] = os.path.getsize(path) if first and os.path.isfile(path) else 0
                    lines, offsets[path] = read_new(path, offsets[path])
                    for title, body in lines[-MAX_VISIBLE:]:
                        show(title, body)
                first = False
            except Exception:  # noqa: BLE001 - un aviso nunca debe tirar el launcher
                pass
            time.sleep(0.4)

    if enabled() and (_watcher is None or not _watcher.is_alive()):
        _watcher = threading.Thread(target=loop, name="bease-toast-watch", daemon=True)
        _watcher.start()


def _run() -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    gp = ctypes.WinDLL("gdiplus")
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
    P, F, U = ctypes.c_void_p, ctypes.c_float, ctypes.c_uint32

    class WNDCLASS(ctypes.Structure):
        _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                    ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
                    ("lpszClassName", w.LPCWSTR)]

    class STARTUP(ctypes.Structure):
        _fields_ = [("version", U), ("callback", P), ("noThread", w.BOOL), ("noCodecs", w.BOOL)]

    class BLEND(ctypes.Structure):
        _fields_ = [("op", ctypes.c_byte), ("flags", ctypes.c_byte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_byte)]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("biSize", U), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long), ("biPlanes", w.WORD),
                    ("biBitCount", w.WORD), ("biCompression", U), ("biSizeImage", U), ("x", ctypes.c_long),
                    ("y", ctypes.c_long), ("used", U), ("important", U), ("colors", U * 3)]

    class RECTF(ctypes.Structure):
        _fields_ = [("x", F), ("y", F), ("width", F), ("height", F)]

    class POINTF(ctypes.Structure):
        _fields_ = [("x", F), ("y", F)]

    def sig(fn, res, *args):
        fn.restype, fn.argtypes = res, list(args)

    sig(user32.DefWindowProcW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
    sig(user32.RegisterClassW, w.ATOM, ctypes.POINTER(WNDCLASS))
    sig(user32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
    sig(user32.DestroyWindow, w.BOOL, w.HWND)
    sig(user32.ShowWindow, w.BOOL, w.HWND, ctypes.c_int)
    sig(user32.SetWindowPos, w.BOOL, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
    sig(user32.UpdateLayeredWindow, w.BOOL, w.HWND, w.HDC, ctypes.POINTER(w.POINT), ctypes.POINTER(w.SIZE),
        w.HDC, ctypes.POINTER(w.POINT), w.COLORREF, ctypes.POINTER(BLEND), w.DWORD)
    sig(user32.PeekMessageW, w.BOOL, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT)
    sig(user32.TranslateMessage, w.BOOL, ctypes.POINTER(w.MSG))
    sig(user32.DispatchMessageW, LRESULT, ctypes.POINTER(w.MSG))
    sig(user32.SystemParametersInfoW, w.BOOL, w.UINT, w.UINT, w.LPVOID, w.UINT)
    sig(gdi32.CreateCompatibleDC, w.HDC, w.HDC)
    sig(gdi32.CreateDIBSection, w.HBITMAP, w.HDC, ctypes.POINTER(BITMAPINFO), w.UINT, ctypes.POINTER(P), w.HANDLE, w.DWORD)
    sig(gdi32.SelectObject, w.HGDIOBJ, w.HDC, w.HGDIOBJ)
    sig(gdi32.DeleteObject, w.BOOL, w.HGDIOBJ)
    sig(gdi32.DeleteDC, w.BOOL, w.HDC)
    sig(kernel32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)

    PP = ctypes.POINTER(P)
    for name, args in {
        "GdipCreateFromHDC": (w.HDC, PP), "GdipDeleteGraphics": (P,), "GdipSetSmoothingMode": (P, ctypes.c_int),
        "GdipSetTextRenderingHint": (P, ctypes.c_int), "GdipGraphicsClear": (P, U),
        "GdipCreatePath": (ctypes.c_int, PP), "GdipDeletePath": (P,), "GdipAddPathArc": (P, F, F, F, F, F, F),
        "GdipClosePathFigure": (P,), "GdipFillPath": (P, P, P), "GdipDrawPath": (P, P, P),
        "GdipCreateSolidFill": (U, PP), "GdipDeleteBrush": (P,), "GdipFillEllipse": (P, P, F, F, F, F),
        "GdipCreateLineBrushFromRect": (ctypes.POINTER(RECTF), U, U, ctypes.c_int, ctypes.c_int, PP),
        "GdipCreatePen1": (U, F, ctypes.c_int, PP), "GdipDeletePen": (P,),
        "GdipSetPenLineCap197819": (P, ctypes.c_int, ctypes.c_int, ctypes.c_int),
        "GdipDrawLine": (P, P, F, F, F, F), "GdipSetClipPath": (P, P, ctypes.c_int), "GdipResetClip": (P,),
        "GdipFillRectangle": (P, P, F, F, F, F),
        "GdipFillPolygon": (P, P, ctypes.POINTER(POINTF), ctypes.c_int, ctypes.c_int),
        "GdipCreateFontFamilyFromName": (w.LPCWSTR, P, PP), "GdipDeleteFontFamily": (P,),
        "GdipCreateFont": (P, F, ctypes.c_int, ctypes.c_int, PP),
        "GdipCreateStringFormat": (ctypes.c_int, w.WORD, PP), "GdipSetStringFormatTrimming": (P, ctypes.c_int),
        "GdipDrawString": (P, w.LPCWSTR, ctypes.c_int, P, ctypes.POINTER(RECTF), P, P),
    }.items():
        sig(getattr(gp, name), ctypes.c_int, *args)

    try:
        user32.SetThreadDpiAwarenessContext.restype = P
        user32.SetThreadDpiAwarenessContext.argtypes = [P]
        user32.SetThreadDpiAwarenessContext(P(-4))
        scale = user32.GetDpiForSystem() / 96.0
    except (AttributeError, OSError):
        scale = 1.0

    token = ctypes.c_size_t()
    startup = STARTUP(1, None, False, False)
    if gp.GdiplusStartup(ctypes.byref(token), ctypes.byref(startup), None):
        return

    def make(fn, *args):
        out = P()
        fn(*args, ctypes.byref(out))
        return out

    def font(name, size, style):
        family = make(gp.GdipCreateFontFamilyFromName, name, None)
        if not family:
            family = make(gp.GdipCreateFontFamilyFromName, "Segoe UI", None)
        return make(gp.GdipCreateFont, family, size, style, 2)  # UnitPixel

    fonts = {"brand": font("Segoe UI", 10.5, 1), "title": font("Segoe UI", 15.5, 1),
             "body": font("Segoe UI", 12.5, 0)}
    one_line = make(gp.GdipCreateStringFormat, 0x1000, 0)  # NoWrap
    wrapped = make(gp.GdipCreateStringFormat, 0x2000, 0)  # LineLimit
    for fmt in (one_line, wrapped):
        gp.GdipSetStringFormatTrimming(fmt, 3)  # EllipsisCharacter

    def rounded(x, y, wd, ht, r):
        path = make(gp.GdipCreatePath, 0)
        d = r * 2
        for ax, ay, start in ((x, y, 180), (x + wd - d, y, 270), (x + wd - d, y + ht - d, 0), (x, y + ht - d, 90)):
            gp.GdipAddPathArc(path, ax, ay, d, d, start, 90)
        gp.GdipClosePathFigure(path)
        return path

    def with_path(g, shape, color=None, brush=None, pen=None):
        if pen is not None:
            gp.GdipDrawPath(g, pen, shape)
        else:
            own = brush or make(gp.GdipCreateSolidFill, color)
            gp.GdipFillPath(g, own, shape)
            gp.GdipDeleteBrush(own)
        gp.GdipDeletePath(shape)

    def gradient(x, y, wd, ht, c1, c2):
        rect = RECTF(x, y, wd, ht)
        return make(gp.GdipCreateLineBrushFromRect, ctypes.byref(rect), c1, c2, 2, 0)  # diagonal

    def pen(color, width):
        p = make(gp.GdipCreatePen1, color, width, 2)
        gp.GdipSetPenLineCap197819(p, 2, 2, 2)  # redondeado
        return p

    def text(g, value, key, color, x, y, wd, ht, fmt):
        brush = make(gp.GdipCreateSolidFill, color)
        rect = RECTF(x, y, wd, ht)
        gp.GdipDrawString(g, value, -1, fonts[key], ctypes.byref(rect), fmt, brush)
        gp.GdipDeleteBrush(brush)

    def snowflake(g, cx, cy, r):
        p = pen(0xFFFFFFFF, 1.9)
        for i in range(6):
            a = math.pi / 3 * i - math.pi / 2
            ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
            gp.GdipDrawLine(g, p, cx, cy, ex, ey)
            bx, by = cx + r * 0.58 * math.cos(a), cy + r * 0.58 * math.sin(a)
            for side in (-0.75, 0.75):
                gp.GdipDrawLine(g, p, bx, by, bx + r * 0.34 * math.cos(a + side), by + r * 0.34 * math.sin(a + side))
        gp.GdipDeletePen(p)

    def anvil(g, x, y, size, color):
        points = (POINTF * len(_ANVIL))(*((x + ax * size, y + ay * size) for ax, ay in _ANVIL))
        brush = make(gp.GdipCreateSolidFill, color)
        gp.GdipFillPolygon(g, brush, points, len(points), 0)
        gp.GdipDeleteBrush(brush)

    def paint(card, left):
        """Redibuja la tarjeta; left = fracción de tiempo restante (barra inferior)."""
        g = make(gp.GdipCreateFromHDC, card["dc"])
        gp.GdipSetSmoothingMode(g, 4)
        gp.GdipSetTextRenderingHint(g, 4)  # antialias
        gp.GdipGraphicsClear(g, 0)
        gp.GdipScaleWorldTransform(g, F(scale), F(scale), 0)
        r, gr, b = _COLORS[card["kind"]]
        accent = (r << 16) | (gr << 8) | b
        x, y = PAD, PAD
        for i in range(12, 0, -1):  # sombra difusa
            with_path(g, rounded(x - i, y - i + 5, WIDTH + i * 2, HEIGHT + i * 2, 16 + i), color=(7 << 24))
        solid = bool(card["anvil"])
        if solid:
            with_path(g, rounded(x, y, WIDTH, HEIGHT, 16), color=0xFA151619)
        else:
            card_brush = gradient(x, y, WIDTH, HEIGHT, 0xFA202A40, 0xFA10141F)
            with_path(g, rounded(x, y, WIDTH, HEIGHT, 16), brush=card_brush)
        clip = rounded(x, y, WIDTH, HEIGHT, 16)
        gp.GdipSetClipPath(g, clip, 0)
        if not solid:  # brillo y nieve solo en Snow
            glow = make(gp.GdipCreateSolidFill, (26 << 24) | accent)
            gp.GdipFillEllipse(g, glow, x - 38, y - 34, 148, 148)
            gp.GdipFillEllipse(g, glow, x - 16, y - 12, 104, 104)
            gp.GdipDeleteBrush(glow)
            for px_, py_, size in ((318, 16, 2.6), (346, 34, 1.8), (292, 9, 1.6), (360, 62, 2.2)):
                flake = make(gp.GdipCreateSolidFill, 0x38FFFFFF)
                gp.GdipFillEllipse(g, flake, x + px_, y + py_, size * 2, size * 2)
                gp.GdipDeleteBrush(flake)
        track = make(gp.GdipCreateSolidFill, 0x22FFFFFF)
        gp.GdipFillRectangle(g, track, x, y + HEIGHT - 3, WIDTH, 3)
        gp.GdipDeleteBrush(track)
        bar = make(gp.GdipCreateSolidFill, 0xFF000000 | accent)
        gp.GdipFillRectangle(g, bar, x, y + HEIGHT - 3, F(WIDTH * max(0.0, min(1.0, left))), 3)
        gp.GdipDeleteBrush(bar)
        gp.GdipResetClip(g)
        gp.GdipDeletePath(clip)
        border = pen((70 << 24) | accent, 1.2)
        with_path(g, rounded(x + 0.6, y + 0.6, WIDTH - 1.2, HEIGHT - 1.2, 15.4), pen=border)
        gp.GdipDeletePen(border)

        ix, iy = x + 18, y + 23
        if card["anvil"]:  # Solid: yunque sobre un cuadrado plano del color del tema
            background, ink = _ANVIL_COLORS[card["anvil"]]
            with_path(g, rounded(ix, iy, 48, 48, 11), color=background)
            anvil(g, ix, iy, 48, ink)
        else:
            icon = gradient(ix, iy, 48, 48, 0xFF57A0FF, 0xFF0A3FD0)
            with_path(g, rounded(ix, iy, 48, 48, 15), brush=icon)
            snowflake(g, ix + 24, iy + 24, 15)
        dot = make(gp.GdipCreateSolidFill, 0xFF151B29)
        gp.GdipFillEllipse(g, dot, ix + 35, iy + 35, 17, 17)
        gp.GdipDeleteBrush(dot)
        dot = make(gp.GdipCreateSolidFill, 0xFF000000 | accent)
        gp.GdipFillEllipse(g, dot, ix + 38.5, iy + 38.5, 10, 10)
        gp.GdipDeleteBrush(dot)

        tx, tw = x + 82, WIDTH - 96
        brand = _ANVIL_COLORS[card["anvil"]][0] if solid else 0xFFE9C46A
        text(g, "B E A S E", "brand", brand, tx, y + 11, tw, 15, one_line)
        text(g, card["title"], "title", 0xFFFFFFFF, tx, y + 27, tw, 22, one_line)
        text(g, card["body"], "body", 0xFFBDC9DD, tx, y + 50, tw, 36, wrapped)
        gp.GdipDeleteGraphics(g)

    sig(gp.GdipScaleWorldTransform, ctypes.c_int, P, F, F, ctypes.c_int)

    def proc(hwnd, msg, wp, lp):
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    wndproc = WNDPROC(proc)
    wc = WNDCLASS()
    wc.lpfnWndProc = wndproc
    wc.hInstance = kernel32.GetModuleHandleW(None)
    wc.lpszClassName = f"BeaseToast{os.getpid()}"
    user32.RegisterClassW(ctypes.byref(wc))

    fw, fh = int((WIDTH + PAD * 2) * scale), int((HEIGHT + PAD * 2) * scale)

    def create(title, body, kind, anvil_color):
        # TOPMOST | TOOLWINDOW | LAYERED | TRANSPARENT | NOACTIVATE, ventana WS_POPUP
        hwnd = user32.CreateWindowExW(0x08000000 | 0x80000 | 0x20 | 0x80 | 0x8, wc.lpszClassName, "Bease",
                                      0x80000000, 0, 0, fw, fh, None, None, wc.hInstance, None)
        if not hwnd:
            return None
        info = BITMAPINFO(40, fw, -fh, 1, 32)
        bits = P()
        dc = gdi32.CreateCompatibleDC(None)
        bmp = gdi32.CreateDIBSection(dc, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        old = gdi32.SelectObject(dc, bmp)
        return {"hwnd": hwnd, "dc": dc, "bmp": bmp, "old": old, "title": title, "body": body, "kind": kind,
                "anvil": anvil_color, "born": time.monotonic(), "y": None, "shown": False}

    def destroy(card):
        user32.DestroyWindow(card["hwnd"])
        gdi32.SelectObject(card["dc"], card["old"])
        gdi32.DeleteObject(card["bmp"])
        gdi32.DeleteDC(card["dc"])

    cards: list[dict] = []
    msg = w.MSG()
    area = w.RECT()
    while True:
        while len(cards) < MAX_VISIBLE:
            try:
                item = _queue.get_nowait()
            except queue.Empty:
                break
            card = create(*item)
            if card:
                cards.append(card)
        now = time.monotonic()
        for card in [c for c in cards if now - c["born"] >= ENTER + SECONDS + LEAVE]:
            destroy(card)
            cards.remove(card)
        if cards:
            user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(area), 0)  # SPI_GETWORKAREA
        # la más nueva abajo; las demás suben
        bottom = area.bottom - int(MARGIN * scale)
        for card in reversed(cards):
            age = now - card["born"]
            target = bottom - fh
            bottom = target + int((PAD * 2 - PAD / 2 - GAP) * scale)
            card["y"] = target if card["y"] is None else card["y"] + (target - card["y"]) * 0.3
            enter = 1 - (1 - min(1.0, age / ENTER)) ** 3
            leave = max(0.0, (age - ENTER - SECONDS) / LEAVE)
            alpha = int(255 * max(0.0, min(1.0, enter - leave)))
            x = area.right - fw - int(MARGIN * scale) + int((1 - enter + leave) * 70 * scale)
            paint(card, 1 - (age - ENTER) / SECONDS)
            pos, size, src = w.POINT(x, int(round(card["y"]))), w.SIZE(fw, fh), w.POINT(0, 0)
            blend = BLEND(0, 0, alpha, 1)
            user32.UpdateLayeredWindow(card["hwnd"], None, ctypes.byref(pos), ctypes.byref(size), card["dc"],
                                       ctypes.byref(src), 0, ctypes.byref(blend), 2)
            # HWND_TOPMOST sin activar: el juego puede haberse puesto encima
            user32.SetWindowPos(card["hwnd"], w.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
            if not card["shown"]:
                user32.ShowWindow(card["hwnd"], 8)  # SW_SHOWNA
                card["shown"] = True
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        time.sleep(0.016 if cards else 0.15)
