# 📦 Plan de empaquetado: un único `Bease.exe` sin firmar (GitHub)

🌐 [English](BUILD_EXE.md) · **Español**

> ⚠️ **Estado:** pendiente. Todavía **no** existe un `Bease.exe` único publicado en Releases. Este documento fija el modelo de distribución acordado y lo que hay que implementar y verificar en la ronda «bease-exe» antes de publicarlo. La versión actual (0.3.7) se distribuye como ZIP portable.

---

## 🎯 Objetivo

1. **Un solo archivo** `Bease.exe` para el usuario final.
2. **Sin firmar** (sin certificado de código): distribución gratuita, con aviso claro de SmartScreen.
3. **Descarga directa desde GitHub Releases** (`https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease.exe`).
4. **Actualización en 1 clic**: Bease comprueba `version.json` en GitHub y, si hay versión nueva, descarga el nuevo `Bease.exe`, lo aplica al cerrarse y se reabre solo — sin reinstalar nada.
5. Compatible con **todo el público real de Bease**: Windows 10/11 x64, WebView2, GPU DirectX 12 (NVIDIA RTX o AMD RX 6000+, 8 GB+ VRAM recomendado).

---

## 🧱 Qué debe llevar dentro

| Contenido | Tamaño sin comprimir | Notas |
|---|---:|---|
| Código Bease (`Bease.py`, `bease_server.py`, `bease_online.py`, `bease_modsweb.py`) | ~0,4 MB | Python 3.13 (solo stdlib) |
| `web/`, `assets/`, `tools/` | ~1,1 MB | interfaz y logo |
| `vendor/` | 5,2 MB | pywebview, Bottle, pythonnet, cffi… |
| `python/` runtime | 23,0 MB | o Python embebido dentro del onefile |
| `vodka/` payload + overlay + runtimes | 813,6 MB | VODKA 0.7.7, DLSS/FSR/MFG/Streamline/D3D12 |
| `menyoo/` | 69,6 MB | Menyoo DX12 4.3.1 instalable |
| `online/` | 3,6 MB | Menyoo Online 4.3.1 |
| **Total actual** | **≈ 875 MB** | sin comprimir (medido 19/12/2026) |

**Estimación del `.exe`:** núcleo ~15–30 MB; completo con VODKA ~300–450 MB (comprimido, a confirmar según qué packs entren y cómo compriman). Los runtimes de GPU y `menyoo-4.3.1-mods.zip` ya están comprimidos, así que no bajan proporcionalmente.

---

## 🛠️ Diseño recomendado

### 1) Empaquetado y primer arranque
- **Opción recomendada:** PyInstaller (o Nuitka) en modo **onefile** con extracción **única** a `%LOCALAPPDATA%\Bease\runtime\` (versión del payload en un marcador para saber cuándo re-extraer).
- En arranques siguientes se reutiliza lo extraído: inicio rápido y sin escribir cientos de MB en `%TEMP%` cada vez.
- **Sin administrador.** Todo vive en `%LOCALAPPDATA%\Bease\` (runtime, `prefs.json`, `config.json`, copias) y los datos de VODKA siguen donde estén.
- **No tocar** `settings.ini`, partidas ni mods al actualizar o reparar.
- Alternativa descartada por arranque lento: onefile que se autodescomprime entero en `%TEMP%` en cada inicio.

### 2) Proveedor de build
- Build en **sandbox** (sin tocar `Bease-v0.3.7.zip` ni la instalación real del usuario).
- Instalar PyInstaller en un entorno de build aislado (no se instala nada en el sistema del usuario sin permiso).
- Ejecutable con **icono propio** (`assets/bease.ico`) y metadatos de versión (FileDescription/ProductName/FileVersion).
- **Sin firma Authenticode** (`signtool` no se usa). No se incluye certificado.

### 3) Autoactualización desde GitHub (cambio necesario en el backend)
La app actual (`update_download` / `apply_bease_update`) solo acepta **ZIP** que contenga `Bease.py` y `bease_server.py`. Para el `.exe` único hay que añadir:

1. `version.json` en `main` con la versión nueva, notas, changelog y `download_url` apuntando al asset (además del bloque `vodka` si aplica).
2. `check_update()` sigue leyendo el manifiesto sin cambios.
3. Nuevo flujo para `.exe`:
   - Descargar el nuevo `Bease.exe` a `%TEMP%\Bease-update\` verificando tamaño y **SHA-256** publicado en el manifiesto.
   - Script auxiliar (`.cmd`/`.vbs` oculto) que espera a que termine el PID actual, sustituye el ejecutable por el nuevo (respaldo `Bease.exe.bak-<fecha>`), relanza y limpia.
   - Rollback automático si el reemplazo falla.
4. El flujo ZIP actual se conserva para compatibilidad con la versión 0.3.7 mientras conviva.
5. `version.json` de este repo se actualiza en cada release; **no** se suben binarios al repo (van a Releases).

### 4) Manejo de SmartScreen (sin firma)
- Publicar en el README y Release: «Bease es gratis y no está firmado; Windows puede avisar. Más información → Ejecutar de todas formas. Descarga solo de github.com/hgsx-frame/BEASE».
- Publicar SHA-256 del `.exe` en las notas del Release.
- No prometer que no habrá avisos: sin certificado, SmartScreen puede avisar según reputación.

---

## ✅ Verificación obligatoria antes de publicar (ronda «bease-exe»)

- [ ] El `.exe` arranca en Windows 11 x64 limpio (sandbox/VM) y en Windows 10 x64 si se dispone de entorno.
- [ ] Primer arranque: extrae a `%LOCALAPPDATA%\Bease\runtime` y abre la UI; segundo arranque: rápido, sin re-extraer.
- [ ] Tamaño real del `.exe`, tamaño extraído, tiempo de arranque en frío y en caliente, RAM en reposo.
- [ ] No pide administrador; no escribe fuera de `%LOCALAPPDATA%\Bease` y las rutas configuradas por el usuario.
- [ ] Autoactualización: manifiesto de prueba con versión superior → descarga, SHA-256, reemplazo al cerrar y reapertura; rollback probado.
- [ ] VODKA/juego lanzados desde el `.exe` (al menos con traza de `launch_game` y prueba real del usuario).
- [ ] Licencias: GPL-3.0-or-later de VODKA/Tequila con fuentes accesibles; MIT de Bease; avisos de terceros.
- [ ] Hash SHA-256 publicado en el Release y en `version.json`.
- [ ] Sin red externa no autorizada; sin telemetría.
- [ ] Probar que `Bease-v0.3.7.zip` y los datos reales del usuario quedan intactos durante el build.

---

## 📋 Publicación en GitHub (cuando exista el `.exe`)

1. Subir el contenido de esta carpeta a la rama `main`.
2. Crear Release con etiqueta `v0.3.8` (o la versión que corresponda) y adjuntar `Bease.exe` como asset.
3. Actualizar `version.json` (`version`, `notes`, `download_url`, `vodka` si cambia) y `CHANGELOG.md`.
4. Probar `Novedades → Comprobar actualizaciones` desde una instalación anterior.

El detalle operativo está en [`MAINTAINERS.md`](MAINTAINERS.es.md).
