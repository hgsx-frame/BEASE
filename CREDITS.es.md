# 🤝 Créditos y agradecimientos — Bease

🌐 [English](CREDITS.md) · **Español**

Bease es **gratis**. Existe gracias al trabajo de su autor, de la comunidad y de los proyectos open source sobre los que se apoya. Si algún crédito falta o es incorrecto, abre un issue o avísanos en el Discord: lo corregimos.

---

## 🧊 Bease

- **Idea, producto y mantenimiento:** hgsx-frame — https://github.com/hgsx-frame
- **Desarrollo asistido y orquestado:** **Klaude** — jefe **Xai** + 4 motores **wai** (backend, verificación, frontend, E2E), construido con **OpenCode** y **DeepSeek V4.1 Flash**.
- **Diseño de la interfaz, pruebas y documentación:** proyecto Bease (rondas de trabajo en sandbox con verificación independiente).
- **Repositorio:** https://github.com/hgsx-frame/BEASE
- **Sugerencias (Discord):** https://discord.gg/uRyqwdjZH
- **Propina opcional (Ko-fi):** https://ko-fi.com/S2P42COIXY

---

## 🍾 VODKA 0.7.7 — motor actual incluido en Bease

- **Autor:** **skuza** — https://github.com/skuza-oss/vodka
- **Origen:** fork de alto rendimiento de **larp** (`larpcity/larp`, capa de compatibilidad Xbox Series) — https://github.com/larpcity/larp
- **Licencia:** **GPL-3.0-or-later**
- **Comunidad:** Fluxer https://fluxer.gg/KWtkSeP9 · Ko-fi https://ko-fi.com/skuza
- **Cambios de Bease en VODKA:** overlay recompilado (build 10) con exactamente dos temas (blanco y negro), letras y acentos azules, sin naranja; panel F9 de VRAM multicolor solo en depuración. Los archivos fuente modificados y su licencia viajan en el paquete (`vodka\fuente`, `vodka\LICENSE`).
- **Créditos upstream de VODKA:** proyecto `larpcity/larp` y sus colaboradores; **OceanDrive** (SpaYco y colaboradores, GPL-3.0) por compilación asíncrona de PSOs, diagnóstico de stalls y fallback TAAU; **Universal MFG-Unlocker** (`dashdogy/MFG-Unlocker`); y el resto de contribuyentes citados en el README de VODKA.

---

## 🌵 Tequila v0.4.1 — próximo motor (adaptado como Bease)

Tequila se está adoptando como nuevo motor de Bease, renombrado y rediseñado con la apariencia y mejoras de Bease, manteniendo su licencia y atribución.

- **Desarrollo:** **recompdev** y **Xmarc** — https://github.com/recompdev/tequila (v0.4.1)
- **Licencia:** **GPL-3.0-or-later**
- **Comunidad:** Fluxer https://fluxer.gg/bRXXJq3X · Buy Me a Coffee https://buymeacoffee.com/recompdev
- **Proyectos y contribuciones de los que parte Tequila:**
  - **VODKA** (`skuza-oss/vodka`, hasta v0.7.7, GPL-3.0-or-later): runtime base, capa D3D12, traductor de shaders, base del launcher, correcciones de VRAM (8–10 GB), logging no bloqueante y frame-limit por defecto.
  - **larp-more-better (LMB)** (hasta v0.6.3 y v0.7.0, GPL-3.0-or-later): guardas de estabilidad, clamps visuales, ordenación de ray-tiles, VSync y tabla radix de sombras lock-free.
  - **Whiskey** (**nerofrizzy**, GPL-3.0-or-later): optimizaciones de rendimiento, streaming, shaders y submission de v0.4.0.
  - **D3D12 Memory Allocator (D3D12MA)** de **AMD** (MIT): asignador de memoria GPU.
  - **VI-Ultrawide** de **outcome**: soporte ultrawide.
  - **LarpCity** (`gamingwithhomie69/larpcity`), **deebsy**, **SASKOMANDO**, **wh0am-i**: base del manifiesto de pipelines y soporte de mod loader.
  - **lobomfz** (`VIctory-xmem`): utilidades de memoria.
  - **@ddxsuperman**: ruta de heap directo `LARP_HEAP_DIRECT`.
  - **tomk134**: soporte experimental Reflex Frame Warp.
  - **Testers de la comunidad en Fluxer**: pruebas en vivo y validación en GPUs de 6–16 GB+.

---

## 🎮 Menyoo DX12 4.3.1 y Menyoo Online 4.3.1

- **Menyoo** (Menyoo PC) — mod original de la comunidad para el juego creado por **MAFINS**; esta distribución usa las builds de la comunidad:
  - **Menyoo DX12 4.3.1** (`MenyooDX12.dll` + `menyoo-4.3.1-mods.zip`): instalable desde Bease en `mods` y obligatorio para el modo Online.
  - **Menyoo Online 4.3.1** — © 2026 **joeplenty**, licencia **MIT** (`online/LICENSE`): servidor dedicado (SQLite + Lua 5.4), navegador de salas y recursos de ejemplo. Comunidad: https://discord.gg/P5yrCNCDFT
- Bease solo los integra como payload instalable; no reclama su autoría.

---

## 🐍 Librerías y componentes de la app

- **Python 3.13** — Python Software Foundation (PSF License 2.0), distribución embebida para Windows x64.
- **pywebview 6.2.1** — ventana nativa con WebView2.
- **Bottle 0.13.5** — framework web ligero en un solo archivo (MIT).
- **pythonnet 3.2.1 / clr_loader 0.3.1 / proxy_tools** — interoperabilidad .NET (MIT).
- **cffi 2.1.1 / pycparser 3.12 / _cffi_backend** — interfaz C (MIT / BSD-3-Clause).
- **typing_extensions 4.16.0** — PSF-2.0.
- **Microsoft Edge WebView2** y **Microsoft Direct3D 12 Agility SDK** — Microsoft y colaboradores.
- **Paquetes de fuentes y sonidos de Bease:** Snow, Moderna, Clásica, Mono; Snow, Cristal, Retro 8-bit (incluidos en la app).

## 🎛️ Runtimes de terceros (payload de VODKA)

Los runtimes de terceros que puede usar VODKA (NVIDIA DLSS / Streamline / Reflex, AMD FSR / FidelityFX, Intel XeSS, **SDL3** (zlib), **MFG-Unlocker** de dashdogy, etc.) pertenecen a sus respectivos autores y están sujetos a sus propias licencias. Bease no reclama su autoría ni los presenta como propios. Consulta también `vodka\licenses` y `vodka\scripts\get-runtimes.ps1` dentro del paquete.

---

## 💬 Comunidad

Gracias a todas las personas que prueban Bease, reportan fallos, proponen ideas y comparten sus ajustes y mods. 💙

---

## ⚖️ Licencias de este repositorio

- **Bease (código y documentación propios):** **MIT** — ver [`LICENSE`](LICENSE).
- **VODKA y Tequila (y los binarios derivados):** **GPL-3.0-or-later**.
- **Menyoo Online:** **MIT** (texto en `online/LICENSE` del paquete de la app).
- El resto de componentes conserva su licencia original.

Bease no está afiliado a los desarrolladores ni editores del juego, NVIDIA, AMD, Intel ni Microsoft.
