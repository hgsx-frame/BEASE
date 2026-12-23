"""Deja entrar a los amigos en la sala: regla del firewall de Windows y puerto en el router (UPnP).

Solo biblioteca estandar. BEASE_NO_PORTMAP=1 desactiva las dos cosas.
"""

from __future__ import annotations

import ctypes
import hashlib
import http.client
import ipaddress
import os
import re
import select
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

_SERVICES = ("urn:schemas-upnp-org:service:WANIPConnection:1",
             "urn:schemas-upnp-org:service:WANIPConnection:2",
             "urn:schemas-upnp-org:service:WANPPPConnection:1")
_NO_WINDOW = 0x08000000
_mapping = None  # (control_url, service, port)
_LEASE_SECONDS = 86400  # si Bease muere sin cerrar, el router borra el puerto solo
# una respuesta rota del router no puede tumbar la creacion de la sala
_ERRORS = (OSError, ValueError, ET.ParseError, http.client.HTTPException)


def _disabled():
    return os.environ.get("BEASE_NO_PORTMAP") == "1"


# ------------------------------------------------------------------ firewall

def rule_name(exe):
    return "Bease sala " + hashlib.sha256(os.path.normcase(exe).encode("utf-8")).hexdigest()[:8]


def _rule_exists(name):
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", "name=" + name],
                           capture_output=True, timeout=8, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def firewall_command(exe):
    """Argumentos de cmd.exe: quita reglas de entrada previas del servidor (un bloqueo gana a
    cualquier permiso) y permite UDP solo para ese programa."""
    return ('/d /c netsh advfirewall firewall delete rule name=all dir=in program="{exe}" & '
            'netsh advfirewall firewall add rule name="{name}" dir=in action=allow program="{exe}" '
            'protocol=UDP profile=any enable=yes').format(exe=exe, name=rule_name(exe))


def ensure_firewall(exe):
    """"ok" si la regla esta puesta; "denied" si no se pudo (p. ej. se cancelo el aviso de Windows)."""
    if _disabled():
        return "skipped"
    name = rule_name(exe)
    if _rule_exists(name):
        return "ok"
    if '"' in exe or '%' in exe:  # entre comillas, & | < > ^ son literales
        return "denied"  # ruta que no se puede pasar a cmd con seguridad
    system = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    # "runas": Windows pide permiso de administrador solo para esta orden
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", os.path.join(system, "cmd.exe"),
                                             firewall_command(exe), system, 0)
    if rc <= 32:
        return "denied"
    for _ in range(20):
        if _rule_exists(name):
            return "ok"
        time.sleep(0.25)
    return "denied"


# ------------------------------------------------------------------ router (UPnP IGD)

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _open(req, timeout=3.0):
    # sin proxy: el router esta en la red local
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(req, timeout=timeout) as resp:
        return resp.read(262144)


def _lan_url(url, host):
    """Solo se habla por http con la direccion privada que contesto."""
    p = urllib.parse.urlsplit(url)
    try:
        private = ipaddress.ip_address(host).is_private
    except ValueError:
        return False
    return p.scheme == "http" and p.hostname == host and private


def _local_ips():
    """Direcciones IPv4 de este PC, primero la de la salida a internet."""
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # no envia nada: solo dice por donde saldria
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        ips += [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    return [ip for ip in dict.fromkeys(ips) if not ip.startswith(("127.", "169.254."))]


def _discover(timeout=2.5):
    """Pregunta por cada tarjeta de red: con una VPN (Radmin, etc.) Windows puede elegir la que no llega al router."""
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           "MX: 1\r\nST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n").encode("ascii")
    socks, order, found = [], {}, {}
    try:
        for ip in _local_ips() or [""]:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                if ip:
                    s.bind((ip, 0))
                    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
                s.sendto(msg, ("239.255.255.250", 1900))
                order[s] = len(socks)  # primero la tarjeta de la salida a internet
                socks.append(s)
            except OSError:
                s.close()
        end, resend = time.monotonic() + timeout, time.monotonic() + 0.7
        while socks and time.monotonic() < end:
            if resend and time.monotonic() >= resend:  # UDP se pierde, sobre todo por wifi
                resend = 0
                for s in socks:
                    try:
                        s.sendto(msg, ("239.255.255.250", 1900))
                    except OSError:
                        pass
            for s in select.select(socks, [], [], 0.2)[0]:
                try:
                    data, (host, _port) = s.recvfrom(4096)
                except OSError:
                    continue
                for line in data.decode("latin-1").split("\r\n"):
                    key, _, value = line.partition(":")
                    if key.strip().lower() == "location" and _lan_url(value.strip(), host):
                        if not found:
                            end = min(end, time.monotonic() + 0.5)  # margen para las demas tarjetas
                        found.setdefault((value.strip(), host), order[s])
    finally:
        for s in socks:
            s.close()
    replies = sorted(found, key=found.get)
    for location, host in replies if len(replies) > 1 else []:
        try:
            if _control_url(location, host)[0]:  # con varios aparatos, el que de verdad abre puertos
                return location, host
        except _ERRORS:
            pass
    return replies[0] if replies else (None, None)


def _control_url(location, host):
    root = ET.fromstring(_open(urllib.request.Request(location)))
    for svc in root.iter():
        if not svc.tag.endswith("}service"):
            continue
        f = {c.tag.rsplit("}", 1)[-1]: (c.text or "").strip() for c in svc}
        if f.get("serviceType") in _SERVICES and f.get("controlURL"):
            url = urllib.parse.urljoin(location, f["controlURL"])
            if _lan_url(url, host):
                return url, f["serviceType"]
    return None, None


def _soap(url, service, action, args):
    body = "".join("<{0}>{1}</{0}>".format(k, escape(str(v))) for k, v in args)
    env = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
           's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
           '<u:{a} xmlns:u="{s}">{b}</u:{a}></s:Body></s:Envelope>').format(a=action, s=service, b=body)
    req = urllib.request.Request(url, data=env.encode("utf-8"), method="POST", headers={
        "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": '"{}#{}"'.format(service, action)})
    return ET.fromstring(_open(req))


def _fault(exc):
    """(errorCode, errorDescription) de un rechazo SOAP, o ("", "")."""
    try:
        body = exc.read(4096).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return "", ""
    code = re.search(r"<errorCode>\s*(\d+)", body)
    text = re.search(r"<errorDescription>\s*([^<]{0,60})", body)
    return code.group(1) if code else "", text.group(1).strip() if text else ""


def _delete_own(url, service, port, local_ip):
    """Borra la regla de ese puerto solo si la puso Bease en este mismo PC (otro PC de casa puede tener sala)."""
    key = [("NewRemoteHost", ""), ("NewExternalPort", port), ("NewProtocol", "UDP")]
    try:
        entry = {el.tag.rsplit("}", 1)[-1]: (el.text or "").strip()
                 for el in _soap(url, service, "GetSpecificPortMappingEntry", key).iter()}
        if entry.get("NewPortMappingDescription") == "Bease" and entry.get("NewInternalClient") == local_ip:
            _soap(url, service, "DeletePortMapping", key)
            return True
    except _ERRORS:
        pass
    return False


def open_port(port):
    """Devuelve {"upnp": "ok"|"unavailable"|"refused"|"skipped", "external_ip": str}."""
    global _mapping
    out = {"upnp": "unavailable", "external_ip": "", "detail": ""}
    if _disabled():
        out["upnp"] = "skipped"
        return out
    close_port()
    try:
        location, host = _discover()
        if not location:
            out["detail"] = "el router no contesta a UPnP"
            return out
        url, service = _control_url(location, host)
        if not url:
            out["detail"] = "el router no ofrece abrir puertos"
            return out
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((host, 1900))
            local_ip = s.getsockname()[0]
    except _ERRORS as exc:
        out["detail"] = "error al hablar con el router: " + type(exc).__name__
        return out
    args = [
        ("NewRemoteHost", ""), ("NewExternalPort", port), ("NewProtocol", "UDP"),
        ("NewInternalPort", port), ("NewInternalClient", local_ip), ("NewEnabled", 1),
        ("NewPortMappingDescription", "Bease")]
    # hay routers que solo aceptan reglas sin caducidad
    leases, cleared = [_LEASE_SECONDS, 0], False
    while leases:
        _mapping = (url, service, port)  # antes de pedirlo: si la respuesta se pierde, se borra igual
        try:
            _soap(url, service, "AddPortMapping", args + [("NewLeaseDuration", leases[0])])
            break
        except urllib.error.HTTPError as exc:
            _mapping = None  # rechazado: no hay nada nuestro que borrar
            code, text = _fault(exc)
            out["detail"] = "el router rechaza abrir el puerto (%s %s)" % (code or exc.code, text)
            # 718: el puerto ya tiene regla, casi siempre una de Bease que quedo de otra sala
            if code == "718" and not cleared and _delete_own(url, service, port, local_ip):
                cleared = True
                continue
            leases.pop(0)
        except _ERRORS as exc:
            out["detail"] = "sin respuesta del router: " + type(exc).__name__
            close_port()
            break
    if _mapping is None:
        out["upnp"] = "refused"
        return out
    out["upnp"], out["detail"] = "ok", ""
    try:
        for el in _soap(url, service, "GetExternalIPAddress", []).iter():
            if el.tag.rsplit("}", 1)[-1] == "NewExternalIPAddress":
                out["external_ip"] = (el.text or "").strip()
    except _ERRORS:
        pass
    return out


def close_port():
    global _mapping
    current, _mapping = _mapping, None
    if current is None:
        return
    url, service, port = current
    try:
        _soap(url, service, "DeletePortMapping",
              [("NewRemoteHost", ""), ("NewExternalPort", port), ("NewProtocol", "UDP")])
    except _ERRORS:
        pass


def behind_cgnat(router_ip, public_ip):
    """True si la IP "publica" del router no es la que se ve desde internet."""
    try:
        r = ipaddress.ip_address(router_ip)
    except ValueError:
        return False
    if r.is_private or r in ipaddress.ip_network("100.64.0.0/10"):
        return True
    try:
        seen = ipaddress.ip_address(public_ip)
    except ValueError:
        return False
    return seen.version == 4 and not seen.is_private and seen != r
