# 🖥️ Components and verified performance

🌐 **English** · [Español](PERFORMANCE.es.md)

This document records the performance verification done with **real components** (the development machine, 2026-12-19), using Bease's own estimator and the measurements logged during the test rounds. It is not a game benchmark: it is the available evidence and its limits.

---

## 🧱 Verification machine

| Component | Detected |
|---|---|
| 🪟 Operating system | Microsoft Windows 11 Home, version 10.0.26300 (x64) |
| 🧠 CPU | AMD Ryzen 7 5800X 8-Core Processor — 8 cores, 16 threads, max 4.2 GHz, AM4 socket |
| 🎮 GPU | NVIDIA GeForce RTX 4060, 8 GB (8188 MiB per `nvidia-smi`), driver 621.47 (`32.0.16.2147`) |
| 🧮 RAM | 32 GB (2 × 16 GB HP modules at 3200 MHz; 31.9 GB visible) |
| 🖥️ Display | 1920 × 1080 at 180 Hz |
| 💽 Storage | C: 1906.7 GB total, 144.8 GB free at verification time |

**Bease detection (`hardware_report`):** GPU `NVIDIA GeForce RTX 4060`, 8.0 GB VRAM, `gpu_score = 100` (the RTX 4060 8 GB is the estimator's 100 reference), CPU 8 cores / 16 threads, RAM 31.9 GB.

---

## 📈 Bease estimate on this machine

Real output of `hardware_report()` (**presented** fps, with each profile's Frame Generation factor and a 60 fps cap):

| Profile | 1080p | 1440p | 4K |
|---|---:|---:|---:|
| 🏆 Series X (recommended) | 59 fps (`base 19.8`) | 40 fps (`base 13.4`) | 25 fps (`base 8.3`) |
| 🎮 Series S (the one in use) | 60 fps (`base 28.2`) | 58 fps (`base 19.2`) | 36 fps (`base 11.9`) |
| ⚡ Series X optimized | 60 fps (`base 19.8`) | 54 fps (`base 13.4`) | 33 fps (`base 8.3`) |
| 💎 Series X ultra quality | 8 fps (`base 7.5`) | 5 fps (`base 5.1`) | 3 fps (`base 3.2`) |
| 🚀 Ultra performance | 60 fps (`base 28.2`) | 58 fps (`base 19.2`) | 36 fps (`base 11.9`) |
| 🧊 Series S stock | 28 fps (`base 28.2`) | 19 fps (`base 19.2`) | 12 fps (`base 11.9`) |

**How Bease estimates** (code in `bease_server.py`):

- Each profile has a base fps (Series X: 20; Series S: 30; Series X optimized: 21 with FG 4x; etc.) and a Frame Generation factor (3x or 4x), capped at 60 presented fps.
- It multiplies by the relative GPU score (RTX 4060 8 GB = 100), a resolution factor (1080p 1.0 · 1440p 0.68 · 4K 0.42), a VRAM factor (1.0 with 8 GB or more in the X family; somewhat less at 4–6 GB), a CPU factor (0.97 with 8 cores) and a RAM factor (1.0 with 32 GB).
- The result is **orientative**: it also depends on the game, the area, texture streaming and mods.

---

## 🎯 Real observed performance (session notes, 2026-12-18)

Real measurements with VODKA 0.7.7 + Bease overlay on this machine (1920×1080, RTX 4060 8 GB):

| Configuration | Base fps | Presented fps | VRAM / budget | Headroom / state |
|---|---:|---:|---|---|
| Series X + DLSS Quality + FG 3x + Frame Warp (GI high, rest high/low) | ~30–33 | ~91–97 | ~6459 / 7xxx MB | ~500 MB headroom; "runs very smooth" |
| GI ultra, foggy/loading area | ~17–21 | ~54 | 6467–6677 / 6990 MB | 111 MB headroom; `over_target=146`; level 1 |
| GI ultra, light area | ~29 | — | 6543–6544 MB | ~413–427 MB headroom; `over_target=0` |
| DLSS Balanced (1120×624 → 1920×1080) + RCAS 0.2 + FG 3x | ~21–22 (initial load) | ~63–66 (theoretical) | 6299 / 6838 MB | 468 MB headroom; `over_target=0`; level 0 (heavy city area still to test) |
| "Everything on ultra" (ruled out) | ~7 | — | **10017 / 6998 MB** | level 4, paging to RAM; reverted from backup |

**Quick read:**

- With 8 GB of VRAM the real headroom is ~100–500 MB depending on area and settings: keep an eye on `card_mb/budget_mb`, `over_target_samples`, `level` and fps in Bease's Monitor.
- The **Series X** profile is the recommended stable one; **Series S** is lighter for modest GPUs.
- **"Everything on ultra" does not fit** in 8 GB: VRAM rises to ~10 GB, causes paging and drops to ~7 base fps.
- Smoothness depends on the area (city/fog weigh more) and on not opening VRAM-hungry apps at the same time.

---

## 🌨️ UI performance (particles and animations)

- **Christmas particles (`snow.js` / `fx.js`)**: `FRAME_MS = 1000/60`, time accumulator with `requestAnimationFrame` timestamps, capped `dt`, one loop per canvas, pre-rendered sprites, DPR ≤ 1.25, real pause on hidden tab, blur, `fx-paused`, `snow-off` and `prefers-reduced-motion`, particle cleanup and debounced resize.
- **Measured in headless Edge with GPU at 1920×1080:** snow **59.98 fps**, FX **59.98 fps** (max per second 61/61). Paused: 0.00 fps. With `prefers-reduced-motion`: snow frozen and FX at ~60 fps.
- **No GPU (software rasterization):** two 1080p canvases drop to ~33 Hz; that is a CPU rasterization limitation, not the animation loop.
- **Theme and fade (next round):** smooth ~150–250 ms transition when switching mode/color, disabled with `prefers-reduced-motion`.

---

## ✅ Tests and verification (last closed round)

"siguientes-cambios" round (10 items) closed on 2026-12-19:

| Suite | Result |
|---|---|
| E2E wai 4 (headless Edge + real backend in sandbox) | **560/560 PASS** (429 UI + 131 backend), 0 FAIL |
| Independent verification wai 2 — backend | **71/71 PASS** |
| Independent verification wai 2 — frontend (CDP/Edge, 9 modes) | **222/222 PASS** |
| Online regression | **135/135 PASS** |
| Web mods regression | **110/110 PASS** |
| External network / console errors | 0 external requests · 0 JS errors |
| Product and real data integrity | Matching hashes; real data intact |

- Everything was tested in a **sandbox** (`%TEMP%`), with copies of the product and simulated data; no real VODKA/game was launched and no saves were touched.
- Honest limitations: the real Discord invite with two accounts, the real in-game launch and `.exe` code signing are still pending user testing/action or the packaging round.

---

## 📦 Measured sizes (2026-12-19)

| Item | Size |
|---|---:|
| Full `Bease\` folder, uncompressed | **874.6 MB** (917,130,908 bytes) |
| `vodka\` (payload, DLSS/FSR runtimes…) | 813.6 MB |
| `menyoo\` (Menyoo DX12 4.3.1) | 69.6 MB |
| Embedded `python\` (includes the `Bease.exe` launcher) | 23.0 MB |
| `vendor\` (pywebview, Bottle, pythonnet, cffi…) | 5.2 MB |
| `online\` (Menyoo Online) | 3.6 MB |
| `web\`, code and assets | ~1.5 MB |
| `Bease-v0.3.7.zip` (current portable ZIP) | **150,972,060 bytes ≈ 151 MB** |
| `Bease-v1.0.0.zip` core (without VODKA) | 12,951,579 bytes ≈ 13 MB |

**Single unsigned `.exe` estimate** (to be confirmed in the "bease-exe" round):

- Core only: ~15–30 MB.
- With full VODKA inside: ~300–450 MB compressed approx. (the 875 MB payload includes runtimes that compress unevenly; the current 151 MB ZIP did not include all current packs).
- Recommendation: onefile with **one-time extraction** to `%LOCALAPPDATA%\Bease\runtime` so startup does not unpack hundreds of MB on every launch. See [`BUILD_EXE.md`](BUILD_EXE.md).
