# 🧊 Bease — The ultimate launcher

🌐 **English** · [Español](README.es.md)

> ⚡ **A mega machine of OC** — powered by OpenCode + DeepSeek V4.1 Flash + Klaude's wai engines.
>
> 🚀 **Everything included. Just enjoy.**

![Version](assets/badges/version.svg)
![Platform](assets/badges/platform.svg)
![Free](assets/badges/price.svg)
![License](assets/badges/license.svg)
![Distribution](assets/badges/distribution.svg)

**Bease** is the **free** desktop launcher for Windows 10/11 (x64) that has it all: launch your game with ready-made profiles, tune the image however you like, manage mods and save games, watch performance live, play online with friends and keep backups — all in one place, with its own Spanish UI and without touching files by hand. 🎮

> 🎁 **It's free and will stay free.** No payments, no ads, no paid features. If it helps you, you can leave an optional tip on [Ko-fi](https://ko-fi.com/S2P42COIXY).

---

## 📥 Download and installation

**Distribution model:** a **single unsigned `Bease.exe`** downloaded straight from **GitHub Releases** and self-updated from GitHub.

- 🔗 **Releases:** https://github.com/hgsx-frame/BEASE/releases/latest
- 📦 **Planned executable:** `Bease.exe` → https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease.exe
- 🧾 **Update manifest:** https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json (read by Bease from `update_config.json`).

### ⚠️ Current packaging status (honest)

| | Status |
|---|---|
| 🧊 **v0.3.7** | Available as a **portable ZIP** (bundles embedded `python\` and `Abrir Bease.cmd`). Latest generated ZIP: `Bease-v0.3.7.zip` (≈151 MB). |
| ⏳ **Single unsigned `.exe`** | **In preparation** ("bease-exe" round). Not uploaded to Releases yet; this repository already holds the manifest and documentation for that release. |
| 🚀 **Self-update from the `.exe`** | The current app updates from a ZIP (checks that it contains `Bease.py`). Once the single `.exe` ships, the updater will fetch the new `Bease.exe` from GitHub Releases and apply it when Bease closes. |

> 📂 **What is in this repository right now:** the documentation (EN/ES), the update manifest, Bease's own **source code** (MIT) and the small source/license files of the bundled third-party components. The heavy payloads — VODKA 0.7.7 binaries and runtimes (~813 MB), Menyoo (~70 MB), embedded Python, `vendor\` libraries, `Bease-v0.3.7.zip` (~151 MB) and the future `Bease.exe` — are **not stored in git** (GitHub rejects files over 100 MB); they are distributed through **GitHub Releases**.

### 🛡️ Opening the unsigned `.exe`

The executable is **not signed** with a code-signing certificate (there is no commercial certificate; the project is free). That is why Windows SmartScreen may warn you the first time:

1. Click **"More info"**.
2. Click **"Run anyway"**.
3. Check that you downloaded it from `github.com/hgsx-frame/BEASE` (official Releases).

Code signing only proves who the publisher is; it does **not** guarantee there is no malware. Always download from the official repository and, if you want, compare the SHA-256 published with every Release.

### 🖱️ How to open the current version (ZIP 0.3.7)

1. Extract **all** files from the ZIP into a folder (do not run it from inside the ZIP).
2. Double-click **`Abrir Bease.cmd`**.
3. No need to install Python: the package bundles its own embedded Python and opens as `Bease.exe` (no console window).

### 🖥️ Requirements

- **OS:** Windows 10 or 11 64-bit (x64). Windows 7/8/8.1 and 32-bit are not supported.
- **UI runtime:** WebView2 (comes with Windows 11 and up-to-date Windows 10); if missing, Bease opens with Edge or Chrome in app mode.
- **GPU:** DirectX 12 with mesh shaders; VODKA asks for at least **NVIDIA RTX or AMD Radeon RX 6000+ (RDNA 2+)** with **8 GB or more VRAM** (NVIDIA RTX is the tested configuration).
- **RAM:** 16 GB minimum recommended; 32 GB is ideal.
- **Disk:** room for Bease (≈875 MB uncompressed with the full VODKA payload) + the game + saves and mods.
- **Permissions:** no administrator rights needed.
- **Game:** Bease does **not** include any game files; use your own copy of the game.

---

## 🖼️ Screenshots

Screenshots of the **0.3.7** UI taken in sandbox tests (simulated data, no personal data).

| ☀️ Light | 🌙 Dark |
|---|---|
| ![Home — Light theme](docs/screenshots/home_claro.png) | ![Home — Dark theme](docs/screenshots/home_oscuro.png) |
| 🍬 Bubblegum pink | 🍏 Lime green |
| ![Home — Bubblegum pink theme](docs/screenshots/home_rosa.png) | ![Home — Lime green theme](docs/screenshots/home_verde.png) |

![Monitor](docs/screenshots/monitor_verde.png)

![Christmas particles at 1080p](docs/screenshots/navidad_1080p.png)

> 🎨 The pink and green colors are evolving: the upcoming "Tequila→Bease" round introduces a **2 modes (Light / Dark) × 3 UI colors** appearance model with light pink **`#f26bd0`**, lime green **`#83ff1f`** and default blue, new icons per color and mode, a fade animation when switching themes and a fixed-size window.

### ☕ Ko-fi cover

| 🇬🇧 English | 🇪🇸 Español |
|---|---|
| ![Ko-fi cover (English)](assets/kofi-cover-en.png) | ![Portada de Ko-fi (español)](assets/kofi-cover.png) |

> 🎨 Both covers are included at 1200×630 (Ko-fi desktop size) and @2x (2400×1260) in [`assets/`](assets/): `kofi-cover-en.png`, `kofi-cover-en@2x.png`, `kofi-cover.png`, `kofi-cover@2x.png`.

---

## ✨ What Bease does

### 🏠 Home (Inicio)
- Launches **VODKA** with the **Series X** or **Series S** profile, stops it and shows live status: base fps, presented fps, VRAM, headroom, water reflections, DLSS and active profile.
- **"Your PC and estimated performance"** card: detects GPU, VRAM, CPU, RAM and display, and estimates fps per profile at 1080p, 1440p and 4K.
- Recommended profiles ready to apply in one click (with a backup of `settings.ini`): Series X, Series S, Series X optimized, Series X ultra quality, Ultra performance, Series S stock.
- **Online** launch with Menyoo DX12 (mandatory to play online) and a **stop game** button.

### 🌐 Online (Menyoo)
- Create or join rooms, share the room code, paste your friends' code and play with Menyoo DX12.
- **Discord account required** to play online; sign in with Discord OAuth.
- **Menyoo DX12 4.3.1** installable from Bease into the `mods` folder (Install / Reinstall); clear block if it is missing or if VODKA is running.
- Official Menyoo relays and servers; no shady external hosts.

### 👥 Friends (Amigos)
- Bease's own friends (`bease1.…`): identity, friends list, requests and private P2P rooms.
- **Invite friends**: the app sends the invite through Discord (`ACTIVITY_INVITE_USER`) and, if that fails, copies the room code so you can share it by hand.
- "Invite friends" card inside the room when you are the host.

### 🧩 Mods
- Lists the `.asi` / `.dll` plugins and folders in VODKA's `mods` folder: enable/disable (renames to `.disabled`), delete with an automatic ZIP backup.
- **Direct mod install**: a ZIP, a single file (`.asi`, `.dll`, `.ini`…) or a whole **folder** (with subfolders) — no need to zip anything.
- **Explore web mods**: catalog of **ViceMods** (`vicemods.net`) and **PortWatch** (`portwatch-vi.xyz`). If a download host is not allowed, only a link or preview is shown (nothing is downloaded).
- Everything is locked while VODKA is running, so nothing gets broken.

### ⚙️ Settings (Ajustes)
- Visual `settings.ini` editor with validation, warnings about unknown keys or weird values and **automatic backup**.
- **Export configuration**: builds an atomic ZIP with `settings.ini`, `prefs.json`, `config.json` and `manifest.json` (no tokens, no logs, no secrets).
- **Migrate configuration** from **VODKA** or **MioLauncherVI**: automatic source and profile detection, or manual folder selection; change preview, applies only valid keys with a prior backup and is idempotent.
- Configurable game, VODKA and saves paths; **Setup wizard** that can be reopened at any time.

### 🎛️ Free config (Config libre)
- All **126 settings** from VODKA's F10 menu with search and filters (All, F10 menu, Untested, Modified).
- Full-text `settings.ini` editor with validation and backups.

### 📊 Monitor
- Chart of fps, VRAM vs. budget, headroom, pressure level, DLSS, water reflections and errors.
- **Key warnings and errors** classified (VRAM, DLSS/Streamline, GPU pipeline, shaders, stutters, crashes, stalls, controllers…).
- **Troubleshooter**: direct actions to Settings, Free config, Backups, Mods or export logs depending on the diagnosis.

### 💾 Backups (Copias)
- `settings.ini` backup history with one-click restore.
- **Save games**: export to ZIP, import with an automatic backup of the current saves and open the folder.

### 📰 News (Novedades)
- Update checks for **Bease** and **VODKA** from the GitHub manifest.
- Built-in changelog and **VODKA included**: install or repair VODKA 0.7.7 with the Bease overlay, runtimes and Series X / Series S launchers from Bease.

### 🎨 Look and feel
- Themes: **Light** and **Dark** (slate with emboss and bloom), plus **Bubblegum pink** and **Lime green** in the current round.
- Font packs (**Snow, Moderna, Clásica, Mono**) and sound packs (**Snow, Cristal, Retro 8-bit**), volume and sound test.
- **Snow** and **Christmas mode** (garland, baubles, hat, tree, gifts, shooting star) with particles at **60 fps** and automatic pause when the window is hidden/blurred or with `prefers-reduced-motion`.
- Animated intro, launch confetti, 3D buttons, custom dropdown menus with keyboard support and sound.

### 🧩 Extras
- **Suggestions** (Sugerencias): button in the footer, next to "Close app", that opens the project's Discord → https://discord.gg/uRyqwdjZH
- **Send a tip**: direct button to Ko-fi (optional) → https://ko-fi.com/S2P42COIXY
- **Export logs** to a ZIP in `Documentos\Bease exportaciones` (logs, settings, launchers, preferences, system summary).
- **Optional question** on the 4th/5th launch ("Are you enjoying Bease?") with an anonymous vote: it only adds 1 to a counter and sends no personal data.
- The whole VODKA overlay keeps its **2 themes (white / black) with blue text and accents**, no orange; multicolor only appears in the VRAM debug view (F9).

---

## 🧠 Engine and architecture

```text
┌──────────────────────────────────────────────────────────────┐
│                        Bease (Windows)                       │
│  ┌────────────────────────┐      ┌────────────────────────┐  │
│  │   Own web UI           │◄────►│  Local Python backend  │  │
│  │  HTML + CSS + JS       │ HTTP │  bease_server.py       │  │
│  │  WebView2 (pywebview)  │      │  + bease_online.py     │  │
│  │  or Edge/Chrome app    │      │  + bease_modsweb.py    │  │
│  └────────────────────────┘      └───────────┬────────────┘  │
│                                              │               │
│              ┌───────────────────────────────┼───────────┐   │
│              ▼               ▼               ▼           ▼   │
│        VODKA 0.7.7      Menyoo DX12     Menyoo Online   Local│
│        (payload +      4.3.1 (mods)     4.3.1 (rooms)   data │
│         overlay)                                   (%LOCALAPPDATA%\Bease)│
└──────────────────────────────────────────────────────────────┘
```

- **Bease (app):** local backend in **Python 3.13 (stdlib only)** with its own HTTP server; frontend in **HTML + CSS + JS** with no frameworks and no CDN; window via **pywebview / WebView2** (Edge/Chrome app-mode fallback). User data lives in `%LOCALAPPDATA%\Bease` (preferences, config, backups), never touching `vodka.exe`.
- **VODKA 0.7.7 (current engine):** D3D12 compatibility layer; Bease bundles the payload with runtimes (DLSS, FSR, MFG, Streamline, D3D12…) and a `vodka.exe` recompiled with the Bease overlay (build 10: two white/black themes, blue text and accents, zero orange). License **GPL-3.0-or-later**; modified files and sources are under `vodka\fuente` and `vodka\LICENSE` inside the package.
- **Tequila v0.4.1 → Bease (in progress):** adopting the **Tequila v0.4.1** engine (D3D12 runtime + its own launcher, GPL-3.0-or-later), renamed and redesigned as Bease, keeping everything from Bease. It includes:
  - 🎨 New appearance model: **mode** Light / Dark × **UI color** Pink (`#f26bd0`) / Green (`#83ff1f`) / Blue (default).
  - 🧩 **New icons** per color and mode (local SVGs, same visual language).
  - 🎞️ **Fade animation** (~150–250 ms) when switching themes, respecting `prefers-reduced-motion`.
  - 🧙 **Wizard** with the selected option clearly marked (stronger color, persistent and accessible state).
  - 🪟 **Fixed window**: no maximizing, no resizing and no fullscreen.
  - 🌨️ Christmas particles at **60 fps** (≈16.67 ms) with clean pauses.
- **Menyoo DX12 4.3.1:** Menyoo mod for DX12, installable from Bease into `mods`; mandatory for Online mode.
- **Menyoo Online 4.3.1:** dedicated server and room browser (SQLite + Lua 5.4); `menyoo-server.exe` component included for online play.
- **Privacy:** Bease only uses the network for updates (GitHub), Discord (login/invites), Menyoo relays and authorized web-mod catalogs. No telemetry or trackers. No tokens in logs or exports.

---

## 🖥️ Components and verified performance

Verified on the development machine with **Bease's real estimator** (`hardware_report`) and the measurements recorded during the test rounds. Full detail in [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md).

### 🧱 Detected components (verification machine)

| Component | Detected |
|---|---|
| 🪟 OS | Windows 11 Home, build 26300 (x64) |
| 🧠 CPU | AMD Ryzen 7 5800X — 8 cores / 16 threads (max 4.2 GHz) |
| 🎮 GPU | NVIDIA GeForce RTX 4060 — 8 GB VRAM (8188 MiB), driver 621.47 (`32.0.16.2147`), Bease GPU score: **100** (reference) |
| 🧮 RAM | 32 GB (2 × 16 GB HP at 3200 MHz; 31.9 GB visible) |
| 🖥️ Display | 1920 × 1080 at 180 Hz |
| 💽 Disk | C: 1906.7 GB total (144.8 GB free at verification time) |

### 📈 Bease estimate on this machine (presented fps, 60 fps cap)

| Profile | 1080p | 1440p | 4K |
|---|---:|---:|---:|
| 🏆 Series X (recommended) | 59 | 40 | 25 |
| 🎮 Series S (the one in use) | 60 | 58 | 36 |
| ⚡ Series X optimized | 60 | 54 | 33 |
| 💎 Series X ultra quality | 8 | 5 | 3 |
| 🚀 Ultra performance | 60 | 58 | 36 |
| 🧊 Series S stock | 28 | 19 | 12 |

> 📝 Orientative Bease estimate based on GPU, VRAM, CPU and RAM (base fps × Frame Generation factor, 60 fps cap). Not a game benchmark.

### 🎯 Real observed performance (RTX 4060 8 GB, 1080p)

- **Series X + DLSS Quality + FG 3x + Frame Warp (GI high):** ~30–33 base fps, **~91–97 presented fps**, VRAM ≈ 6459/7xxx MB, headroom ~500 MB.
- **GI ultra (tuned state):** in foggy areas ~17–21 base fps (~54 presented), VRAM 6467–6677/6990 MB, headroom 111 MB; in light areas ~29 base fps with ~413–427 MB headroom.
- **DLSS Balanced (1120×624 → 1920×1080) + RCAS 0.2, FG 3x:** initial load ~21–22 base fps, VRAM 6299/6838 MB, headroom 468 MB, 0 over-budget samples (still to confirm in the heaviest city area).
- **"Everything on ultra":** ruled out — VRAM jumped to 10017/6998 MB, pressure level 4 and ~7 base fps; reverted from backup.
- **Christmas particles (UI):** ~60 fps measured with GPU in headless Edge at 1080p (**59.98 fps** snow and **59.98 fps** FX); software rasterization drops to ~33 Hz (limitation of the GPU-less environment).
- **Last closed round tests (0.3.7 + siguientes-cambios):** E2E **560/560 PASS** (429 UI + 131 backend); independent verification **71/71 backend + 222/222 frontend**; regressions **135/135 online** and **110/110 web mods**; 0 console errors, 0 unauthorized external network requests.

---

## 🗺️ Roadmap

- ✅ **v0.3.7** — VODKA included with Bease overlay, Mods, wizard, dark theme, estimated performance, Series X/S profiles, saves, Backups.
- ✅ **Online and Friends** — Menyoo Online, Discord accounts, rooms, Bease friends (`bease1.…`), invites, installable Menyoo DX12, web mods, Ko-fi.
- ✅ **"siguientes-cambios" round** — launcher steps without green/orange, pink/green themes, 60 fps particles, Monitor warnings and troubleshooter, Suggestions button, install file/folder/ZIP mods, export and migrate configuration, invite friends.
- 🔄 **In progress — "Tequila→Bease"** — adopt Tequila v0.4.1 and redesign it as Bease: Light/Dark mode × Pink `#f26bd0` / Green `#83ff1f` / Blue color, new icons per color and mode, fade when switching themes, visible selection in the wizard, fixed non-resizable window.
- ⏳ **Next — "bease-exe"** — packaging as a **single unsigned `.exe`** downloaded from GitHub Releases, with one-time extraction and self-update of the `.exe` itself from GitHub. See [`docs/BUILD_EXE.md`](docs/BUILD_EXE.md).
- 🧪 **Pending real user testing** — real Discord invite with two accounts; real VODKA/game/Menyoo in-game launch; code signing (not planned: unsigned distribution).

---

## 📁 Repository structure

```text
BEASE AUTO/ (repository root)
├─ README.md                 ← English README (this file)
├─ README.es.md              ← Spanish README
├─ CHANGELOG.md / .es.md     ← version history (0.1.0 → 0.3.7 + in development)
├─ CREDITS.md / .es.md       ← full credits and third-party licenses
├─ LICENSE                   ← Bease MIT license (plus third-party notice)
├─ SECURITY.md / .es.md      ← how to report security issues
├─ CONTRIBUTING.md / .es.md  ← how to contribute
├─ Bease.py                  ← desktop entry point (window + local server)
├─ bease_server.py           ← backend: settings, monitor, mods, backups, wizard, updates
├─ bease_online.py           ← Menyoo Online + Discord + Bease friends
├─ bease_modsweb.py          ← external mod catalogs (ViceMods, PortWatch)
├─ web/                      ← launcher UI: index.html, app.js, style.css, snow.js, fx.js (offline)
├─ tools/make_icon.py        ← icon generator utility
├─ f10_catalog.json          ← F10 settings catalog metadata (VODKA 0.7.7)
├─ changelog.json, VERSION, update_config.json, Abrir Bease.cmd, LEEME.txt
├─ online/                   ← Menyoo Online 4.3.1 docs, MIT license and Lua sample resources (server binary in Releases)
├─ vodka/                    ← VODKA 0.7.7 LICENSE, licenses, runtime script and modified overlay source (vodka/fuente/); binaries in Releases
├─ menyoo/manifest.json      ← Menyoo DX12 4.3.1 manifest (payload in Releases)
├─ version.json              ← update manifest read by Bease
├─ .gitignore / .gitattributes
├─ assets/                   ← logo/icon (PNG 256×256, ICO), local badges + Ko-fi covers (EN/ES, 1x/@2x)
├─ docs/
│  ├─ PERFORMANCE.md / .es.md  ← components, estimates and measured performance
│  ├─ BUILD_EXE.md / .es.md    ← plan for the single unsigned .exe and self-update
│  ├─ FAQ.md / .es.md          ← frequently asked questions
│  ├─ MAINTAINERS.md / .es.md  ← how to publish releases and maintain the manifest
│  └─ screenshots/             ← UI screenshots (sandbox)
└─ .github/                    ← issue templates
```

> 🌐 Every document is available in **English** (`NAME.md`) and **Spanish** (`NAME.es.md`). English is the primary language on GitHub; Spanish is the original language of the app.
>
> 📦 Third-party binaries, the portable ZIP and the future single `.exe` are attached to **Releases**, not committed to git.

---

## 🤝 Credits

Bease would not be possible without the work of many people. Full list and licenses in [`CREDITS.md`](CREDITS.md).

- 🧊 **Bease** — idea, product and maintenance: **hgsx-frame**. Assisted and orchestrated development by **Klaude** (boss **Xai** + 4 **wai** engines), built with **OpenCode** and **DeepSeek V4.1 Flash**.
- 🍾 **VODKA 0.7.7** — by **skuza** ([skuza-oss/vodka](https://github.com/skuza-oss/vodka), fork of [larpcity/larp](https://github.com/larpcity/larp)), GPL-3.0-or-later. Bease overlay recompiled by the Bease project; modified sources and license in the package (`vodka/fuente`, `vodka/LICENSE`). Community: [Fluxer](https://fluxer.gg/KWtkSeP9) · [Ko-fi](https://ko-fi.com/skuza).
- 🌵 **Tequila v0.4.1** — by **recompdev** and **Xmarc**, GPL-3.0-or-later, on top of VODKA (`skuza-oss/vodka`), with improvements from **larp-more-better (LMB)**, **Whiskey** (nerofrizzy), **D3D12MA** (AMD, MIT), **VI-Ultrawide** (outcome), **LarpCity**, **deebsy**, **SASKOMANDO**, **wh0am-i**, **lobomfz**, **@ddxsuperman**, **tomk134** and community testers. Community: [Fluxer](https://fluxer.gg/bRXXJq3X) · [Buy Me a Coffee](https://buymeacoffee.com/recompdev).
- 🎮 **Menyoo DX12 4.3.1** and **Menyoo Online 4.3.1** — original Menyoo from the community (MAFINS); Menyoo Online © 2026 **joeplenty**, MIT. Menyoo Online Discord: https://discord.gg/P5yrCNCDFT.
- 🐍 **Python 3.13** (PSF), **pywebview 6.2.1**, **Bottle 0.13.5**, **pythonnet 3.2.1**, **cffi 2.1.1**, **WebView2 / Microsoft Edge**, and third-party runtimes (NVIDIA DLSS/Streamline/Reflex, AMD FSR/FidelityFX, Intel XeSS, SDL3, MFG-Unlocker by dashdogy) under their own licenses.
- 💬 **Community** — everyone who tests, reports and shares mods and settings.

---

## ⚖️ License and notices

- **Bease's own code and documentation:** **MIT** license (see [`LICENSE`](LICENSE)). **Free**, no payments and no ads.
- **Third-party components:** keep their original licenses. **VODKA** and **Tequila** are **GPL-3.0-or-later**; **Menyoo Online** is **MIT**; libraries and runtimes have their own licenses (see [`CREDITS.md`](CREDITS.md)). When Bease distributes modified VODKA/Tequila binaries, it publishes their license and access to the corresponding source code alongside them.
- **No game files:** this repository and Bease packages **do not contain** proprietary game files, code, assets, saves or SDKs. You need your own copy of the game.
- **Trademarks:** Bease is not affiliated with the game's developers or publishers, NVIDIA, AMD, Intel or Microsoft. All trademarks belong to their owners.
- **Use:** at your own risk. Respect the laws and terms that apply to you.

---

## 💬 Community and support

- 💡 **Suggestions and feedback:** https://discord.gg/uRyqwdjZH
- 🐞 **Bugs:** open an *issue* at https://github.com/hgsx-frame/BEASE/issues
- ☕ **Optional tip (Ko-fi):** https://ko-fi.com/S2P42COIXY
- 🔐 **Security:** see [`SECURITY.md`](SECURITY.md)

Made with ❄️, lots of coffee and a mega OC machine. ⚡
