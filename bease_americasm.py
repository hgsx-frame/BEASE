"""AmericasM (github.com/Vonsek/AmericasM): el otro mod online.

Bease no lo incluye: lo descarga de su release oficial cuando el usuario lo pide y
comprueba el SHA-256 que publica GitHub. El .asi está dormido sin AMERICASM_MP=1; aun así
solo se copia a mods al jugar con él y se retira al cerrar el juego.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request

RELEASE_API = "https://api.github.com/repos/Vonsek/AmericasM/releases/latest"
ASSET_PREFIX = "https://github.com/Vonsek/AmericasM/releases/download/"
FILES = ("americasm.asi", "americasm-signatures.toml")
ENV_GATES = ("AMERICASM_MP", "CTA_MP", "LARP_MP")
MAX_BYTES = 100 * 1024 * 1024


def _store(data_dir: str) -> str:
    return os.path.join(data_dir, "americasm")


def _meta_path(data_dir: str) -> str:
    return os.path.join(_store(data_dir), "meta.json")


def _meta(data_dir: str) -> dict:
    try:
        with open(_meta_path(data_dir), encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_meta(data_dir: str, meta: dict) -> None:
    tmp = _meta_path(data_dir) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    os.replace(tmp, _meta_path(data_dir))


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def installed_version(data_dir: str) -> str:
    """Versión descargada, o "" si falta algún archivo."""
    meta = _meta(data_dir)
    ok = all(os.path.isfile(os.path.join(_store(data_dir), n)) for n in FILES)
    return str(meta.get("version") or "") if ok else ""


def _get(url: str, opener) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Bease"})
    with opener(req, timeout=120) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("too large")
    return data


def install(data_dir: str, opener=urllib.request.urlopen) -> str:
    """Descarga la última release. Solo sustituye lo anterior si los dos archivos cuadran."""
    release = json.loads(_get(RELEASE_API, opener).decode("utf-8"))
    assets = {a.get("name"): a for a in release.get("assets") or [] if isinstance(a, dict)}
    blobs = {}
    for name in FILES:
        asset = assets.get(name) or {}
        url = str(asset.get("browser_download_url") or "")
        digest = str(asset.get("digest") or "")
        if not url.startswith(ASSET_PREFIX) or not digest.startswith("sha256:"):
            raise ValueError("asset " + name)
        data = _get(url, opener)
        if hashlib.sha256(data).hexdigest() != digest[7:].lower():
            raise ValueError("sha256 " + name)
        blobs[name] = data
    os.makedirs(_store(data_dir), exist_ok=True)
    for name, data in blobs.items():
        tmp = os.path.join(_store(data_dir), name + ".tmp")
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, os.path.join(_store(data_dir), name))
    version = str(release.get("tag_name") or "?")[:32]
    _save_meta(data_dir, {**_meta(data_dir), "version": version})
    return version


SETUP_ASSET = "AmericasM-Setup.exe"
SETUP_STORE = "AmericasM-Setup.exe"
# Variables documentadas del instalador: sin ellas escribe en el registro de HKCU (desinstalador y americasm://).
QUIET_ENV = {"AMERICASM_SKIP_REGISTRY": "1", "AMERICASM_SKIP_URL_PROTOCOL": "1"}


def setup_path(data_dir: str) -> str:
    return os.path.join(_store(data_dir), SETUP_STORE)


def launcher_exe(target: str) -> str:
    """El launcher oficial (panel de servidores) vive en la carpeta del host, junto a vodka.exe."""
    return os.path.join(target, "AmericasM.exe")


def setup_version(data_dir: str) -> str:
    meta = _meta(data_dir)
    return str(meta.get("setup_version") or "") if os.path.isfile(setup_path(data_dir)) else ""


def download_setup(data_dir: str, opener=urllib.request.urlopen) -> str:
    """Baja AmericasM-Setup.exe de su release oficial y comprueba el SHA-256 que publica GitHub."""
    release = json.loads(_get(RELEASE_API, opener).decode("utf-8"))
    assets = {a.get("name"): a for a in release.get("assets") or [] if isinstance(a, dict)}
    asset = assets.get(SETUP_ASSET) or {}
    url = str(asset.get("browser_download_url") or "")
    digest = str(asset.get("digest") or "")
    if not url.startswith(ASSET_PREFIX) or not digest.startswith("sha256:") or len(digest) != 71:
        raise ValueError("asset " + SETUP_ASSET)
    data = _get(url, opener)
    if hashlib.sha256(data).hexdigest() != digest[7:].lower():
        raise ValueError("sha256 " + SETUP_ASSET)
    os.makedirs(_store(data_dir), exist_ok=True)
    tmp = setup_path(data_dir) + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, setup_path(data_dir))
    version = str(release.get("tag_name") or "?")[:32]
    _save_meta(data_dir, {**_meta(data_dir), "setup_version": version})
    return version


def write_game_dir(target: str, game_dir: str) -> None:
    """game-dir.txt: primera linea = carpeta con game_scarlett_master.exe. No pisa uno existente."""
    path = os.path.join(target, "game-dir.txt")
    if game_dir and not os.path.isfile(path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(game_dir + "\n")


def run_setup(data_dir: str, target: str, force: bool, run) -> tuple[bool, str]:
    """Instalacion firmada del propio AmericasM en la carpeta del host (`--target`, y `--force` para reinstalar)."""
    cmd = [setup_path(data_dir), "--target", target] + (["--force"] if force else [])
    res = run(cmd, {**os.environ, **QUIET_ENV})
    out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
    tail = " | ".join(line.strip() for line in out.splitlines() if line.strip())[-400:]
    return res.returncode == 0 and os.path.isfile(launcher_exe(target)), tail


def place(data_dir: str, mods_dir: str) -> None:
    """Copia el mod a mods y apunta lo copiado para poder retirarlo."""
    os.makedirs(mods_dir, exist_ok=True)
    placed = []
    for name in FILES:
        src = os.path.join(_store(data_dir), name)
        dst = os.path.join(mods_dir, name)
        placed.append([dst, _sha(src)])
        _save_meta(data_dir, {**_meta(data_dir), "placed": placed})
        with open(src, "rb") as fh, open(dst + ".tmp", "wb") as out:
            out.write(fh.read())
        os.replace(dst + ".tmp", dst)


def remove(data_dir: str) -> None:
    """Borra de mods solo lo que copió place() y sigue igual."""
    meta = _meta(data_dir)
    left = []
    for path, digest in meta.get("placed") or []:
        try:
            if os.path.isfile(path) and _sha(path) == digest:
                os.remove(path)
        except OSError:
            left.append([path, digest])
    if meta.get("placed"):
        _save_meta(data_dir, {**meta, "placed": left})
