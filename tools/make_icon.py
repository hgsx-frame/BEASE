"""Genera el icono de Bease (copo de nieve blanco sobre azul) -> assets/bease.ico + bease.png.

Uso: py -3 tools/make_icon.py   (solo stdlib: struct + zlib)
"""
import math
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
os.makedirs(ASSETS, exist_ok=True)


def png_bytes(size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        row = pixels[y * size:(y + 1) * size]
        for r, g, b, a in row:
            raw += bytes((r, g, b, a))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def hex_rgb(h: str):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def render(size: int, ss: int = 3) -> list[tuple[int, int, int, int]]:
    S = 1.0
    c = 0.5
    # geometria del copo (coordenadas normalizadas 0..1)
    arms = []
    L = 0.345
    W = 0.042
    for k in range(6):
        ang = math.radians(60 * k - 90)  # un brazo hacia arriba
        ux, uy = math.cos(ang), math.sin(ang)
        ex, ey = c + ux * L, c + uy * L
        arms.append((c, c, ex, ey, W))
        for frac, blen, bw in ((0.56, 0.150, 0.034), (0.82, 0.105, 0.030)):
            bx, by = c + ux * L * frac, c + uy * L * frac
            for sgn in (-1, 1):
                ba = ang + sgn * math.radians(52)
                arms.append((bx, by, bx + math.cos(ba) * blen, by + math.sin(ba) * blen, bw))
    # pequeño hexagono central decorativo
    # colores
    cA = hex_rgb("#74b4ff")
    cB = hex_rgb("#1f66ff")
    cC = hex_rgb("#0a3cc4")
    snow_hi = (255, 255, 255)
    snow_lo = hex_rgb("#dbeaff")
    shadow = hex_rgb("#06246e")
    rad = 0.235  # radio de esquina

    out: list[tuple[int, int, int, int]] = []
    inv = 1.0 / ss
    samples = [(i + 0.5) * inv for i in range(ss)]
    for py_i in range(size):
        for px_i in range(size):
            ar = ag = ab = aa = 0.0
            n = ss * ss
            for sy in samples:
                y = (py_i + sy) / size
                for sx in samples:
                    x = (px_i + sx) / size
                    # mascara rounded-square
                    qx = abs(x - 0.5) - (0.5 - rad)
                    qy = abs(y - 0.5) - (0.5 - rad)
                    if qx > 0 and qy > 0 and (qx * qx + qy * qy) > rad * rad:
                        continue
                    # fondo: gradiente diagonal + brillo superior
                    t = max(0.0, min(1.0, x * 0.35 + y * 0.78))
                    col = mix(mix(cA, cB, min(1.0, t * 1.5)), cC, max(0.0, t - 0.45) * 1.5)
                    # halo superior izquierdo
                    hl = max(0.0, 1.0 - math.hypot(x - 0.26, y - 0.14) / 0.62)
                    col = mix(col, (255, 255, 255), hl * hl * 0.34)
                    # sombra inferior derecha
                    sh = max(0.0, 1.0 - math.hypot(x - 0.86, y - 0.95) / 0.7)
                    col = mix(col, (4, 22, 92), sh * 0.30)
                    # borde interior brillante
                    edge = max(abs(abs(x - 0.5) - (0.5 - rad)) if (abs(x - 0.5) > 0.5 - rad and abs(y - 0.5) > 0.5 - rad) else max(abs(x - 0.5), abs(y - 0.5)), 0)
                    # snowflake: sombra
                    dmin_s = 9.0
                    dmin_w = 9.0
                    for (ax, ay, bx, by, w) in arms:
                        # sombra desplazada
                        ds = seg_dist(x - 0.012, y - 0.018, ax, ay, bx, by) - w * 0.60
                        if ds < dmin_s:
                            dmin_s = ds
                        dw = seg_dist(x, y, ax, ay, bx, by) - w * 0.5
                        if dw < dmin_w:
                            dmin_w = dw
                    if dmin_s <= 0:
                        col = mix(col, shadow, 0.42)
                    if dmin_w <= 0.004:
                        tt = max(0.0, min(1.0, 0.55 + (0.35 - (y - 0.12)) * 0.9))
                        col = mix(snow_lo, snow_hi, tt)
                    # reflejo interior del borde
                    if max(abs(x - 0.5), abs(y - 0.5)) > 0.5 - 0.022 and dmin_w > 0.004:
                        col = mix(col, (255, 255, 255), 0.10)
                    ar += col[0]; ag += col[1]; ab += col[2]; aa += 255.0
            if aa == 0:
                out.append((0, 0, 0, 0))
            else:
                # color sin premultiplicar (alfa recta) para PNG e ICO DIB
                out.append((int(round(ar / aa * 255.0)), int(round(ag / aa * 255.0)), int(round(ab / aa * 255.0)), int(round(aa / n))))
    return out


def dib_frame(size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Icono clasico (BITMAPINFOHEADER + XOR BGRA + mascara AND), compatible con todo Windows."""
    row_bytes = ((size + 31) // 32) * 4
    and_mask = bytearray()
    for y in range(size - 1, -1, -1):
        row = bytearray(row_bytes)
        for x in range(size):
            a = pixels[y * size + x][3]
            if a < 128:
                row[x // 8] |= 0x80 >> (x % 8)
        and_mask += row
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        for x in range(size):
            r, g, b, a = pixels[y * size + x]
            xor += bytes((b, g, r, a))
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(xor), 0, 0, 0, 0)
    return header + bytes(xor) + bytes(and_mask)


def make_ico(entries: list[tuple[int, bytes]], path: str):
    count = len(entries)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    dirs = b""
    blobs = b""
    for size, data in entries:
        w = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    with open(path, "wb") as fh:
        fh.write(header + dirs + blobs)


def main():
    entries = []
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ss = 3 if size <= 32 else 2
        pix = render(size, ss)
        entries.append((size, dib_frame(size, pix)))
        if size == 256:
            with open(os.path.join(ASSETS, "bease.png"), "wb") as fh:
                fh.write(png_bytes(size, pix))
        print("ok", size)
    make_ico(entries, os.path.join(ASSETS, "bease.ico"))
    print("icono escrito:", os.path.join(ASSETS, "bease.ico"))


if __name__ == "__main__":
    main()
