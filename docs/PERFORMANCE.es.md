# 🖥️ Componentes y rendimiento verificado

🌐 [English](PERFORMANCE.md) · **Español**

Este documento recoge la verificación de rendimiento hecha con **componentes reales** (el equipo de desarrollo, 19/12/2026), usando el estimador propio de Bease y las mediciones registradas durante las pruebas de las rondas. No es un benchmark del juego: es la evidencia disponible y sus límites.

---

## 🧱 Equipo de verificación

| Componente | Detectado |
|---|---|
| 🪟 Sistema operativo | Microsoft Windows 11 Home, versión 10.0.26300 (x64) |
| 🧠 CPU | AMD Ryzen 7 5800X 8-Core Processor — 8 núcleos, 16 hilos, máx. 4,2 GHz, socket AM4 |
| 🎮 GPU | NVIDIA GeForce RTX 4060, 8 GB (8188 MiB según `nvidia-smi`), driver 621.47 (`32.0.16.2147`) |
| 🧮 RAM | 32 GB (2 módulos HP de 16 GB a 3200 MHz; 31,9 GB visibles) |
| 🖥️ Pantalla | 1920 × 1080 a 180 Hz |
| 💽 Almacenamiento | C: 1906,7 GB totales, 144,8 GB libres en el momento de la verificación |

**Detección de Bease (`hardware_report`):** GPU `NVIDIA GeForce RTX 4060`, 8,0 GB VRAM, `gpu_score = 100` (la RTX 4060 8 GB es la referencia 100 del estimador), CPU 8 núcleos / 16 hilos, RAM 31,9 GB.

---

## 📈 Estimación de Bease en este equipo

Salida real de `hardware_report()` (fps **presentados**, con el factor de Frame Generation de cada perfil y tope de 60 fps):

| Perfil | 1080p | 1440p | 4K |
|---|---:|---:|---:|
| 🏆 Series X (recomendado) | 59 fps (`base 19,8`) | 40 fps (`base 13,4`) | 25 fps (`base 8,3`) |
| 🎮 Series S (la usada) | 60 fps (`base 28,2`) | 58 fps (`base 19,2`) | 36 fps (`base 11,9`) |
| ⚡ Series X optimizado | 60 fps (`base 19,8`) | 54 fps (`base 13,4`) | 33 fps (`base 8,3`) |
| 💎 Series X ultra calidad | 8 fps (`base 7,5`) | 5 fps (`base 5,1`) | 3 fps (`base 3,2`) |
| 🚀 Ultra rendimiento | 60 fps (`base 28,2`) | 58 fps (`base 19,2`) | 36 fps (`base 11,9`) |
| 🧊 Series S de serie | 28 fps (`base 28,2`) | 19 fps (`base 19,2`) | 12 fps (`base 11,9`) |

**Cómo estima Bease** (código de `bease_server.py`):

- Cada perfil tiene unos fps base (Series X: 20; Series S: 30; Series X optimizado: 21 con FG 4x; etc.) y un factor de Frame Generation (3x o 4x), con tope de 60 fps presentados.
- Se multiplica por la puntuación relativa de GPU (RTX 4060 8 GB = 100), un factor de resolución (1080p 1,0 · 1440p 0,68 · 4K 0,42), un factor de VRAM (1,0 con 8 GB o más en la familia X; algo menos en 4–6 GB), un factor de CPU (0,97 con 8 núcleos) y uno de RAM (1,0 con 32 GB).
- El resultado es **orientativo**: depende también del juego, la zona, el streaming de texturas y los mods.

---

## 🎯 Rendimiento real observado (notas de sesión, 18/12/2026)

Mediciones reales con VODKA 0.7.7 + overlay Bease en este equipo (1920×1080, RTX 4060 8 GB):

| Configuración | fps base | fps presentados | VRAM / presupuesto | Margen / estado |
|---|---:|---:|---|---|
| Series X + DLSS Quality + FG 3x + Frame Warp (GI high, resto high/low) | ~30–33 | ~91–97 | ~6459 / 7xxx MB | ~500 MB de margen; «va muy fino» |
| GI ultra, zona con niebla/carga | ~17–21 | ~54 | 6467–6677 / 6990 MB | margen 111 MB; `over_target=146`; nivel 1 |
| GI ultra, zona sin carga | ~29 | — | 6543–6544 MB | margen ~413–427 MB; `over_target=0` |
| DLSS Balanced (1120×624 → 1920×1080) + RCAS 0.2 + FG 3x | ~21–22 (carga inicial) | ~63–66 (teórico) | 6299 / 6838 MB | margen 468 MB; `over_target=0`; nivel 0 (pendiente zona pesada de ciudad) |
| «Todo en ultra» (descartado) | ~7 | — | **10017 / 6998 MB** | nivel 4, paging a RAM; revertido con backup |

**Lectura rápida:**

- Con 8 GB de VRAM el margen real es de ~100–500 MB según zona y ajustes: conviene vigilar `card_mb/budget_mb`, `over_target_samples`, `level` y los fps en el Monitor de Bease.
- El perfil **Series X** es el estable recomendado; **Series S** es más ligero para GPUs modestas.
- **«Todo en ultra» no cabe** en 8 GB: sube la VRAM a ~10 GB, provoca paging y cae a ~7 fps base.
- La fluidez depende de la zona (ciudad/niebla pesan más) y de no abrir apps que consuman VRAM a la vez.

---

## 🌨️ Rendimiento de la interfaz (partículas y animaciones)

- **Partículas de Navidad (`snow.js` / `fx.js`)**: `FRAME_MS = 1000/60`, acumulador de tiempo con timestamps de `requestAnimationFrame`, `dt` limitado, un solo bucle por canvas, sprites pre-renderizados, DPR ≤ 1,25, pausa real con pestaña oculta, blur, `fx-paused`, `snow-off` y `prefers-reduced-motion`, limpieza de partículas y resize con debounce.
- **Medido en Edge headless con GPU a 1920×1080:** nieve **59,98 fps**, FX **59,98 fps** (máximo por segundo 61/61). En pausa: 0,00 fps. Con `prefers-reduced-motion`: nieve congelada y FX a ~60 fps.
- **Sin GPU (rasterizado software):** dos canvas 1080p caen a ~33 Hz; es una limitación del rasterizado por CPU, no del bucle de animación.
- **Tema y fade (próxima ronda):** transición suave de ~150–250 ms al cambiar modo/color, desactivada con `prefers-reduced-motion`.

---

## ✅ Pruebas y verificación (última ronda cerrada)

Ronda «siguientes-cambios» (10 puntos) cerrada el 19/12/2026:

| Suite | Resultado |
|---|---|
| E2E wai 4 (Edge headless + backend real en sandbox) | **560/560 PASS** (429 UI + 131 backend), 0 FAIL |
| Verificación independiente wai 2 — backend | **71/71 PASS** |
| Verificación independiente wai 2 — frontend (CDP/Edge, 9 modos) | **222/222 PASS** |
| Regresión online | **135/135 PASS** |
| Regresión mods webs | **110/110 PASS** |
| Red externa / errores de consola | 0 peticiones externas · 0 errores JS |
| Integridad de producto y datos reales | Hashes coincidentes; datos reales intactos |

- Todo se probó en **sandbox** (`%TEMP%`), con copias del producto y datos simulados; no se ejecutaron VODKA/juego reales ni se tocaron partidas.
- Limitaciones honestas: la invitación real por Discord con dos cuentas, el arranque real in-game y la firma del `.exe` quedan pendientes de prueba/acción del usuario o de la ronda de empaquetado.

---

## 📦 Tamaños medidos (19/12/2026)

| Elemento | Tamaño |
|---|---:|
| Carpeta `Bease\` completa sin comprimir | **874,6 MB** (917.130.908 bytes) |
| `vodka\` (payload, runtimes DLSS/FSR…) | 813,6 MB |
| `menyoo\` (Menyoo DX12 4.3.1) | 69,6 MB |
| `python\` embebido (incluye `Bease.exe` lanzador) | 23,0 MB |
| `vendor\` (pywebview, Bottle, pythonnet, cffi…) | 5,2 MB |
| `online\` (Menyoo Online) | 3,6 MB |
| `web\`, código y assets | ~1,5 MB |
| `Bease-v0.3.7.zip` (ZIP portable actual) | **150.972.060 bytes ≈ 151 MB** |
| Núcleo `Bease-v1.0.0.zip` (sin VODKA) | 12.951.579 bytes ≈ 13 MB |

**Estimación del `.exe` único sin firmar** (a confirmar en la ronda «bease-exe»):

- Solo núcleo: ~15–30 MB.
- Con VODKA completo dentro: ~300–450 MB comprimido aprox. (el payload de 875 MB incluye runtimes que comprimen de forma desigual; el ZIP actual de 151 MB no llevaba todos los packs actuales).
- Recomendación: onefile con **extracción única** a `%LOCALAPPDATA%\Bease\runtime` para que el arranque no descomprima cientos de MB en cada inicio. Ver [`BUILD_EXE.md`](BUILD_EXE.es.md).
