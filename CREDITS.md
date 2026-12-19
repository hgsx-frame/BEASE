# 🤝 Credits and thanks — Bease

🌐 **English** · [Español](CREDITS.es.md)

Bease is **free**. It exists thanks to the work of its author, the community and the open-source projects it builds on. If any credit is missing or wrong, open an issue or tell us on Discord and we will fix it.

---

## 🧊 Bease

- **Idea, product and maintenance:** hgsx-frame — https://github.com/hgsx-frame
- **Assisted and orchestrated development:** **Klaude** — boss **Xai** + 4 **wai** engines (backend, verification, frontend, E2E), built with **OpenCode** and **DeepSeek V4.1 Flash**.
- **UI design, testing and documentation:** Bease project (sandbox work rounds with independent verification).
- **Repository:** https://github.com/hgsx-frame/BEASE
- **Suggestions (Discord):** https://discord.gg/uRyqwdjZH
- **Optional tip (Ko-fi):** https://ko-fi.com/S2P42COIXY

---

## 🍾 VODKA 0.7.7 — current engine bundled in Bease

- **Author:** **skuza** — https://github.com/skuza-oss/vodka
- **Origin:** high-performance fork of **larp** (`larpcity/larp`, Xbox Series compatibility layer) — https://github.com/larpcity/larp
- **License:** **GPL-3.0-or-later**
- **Community:** Fluxer https://fluxer.gg/KWtkSeP9 · Ko-fi https://ko-fi.com/skuza
- **Bease changes in VODKA:** recompiled overlay (build 10) with exactly two themes (white and black), blue text and accents, no orange; multicolor F9 VRAM panel only in debug mode. Modified source files and their license ship inside the package (`vodka\fuente`, `vodka\LICENSE`).
- **Upstream VODKA credits:** the `larpcity/larp` project and its contributors; **OceanDrive** (SpaYco and contributors, GPL-3.0) for asynchronous PSO compilation, stall diagnostics and TAAU fallback; **Universal MFG-Unlocker** (`dashdogy/MFG-Unlocker`); and the rest of the contributors listed in VODKA's README.

---

## 🌵 Tequila v0.4.1 — upcoming engine (adapted as Bease)

Tequila is being adopted as Bease's new engine, renamed and redesigned with Bease's look and improvements, keeping its license and attribution.

- **Development:** **recompdev** and **Xmarc** — https://github.com/recompdev/tequila (v0.4.1)
- **License:** **GPL-3.0-or-later**
- **Community:** Fluxer https://fluxer.gg/bRXXJq3X · Buy Me a Coffee https://buymeacoffee.com/recompdev
- **Projects and contributions Tequila builds on:**
  - **VODKA** (`skuza-oss/vodka`, up to v0.7.7, GPL-3.0-or-later): base runtime, D3D12 layer, shader translator, launcher base, VRAM fixes (8–10 GB), non-blocking logging and default frame limit.
  - **larp-more-better (LMB)** (up to v0.6.3 and v0.7.0, GPL-3.0-or-later): stability guards, visual clamps, ray-tile sorting, VSync and lock-free radix shadow table.
  - **Whiskey** (**nerofrizzy**, GPL-3.0-or-later): performance, streaming, shader and submission optimizations from v0.4.0.
  - **D3D12 Memory Allocator (D3D12MA)** by **AMD** (MIT): GPU memory allocator.
  - **VI-Ultrawide** by **outcome**: ultrawide support.
  - **LarpCity** (`gamingwithhomie69/larpcity`), **deebsy**, **SASKOMANDO**, **wh0am-i**: pipeline manifest base and mod loader support.
  - **lobomfz** (`VIctory-xmem`): memory utilities.
  - **@ddxsuperman**: direct heap path `LARP_HEAP_DIRECT`.
  - **tomk134**: experimental Reflex Frame Warp support.
  - **Community testers on Fluxer**: live testing and validation on 6–16 GB+ GPUs.

---

## 🎮 Menyoo DX12 4.3.1 and Menyoo Online 4.3.1

- **Menyoo** (Menyoo PC) — original community mod for the game created by **MAFINS**; this distribution uses the community builds:
  - **Menyoo DX12 4.3.1** (`MenyooDX12.dll` + `menyoo-4.3.1-mods.zip`): installable from Bease into `mods` and mandatory for Online mode.
  - **Menyoo Online 4.3.1** — © 2026 **joeplenty**, **MIT** license (`online/LICENSE`): dedicated server (SQLite + Lua 5.4), room browser and sample resources. Community: https://discord.gg/P5yrCNCDFT
- Bease only bundles them as an installable payload; it does not claim authorship.

---

## 🐍 App libraries and components

- **Python 3.13** — Python Software Foundation (PSF License 2.0), embeddable distribution for Windows x64.
- **pywebview 6.2.1** — native window with WebView2.
- **Bottle 0.13.5** — lightweight single-file web framework (MIT).
- **pythonnet 3.2.1 / clr_loader 0.3.1 / proxy_tools** — .NET interoperability (MIT).
- **cffi 2.1.1 / pycparser 3.12 / _cffi_backend** — C interface (MIT / BSD-3-Clause).
- **typing_extensions 4.16.0** — PSF-2.0.
- **Microsoft Edge WebView2** and **Microsoft Direct3D 12 Agility SDK** — Microsoft and contributors.
- **Bease font and sound packs:** Snow, Moderna, Clásica, Mono; Snow, Cristal, Retro 8-bit (bundled in the app).

## 🎛️ Third-party runtimes (VODKA payload)

Third-party runtimes that VODKA may use (NVIDIA DLSS / Streamline / Reflex, AMD FSR / FidelityFX, Intel XeSS, **SDL3** (zlib), **MFG-Unlocker** by dashdogy, etc.) belong to their respective authors and are subject to their own licenses. Bease does not claim authorship or present them as its own. Also see `vodka\licenses` and `vodka\scripts\get-runtimes.ps1` inside the package.

---

## 💬 Community

Thanks to everyone who tests Bease, reports bugs, suggests ideas and shares their settings and mods. 💙

---

## ⚖️ Licenses of this repository

- **Bease (own code and documentation):** **MIT** — see [`LICENSE`](LICENSE).
- **VODKA and Tequila (and derived binaries):** **GPL-3.0-or-later**.
- **Menyoo Online:** **MIT** (text in `online/LICENSE` of the app package).
- All other components keep their original license.

Bease is not affiliated with the game's developers or publishers, NVIDIA, AMD, Intel or Microsoft.
