# 🛠️ Maintainer guide

🌐 **English** · [Español](MAINTAINERS.es.md)

This repository is the public channel of **Bease** (documentation, update manifest and Releases). Large binaries are **not** stored in git: they go up as GitHub Releases assets. The documentation is bilingual: English (`*.md`, primary language) and Spanish (`*.es.md`).

---

## 📤 Uploading this folder to the repository (manual)

> These commands are run by the maintainer; the assistant does not commit or push.

```powershell
cd "<local-path-where-you-copied-BEASE-AUTO>"
git init
git branch -M main
git add .
git commit -m "docs: Bease 0.3.7 description, credits and documentation (EN/ES)"
git remote add origin https://github.com/hgsx-frame/BEASE.git
git push -u origin main
```

The `hgsx-frame/BEASE` repo is empty right now (`main` with no commits), so the first push creates the branch.

### 🕵️ Staying anonymous when publishing

The files in this repository are cleaned of personal data (no user paths, no emails, no real IPs, no tokens, and screenshots with simulated data sanitized). To avoid leaking your identity when committing:

```powershell
git config user.name "hgsx-frame"
git config user.email "<your-id>+hgsx-frame@users.noreply.github.com"
```

- Use GitHub's **noreply** email (or a disposable one) as `user.email`: the commit publishes that email.
- Check that your GitHub, Discord and Ko-fi profiles do not show your real name, photo or personal data if you want to stay anonymous.
- Do not upload logs, `settings.ini`, `prefs.json`, saves or your own screenshots without sanitizing them first.

### Recommended repo metadata

- **Description:** `🧊 Bease — the ultimate launcher. Everything included, just enjoy. Free for Windows: profiles, mods, online, monitor and performance. A single unsigned .exe from GitHub.`
- **Website:** https://github.com/hgsx-frame/BEASE/releases/latest
- **Topics:** `bease`, `game-launcher`, `vodka`, `launcher`, `windows`, `python`, `pywebview`, `menyoo`, `tequila`, `free`
- Enable **Releases** and **Issues**.

---

## 🧾 `version.json` manifest (read by Bease)

URL configured in the app (`update_config.json`):
`https://raw.githubusercontent.com/hgsx-frame/BEASE/main/version.json`

Fields used by `check_update()`:

| Field | Purpose |
|---|---|
| `version` | Latest published version. Bease warns if it is higher than the installed one. |
| `notes` | Summary shown in News. |
| `download_url` | Download URL for the Bease update. |
| `changelog` | List of `{version, date, title, changes[]}`. |
| `vodka.version` / `vodka.notes` / `vodka.download_url` | VODKA update (ZIP containing `vodka.exe`). |

> ⚠️ The 0.3.7 app can only apply Bease updates as a **ZIP** containing `Bease.py` and `bease_server.py` (`apply_bease_update`). The current `download_url` points to `archive/refs/heads/main.zip`, intended for when the repo contains the app package. While this repo holds documentation only, **do not bump the version** in `version.json` until a valid Release exists; when the single `.exe` is ready, the backend will be adapted to download the `.exe` (see [`BUILD_EXE.md`](BUILD_EXE.md)).

---

## 🚀 Release checklist (when the version changes)

1. [ ] Build and test in a sandbox (integrity, hashes, E2E).
2. [ ] Create a GitHub Release tagged `vX.Y.Z`.
3. [ ] Attach `Bease.exe` (unsigned) and, if applicable, the VODKA payload.
4. [ ] Compute the `.exe` SHA-256 and put it in the Release notes.
5. [ ] Update `version.json` (`version`, `notes`, `download_url`, `changelog`, `vodka`).
6. [ ] Update `CHANGELOG.md`, `CHANGELOG.es.md` and the README version.
7. [ ] Test `News → Check for updates` from the previous version.
8. [ ] Announce on Discord: https://discord.gg/uRyqwdjZH

---

## 🧭 Project rules

- Bease is **free**; no ads and no payments.
- No game files and no personal data in the repo.
- Respect the licenses: MIT for Bease; GPL-3.0-or-later for VODKA/Tequila and derivatives (with sources available); MIT for Menyoo Online.
- Do not sign the `.exe` unless the maintainer decides otherwise later; if it is ever signed, document the certificate and update README/BUILD_EXE.
- Users' personal data (tokens, `settings.ini`, saves, logs) **never** goes into the repository.
