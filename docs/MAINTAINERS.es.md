# 🛠️ Guía del mantenedor

🌐 [English](MAINTAINERS.md) · **Español**

Este repositorio es el canal público de **Bease** (documentación, manifiesto de actualizaciones y Releases). Los binarios grandes **no** se guardan en git: van como assets de GitHub Releases. La documentación es bilingüe: inglés (`*.md`, idioma principal) y español (`*.es.md`).

---

## 📤 Subir esta carpeta al repositorio (manual)

> Estas órdenes las ejecuta el mantenedor; el asistente no hace commits ni push.

```powershell
cd "<ruta-local-donde-copie-BEASE-AUTO>"
git init
git branch -M main
git add .
git commit -m "docs: descripción, créditos y documentación de Bease 0.3.7"
git remote add origin https://github.com/hgsx-frame/BEASE.git
git push -u origin main
```

El repo `hgsx-frame/BEASE` está vacío ahora mismo (`main` sin commits), así que el primer push crea la rama.

### 🕵️ Anonimato al publicar

Los archivos de este repositorio están limpiados de datos personales (sin rutas de usuario, sin correos, sin IPs reales, sin tokens y capturas con datos simulados saneados). Para no filtrar tu identidad al hacer commit:

```powershell
git config user.name "hgsx-frame"
git config user.email "<tu-id>+hgsx-frame@users.noreply.github.com"
```

- Usa el correo **noreply** de GitHub (o uno desechable) como `user.email`: el commit publica ese correo.
- Revisa que tu perfil de GitHub, Discord y Ko-fi no muestren tu nombre real, foto o datos personales si quieres mantener el anonimato.
- No subas logs, `settings.ini`, `prefs.json`, partidas ni capturas propias sin sanear.

### Metadatos recomendados del repo

- **Descripción:** `🧊 Bease — el launcher definitivo. Todo incluido, tú solo disfruta. Gratis para Windows: perfiles, mods, online, monitor y rendimiento. Un solo .exe sin firmar desde GitHub.`
- **Web:** https://github.com/hgsx-frame/BEASE/releases/latest
- **Topics:** `bease`, `game-launcher`, `vodka`, `launcher`, `windows`, `python`, `pywebview`, `menyoo`, `tequila`, `free`
- Activar **Releases** e **Issues**.

---

## 🧾 Manifiesto `version.json` (lo lee Bease)

URL configurada en la app (`update_config.json`):
`https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json`

Campos que usa `check_update()`:

| Campo | Uso |
|---|---|
| `version` | Última versión publicada. Bease avisa si es mayor que la instalada. |
| `notes` | Resumen que se muestra en Novedades. |
| `download_url` | URL de descarga de la actualización de Bease. |
| `changelog` | Lista de `{version, date, title, changes[]}`. |
| `vodka.version` / `vodka.notes` / `vodka.download_url` | Actualización de VODKA (ZIP con `vodka.exe`). |

> ⚠️ La app 0.3.7 solo sabe aplicar actualizaciones de Bease en **ZIP** que contengan `Bease.py` y `bease_server.py` (`apply_bease_update`). El `download_url` actual apunta a `archive/refs/heads/main.zip`, pensado para cuando el repo contenga el paquete de la app. Mientras este repo solo tenga documentación, **no subas la versión** de `version.json` hasta que exista un Release válido; cuando el `.exe` único esté listo, el backend se adaptará para descargar el `.exe` (ver [`BUILD_EXE.md`](BUILD_EXE.es.md)).

---

## 🚀 Checklist de release (cuando cambie la versión)

1. [ ] Build y pruebas en sandbox (integridad, hashes, E2E).
2. [ ] Crear Release en GitHub con etiqueta `vX.Y.Z`.
3. [ ] Adjuntar `Bease.exe` (sin firmar) y, si aplica, el payload de VODKA.
4. [ ] Calcular SHA-256 del `.exe` y ponerlo en las notas del Release.
5. [ ] Actualizar `version.json` (`version`, `notes`, `download_url`, `changelog`, `vodka`).
6. [ ] Actualizar `CHANGELOG.md` y la versión del README.
7. [ ] Probar `Novedades → Comprobar actualizaciones` desde la versión anterior.
8. [ ] Anunciar en Discord: https://discord.gg/uRyqwdjZH

---

## 🧭 Reglas del proyecto

- Bease es **gratis**; sin anuncios ni pagos.
- Nada de archivos del juego ni datos personales en el repo.
- Respetar las licencias: MIT para Bease; GPL-3.0-or-later para VODKA/Tequila y derivados (con fuentes disponibles); MIT para Menyoo Online.
- No firmar el `.exe` salvo decisión futura del mantenedor; si algún día se firma, documentar el certificado y actualizar README/BUILD_EXE.
- Datos personales de usuarios (tokens, `settings.ini`, partidas, logs) **nunca** al repositorio.
