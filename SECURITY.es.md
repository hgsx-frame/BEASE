# 🔐 Seguridad

🌐 [English](SECURITY.md) · **Español**

## Versiones soportadas

| Versión | Soporte |
|---|---|
| 0.3.7 (actual, ZIP portable) | ✅ |
| Anteriores (0.1.x, 0.2.0, 1.0.0) | ❌ sustituidas |

## 📣 Cómo reportar un problema de seguridad

- Usa **GitHub Security Advisories** (reporte privado) en https://github.com/hgsx-frame/BEASE/security/advisories/new.
- Si no puedes, avisa en el Discord del proyecto: https://discord.gg/uRyqwdjZH (sin publicar detalles explotables en canales públicos).
- Incluye: versión de Bease, pasos para reproducir, impacto y evidencia (logs/capturas sin tokens ni datos personales).

No publiques vulnerabilidades abiertas hasta que se haya corregido.

## 🛡️ Modelo de seguridad y notas honestas

- **Bease es gratis y no está firmado:** el `.exe` único (cuando se publique) y los binarios del ZIP no llevan firma Authenticode. Windows SmartScreen puede avisar. Descarga siempre desde https://github.com/hgsx-frame/BEASE/releases y compara el SHA-256 publicado en cada Release.
- **Red:** Bease solo debe contactar con GitHub (actualizaciones), Discord (login/invitaciones), relés Menyoo y catálogos de mods webs autorizados (ViceMods, PortWatch). Cualquier otra conexión externa es un bug.
- **Secretos:** Bease no incluye tokens, contraseñas ni claves. Las exportaciones de configuración/logs no deben contener `online_settings.json`, tokens ni identidades de amigos.
- **Datos locales:** preferencias y copias en `%LOCALAPPDATA%\Bease`. El repo nunca debe contener `settings.ini`, `prefs.json`, partidas, logs ni identidades reales.
- **Alcance:** vulnerabilidades en VODKA, Tequila o Menyoo deben reportarse también a sus proyectos de origen (ver [`CREDITS.md`](CREDITS.es.md)).
