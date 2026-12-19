# 📦 Packaging plan: a single unsigned `Bease.exe` (GitHub)

🌐 **English** · [Español](BUILD_EXE.es.md)

> ⚠️ **Status:** pending. There is **no** single `Bease.exe` published in Releases yet. This document sets the agreed distribution model and what must be implemented and verified in the "bease-exe" round before publishing it. The current version (0.3.7) ships as a portable ZIP.

---

## 🎯 Goal

1. **One single file** `Bease.exe` for the end user.
2. **Unsigned** (no code-signing certificate): free distribution, with a clear SmartScreen warning.
3. **Direct download from GitHub Releases** (`https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease.exe`).
4. **One-click update**: Bease checks `version.json` on GitHub and, if a newer version exists, downloads the new `Bease.exe`, applies it on close and reopens itself — no reinstalling anything.
5. Compatible with **Bease's whole real audience**: Windows 10/11 x64, WebView2, DirectX 12 GPU (NVIDIA RTX or AMD RX 6000+, 8 GB+ VRAM recommended).

---

## 🧱 What it must contain

| Content | Uncompressed size | Notes |
|---|---:|---|
| Bease code (`Bease.py`, `bease_server.py`, `bease_online.py`, `bease_modsweb.py`) | ~0.4 MB | Python 3.13 (stdlib only) |
| `web/`, `assets/`, `tools/` | ~1.1 MB | UI and logo |
| `vendor/` | 5.2 MB | pywebview, Bottle, pythonnet, cffi… |
| `python/` runtime | 23.0 MB | or embedded Python inside the onefile |
| `vodka/` payload + overlay + runtimes | 813.6 MB | VODKA 0.7.7, DLSS/FSR/MFG/Streamline/D3D12 |
| `menyoo/` | 69.6 MB | installable Menyoo DX12 4.3.1 |
| `online/` | 3.6 MB | Menyoo Online 4.3.1 |
| **Current total** | **≈ 875 MB** | uncompressed (measured 2026-12-19) |

**`.exe` estimate:** core ~15–30 MB; full with VODKA ~300–450 MB (compressed, to be confirmed depending on which packs go in and how they compress). GPU runtimes and `menyoo-4.3.1-mods.zip` are already compressed, so they will not shrink proportionally.

---

## 🛠️ Recommended design

### 1) Packaging and first launch
- **Recommended option:** PyInstaller (or Nuitka) in **onefile** mode with **one-time extraction** to `%LOCALAPPDATA%\Bease\runtime\` (payload version stored in a marker so Bease knows when to re-extract).
- Later launches reuse what was extracted: fast start and no writing hundreds of MB to `%TEMP%` every time.
- **No administrator rights.** Everything lives in `%LOCALAPPDATA%\Bease\` (runtime, `prefs.json`, `config.json`, backups) and VODKA's data stays wherever it is.
- **Never touch** `settings.ini`, saves or mods when updating or repairing.
- Rejected alternative (slow start): onefile that fully self-extracts into `%TEMP%` on every launch.

### 2) Build provider
- Build in a **sandbox** (without touching `Bease-v0.3.7.zip` or the user's real installation).
- Install PyInstaller in an isolated build environment (nothing is installed on the user's system without permission).
- Executable with its **own icon** (`assets/bease.ico`) and version metadata (FileDescription/ProductName/FileVersion).
- **No Authenticode signature** (`signtool` is not used). No certificate is included.

### 3) Self-update from GitHub (backend change required)
The current app (`update_download` / `apply_bease_update`) only accepts a **ZIP** containing `Bease.py` and `bease_server.py`. For the single `.exe`, add:

1. `version.json` on `main` with the new version, notes, changelog and `download_url` pointing to the asset (plus the `vodka` block if applicable).
2. `check_update()` keeps reading the manifest unchanged.
3. New flow for `.exe`:
   - Download the new `Bease.exe` to `%TEMP%\Bease-update\`, verifying size and the **SHA-256** published in the manifest.
   - Helper script (hidden `.cmd`/`.vbs`) that waits for the current PID to exit, replaces the executable with the new one (backup `Bease.exe.bak-<date>`), relaunches and cleans up.
   - Automatic rollback if the replacement fails.
4. The current ZIP flow is kept for compatibility with 0.3.7 while both coexist.
5. This repo's `version.json` is updated with every release; **no** binaries are uploaded to the repo (they go to Releases).

### 4) Handling SmartScreen (no signature)
- State in the README and Release: "Bease is free and unsigned; Windows may warn. More info → Run anyway. Download only from github.com/hgsx-frame/BEASE".
- Publish the `.exe` SHA-256 in the Release notes.
- Do not promise there will be no warnings: without a certificate, SmartScreen may warn depending on reputation.

---

## ✅ Mandatory verification before publishing ("bease-exe" round)

- [ ] The `.exe` launches on a clean Windows 11 x64 (sandbox/VM) and on Windows 10 x64 if an environment is available.
- [ ] First launch: extracts to `%LOCALAPPDATA%\Bease\runtime` and opens the UI; second launch: fast, no re-extraction.
- [ ] Real `.exe` size, extracted size, cold and warm start time, idle RAM.
- [ ] Does not request administrator rights; does not write outside `%LOCALAPPDATA%\Bease` and user-configured paths.
- [ ] Self-update: test manifest with a higher version → download, SHA-256, replacement on close and reopen; rollback tested.
- [ ] VODKA/game launched from the `.exe` (at least with a `launch_game` trace and real user testing).
- [ ] Licenses: GPL-3.0-or-later for VODKA/Tequila with accessible sources; MIT for Bease; third-party notices.
- [ ] SHA-256 hash published in the Release and in `version.json`.
- [ ] No unauthorized external network; no telemetry.
- [ ] Verify that `Bease-v0.3.7.zip` and the user's real data stay intact during the build.

---

## 📋 Publishing on GitHub (once the `.exe` exists)

1. Upload the contents of this folder to the `main` branch.
2. Create a Release tagged `v0.3.8` (or the applicable version) and attach `Bease.exe` as an asset.
3. Update `version.json` (`version`, `notes`, `download_url`, `vodka` if changed) and `CHANGELOG.md`.
4. Test `News → Check for updates` from a previous installation.

Operational details are in [`MAINTAINERS.md`](MAINTAINERS.md).
