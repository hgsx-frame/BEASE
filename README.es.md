# 🧊 Bease — El launcher definitivo

🌐 [English](README.md) · **Español**

> ⚡ **A mega machine of OC** — powered by OpenCode + DeepSeek V4.1 Flash + Klaude's wai engines.
>
> 🚀 **Todo incluido. Tú solo disfruta.**

![Versión](assets/badges/version-es.svg)
![Plataforma](assets/badges/platform-es.svg)
![Gratis](assets/badges/price-es.svg)
![Licencia](assets/badges/license-es.svg)
![Distribución](assets/badges/distribution-es.svg)

**Bease** es el launcher de escritorio **gratuito** para Windows 10/11 (x64) que lo tiene todo: lanza tu juego con perfiles listos, ajusta la imagen como quieras, gestiona mods y partidas guardadas, vigila el rendimiento en vivo, juega online con amigos y mantén copias de seguridad — todo desde un solo sitio, con interfaz propia en español y sin tocar archivos a mano. 🎮

> 🎁 **Es gratis y lo seguirá siendo.** No hay pagos, ni anuncios, ni funciones de pago. Si te sirve, puedes dejar una propina opcional en [Ko-fi](https://ko-fi.com/S2P42COIXY).

---

## 📥 Descarga e instalación

**Modelo de distribución:** un **único `Bease.exe` sin firmar** que se descarga directamente de **GitHub Releases** y se actualiza solo desde GitHub.

- 🔗 **Releases:** https://github.com/hgsx-frame/BEASE/releases/latest
- 📦 **Ejecutable previsto:** `Bease.exe` → https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease.exe
- 🧾 **Manifiesto de actualizaciones:** https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json (lo lee Bease desde `update_config.json`).

### ⚠️ Estado actual del empaquetado (honesto)

| | Estado |
|---|---|
| 🧊 **v0.3.7** | Disponible como **ZIP portable** (incluye `python\` embebido y `Abrir Bease.cmd`). Último ZIP generado: `Bease-v0.3.7.zip` (≈151 MB). |
| ⏳ **`.exe` único sin firmar** | **En preparación** (ronda «bease-exe»). Todavía no está subido a Releases; este repositorio ya guarda el manifiesto y la documentación para esa publicación. |
| 🚀 **Autoactualización desde el `.exe`** | La app actual se actualiza desde ZIP (comprueba que contenga `Bease.py`). Cuando salga el `.exe` único, el actualizador descargará el nuevo `Bease.exe` de GitHub Releases y lo aplicará al cerrar Bease. |

> 📂 **Qué hay ahora mismo en este repositorio:** la documentación (EN/ES), el manifiesto de actualizaciones, el **código fuente** propio de Bease (MIT) y los archivos pequeños de fuentes/licencias de los componentes de terceros incluidos. Los payloads pesados — binarios y runtimes de VODKA 0.7.7 (~813 MB), Menyoo (~70 MB), Python embebido, librerías de `vendor\`, `Bease-v0.3.7.zip` (~151 MB) y el futuro `Bease.exe` — **no se guardan en git** (GitHub rechaza archivos de más de 100 MB); se distribuyen mediante **GitHub Releases**.

### 🛡️ Al abrir el `.exe` sin firmar

El ejecutable **no está firmado** con un certificado de código (no hay certificado comercial; el proyecto es gratuito). Por eso Windows SmartScreen puede mostrar un aviso la primera vez:

1. Pulsa **«Más información»**.
2. Pulsa **«Ejecutar de todas formas»**.
3. Comprueba que lo has descargado de `github.com/hgsx-frame/BEASE` (Releases oficiales).

La firma de código solo acredita al editor; **no** garantiza que no haya malware. Descarga siempre desde el repositorio oficial y, si quieres, compara el SHA-256 que se publica en cada Release.

### 🖱️ Cómo abrir la versión actual (ZIP 0.3.7)

1. Descomprime **todo** el ZIP en una carpeta (no lo ejecutes desde dentro del ZIP).
2. Doble clic en **`Abrir Bease.cmd`**.
3. No hace falta instalar Python: el paquete incluye su propio Python embebido y se abre como `Bease.exe` (sin consola visible).

### 🖥️ Requisitos

- **Sistema:** Windows 10 u 11 de 64 bits (x64). Windows 7/8/8.1 y 32 bits no son compatibles.
- **Interfaz:** WebView2 (viene con Windows 11 y Windows 10 actualizado); si no está, Bease abre con Edge o Chrome en modo app.
- **GPU:** DirectX 12 con mesh shaders; VODKA pide como mínimo **NVIDIA RTX o AMD Radeon RX 6000+ (RDNA 2+)** con **8 GB o más de VRAM** (NVIDIA RTX es la configuración probada).
- **RAM:** 16 GB mínimo recomendable; 32 GB es lo ideal.
- **Disco:** espacio para Bease (≈875 MB sin comprimir con todo el payload de VODKA) + el juego + partidas y mods.
- **Permisos:** no necesita administrador.
- **Juego:** Bease **no incluye** archivos del juego; usa tu propia copia.

---

## 🖼️ Capturas

Capturas de la interfaz **0.3.7** tomadas en pruebas sandbox (datos simulados, sin datos personales).

| ☀️ Claro | 🌙 Oscuro |
|---|---|
| ![Inicio en tema Claro](docs/screenshots/home_claro.png) | ![Inicio en tema Oscuro](docs/screenshots/home_oscuro.png) |
| 🍬 Rosa chicle | 🍏 Verde lima |
| ![Inicio en tema Rosa chicle](docs/screenshots/home_rosa.png) | ![Inicio en tema Verde lima](docs/screenshots/home_verde.png) |

![Monitor](docs/screenshots/monitor_verde.png)

![Partículas de Navidad a 1080p](docs/screenshots/navidad_1080p.png)

> 🎨 Los colores rosa y verde están en evolución: la próxima ronda «Tequila→Bease» estrena un modelo de apariencia de **2 modos (Claro / Oscuro) × 3 colores de interfaz** con rosa claro **`#f26bd0`**, verde lima **`#83ff1f`** y azul predeterminado, iconos nuevos por color y modo, animación fade al cambiar de tema y ventana fija.

### ☕ Portada de Ko-fi

| 🇪🇸 Español | 🇬🇧 English |
|---|---|
| ![Portada de Ko-fi (español)](assets/kofi-cover.png) | ![Ko-fi cover (English)](assets/kofi-cover-en.png) |

> 🎨 Ambas portadas están en `assets/` a 1200×630 (tamaño escritorio de Ko-fi) y @2x (2400×1260): `kofi-cover.png`, `kofi-cover@2x.png`, `kofi-cover-en.png` y `kofi-cover-en@2x.png`.

---

## ✨ Qué hace Bease

### 🏠 Inicio
- Lanza **VODKA** en perfil **Series X** o **Series S**, lo detiene y muestra estado en vivo: fps base, fps presentados, VRAM, margen, reflejos de agua, DLSS y perfil activo.
- Tarjeta **«Tu PC y rendimiento estimado»**: detecta GPU, VRAM, CPU, RAM y pantalla, y estima fps por perfil en 1080p, 1440p y 4K.
- Perfiles recomendados listos para aplicar con un clic (con copia de seguridad de `settings.ini`): Series X, Series S, Series X optimizado, Series X ultra calidad, Ultra rendimiento, Series S de serie.
- Lanzamiento **Online** con Menyoo DX12 (obligatorio para jugar online) y botón de **detener juego**.

### 🌐 Online (Menyoo)
- Crea o únete a salas, comparte código de sala, pega tu código de amigos y juega con Menyoo DX12.
- **Cuenta de Discord obligatoria** para jugar online; inicio de sesión con OAuth de Discord.
- **Menyoo DX12 4.3.1** instalable desde Bease en la carpeta `mods` (Instalar / Reinstalar); bloqueo claro si falta o si VODKA está abierto.
- Relés y servidores oficiales de Menyoo; nada de hosts externos raros.

### 👥 Amigos
- Amigos propios de Bease (`bease1.…`): identidad, lista de amigos, solicitudes y salas privadas P2P.
- **Invitar amigos**: la app envía la invitación por Discord (`ACTIVITY_INVITE_USER`) y, si no se puede, copia el código de sala para pasarlo a mano.
- Tarjeta «Invitar amigos» dentro de la sala cuando eres el host.

### 🧩 Mods
- Lista los plugins `.asi` / `.dll` y las carpetas de la carpeta `mods` de VODKA: activar/desactivar (renombra a `.disabled`), borrar con copia ZIP automática.
- **Instalar mods directos**: ZIP, un archivo suelto (`.asi`, `.dll`, `.ini`…) o una **carpeta** completa (con subcarpetas) — sin tener que comprimir nada.
- **Explorar mods webs**: catálogo de **ViceMods** (`vicemods.net`) y **PortWatch** (`portwatch-vi.xyz`). Si un host de descarga no está permitido, solo se muestra enlace o vista previa (no se descarga).
- Todo bloqueado mientras VODKA está abierto, para no romper nada.

### ⚙️ Ajustes
- Editor visual de `settings.ini` con validación, aviso de claves desconocidas o valores raros y **copia de seguridad automática**.
- **Exportar configuración**: genera un ZIP atómico con `settings.ini`, `prefs.json`, `config.json` y `manifest.json` (sin tokens, sin logs, sin secretos).
- **Migrar configuración** desde **VODKA** o **MioLauncherVI**: detección automática de fuentes y perfiles, o elección manual de carpeta; vista previa de cambios, aplicar solo claves válidas con backup previo e idempotencia.
- Rutas del juego, VODKA y partidas configurables; **Asistente de configuración** reabrible en cualquier momento.

### 🎛️ Config libre
- Los **126 ajustes** del menú F10 de VODKA con buscador y filtros (Todos, Menú F10, Sin probar, Modificados).
- Editor de texto completo de `settings.ini` con validación y backups.

### 📊 Monitor
- Gráfica de fps, VRAM frente a presupuesto, margen, nivel de presión, DLSS, reflejos de agua y errores.
- **Avisos y errores clave** clasificados (VRAM, DLSS/Streamline, pipeline GPU, shaders, tirones, crashes, stalls, mandos…).
- **Solucionador de problemas**: acciones directas a Ajustes, Config libre, Copias, Mods o exportar logs según el diagnóstico.

### 💾 Copias
- Historial de backups de `settings.ini` con restauración en un clic.
- **Partidas guardadas**: exportar a ZIP, importar con copia automática de las partidas actuales y abrir la carpeta.

### 📰 Novedades
- Comprobación de actualizaciones de **Bease** y de **VODKA** desde el manifiesto de GitHub.
- Historial de cambios integrado y **VODKA incluido**: instalar o reparar VODKA 0.7.7 con overlay Bease, runtimes y lanzadores Series X / Series S desde Bease.

### 🎨 Ambiente y experiencia
- Temas: **Claro** y **Oscuro** (pizarra con relieve y bloom), más **Rosa chicle** y **Verde lima** en la ronda actual.
- Paquetes de fuentes (**Snow, Moderna, Clásica, Mono**) y de sonido (**Snow, Cristal, Retro 8-bit**), volumen y prueba de sonido.
- **Nieve** y **modo navideño** (guirnalda, bolas, gorro, árbol, regalos, estrella fugaz) con partículas a **60 fps** y pausa automática al ocultar/desenfocar la ventana o con `prefers-reduced-motion`.
- Intro animada, confeti de lanzamiento, botones 3D, menús desplegables propios con teclado y sonido.

### 🧩 Extras
- **Sugerencias**: botón en el pie, junto a «Cerrar app», que abre el Discord del proyecto → https://discord.gg/uRyqwdjZH
- **Enviar propina**: botón directo a Ko-fi (opcional) → https://ko-fi.com/S2P42COIXY
- **Exportar logs** a un ZIP en `Documentos\Bease exportaciones` (logs, settings, lanzadores, preferencias, resumen del sistema).
- **Pregunta opcional** en el 4.º/5.º arranque («¿Te está gustando Bease?») con voto anónimo: solo suma 1 a un contador, no envía datos personales.
- Todo el overlay de VODKA mantiene sus **2 temas (blanco / negro) con letras y acentos azules**, sin naranja; el multicolor solo aparece en la depuración de VRAM (F9).

---

## 🧠 Motor y arquitectura

```text
┌──────────────────────────────────────────────────────────────┐
│                        Bease (Windows)                       │
│  ┌────────────────────────┐      ┌────────────────────────┐  │
│  │  Interfaz web propia   │◄────►│  Backend local Python  │  │
│  │  HTML + CSS + JS       │ HTTP │  bease_server.py       │  │
│  │  WebView2 (pywebview)  │      │  + bease_online.py     │  │
│  │  o Edge/Chrome modo app│      │  + bease_modsweb.py    │  │
│  └────────────────────────┘      └───────────┬────────────┘  │
│                                              │               │
│              ┌───────────────────────────────┼───────────┐   │
│              ▼               ▼               ▼           ▼   │
│        VODKA 0.7.7      Menyoo DX12     Menyoo Online   Datos │
│        (payload +      4.3.1 (mods)     4.3.1 (salas)  locales│
│         overlay)                                       (%LOCALAPPDATA%\Bease)│
└──────────────────────────────────────────────────────────────┘
```

- **Bease (app):** backend local en **Python 3.13 (solo stdlib)** con servidor HTTP propio; frontend en **HTML + CSS + JS** sin frameworks ni CDN; ventana con **pywebview / WebView2** (fallback Edge/Chrome en modo app). Datos de usuario en `%LOCALAPPDATA%\Bease` (preferencias, config, copias), sin tocar `vodka.exe`.
- **VODKA 0.7.7 (motor actual):** capa de compatibilidad D3D12; Bease incluye el payload con runtimes (DLSS, FSR, MFG, Streamline, D3D12…) y un `vodka.exe` recompilado con overlay Bease (build 10: dos temas blanco/negro, letras y acentos azules, cero naranja). Licencia **GPL-3.0-or-later**; archivos modificados y fuentes en `vodka\fuente` y `vodka\LICENSE` dentro del paquete.
- **Tequila v0.4.1 → Bease (en curso):** adopción del motor **Tequila v0.4.1** (runtime D3D12 + launcher propio, GPL-3.0-or-later) renombrado y rediseñado como Bease, conservando todo lo de Bease. Incluye:
  - 🎨 Nuevo modelo de apariencia: **modo** Claro / Oscuro × **color de interfaz** Rosa (`#f26bd0`) / Verde (`#83ff1f`) / Azul (predeterminado).
  - 🧩 **Iconos nuevos** por color y modo (SVG locales, mismo lenguaje visual).
  - 🎞️ **Animación fade** (~150–250 ms) al cambiar tema, respetando `prefers-reduced-motion`.
  - 🧙 **Asistente** con la opción seleccionada claramente marcada (color más fuerte, estado persistente y accesible).
  - 🪟 **Ventana fija**: sin maximizar, sin estirar y sin pantalla completa.
  - 🌨️ Partículas de Navidad a **60 fps** (≈16,67 ms) con pausas limpias.
- **Menyoo DX12 4.3.1:** mod de Menyoo para DX12, instalable desde Bease en `mods`; obligatorio para el modo Online.
- **Menyoo Online 4.3.1:** servidor dedicado y navegador de salas (SQLite + Lua 5.4); componente `menyoo-server.exe` incluido para el online.
- **Privacidad:** Bease solo usa la red para actualizaciones (GitHub), Discord (login/invitaciones), relés Menyoo y catálogos de mods webs autorizados. Sin telemetría ni rastreadores. Nada de tokens en logs ni en exportaciones.

---

## 🖥️ Componentes y rendimiento verificado

Verificado en el equipo de desarrollo con el **estimador real de Bease** (`hardware_report`) y con las mediciones registradas en las pruebas de las rondas. Detalle completo en [`docs/PERFORMANCE.es.md`](docs/PERFORMANCE.es.md).

### 🧱 Componentes detectados (equipo de verificación)

| Componente | Detectado |
|---|---|
| 🪟 Sistema | Windows 11 Home, build 26300 (x64) |
| 🧠 CPU | AMD Ryzen 7 5800X — 8 núcleos / 16 hilos (máx. 4,2 GHz) |
| 🎮 GPU | NVIDIA GeForce RTX 4060 — 8 GB VRAM (8188 MiB), driver 621.47 (`32.0.16.2147`), puntuación GPU Bease: **100** (referencia) |
| 🧮 RAM | 32 GB (2 × 16 GB HP a 3200 MHz; 31,9 GB visibles) |
| 🖥️ Pantalla | 1920 × 1080 a 180 Hz |
| 💽 Disco | C: 1906,7 GB totales (144,8 GB libres en la verificación) |

### 📈 Estimación de Bease en este equipo (fps presentados, tope 60)

| Perfil | 1080p | 1440p | 4K |
|---|---:|---:|---:|
| 🏆 Series X (recomendado) | 59 | 40 | 25 |
| 🎮 Series S (la usada) | 60 | 58 | 36 |
| ⚡ Series X optimizado | 60 | 54 | 33 |
| 💎 Series X ultra calidad | 8 | 5 | 3 |
| 🚀 Ultra rendimiento | 60 | 58 | 36 |
| 🧊 Series S de serie | 28 | 19 | 12 |

> 📝 Estimación orientativa de Bease según GPU, VRAM, CPU y RAM (fps base × factor de Frame Generation, tope 60). No es un benchmark del juego.

### 🎯 Rendimiento real observado (RTX 4060 8 GB, 1080p)

- **Series X + DLSS Quality + FG 3x + Frame Warp (GI high):** ~30–33 fps base, **~91–97 fps presentados**, VRAM ≈ 6459/7xxx MB, margen ~500 MB.
- **GI ultra (estado ajustado):** en zona con niebla ~17–21 fps base (~54 presentados), VRAM 6467–6677/6990 MB, margen 111 MB; en zona sin carga ~29 fps base con margen ~413–427 MB.
- **DLSS Balanced (1120×624 → 1920×1080) + RCAS 0.2, FG 3x:** carga inicial ~21–22 fps base, VRAM 6299/6838 MB, margen 468 MB, 0 muestras sobre presupuesto (pendiente de confirmar en la zona más pesada de ciudad).
- **«Todo en ultra»:** descartado — subió la VRAM a 10017/6998 MB, presión nivel 4 y ~7 fps base; se revirtió con backup.
- **Partículas de Navidad (UI):** ~60 fps medidas con GPU en Edge headless a 1080p (**59,98 fps** nieve y **59,98 fps** FX); con rasterizado software caen a ~33 Hz (limitación del entorno sin GPU).
- **Pruebas de la última ronda (0.3.7 + siguientes-cambios):** E2E **560/560 PASS** (429 UI + 131 backend); verificación independiente **71/71 backend + 222/222 frontend**; regresiones **135/135 online** y **110/110 mods webs**; 0 errores de consola, 0 red externa no autorizada.

---

## 🗺️ Hoja de ruta

- ✅ **v0.3.7** — VODKA incluido con overlay Bease, Mods, asistente, tema oscuro, rendimiento estimado, perfiles Series X/S, partidas, Copias.
- ✅ **Online y Amigos** — Menyoo Online, cuentas Discord, salas, amigos Bease (`bease1.…`), invitaciones, Menyoo DX12 instalable, mods webs, Ko-fi.
- ✅ **Ronda «siguientes-cambios»** — pasos del lanzador sin verde/naranja, temas rosa/verde, partículas 60 fps, Monitor con avisos y solucionador, botón Sugerencias, instalar mods archivo/carpeta/ZIP, exportar y migrar configuración, invitar amigos.
- 🔄 **En curso — «Tequila→Bease»** — adoptar Tequila v0.4.1 y rediseñarlo como Bease: modo Claro/Oscuro × color Rosa `#f26bd0` / Verde `#83ff1f` / Azul, iconos nuevos por color y modo, fade al cambiar tema, selección visible en el asistente, ventana fija no redimensionable.
- ⏳ **Siguiente — «bease-exe»** — empaquetado en **un único `.exe` sin firmar** descargado de GitHub Releases, con extracción única y autoactualización del propio `.exe` desde GitHub. Ver [`docs/BUILD_EXE.es.md`](docs/BUILD_EXE.es.md).
- 🧪 **Pendiente de prueba real del usuario** — invitación real por Discord con dos cuentas; arranque real de VODKA/juego/Menyoo in-game; firma de código (no prevista: distribución sin firmar).

---

## 📁 Estructura del repositorio

```text
BEASE AUTO/ (raíz del repositorio)
├─ README.md / README.es.md                 ← descripción mega (inglés / español)
├─ CHANGELOG.md / CHANGELOG.es.md           ← historial de versiones (0.1.0 → 0.3.7 + en desarrollo)
├─ CREDITS.md / CREDITS.es.md               ← créditos completos y licencias de terceros
├─ LICENSE                                  ← licencia MIT de Bease (con aviso de terceros)
├─ SECURITY.md / SECURITY.es.md             ← cómo reportar problemas de seguridad
├─ CONTRIBUTING.md / CONTRIBUTING.es.md     ← cómo colaborar
├─ Bease.py                                 ← punto de entrada de escritorio (ventana + servidor local)
├─ bease_server.py                          ← backend: ajustes, monitor, mods, copias, asistente, actualizaciones
├─ bease_online.py                          ← Menyoo Online + Discord + amigos Bease
├─ bease_modsweb.py                         ← catálogos externos de mods (ViceMods, PortWatch)
├─ web/                                     ← interfaz del launcher: index.html, app.js, style.css, snow.js, fx.js (offline)
├─ tools/make_icon.py                       ← utilidad para generar el icono
├─ f10_catalog.json                         ← metadatos del catálogo de ajustes F10 (VODKA 0.7.7)
├─ changelog.json, VERSION, update_config.json, Abrir Bease.cmd, LEEME.txt
├─ online/                                  ← docs, licencia MIT y recursos Lua de ejemplo de Menyoo Online 4.3.1 (binario del servidor en Releases)
├─ vodka/                                   ← LICENSE de VODKA 0.7.7, licencias, script de runtimes y fuentes modificadas del overlay (vodka/fuente/); binarios en Releases
├─ menyoo/manifest.json                     ← manifiesto de Menyoo DX12 4.3.1 (payload en Releases)
├─ version.json                             ← manifiesto de actualizaciones que lee Bease
├─ .gitignore / .gitattributes
├─ assets/                                  ← logo e icono (PNG 256×256, ICO), insignias locales + portadas Ko-fi (ES/EN, 1x/@2x)
├─ docs/
│  ├─ PERFORMANCE.md / PERFORMANCE.es.md    ← componentes, estimaciones y rendimiento medido
│  ├─ BUILD_EXE.md / BUILD_EXE.es.md        ← plan del .exe único sin firmar y autoactualización
│  ├─ FAQ.md / FAQ.es.md                    ← preguntas frecuentes
│  ├─ MAINTAINERS.md / MAINTAINERS.es.md    ← cómo publicar releases y mantener el manifiesto
│  └─ screenshots/                          ← capturas de la interfaz (sandbox)
└─ .github/                                 ← plantillas de issues
```

> 🌐 Toda la documentación está en **inglés** (`NOMBRE.md`, idioma principal en GitHub) y **español** (`NOMBRE.es.md`). El README principal de GitHub es [`README.md`](README.md) (inglés); la versión en español es este archivo.
>
> 📦 Los binarios de terceros, el ZIP portable y el futuro `.exe` único van como assets de **Releases**, no dentro de git.

---

## 🤝 Créditos

Bease no sería posible sin el trabajo de mucha gente. Lista completa y licencias en [`CREDITS.es.md`](CREDITS.es.md).

- 🧊 **Bease** — idea, producto y mantenimiento: **hgsx-frame**. Desarrollo asistido y orquestado por **Klaude** (jefe **Xai** + 4 motores **wai**), construido con **OpenCode** y **DeepSeek V4.1 Flash**.
- 🍾 **VODKA 0.7.7** — por **skuza** ([skuza-oss/vodka](https://github.com/skuza-oss/vodka), fork de [larpcity/larp](https://github.com/larpcity/larp)), GPL-3.0-or-later. Overlay Bease recompilado por el proyecto Bease; fuentes modificadas y licencia en el paquete (`vodka/fuente`, `vodka/LICENSE`). Comunidad: [Fluxer](https://fluxer.gg/KWtkSeP9) · [Ko-fi](https://ko-fi.com/skuza).
- 🌵 **Tequila v0.4.1** — por **recompdev** y **Xmarc**, GPL-3.0-or-later, sobre VODKA (`skuza-oss/vodka`), con mejoras de **larp-more-better (LMB)**, **Whiskey** (nerofrizzy), **D3D12MA** (AMD, MIT), **VI-Ultrawide** (outcome), **LarpCity**, **deebsy**, **SASKOMANDO**, **wh0am-i**, **lobomfz**, **@ddxsuperman**, **tomk134** y testers de la comunidad. Comunidad: [Fluxer](https://fluxer.gg/bRXXJq3X) · [Buy Me a Coffee](https://buymeacoffee.com/recompdev).
- 🎮 **Menyoo DX12 4.3.1** y **Menyoo Online 4.3.1** — Menyoo original de la comunidad (MAFINS); Menyoo Online © 2026 **joeplenty**, MIT. Discord de Menyoo Online: https://discord.gg/P5yrCNCDFT.
- 🐍 **Python 3.13** (PSF), **pywebview 6.2.1**, **Bottle 0.13.5**, **pythonnet 3.2.1**, **cffi 2.1.1**, **WebView2 / Microsoft Edge**, y runtimes de terceros (DLSS/Streamline/Reflex de NVIDIA, FSR/FidelityFX de AMD, XeSS de Intel, SDL3, MFG-Unlocker de dashdogy) bajo sus propias licencias.
- 💬 **Comunidad** — a todos los que prueban, reportan y comparten mods y ajustes.

---

## ⚖️ Licencia y avisos

- **Código y documentación propios de Bease:** licencia **MIT** (ver [`LICENSE`](LICENSE)). **Gratis**, sin pagos ni anuncios.
- **Componentes de terceros:** conservan sus licencias originales. **VODKA** y **Tequila** son **GPL-3.0-or-later**; **Menyoo Online** es **MIT**; las librerías y runtimes tienen sus propias licencias (ver [`CREDITS.es.md`](CREDITS.es.md)). Cuando Bease distribuye binarios modificados de VODKA/Tequila, publica junto a ellos su licencia y el acceso al código fuente correspondiente.
- **Sin archivos del juego:** este repositorio y los paquetes de Bease **no contienen** archivos, código, assets, partidas ni SDK propietarios del juego. Necesitas tu propia copia del juego.
- **Marcas:** Bease no está afiliado a los desarrolladores ni editores del juego, NVIDIA, AMD, Intel ni Microsoft. Todas las marcas pertenecen a sus dueños.
- **Uso:** bajo tu responsabilidad. Respeta las leyes y los términos que te apliquen.

---

## 💬 Comunidad y soporte

- 💡 **Sugerencias y avisos:** https://discord.gg/uRyqwdjZH
- 🐞 **Bugs:** abre un *issue* en https://github.com/hgsx-frame/BEASE/issues
- ☕ **Propina opcional (Ko-fi):** https://ko-fi.com/S2P42COIXY
- 🔐 **Seguridad:** ver [`SECURITY.es.md`](SECURITY.es.md)

Hecho con ❄️, mucho café y una mega máquina de OC. ⚡
