"""Descarga launchers alternativos desde sus releases oficiales de GitHub, verificando el SHA256 publicado."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile

CATALOG = {
    # La copia incluida en Bease (0.8.1) ya no se ofrece; la entrada queda para reconocer las que hay instaladas.
    "vodka": {
        "name": "VODKA 0.8.1", "repo": "skuza-oss/vodka", "asset": "", "exe": "vodka.exe",
        "gone": True, "hidden": True, "gpus": ["NVIDIA", "AMD"], "note": "",
    },
    # GitHub retiro el repositorio (HTTP 451). Version y SHA256 fijados: el servidor de respaldo no decide que se instala.
    "vodka-beta": {
        "name": "VODKA 0.9.1", "repo": "skuza/vodka", "host": "https://git.gtahub.st",
        "asset": "vodka-win64.zip", "exe": "vodka.exe", "gpus": ["NVIDIA", "AMD"],
        "pin": {"tag": "v0.9.1", "sha256": "4d03d6493c246b33a69490f38fe852b56cd525ea1ff137b9d4b28b870410e068"},
        "note": "VODKA 0.9.1 oficial de skuza. NVIDIA RTX probado; AMD Radeon RX 6000 o superior es experimental según su autor. Usa una copia de tus partidas.",
    },
    "vodka-rdna": {
        "name": "VODKA-RDNA", "repo": "VGLALALA/vodka-rdna", "asset": "vodka-rdna-win64.zip", "exe": "vodka.exe",
        "gpus": ["AMD"], "host": "https://git.gtahub.st",  # retirado de GitHub: copia de respaldo con SHA256 fijado
        "pin": {"tag": "v1.4.2", "sha256": "0e1db53d40d2387439790892173f18acefb10cf8129b2a948c064a3f1a0ed4d1"},
        "note": "VODKA-RDNA 1.4.2, fork para AMD Radeon. Temprano: su autor solo lo ha probado en una RX 7900 XTX.",
    },
    "tequila": {
        "name": "Tequila", "repo": "recompdev/tequila", "asset": "tequila-win64.zip", "exe": "tequila.exe",
        "gpus": ["NVIDIA", "AMD"], "note": "NVIDIA RTX o AMD Radeon RX 6000 o superior, según su autor.",
    },
    # El ZIP lleva la version en el nombre (LarpMoreBetter-0.8.1.zip); "asset" solo da el nombre local.
    "larp-mb": {
        "name": "Larp More Better", "repo": "larp-more-better/larp-more-better", "asset": "LarpMoreBetter.zip",
        "asset_re": r"LarpMoreBetter-\d+(?:\.\d+)+\.zip", "exe": "larp-launcher.exe",
        "gpus": ["NVIDIA", "AMD"],
        "note": "Runtime Larp con su propio launcher (perfiles PS5 Pro, Series X y S). NVIDIA y AMD; pide una CPU con AVX2. Descarga de unos 230 MB.",
    },
    # GitHub retiro el repositorio (HTTP 451); el autor publica en su propio servidor Gitea.
    "bogdy": {
        "name": "VIctory Bogdy", "repo": "victory-bogdy/victory-bogdy", "host": "https://git.victorybogdy.com",
        "asset": "VIctory-Bogdy-Launcher.exe", "exe": "VIctory-Bogdy-Launcher.exe", "tag_prefix": "launcher-v",
        "gpus": ["AMD"], "note": "Solo AMD Radeon. Abre su propio launcher, donde eliges la versión y le das a jugar.",
    },
}
RECOMMENDED = {"AMD": "vodka-rdna", "NVIDIA": "vodka-beta"}
# VODKA-RDNA no trae shaders: su script los bajaba del GitHub de VODKA, ya retirado. Salen de la VODKA 0.8.1,
# la de los mismos dias que la 1.4.2, desde el respaldo y con su SHA256.
RDNA_SHADERS = {"url": "https://git.gtahub.st/skuza/vodka/releases/download/v0.8.1/vodka-win64.zip",
                "sha256": "e12bd35aa927ef22825e6ae130b85f83de66baf06bf6e869c755f0d3662de040"}
MARKER = ".bease-launcher.json"
MAX_ZIP = 300 * 1024 * 1024
MAX_UNPACKED = 900 * 1024 * 1024
KEEP = ("launcher-config.json", "bindings.ini")
USER_FILES = KEEP + ("mods", "menyooStuff", "scripts", "shader-replace-backup", "hispano-respaldo", "data")
_BUSY = threading.Lock()


def removed_msg(srv, name: str) -> str:
    return srv._t("%s no está disponible: lo han retirado de GitHub (reclamación DMCA). No se puede descargar ni "
                  "actualizar; si ya lo tienes instalado, sigue funcionando." % name,
                  "%s is not available: it has been removed from GitHub (DMCA claim). It can't be downloaded or "
                  "updated; if you already have it installed, it keeps working." % name)


def _vendor(srv) -> str:
    try:
        return str(srv.detect_hardware().get("gpu_vendor") or "").strip().upper()
    except Exception:  # noqa: BLE001
        return ""


def default_dest(srv, lid: str) -> str:
    return os.path.join(srv.DATA_DIR, "launchers", lid)


def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path)) if path else ""


def _registry(srv) -> dict:
    """Carpeta usada por cada launcher, para poder volver a ella."""
    try:
        with open(os.path.join(srv.DATA_DIR, "launchers.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _remember(srv, lid: str, path: str) -> None:
    data = _registry(srv)
    data[lid] = path
    os.makedirs(srv.DATA_DIR, exist_ok=True)
    with open(os.path.join(srv.DATA_DIR, "launchers.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def _identify(path: str) -> str:
    """Qué launcher del catálogo hay en una carpeta ('' si ninguno)."""
    try:
        with open(os.path.join(path, MARKER), encoding="utf-8") as fh:
            lid = str(json.load(fh).get("id") or "")
        if lid in CATALOG:
            return lid
    except (OSError, ValueError, AttributeError):
        pass
    for lid in ("tequila", "vodka", "bogdy"):
        if os.path.isfile(os.path.join(path, CATALOG[lid]["exe"])):
            return lid
    return ""


def _updatable(path: str, lid: str) -> bool:
    """Solo se escribe encima de lo que instaló Bease."""
    return _same_launcher(path, lid) or (lid == "vodka" and os.path.isfile(os.path.join(path, ".bease-vodka.json"))
                                         and _identify(path) == "vodka")


def foreign_name(path: str) -> str:
    """Nombre del launcher de una carpeta donde NO se debe copiar el VODKA incluido, o ''."""
    lid = _identify(path)
    return CATALOG[lid]["name"] if lid not in ("", "vodka") else ""


def _in_use(path: str) -> bool:
    """Un .exe en ejecución no se puede abrir para escritura."""
    for dp, _dns, fns in os.walk(path):
        for fn in fns:
            if fn.lower().endswith(".exe"):
                try:
                    with open(os.path.join(dp, fn), "r+b"):
                        pass
                except PermissionError:
                    return True
                except OSError:
                    pass
    return False


def _folder(srv, lid: str) -> str:
    """Carpeta donde está instalado ese launcher, o ''."""
    for path in (srv.base_dir(), _registry(srv).get(lid), default_dest(srv, lid)):
        if path and os.path.isfile(os.path.join(path, CATALOG[lid]["exe"])) and _identify(path) == lid:
            return os.path.abspath(path)
    return ""


def catalog(srv) -> dict:
    vendor = _vendor(srv)
    items = []
    current = _norm(srv.base_dir())
    for lid, c in CATALOG.items():
        if c.get("hidden") or not _allowed(c, vendor):
            continue
        dest = _folder(srv, lid)
        items.append({"id": lid, "name": c["name"], "repo": c["repo"],
                      "site": c.get("host", "https://github.com").split("//")[1] + "/" + c["repo"],
                      "gpus": c["gpus"], "note": c["note"],
                      "compatible": vendor not in ("AMD", "NVIDIA") or vendor in c["gpus"],
                      "recommended": RECOMMENDED.get(vendor) == lid and (bool(dest) or lid == "vodka" or not c.get("gone")),
                      "gone": bool(c.get("gone")), "bundled": lid == "vodka",
                      "installed": bool(dest), "dest": dest, "active": bool(dest) and _norm(dest) == current,
                      "removable": bool(dest) and _same_launcher(dest, lid),
                      "updatable": bool(dest) and _updatable(dest, lid),
                      "outdated": bool(dest) and _outdated(dest, c)})
    return {"ok": True, "gpu_vendor": vendor, "items": items}


def _mark(dest: str, lid: str, tag: str) -> None:
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as fh:
        json.dump({"id": lid, "tag": tag}, fh)


def _outdated(path: str, c: dict) -> bool:
    """Hay una version fijada y la instalada por Bease es otra."""
    if not c.get("pin"):
        return False
    try:
        with open(os.path.join(path, MARKER), encoding="utf-8") as fh:
            return str(json.load(fh).get("tag") or "") != c["pin"]["tag"]
    except (OSError, ValueError, AttributeError):
        return False


def _pinned_asset(c: dict) -> dict:
    pin = c["pin"]
    return {"url": "%s/%s/releases/download/%s/%s" % (c["host"], c["repo"], pin["tag"], c["asset"]),
            "sha256": pin["sha256"], "tag": pin["tag"]}


def _allowed(c: dict, vendor: str) -> bool:
    """Los launchers con "only" no se ofrecen fuera de esa marca de grafica."""
    return not c.get("only") or vendor == c["only"]


def _open(url: str, srv, timeout: float):
    req = urllib.request.Request(url, headers={"User-Agent": "Bease/" + srv.read_version()})
    return urllib.request.urlopen(req, timeout=timeout)


def _release_asset(srv, c: dict) -> dict:
    channel = c.get("channel")
    api = "https://api.github.com/repos/%s/releases%s" % (c["repo"], "?per_page=20" if channel else "/latest")
    with _open(api, srv, 20) as resp:
        rel = json.loads(resp.read(4_000_000).decode("utf-8", "replace"))
    if channel:
        rel = _newest(rel, channel)
    for a in rel.get("assets") or []:
        name = str(a.get("name") or "")
        if name == c["asset"] or (c.get("asset_re") and re.fullmatch(c["asset_re"], name)):
            url = str(a.get("browser_download_url") or "")
            digest = str(a.get("digest") or "")
            if not url.startswith("https://github.com/%s/releases/download/" % c["repo"]):
                raise ValueError("URL de descarga inesperada")
            if not digest.startswith("sha256:") or len(digest) != 71:
                raise ValueError("la release no publica un SHA256; no se descarga")
            return {"url": url, "sha256": digest[7:].lower(), "tag": str(rel.get("tag_name") or "")}
    raise ValueError("la última release no trae " + c["asset"])


def _newest(releases: object, channel: str) -> dict:
    """La version mas nueva de una rama, pre-releases incluidas; la estable gana a sus candidatas."""
    found = []
    for rel in releases if isinstance(releases, list) else []:
        m = re.fullmatch(re.escape(channel) + r"(\d+)(?:-rc\.(\d+))?", str(rel.get("tag_name") or ""))
        if m and not rel.get("draft"):
            found.append(((int(m[1]), m[2] is None, int(m[2] or 0)), rel))
    if not found:
        raise ValueError("no hay ninguna release " + channel + "x")
    return max(found, key=lambda x: x[0])[1]


def _gitea_asset(srv, c: dict) -> dict:
    """Ultima release del launcher en el Gitea del autor, con el SHA256 que publica junto al archivo."""
    base = "%s/%s/releases/download/" % (c["host"], c["repo"])
    with _open("%s/api/v1/repos/%s/releases?limit=20" % (c["host"], c["repo"]), srv, 20) as resp:
        releases = json.loads(resp.read(4_000_000).decode("utf-8", "replace"))
    found = []
    for rel in releases if isinstance(releases, list) else []:
        tag = str(rel.get("tag_name") or "")
        version = tag[len(c["tag_prefix"]):] if tag.startswith(c["tag_prefix"]) else ""
        parts = version.split(".")
        if rel.get("draft") or rel.get("prerelease") or not version or not all(p.isdigit() for p in parts):
            continue
        found.append((tuple(int(p) for p in parts), tag, rel.get("assets") or []))
    if not found:
        raise ValueError("no hay ninguna release del launcher")
    _num, tag, assets = max(found, key=lambda x: x[0])
    urls = {str(a.get("name") or ""): str(a.get("browser_download_url") or "") for a in assets}
    url, sums = urls.get(c["asset"], ""), urls.get("SHA256.txt", "")
    if not url.startswith(base) or not sums.startswith(base):
        raise ValueError("la release %s no trae %s con su SHA256" % (tag, c["asset"]))
    with _open(sums, srv, 20) as resp:
        text = resp.read(4096).decode("utf-8", "replace")
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1].lstrip("*") == c["asset"] and len(fields[0]) == 64:
            return {"url": url, "sha256": fields[0].lower(), "tag": tag[len("launcher-"):]}
    raise ValueError("la release no publica un SHA256; no se descarga")


# El launcher de Bogdy solo ve <raiz>\\<version>\\victory-amd.exe en su carpeta o en su «install_dir».
BOGDY_ENGINE = "victory-amd.exe"
_BOGDY_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)(-[A-Za-z0-9.]{1,32})?$")
_BOGDY_SKIP = {"windows", "appdata", "programdata", "$recycle.bin", "system volume information", "node_modules", ".git"}


def _bogdy_versions(root: str) -> dict[tuple, str]:
    """Versiones con motor dentro de root: {clave de orden: nombre de la carpeta}."""
    out = {}
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for name in names:
        m = _BOGDY_TAG.match(name)
        if m and os.path.isfile(os.path.join(root, name, BOGDY_ENGINE)):
            pre = m[4][1:] if m[4] else ""
            word = re.match(r"[A-Za-z]*", pre)[0].lower()
            rank = 0 if word in ("alpha", "a") else 2 if word in ("rc", "candidate") else 1
            order = (not pre, rank, tuple(int(n) for n in re.findall(r"\d+", pre)))
            out[(int(m[1]), int(m[2]), int(m[3]), *order)] = name
    return out


def _bogdy_search_roots(srv) -> list[tuple[str, int]]:
    """(carpeta, niveles) donde suele acabar el motor, de lo mas probable a lo menos."""
    home, local = os.path.expanduser("~"), os.environ.get("LOCALAPPDATA", "")
    roots = [(srv.base_dir(), 4), (os.path.join(local, "Bease", "launchers", "bogdy"), 4)]
    for base in (home, os.path.join(home, "OneDrive")):
        for name in ("Downloads", "Desktop", "Documents", "Descargas", "Escritorio", "Documentos"):
            roots.append((os.path.join(base, name), 5))
    gta = srv.gta_dir()
    if gta:
        roots.append((os.path.dirname(os.path.abspath(gta)), 4))
    try:
        import ctypes
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            if ctypes.windll.kernel32.GetDriveTypeW(letter + ":\\") == 3:  # solo discos fijos
                roots.append((letter + ":\\", 5))
    except (AttributeError, OSError):
        pass
    return roots


def _find_bogdy_root(srv, seconds: float = 6.0) -> str:
    """La carpeta que contiene la version mas nueva encontrada, o ""."""
    end, best, best_key, seen = time.monotonic() + seconds, "", None, set()
    levels: list[list] = [[] for _ in range(8)]
    for top, depth in _bogdy_search_roots(srv):
        levels[0].append((top, depth - 1))
    for level, queue in enumerate(levels[:-1]):
        for path, left in queue:
            if time.monotonic() >= end:
                return best
            key = os.path.normcase(os.path.abspath(path))
            if key in seen:
                continue
            seen.add(key)
            found = _bogdy_versions(path)
            if found and (best_key is None or max(found) > best_key):
                best, best_key = os.path.abspath(path), max(found)
            if left <= 0:
                continue
            try:
                with os.scandir(path) as entries:
                    levels[level + 1].extend((e.path, left - 1) for e in entries
                                             if e.is_dir(follow_symlinks=False) and e.name.lower() not in _BOGDY_SKIP)
            except OSError:
                pass
    return best


def _seed_bogdy(srv) -> None:
    """Le deja puestos el juego y el motor que ya tengas, para que no los pida ni descargue. No pisa lo tuyo."""
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return
    home = os.path.join(local, "VIctoryBogdy", "launcher")
    path = os.path.join(home, "config.json")
    try:
        data = {}
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        if not isinstance(data, dict):
            return
        fresh = not os.path.isfile(path)
        changed = False
        gta = srv.gta_dir()
        if not data.get("game_dir") and gta and os.path.isfile(os.path.join(gta, "game_scarlett_master.exe")):
            data["game_dir"], changed = gta, True
        chosen = str(data.get("install_dir") or "").strip()
        visible = _bogdy_versions(os.path.join(home, "versions"))
        if chosen and os.path.isabs(chosen):
            visible.update(_bogdy_versions(chosen))
        # tu carpeta se respeta: vacia recien elegida, o en un disco que ahora no esta
        moved = not chosen or (os.path.isdir(os.path.splitdrive(chosen)[0] + os.sep) and not os.path.isdir(chosen))
        if not visible and moved:
            found = _find_bogdy_root(srv)
            if found:
                versions = _bogdy_versions(found)
                data["install_dir"], changed = found, True
                if data.get("selected") not in versions.values():
                    data["selected"] = versions[max(versions)]
        if not changed:
            return
        if fresh and str(srv.detect_hardware().get("gpu_vendor") or "").upper() == "AMD":
            data.update(ray_tracing=True, own_picture="1080p-fsr", frame_generator="fsr")
        os.makedirs(home, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        os.replace(path + ".tmp", path)
    except (OSError, ValueError):
        pass


def _download(srv, asset: dict, path: str) -> None:
    h = hashlib.sha256()
    total = 0
    with _open(asset["url"], srv, 60) as resp, open(path, "wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_ZIP:
                raise ValueError("archivo demasiado grande")
            h.update(chunk)
            fh.write(chunk)
    if h.hexdigest() != asset["sha256"]:
        raise ValueError("el SHA256 no coincide; no se instaló")


def _extract(zpath: str, stage: str, exe: str) -> str:
    """Extrae sin salirse de stage y devuelve la carpeta que contiene el ejecutable."""
    root = os.path.realpath(stage)
    with zipfile.ZipFile(zpath) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
            raise ValueError("el ZIP es demasiado grande")
        for info in z.infolist():
            target = os.path.realpath(os.path.join(root, info.filename))
            if target != root and not target.startswith(root + os.sep):
                raise ValueError("el ZIP contiene rutas no permitidas")
        z.extractall(root)
    for cand in [root] + [os.path.join(root, d) for d in sorted(os.listdir(root))]:
        if os.path.isfile(os.path.join(cand, exe)):
            return cand
    raise ValueError("el ZIP no contiene " + exe)


# Estos paquetes se publican sin librerias: su propio script las baja y comprueba su SHA256.
RUNTIME_FILES = {
    "Shaders": ("shader-replace",),
    "D3D12": ("D3D12", "D3D12Core.dll"),
    "DLSS": ("dlss", "nvngx_dlss.dll"),
    "Streamline": ("streamline", "sl.interposer.dll"),
    "MFG": ("mfg", "MFGUnlocker.dll"),
    "FSR": ("fsr", "amd_fidelityfx_loader_dx12.dll"),
    "XeSS": ("xess", "libxess.dll"),
    "SDL3": ("SDL3.dll",),
}
RUNTIMES = {
    "vodka-rdna": ("Shaders", "D3D12", "FSR", "XeSS", "SDL3"),
    "vodka-beta": ("D3D12", "DLSS", "Streamline", "MFG", "FSR", "XeSS", "SDL3"),  # los shaders van en su ZIP
}


def runtimes_missing(path: str) -> list[str]:
    out = []
    for name in RUNTIMES.get(_identify(path), ()):
        target = os.path.join(path, *RUNTIME_FILES[name])
        if name == "Shaders":
            ok = os.path.isdir(target) and any(n.lower().endswith(".dxil") for n in os.listdir(target))
        else:
            ok = os.path.isfile(target)
        if not ok:
            out.append(name)
    return out


def _fetch_shaders(srv, path: str) -> None:
    """Pone shader-replace en una VODKA-RDNA a la que le falte (solo los archivos sueltos, como su script)."""
    if "Shaders" not in runtimes_missing(path):
        return
    with tempfile.TemporaryDirectory(prefix="bease-shaders-") as tmp:
        zpath = os.path.join(tmp, "vodka.zip")
        _download(srv, RDNA_SHADERS, zpath)
        with zipfile.ZipFile(zpath) as z:
            files = [(i, i.filename.partition("/")) for i in z.infolist() if not i.is_dir()]
            files = [(i, name) for i, (top, _s, name) in files
                     if top == "shader-replace" and re.fullmatch(r"[0-9A-Za-z_-][0-9A-Za-z._-]*", name)]
            if not any(name.lower().endswith(".dxil") for _i, name in files):
                raise ValueError("el paquete no trae shaders")
            if sum(i.file_size for i, _n in files) > MAX_UNPACKED:
                raise ValueError("paquete de shaders demasiado grande")
            out = os.path.join(path, "shader-replace")
            os.makedirs(out, exist_ok=True)
            # los .dxil al final: hasta que estan todos, la carpeta sigue contando como incompleta
            for info, name in sorted(files, key=lambda f: f[1].lower().endswith(".dxil")):
                with z.open(info) as src, open(os.path.join(out, name), "wb") as dst:
                    shutil.copyfileobj(src, dst)


def fetch_runtimes(path: str) -> tuple[bool, str]:
    script = os.path.join(path, "scripts", "get-runtimes.ps1")
    missing = [n for n in runtimes_missing(path) if n != "Shaders"]  # los shaders los pone Bease
    if not missing:
        return (False, "faltan los shaders") if runtimes_missing(path) else (True, "")
    if not os.path.isfile(script):
        return False, "falta scripts\\get-runtimes.ps1"
    quote = lambda s: "'" + s.replace("'", "''") + "'"
    command = "$ErrorActionPreference='Stop'; & %s -Destination %s -Components %s" % (
        quote(script), quote(path), ",".join(missing))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
                           capture_output=True, text=True, errors="replace", timeout=900,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    still = runtimes_missing(path)
    if still:
        lines = (r.stderr or r.stdout or "").strip().splitlines()
        return False, "no se pudieron descargar %s. %s" % (", ".join(still), lines[0][:200] if lines else "")
    return True, ""


def ensure_runtimes(srv) -> tuple[bool, str]:
    """Antes de jugar: si al launcher activo le falta una libreria, se descarga."""
    path = srv.base_dir()
    if not runtimes_missing(path):
        return True, ""
    name = CATALOG[_identify(path)]["name"]
    if not _BUSY.acquire(blocking=False):
        return False, "%s se está preparando. Espera unos minutos." % name
    try:
        _fetch_shaders(srv, path)
        ok, msg = fetch_runtimes(path)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        ok, msg = False, str(exc)
    finally:
        _BUSY.release()
    return (True, "") if ok else (False, "Faltan librerías de %s: %s" % (name, msg))


def _adopt_saves(srv, sources: list[str], dest: str, storage: bool = False) -> None:
    """Lleva partidas y settings.ini a la carpeta de datos de `dest` si alli no hay. Nunca pisa nada."""
    dst = os.path.join(srv.vodka_dirs(dest)[0], "7952987A")
    for data in sources:
        src = os.path.join(data, "7952987A")
        if _norm(src) == _norm(dst):
            continue
        try:
            have = any(files for _d, _n, files in os.walk(os.path.join(dst, "saves")))
            if not have and any(files for _d, _n, files in os.walk(os.path.join(src, "saves"))):
                shutil.copytree(os.path.join(src, "saves"), os.path.join(dst, "saves"), dirs_exist_ok=True)
                # Larp guarda el perfil en saves y storage a la vez: con uno solo lo toma por vacío
                if storage and os.path.isdir(os.path.join(src, "storage")) and not os.path.exists(os.path.join(dst, "storage")):
                    shutil.copytree(os.path.join(src, "storage"), os.path.join(dst, "storage"))
            ini = os.path.join(src, "settings.ini")
            if os.path.isfile(ini) and not os.path.exists(os.path.join(dst, "settings.ini")):
                os.makedirs(dst, exist_ok=True)
                shutil.copy2(ini, os.path.join(dst, "settings.ini"))
        except OSError:
            pass


def _seed_beta_data(srv, dest: str) -> bool:
    """VODKA 0.9.x usa su propia copia de partidas y ajustes (carpeta data junto a su exe): la anterior no se toca.
    Si la copia falla, lanza la excepcion antes de instalar nada."""
    data = os.path.join(dest, "data")
    profile = os.path.join(data, "7952987A")
    if srv._has_progress(data):
        return False  # ya tiene progreso propio: se respeta
    # la carpeta en uso; si no tiene partidas, la de una VODKA anterior o la de LocalAppData
    sources = [srv.vodka_dirs(srv.base_dir())[0]]
    sources += [os.path.join(d, "data") for d in (_registry(srv).get("vodka"), srv.DEFAULT_VODKA) if d]
    local = os.environ.get("LOCALAPPDATA")
    sources += [os.path.join(local, "larp", "data")] if local else []
    found = next((d for d in sources if _norm(d) != _norm(data) and srv._has_progress(d)), "")
    src = os.path.join(found or sources[0], "7952987A")
    os.makedirs(profile, exist_ok=True)
    if os.path.isdir(os.path.join(src, "saves")):
        shutil.copytree(os.path.join(src, "saves"), os.path.join(profile, "saves"), dirs_exist_ok=True)
    if os.path.isfile(os.path.join(src, "settings.ini")):
        shutil.copy2(os.path.join(src, "settings.ini"), os.path.join(profile, "settings.ini"))
    return bool(found)


def auto_amd(srv) -> None:
    """En AMD, VODKA-RDNA queda puesto una sola vez, si no habias elegido otro launcher."""
    try:
        cfg = srv.read_config()
        # una copia de respaldo no se instala sola: solo si la pides
        if CATALOG["vodka-rdna"].get("gone") or CATALOG["vodka-rdna"].get("pin") or cfg.get("amd_default_done"):
            return
        hw = srv.detect_hardware()
        if str(hw.get("gpu_vendor") or "").upper() != "AMD" or str(hw.get("rdna") or "") not in ("rdna2", "rdna3", "rdna4"):
            return
        base = srv.base_dir()
        cfg = srv.read_config()
        bundled = [_norm(d) for d in (srv.DEFAULT_VODKA, srv.VODKA_PAYLOAD_DIR) if d]
        chosen = bool(cfg.get("launcher_dir")) and _norm(base) not in bundled
        # "pending": Bease se cerro a media descarga; la carpeta recordada no es una eleccion tuya
        had = _registry(srv).get("vodka-rdna") and not cfg.get("amd_default_pending")
        if _identify(base) in ("tequila", "bogdy") or chosen or had:
            ok = True  # ya elegiste: se respeta
        else:
            cfg["amd_default_pending"] = True
            srv.write_config(cfg)
            ok = install(srv, "vodka-rdna", only_from=base)[0]
        if ok:  # sin red se reintenta en el siguiente arranque
            cfg = srv.read_config()
            cfg["amd_default_done"] = True
            cfg.pop("amd_default_pending", None)
            srv.write_config(cfg)
    except Exception:  # noqa: BLE001
        pass


def install(srv, lid: object, dest: object = None, only_from: str | None = None) -> tuple[bool, str]:
    """only_from: instalacion automatica; solo se activa si sigues en esa carpeta y sin el juego abierto."""
    c = CATALOG.get(str(lid or ""))
    if not c:
        return False, "Launcher no válido."
    if not _allowed(c, _vendor(srv)):
        return False, "%s es solo para gráficas %s." % (c["name"], c["only"])
    if srv.game_running():
        return False, "Cierra VODKA antes de instalar."
    if dest is not None and not isinstance(dest, str):
        return False, "Destino no válido."
    lid = str(lid)
    _keep_current(srv)
    # sin destino: se actualiza donde Bease lo instaló; una carpeta tuya nunca se pisa
    cur = _folder(srv, lid)
    dest = os.path.abspath((dest or "").strip().strip('"') or (cur if cur and _updatable(cur, lid) else default_dest(srv, lid)))
    # propia = la crea Bease ahora (no existe o está vacía) o ya lleva su marca
    own = not os.path.isdir(dest) or not os.listdir(dest) or _same_launcher(dest, lid)
    if not own and not _updatable(dest, lid):
        return False, "La carpeta de destino no la instaló Bease. No se toca."
    if os.path.isdir(dest) and _in_use(dest):
        return False, "Cierra antes ese launcher."
    if lid == "vodka":
        if own:  # antes de copiar: una instalación a medias debe poder reintentarse o borrarse
            os.makedirs(dest, exist_ok=True)
            with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as fh:
                json.dump({"id": lid, "tag": "v0.8.1"}, fh)
        ok, msg, _st = srv.install_vodka(dest)
        if ok:
            _remember(srv, lid, dest)
            msg = srv._t("Lo han retirado de GitHub y ya no habrá versiones nuevas: se ha puesto la copia incluida en Bease. ",
                         "It has been removed from GitHub, so there will be no new versions: the copy bundled with Bease was installed. ") + msg
        return ok, msg
    err = srv._check_launcher_paths(dest, srv.gta_dir())
    if err:
        return False, err
    _keep_game_dir(srv)
    if not _BUSY.acquire(blocking=False):
        return False, "Ya hay una descarga en curso."
    try:
        with tempfile.TemporaryDirectory(prefix="bease-launcher-") as tmp:
            asset = _pinned_asset(c) if c.get("pin") else _gitea_asset(srv, c) if c.get("host") else _release_asset(srv, c)
            zpath = os.path.join(tmp, c["asset"])
            _download(srv, asset, zpath)
            if c["asset"].lower().endswith(".zip"):
                src = _extract(zpath, os.path.join(tmp, "x"), c["exe"])
            else:  # el propio ejecutable
                src = os.path.join(tmp, "x")
                os.makedirs(src)
                os.replace(zpath, os.path.join(src, c["exe"]))
            os.makedirs(dest, exist_ok=True)
            copied = lid == "vodka-beta" and _seed_beta_data(srv, dest)
            # sin version hasta copiar todo: una actualizacion a medias sigue pidiendo actualizar
            _mark(dest, lid, "")
            if lid == "vodka-beta":  # el paquete de shaders debe ser exactamente el de esta version
                shutil.rmtree(os.path.join(dest, "shader-replace"), ignore_errors=True)
            for dp, _dns, fns in os.walk(src):
                rel = os.path.relpath(dp, src)
                out = dest if rel == "." else os.path.join(dest, rel)
                os.makedirs(out, exist_ok=True)
                for fn in fns:
                    target = os.path.join(out, fn)
                    if rel.split(os.sep)[0].lower() == "data" and os.path.exists(target):
                        continue
                    if rel == "." and fn.lower() in KEEP and os.path.exists(target):
                        continue
                    shutil.copy2(os.path.join(dp, fn), target)
            _mark(dest, lid, asset["tag"])
        _remember(srv, lid, dest)
        if lid == "bogdy":
            _seed_bogdy(srv)
        libs_ok, libs_msg = True, ""
        if lid in RUNTIMES:
            try:
                _fetch_shaders(srv, dest)
                libs_ok, libs_msg = fetch_runtimes(dest)
            except (OSError, ValueError, zipfile.BadZipFile) as exc:
                libs_ok, libs_msg = False, "no se pudieron descargar los shaders: %s." % exc
        if only_from is not None:
            if _norm(srv.base_dir()) != _norm(only_from):
                return True, ""  # mientras descargaba elegiste otro
            if srv.game_running():
                return False, "Juego abierto: se activara en el siguiente arranque."
        if lid == "vodka-rdna":
            roaming = os.environ.get("APPDATA")
            sources = [srv.vodka_dirs(srv.base_dir())[0]]
            if roaming:  # su propio launcher guarda aqui
                sources.append(os.path.join(roaming, "app.vglalala.vodka-rdna", "data"))
            _adopt_saves(srv, sources, dest)
        if lid == "larp-mb":
            _adopt_saves(srv, [srv.vodka_dirs(srv.base_dir())[0]], dest, storage=True)
        ok, msg = _activate(srv, dest)
        if not ok:
            return False, "Se descargó, pero no se pudo seleccionar: " + str(msg)
        if lid == "vodka-rdna":
            srv.refresh_data_dirs()  # SETTINGS debe apuntar ya a la carpeta del launcher nuevo
            if not os.path.isfile(srv.SETTINGS):
                srv.save_settings({k: v for k, v in srv._AMD_RECOMMENDED.items() if srv._is_known_setting_key(k)})
            if not libs_ok:
                return False, "VODKA-RDNA instalado, pero %s Se reintentará al pulsar Jugar." % libs_msg
            return True, "%s %s instalado con sus librerías. Ya puedes jugar." % (c["name"], asset["tag"])
        if lid == "vodka-beta":
            if not libs_ok:
                return False, "%s instalado, pero %s Se reintentará al pulsar Jugar." % (c["name"], libs_msg)
            extra = ", con una copia de tus partidas y ajustes. Lo que juegues aquí no pasa a otras versiones" if copied else ""
            return True, "%s instalado con sus librerías%s." % (c["name"], extra)
        if lid == "larp-mb":
            return True, ("%s %s instalado. Jugar desde Bease arranca su motor directo, sin abrir su launcher, con el lmb.toml y la "
                          "carpeta data de esa carpeta. Si tienes otra instalación de Larp, copia su lmb.toml y su data a la nueva. "
                          "Abre larp-launcher.exe una sola vez si quieres que cree el lmb.toml y aplique el arreglo de shaders de NVIDIA." % (c["name"], asset["tag"]))
        return True, "%s %s instalado. Abre su launcher una vez para bajar runtimes y shaders." % (c["name"], asset["tag"])
    except Exception as exc:  # noqa: BLE001
        if getattr(exc, "code", None) in (404, 410, 451):  # repositorio o release borrados
            return False, removed_msg(srv, c["name"])
        return False, "No se pudo instalar %s: %s" % (c["name"], exc)
    finally:
        _BUSY.release()


def _activate(srv, path: str) -> tuple[bool, str]:
    if _norm(srv.base_dir()) == _norm(path):
        return True, ""  # ya activo: no se toca su configuración
    saved = (_registry(srv).get("cfg") or {}).get(_identify(path)) or {}
    ok, msg, _info = srv.set_paths({"launcher_dir": path, "launcher_kind": saved.get("launcher_kind") or "auto",
                                    "launcher_exe": saved.get("launcher_exe") or "",
                                    "launcher_args": saved.get("launcher_args") or ""})
    if ok and _norm(srv.base_dir()) != _norm(path):
        return False, "La variable BEASE_VODKA_DIR o BEASE_LAUNCHER_DIR fija otra carpeta."
    return ok, msg


def _keep_game_dir(srv) -> None:
    """La ruta del juego puede venir de los .cmd de la carpeta actual: se guarda antes de cambiar."""
    gta = srv.gta_dir()
    if gta and not srv.read_config().get("gta_dir") and os.path.isfile(os.path.join(gta, "game_scarlett_master.exe")):
        srv.set_paths({"gta_dir": gta})


def _keep_current(srv) -> None:
    """Recuerda la carpeta actual antes de cambiar a otra."""
    cur = srv.base_dir()
    lid = _identify(cur)
    if lid:
        _remember(srv, lid, os.path.abspath(cur))
        cfg = srv.read_config()
        per = dict(_registry(srv).get("cfg") or {})
        per[lid] = {k: cfg.get(k) or "" for k in ("launcher_kind", "launcher_exe", "launcher_args")}
        _remember(srv, "cfg", per)


def select(srv, lid: object) -> tuple[bool, str]:
    lid = str(lid or "")
    if lid not in CATALOG or not _allowed(CATALOG[lid], _vendor(srv)):
        return False, "Launcher no válido."
    if srv.game_running():
        return False, "Cierra VODKA antes de cambiar de launcher."
    path = _folder(srv, lid)
    if not path:
        return False, "Ese launcher no está instalado."
    _keep_current(srv)
    _keep_game_dir(srv)
    ok, msg = _activate(srv, path)
    return (True, "Ahora usas %s." % CATALOG[lid]["name"]) if ok else (False, msg)


def remove(srv, lid: object) -> tuple[bool, str]:
    """Borra solo carpetas que Bease instaló (con su marca); nunca una carpeta tuya."""
    lid = str(lid or "")
    if lid not in CATALOG:
        return False, "Launcher no válido."
    if srv.game_running():
        return False, "Cierra VODKA antes de eliminar."
    path = _folder(srv, lid)
    if not path or not _same_launcher(path, lid):
        return False, "Bease no instaló ese launcher; bórralo tú si quieres."
    active = _norm(path) == _norm(srv.base_dir())
    if os.path.islink(path) or _norm(os.path.dirname(path)) == _norm(path):
        return False, "Carpeta no válida."
    gta = srv.gta_dir()
    if gta and (_norm(gta) + os.sep).startswith(_norm(path) + os.sep):
        return False, "La carpeta del juego está dentro; no se borra."
    if not _BUSY.acquire(blocking=False):
        return False, "Hay una descarga en curso."
    try:
        if _in_use(path):
            return False, "Cierra antes ese launcher."
        _keep_game_dir(srv)
        saved = _backup_user_files(srv, path, lid)
        # renombrar primero: si algo está abierto falla sin dejar la carpeta a medias
        doomed = path + ".borrando-" + os.urandom(3).hex()
        os.rename(path, doomed)
        shutil.rmtree(doomed, ignore_errors=True)
    except OSError as exc:
        return False, "No se pudo eliminar (¿está abierto su launcher?): %s" % exc
    finally:
        _BUSY.release()
    note = (" Copia de tus partidas, mods y configuración en %s." % saved) if saved else ""
    if active:
        for other in sorted(CATALOG, key=lambda k: bool(CATALOG[k].get("hidden"))):  # la retirada, al final
            alt = _folder(srv, other) if other != lid else ""
            if alt and _norm(alt) != _norm(path):
                _activate(srv, alt)
                return True, "%s eliminado. Ahora usas %s.%s" % (CATALOG[lid]["name"], CATALOG[other]["name"], note)
    return True, "%s eliminado.%s" % (CATALOG[lid]["name"], note)


def _backup_user_files(srv, path: str, lid: str) -> str:
    names = [n for n in USER_FILES if os.path.exists(os.path.join(path, n))]
    if not names:
        return ""
    out = os.path.join(srv.DATA_DIR, "launcher-backups", "%s-%s-%s" % (lid, time.strftime("%Y%m%d-%H%M%S"), os.urandom(2).hex()))
    os.makedirs(out)
    for n in names:
        src = os.path.join(path, n)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(out, n))
        else:
            shutil.copy2(src, os.path.join(out, n))
    return out


def _same_launcher(dest: str, lid: str) -> bool:
    try:
        with open(os.path.join(dest, MARKER), encoding="utf-8") as fh:
            return json.load(fh).get("id") == lid
    except (OSError, ValueError, AttributeError):
        return False
