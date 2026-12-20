"""bease_modsafe - Analisis estatico orientativo de archivos ZIP de mods (Bease).

Solo stdlib. Sin red. Determinista. Sin estado global mutable.
UTF-8 sin BOM.

Nunca lanza excepciones hacia afuera por ZIP corrupto, permisos, entradas raras,
encoding o limites: devuelve un informe con nivel/flags y un flag de lectura
cuando algo falla. No extrae nada a disco; lee en memoria de forma acotada.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import re
import struct
import zipfile
from typing import Any, Dict, List, Tuple

REPORT_VERSION = 1

# --------------------------------------------------------------------------- límites por defecto

MAX_FILES = 4000
MAX_ENTRY_READ = 524288          # 512 KB por entrada
MAX_TOTAL_READ = 64 * 1024 * 1024  # 64 MB en total
MAX_STRINGS_PER_FILE = 500
MAX_STRING_LEN = 4096

# --------------------------------------------------------------------------- etiquetas y disclaimers

LABEL_ES = {
    "safe": "Sin indicios en el analisis basico",
    "caution": "Requiere revision",
    "danger": "Riesgo detectado",
    "unknown": "Sin analizar",
}
LABEL_EN = {
    "safe": "No signs in basic analysis",
    "caution": "Requires review",
    "danger": "Risk detected",
    "unknown": "Not analyzed",
}
SUMMARY_ES = {
    "safe": "Solo datos/texto/configuraciones limpias; sin extensiones ejecutables, scripts ni patrones sospechosos.",
    "caution": "Contiene extensiones propias de mods (.asi/.dll/.lua/.py/.ps1/.bat/.cmd) o cadenas sospechosas no concluyentes. Revisar antes de instalar.",
    "danger": "Evidence fuerte de codigo malicioso o ruta insegura en el ZIP. No instalar salvo que se acepte el riesgo de forma expresa.",
    "unknown": "No se pudo analizar el archivo (vacío, corrupto, ilegible o sin archivos analizables).",
}
SUMMARY_EN = {
    "safe": "Only clean data/text/configs; no executable extensions, scripts or suspicious patterns.",
    "caution": "Contains mod-typical extensions (.asi/.dll/.lua/.py/.ps1/.bat/.cmd) or inconclusive suspicious strings. Review before installing.",
    "danger": "Strong evidence of malicious code or unsafe path in the ZIP. Do not install unless risk is explicitly accepted.",
    "unknown": "Could not analyze the file (empty, corrupt, unreadable or no analyzable files).",
}
DISCLAIMER_ES = (
    "Analisis estatico basico; no sustituye a un antivirus."
)
DISCLAIMER_EN = (
    "Basic static analysis; not a substitute for antivirus."
)

# extensiones propias de mods / scripts (caution si no hay danger)
MOD_EXTENSIONS = {
    ".asi", ".dll", ".exe", ".lua", ".luau", ".js", ".py", ".ps1",
    ".bat", ".cmd", ".vbs", ".sh",
}
SCRIPT_EXTENSIONS = {".lua", ".luau", ".js", ".py", ".ps1", ".bat", ".cmd", ".vbs", ".sh"}

# --------------------------------------------------------------------------- helpers de salida


def _safe_str(s: str, maxlen: int = 80) -> str:
    s = s or ""
    if len(s) > maxlen:
        s = s[: maxlen - 3] + "..."
    # quitar saltos de línea y tabs para textos cortos
    return s.replace("\n", " ").replace("\t", " ").replace("\r", " ")


def _empty_report(level: str = "unknown", reason: str = "") -> Dict[str, Any]:
    return {
        "version": REPORT_VERSION,
        "level": level,
        "label_es": LABEL_ES.get(level, "Sin analizar"),
        "label_en": LABEL_EN.get(level, "Not analyzed"),
        "summary_es": SUMMARY_ES.get(level, reason),
        "summary_en": SUMMARY_EN.get(level, reason),
        "flags": [],
        "stats": {
            "files": 0,
            "bytes": 0,
            "scanned_files": 0,
            "scanned_bytes": 0,
            "types": {"text": 0, "script": 0, "binary": 0, "other": 0},
        },
        "truncated": False,
        "disclaimer_es": DISCLAIMER_ES,
        "disclaimer_en": DISCLAIMER_EN,
    }


def _sort_flags(flags: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sev_order = {"danger": 0, "caution": 1, "info": 2}
    return sorted(
        flags,
        key=lambda f: (
            sev_order.get(f.get("severity", "info"), 2),
            str(f.get("code", "")),
        ),
    )


# --------------------------------------------------------------------------- detección de binarios y strings


def _is_text_like(data: bytes) -> bool:
    if not data:
        return True
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        pass
    try:
        data.decode("latin-1")
        # contar caracteres de control no imprimibles
        ctrl = sum(1 for b in data if b < 9 or (11 <= b <= 31) or b == 127)
        return ctrl < max(1, len(data) // 100)
    except Exception:
        return False


def _extract_strings(data: bytes, min_len: int = 4) -> List[str]:
    """Extrae cadenas ASCII imprimibles acotadas."""
    out: List[str] = []
    cur = bytearray()
    for b in data:
        if 32 <= b < 127:
            cur.append(b)
        else:
            if len(cur) >= min_len:
                try:
                    out.append(cur.decode("ascii"))
                except Exception:
                    pass
            cur = bytearray()
            if len(out) >= MAX_STRINGS_PER_FILE:
                break
    if len(cur) >= min_len and len(out) < MAX_STRINGS_PER_FILE:
        try:
            out.append(cur.decode("ascii"))
        except Exception:
            pass
    return out


def _extract_strings_utf16le(data: bytes, min_len: int = 4) -> List[str]:
    out: List[str] = []
    i = 0
    n = len(data)
    while i + 1 < n:
        c1 = data[i]
        c2 = data[i + 1]
        if 32 <= c1 < 127 and c2 == 0:
            j = i
            s = bytearray()
            while j + 1 < n and 32 <= data[j] < 127 and data[j + 1] == 0:
                s.append(data[j])
                j += 2
            if len(s) >= min_len * 2:
                try:
                    out.append(s.decode("ascii"))
                except Exception:
                    pass
            i = j
            if len(out) >= MAX_STRINGS_PER_FILE:
                break
        else:
            i += 2
    return out


def _has_pe_header(data: bytes) -> bool:
    return data.startswith(b"MZ") and len(data) > 64 and data[60:64] == b"PE\x00\x00"


# --------------------------------------------------------------------------- heurísticas fuertes (danger)

_PS_DOWNLOAD_PATTERNS = [
    re.compile(r"DownloadString", re.I),
    re.compile(r"Invoke-WebRequest", re.I),
    re.compile(r"Invoke-RestMethod", re.I),
    re.compile(r"Net\.WebClient", re.I),
    re.compile(r"curl\.exe", re.I),
    re.compile(r"wget\.exe", re.I),
    re.compile(r"bitsadmin", re.I),
    re.compile(r"-enc\s", re.I),
    re.compile(r"-encodedcommand", re.I),
    re.compile(r"FromBase64String", re.I),
]
_PS_EXEC_PATTERNS = [
    re.compile(r"\biex\b", re.I),
    re.compile(r"Invoke-Expression", re.I),
    re.compile(r"Start-Process", re.I),
    re.compile(r"cmd\s*/c", re.I),
    re.compile(r"cmd\.exe", re.I),
    re.compile(r"wscript", re.I),
    re.compile(r"mshta", re.I),
    re.compile(r"regsvr32", re.I),
]
_PS_DEFENDER_PATTERNS = [
    re.compile(r"DisableRealtimeMonitoring", re.I),
    re.compile(r"Add-MpPreference", re.I),
    re.compile(r"Set-MpPreference", re.I),
    re.compile(r"ExclusionPath", re.I),
]
_PS_SHADOW_PATTERNS = [
    re.compile(r"vssadmin\s+delete\s+shadows", re.I),
    re.compile(r"wbadmin\s+delete\s+catalog", re.I),
]
_PS_BOOT_PATTERNS = [
    re.compile(r"bcdedit", re.I),
]

_DANGER_SCRIPT_PATTERNS = [
    re.compile(r"loadstring\s*\(", re.I),
    re.compile(r"os\.execute\s*\(", re.I),
    re.compile(r"io\.popen\s*\(", re.I),
    re.compile(r"require\s*\([\"']os[\"']\)", re.I),
]

_URL_PATTERN = re.compile(r"https?://[^\s\"'<>]+", re.I)

_BASE64_CHUNK = re.compile(r"[A-Za-z0-9+/]{200,}={0,2}")


def _check_zip_slip(names: List[str]) -> Tuple[bool, str]:
    """Detecta rutas inseguras en el ZIP (.., absolutas, unidades Windows, NUL)."""
    for name in names:
        n = name.replace("\\", "/")
        if "\x00" in name:
            return True, "nul_byte_in_path"
        if n.startswith("/"):
            return True, "absolute_path"
        # unidad Windows (C:/...)
        if re.match(r"^[A-Za-z]:[/\\]", n):
            return True, "windows_drive_path"
        if ".." in n.split("/"):
            return True, "parent_path_traversal"
    return False, ""


def _check_strong_patterns(strings: List[str]) -> List[str]:
    """Devuelve lista de codes de patrones fuertes de danger."""
    found: List[str] = []
    text = "\n".join(strings)
    for pat in _PS_DOWNLOAD_PATTERNS:
        if pat.search(text):
            found.append("powershell_download")
            break
    for pat in _PS_EXEC_PATTERNS:
        if pat.search(text):
            found.append("powershell_exec")
            break
    for pat in _PS_DEFENDER_PATTERNS:
        if pat.search(text):
            found.append("defender_tamper")
            break
    for pat in _PS_SHADOW_PATTERNS:
        if pat.search(text):
            found.append("shadow_delete")
            break
    for pat in _PS_BOOT_PATTERNS:
        if pat.search(text):
            found.append("boot_tamper")
            break
    return found


def _check_base64_pe(strings: List[str]) -> List[str]:
    """Detecta blobs base64 largos que decodifican a PE o comando sospechoso."""
    found: List[str] = []
    for s in strings:
        m = _BASE64_CHUNK.search(s)
        if not m:
            continue
        chunk = m.group(0)
        try:
            decoded = base64.b64decode(chunk, validate=False)
        except Exception:
            continue
        if _has_pe_header(decoded):
            found.append("base64_pe_blob")
            break
        # si decodifica a texto con patrones de exec fuerte
        try:
            dec_text = decoded.decode("utf-8", errors="ignore")
        except Exception:
            dec_text = ""
        if any(p.search(dec_text) for p in _PS_EXEC_PATTERNS + _PS_DOWNLOAD_PATTERNS):
            if len(decoded) >= 512:
                found.append("base64_suspicious_blob")
                break
    return found


def _check_danger_script_strings(strings: List[str]) -> List[str]:
    found: List[str] = []
    text = "\n".join(strings)
    for pat in _DANGER_SCRIPT_PATTERNS:
        if pat.search(text):
            found.append("danger_script_pattern")
            break
    # URLs http(s) en scripts: si hay varias o con ejecutable, caution->danger si baja+ejecuta
    urls = _URL_PATTERN.findall(text)
    if urls and any(
        p.search(text) for p in _PS_EXEC_PATTERNS + _DANGER_SCRIPT_PATTERNS
    ):
        found.append("script_url_with_exec")
    return found


# --------------------------------------------------------------------------- escaneo de una entrada


def _scan_entry(data: bytes, filename: str) -> Tuple[str, List[Dict[str, Any]], int]:
    """Devuelve (tipo, flags, leidos). tipo en {text, script, binary, other}."""
    flags: List[Dict[str, Any]] = []
    lower = filename.lower()
    ext = os.path.splitext(lower)[1]

    read_ok = True
    try:
        data = data[:MAX_ENTRY_READ]
    except Exception:
        read_ok = False
        data = b""

    leidos = len(data)

    tipo = "other"
    if ext in MOD_EXTENSIONS:
        tipo = "binary" if ext in {".dll", ".exe", ".asi"} else "script"
        if tipo == "binary":
            flags.append({
                "code": "binary_extension",
                "severity": "caution",
                "count": 1,
                "label_es": f"Binario ejecutable: {ext}",
                "label_en": f"Executable binary: {ext}",
            })
        else:
            flags.append({
                "code": "script_extension",
                "severity": "caution",
                "count": 1,
                "label_es": f"Script propio de mods: {ext}",
                "label_en": f"Mod-typical script: {ext}",
            })
    elif _is_text_like(data):
        tipo = "text"
    elif _has_pe_header(data):
        tipo = "binary"

    # leer strings si es texto o si es binario pequeño
    strings: List[str] = []
    try:
        if _is_text_like(data) or leidos <= 65536:
            strings = _extract_strings(data)
            strings += _extract_strings_utf16le(data)
    except Exception:
        strings = []

    # patrones fuertes en strings (danger)
    strong = _check_strong_patterns(strings)
    for code in strong:
        flags.append({
            "code": code,
            "severity": "danger",
            "count": 1,
            "label_es": _danger_label_es(code),
            "label_en": _danger_label_en(code),
        })

    # base64 largo -> PE
    b64 = _check_base64_pe(strings)
    for code in b64:
        flags.append({
            "code": code,
            "severity": "danger",
            "count": 1,
            "label_es": _danger_label_es(code),
            "label_en": _danger_label_en(code),
        })

    # patrones de script peligroso
    ds = _check_danger_script_strings(strings)
    for code in ds:
        flags.append({
            "code": code,
            "severity": "danger",
            "count": 1,
            "label_es": _danger_label_es(code),
            "label_en": _danger_label_en(code),
        })

    # URLs http en scripts (caution si no hay danger fuerte ya)
    if ext in SCRIPT_EXTENSIONS:
        urls = _URL_PATTERN.findall("\n".join(strings))
        if urls and not any(f["severity"] == "danger" for f in flags):
            flags.append({
                "code": "script_http_urls",
                "severity": "caution",
                "count": min(len(urls), 5),
                "label_es": f"URLs http(s) en script ({min(len(urls),5)})",
                "label_en": f"http(s) URLs in script ({min(len(urls),5)})",
            })

    # PE embebido en texto/script
    if _has_pe_header(data) and ext not in {".dll", ".exe", ".asi"}:
        flags.append({
            "code": "pe_embedded_in_text",
            "severity": "danger",
            "count": 1,
            "label_es": "Cabecera PE incrustada en texto/script",
            "label_en": "PE header embedded in text/script",
        })

    return tipo, flags, leidos


def _danger_label_es(code: str) -> str:
    m = {
        "powershell_download": "PowerShell descarga contenido remoto",
        "powershell_exec": "PowerShell ejecuta comandos descargados",
        "defender_tamper": "Manipulacion de Windows Defender",
        "shadow_delete": "Borrado de copias de sombra (vssadmin)",
        "boot_tamper": "Manipulacion de arranque (bcdedit)",
        "base64_pe_blob": "Blob base64 que decodifica a ejecutable PE",
        "base64_suspicious_blob": "Blob base64 sospechoso con comando de ejecucion",
        "danger_script_pattern": "Patron de script peligroso (loadstring/os.execute/io.popen)",
        "script_url_with_exec": "Script con URL remota y ejecucion",
        "pe_embedded_in_text": "Cabecera PE incrustada en archivo de texto",
    }
    return m.get(code, "Patron peligroso detectado")


def _danger_label_en(code: str) -> str:
    m = {
        "powershell_download": "PowerShell downloads remote content",
        "powershell_exec": "PowerShell executes downloaded commands",
        "defender_tamper": "Windows Defender tampering",
        "shadow_delete": "Shadow copy deletion (vssadmin)",
        "boot_tamper": "Boot manipulation (bcdedit)",
        "base64_pe_blob": "Base64 blob decoding to PE executable",
        "base64_suspicious_blob": "Suspicious base64 blob with execution command",
        "danger_script_pattern": "Dangerous script pattern (loadstring/os.execute/io.popen)",
        "script_url_with_exec": "Script with remote URL and execution",
        "pe_embedded_in_text": "PE header embedded in text/script",
    }
    return m.get(code, "Dangerous pattern detected")


def _caution_label_es(code: str) -> str:
    m = {
        "binary_extension": "Binario ejecutable en el ZIP",
        "script_extension": "Script propio de mods en el ZIP",
        "script_http_urls": "URLs remotas en script",
        "nested_archive": "Archivo anidado dentro del ZIP",
        "unknown_binary": "Binario desconocido",
        "truncated_entry": "Entrada truncada por limite de lectura",
        "read_error": "Error de lectura de entrada",
        "empty_zip": "ZIP vacio",
        "too_many_files": "Demasiados archivos en el ZIP",
        "total_read_limit": "Limite de lectura total alcanzado",
    }
    return m.get(code, "Indicio de revision")


def _caution_label_en(code: str) -> str:
    m = {
        "binary_extension": "Executable binary in ZIP",
        "script_extension": "Mod-typical script in ZIP",
        "script_http_urls": "Remote URLs in script",
        "nested_archive": "Nested archive inside ZIP",
        "unknown_binary": "Unknown binary",
        "truncated_entry": "Entry truncated by read limit",
        "read_error": "Read error on entry",
        "empty_zip": "Empty ZIP",
        "too_many_files": "Too many files in ZIP",
        "total_read_limit": "Total read limit reached",
    }
    return m.get(code, "Review indication")


# --------------------------------------------------------------------------- API pública


def scan_zip(path: str, *, max_files: int = MAX_FILES,
             max_entry_read: int = MAX_ENTRY_READ,
             max_total_read: int = MAX_TOTAL_READ) -> Dict[str, Any]:
    """Escanea un archivo ZIP en disco sin extraerlo."""
    report = _empty_report("unknown")
    try:
        zf = zipfile.ZipFile(path)
    except Exception as exc:
        report["flags"].append({
            "code": "zip_open_error",
            "severity": "caution",
            "count": 1,
            "label_es": f"No se pudo abrir el ZIP: {_safe_str(str(exc), 60)}",
            "label_en": f"Could not open ZIP: {_safe_str(str(exc), 60)}",
        })
        report["level"] = "unknown"
        report["summary_es"] = "No se pudo abrir el ZIP (corrupto o ilegible)."
        report["summary_en"] = "Could not open the ZIP (corrupt or unreadable)."
        return report

    try:
        infos = [i for i in zf.infolist() if not i.is_dir()]
    except Exception as exc:
        try:
            zf.close()
        except Exception:
            pass
        report["flags"].append({
            "code": "zip_list_error",
            "severity": "caution",
            "count": 1,
            "label_es": f"No se pudo listar el ZIP: {_safe_str(str(exc), 60)}",
            "label_en": f"Could not list ZIP: {_safe_str(str(exc), 60)}",
        })
        report["level"] = "unknown"
        report["summary_es"] = "No se pudo listar el contenido del ZIP."
        report["summary_en"] = "Could not list ZIP contents."
        return report

    # zip-slip / rutas inseguras (danger fuerte)
    names = [i.filename.replace("\\", "/") for i in infos]
    slip, slip_code = _check_zip_slip(names)
    if slip:
        try:
            zf.close()
        except Exception:
            pass
        return {
            "version": REPORT_VERSION,
            "level": "danger",
            "label_es": "Riesgo detectado",
            "label_en": "Risk detected",
            "summary_es": "Ruta insegura detectada en el ZIP (desplazamiento de rutas o ruta absoluta).",
            "summary_en": "Unsafe path detected in ZIP (path traversal or absolute path).",
            "flags": [{
                "code": slip_code,
                "severity": "danger",
                "count": 1,
                "label_es": _danger_label_es(slip_code),
                "label_en": _danger_label_en(slip_code),
            }],
            "stats": {
                "files": len(infos),
                "bytes": 0,
                "scanned_files": 0,
                "scanned_bytes": 0,
                "types": {"text": 0, "script": 0, "binary": 0, "other": 0},
            },
            "truncated": False,
            "disclaimer_es": DISCLAIMER_ES,
            "disclaimer_en": DISCLAIMER_EN,
        }

    if not infos:
        try:
            zf.close()
        except Exception:
            pass
        return _empty_report("unknown") | {
            "flags": [{
                "code": "empty_zip",
                "severity": "caution",
                "count": 1,
                "label_es": "El ZIP esta vacio",
                "label_en": "The ZIP is empty",
            }],
            "summary_es": "El ZIP esta vacio (sin archivos).",
            "summary_en": "The ZIP is empty (no files).",
        }

    # límites de cantidad
    truncated = False
    if len(infos) > max_files:
        truncated = True
        infos = infos[:max_files]

    total_types = {"text": 0, "script": 0, "binary": 0, "other": 0}
    scanned_files = 0
    scanned_bytes = 0
    total_bytes = 0
    all_flags: List[Dict[str, Any]] = []
    total_read = 0

    try:
        for info in infos:
            if total_read >= max_total_read:
                truncated = True
                all_flags.append({
                    "code": "total_read_limit",
                    "severity": "caution",
                    "count": 1,
                    "label_es": "Limite de lectura total alcanzado",
                    "label_en": "Total read limit reached",
                })
                break
            try:
                with zf.open(info) as fh:
                    data = fh.read(max_entry_read + 1)
            except Exception:
                all_flags.append({
                    "code": "read_error",
                    "severity": "caution",
                    "count": 1,
                    "label_es": f"Error leyendo entrada: {_safe_str(info.filename, 60)}",
                    "label_en": f"Read error on entry: {_safe_str(info.filename, 60)}",
                })
                total_bytes += info.file_size
                continue

            if data[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
                all_flags.append({
                    "code": "nested_archive",
                    "severity": "caution",
                    "count": 1,
                    "label_es": _caution_label_es("nested_archive"),
                    "label_en": _caution_label_en("nested_archive"),
                })

            leidos = len(data)
            total_read += leidos
            total_bytes += info.file_size
            ext = os.path.splitext(info.filename.lower())[1]

            if ext in MOD_EXTENSIONS:
                tipo = "binary" if ext in {".dll", ".exe", ".asi"} else "script"
            elif _is_text_like(data[:leidos]):
                tipo = "text"
            elif _has_pe_header(data[:leidos]):
                tipo = "binary"
            else:
                tipo = "other"
            total_types[tipo] = total_types.get(tipo, 0) + 1

            if leidos > max_entry_read:
                all_flags.append({
                    "code": "truncated_entry",
                    "severity": "caution",
                    "count": 1,
                    "label_es": f"Entrada truncada: {_safe_str(info.filename, 60)}",
                    "label_en": f"Entry truncated: {_safe_str(info.filename, 60)}",
                })
                data = data[:max_entry_read]
                leidos = len(data)

            _, entry_flags, entry_leidos = _scan_entry(data, info.filename)
            scanned_files += 1
            scanned_bytes += entry_leidos
            all_flags.extend(entry_flags)

    except Exception as exc:
        all_flags.append({
            "code": "scan_error",
            "severity": "caution",
            "count": 1,
            "label_es": f"Error durante el escaneo: {_safe_str(str(exc), 60)}",
            "label_en": f"Error during scan: {_safe_str(str(exc), 60)}",
        })

    try:
        zf.close()
    except Exception:
        pass

    # dedupe flags por código
    deduped: Dict[str, Dict[str, Any]] = {}
    for fl in all_flags:
        code = fl["code"]
        if code in deduped:
            deduped[code]["count"] += fl.get("count", 1)
        else:
            deduped[code] = dict(fl)

    flags = _sort_flags(list(deduped.values()))[:12]

    # determinar nivel
    level = "safe"
    if any(f["severity"] == "danger" for f in flags):
        level = "danger"
    elif any(f["severity"] == "caution" for f in flags):
        level = "caution"
    elif scanned_files == 0:
        level = "unknown"

    # si hay solo otros (no scripts/binarios) y sin flags -> safe
    if level == "safe" and total_types["script"] == 0 and total_types["binary"] == 0:
        level = "safe"

    report = _empty_report(level)
    report["flags"] = flags
    report["stats"] = {
        "files": len(infos),
        "bytes": total_bytes,
        "scanned_files": scanned_files,
        "scanned_bytes": scanned_bytes,
        "types": total_types,
    }
    report["truncated"] = truncated
    return report


def scan_bytes(data: bytes, filename: str = "") -> Dict[str, Any]:
    """Escanea bytes en memoria (simula un ZIP en memoria)."""
    import io
    if not data:
        return _empty_report("unknown") | {
            "flags": [{
                "code": "empty_input",
                "severity": "caution",
                "count": 1,
                "label_es": "Entrada vacia",
                "label_en": "Empty input",
            }],
            "summary_es": "Entrada vacia (sin datos).",
            "summary_en": "Empty input (no data).",
        }
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        # no es ZIP: escanear como un solo archivo acotado
        tipo = "text" if _is_text_like(data) else "binary"
        flags: List[Dict[str, Any]] = []
        if _has_pe_header(data):
            flags.append({
                "code": "pe_embedded",
                "severity": "danger",
                "count": 1,
                "label_es": "Cabecera PE detectada en datos no ZIP",
                "label_en": "PE header detected in non-ZIP data",
            })
        level = "danger" if flags else ("safe" if tipo == "text" else "caution")
        report = _empty_report(level)
        report["flags"] = flags
        report["stats"] = {
            "files": 1,
            "bytes": len(data),
            "scanned_files": 1,
            "scanned_bytes": min(len(data), MAX_ENTRY_READ),
            "types": {"text": 0, "script": 0, "binary": 0, "other": 0},
        }
        report["stats"]["types"][tipo] = 1
        report["truncated"] = len(data) > MAX_ENTRY_READ
        return report
    # escribir a temp y usar scan_zip (más simple y consistente)
    tmp_path = os.path.join(_tmp_dir(), "__modsafe_scan_" + _token())
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(data)
        return scan_zip(tmp_path)
    except Exception as exc:
        return _empty_report("unknown") | {
            "flags": [{
                "code": "temp_write_error",
                "severity": "caution",
                "count": 1,
                "label_es": f"No se pudo escribir temp: {_safe_str(str(exc), 60)}",
                "label_en": f"Could not write temp: {_safe_str(str(exc), 60)}",
            }],
            "summary_es": "No se pudo escribir el archivo temporal para escaneo.",
            "summary_en": "Could not write temp file for scan.",
        }
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass


def scan_path(path: str) -> Dict[str, Any]:
    """Punto de entrada unificado: .zip -> scan_zip; otro -> scan_bytes acotado."""
    if not path or not os.path.exists(path):
        return _empty_report("unknown") | {
            "flags": [{
                "code": "path_not_found",
                "severity": "caution",
                "count": 1,
                "label_es": "Ruta no encontrada",
                "label_en": "Path not found",
            }],
            "summary_es": "La ruta especificada no existe.",
            "summary_en": "The specified path does not exist.",
        }
    if path.lower().endswith(".zip"):
        return scan_zip(path)
    try:
        with open(path, "rb") as fh:
            data = fh.read(MAX_ENTRY_READ + 1)
    except Exception as exc:
        return _empty_report("unknown") | {
            "flags": [{
                "code": "file_read_error",
                "severity": "caution",
                "count": 1,
                "label_es": f"No se pudo leer el archivo: {_safe_str(str(exc), 60)}",
                "label_en": f"Could not read file: {_safe_str(str(exc), 60)}",
            }],
            "summary_es": "No se pudo leer el archivo para escaneo.",
            "summary_en": "Could not read file for scan.",
        }
    return scan_bytes(data, os.path.basename(path))


# --------------------------------------------------------------------------- helpers internos de temp


def _tmp_dir() -> str:
    import tempfile
    return tempfile.gettempdir()


def _token() -> str:
    import secrets
    return secrets.token_hex(8)
