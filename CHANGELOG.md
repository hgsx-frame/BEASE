# Bease — Changelog

🌐 **English** · [Español](CHANGELOG.es.md)

## v0.4.0 - 2026-12-19

- Per-room **Enable cheats** toggle when creating an online room (off by default).
- Troubleshooter: button that applies the recommended settings for errors with an automatic fix.
- Friend nicknames (and your own), synced with Menyoo.
- Bease notifications in the bottom-right corner.
- Bease-style Menyoo menu.
- Friends: Discord friends now show whether they're playing the story, in a Bease room, or just in the launcher.
- Bease friends: a friend's Discord profile picture now shows in the list when they have one linked.
- Invite to room via Discord: the button briefly disables while sending so it can't be sent twice.
- Dedicated rooms: 2-minute reserved slot to reconnect without losing your spot if the connection drops.
- Home: the Cheats button now matches Play's width, and the "All good" check has its own panel on the right.
- Fixed: the Play button could overflow past the profile selector's frame on some displays.
- **Updating from 0.3.7:** close Bease after pressing update so it gets applied.

## 🚧 In development (after v0.3.7)

> Changes already integrated in the working tree plus the round in progress. The number of the next release will be confirmed when the single `.exe` is published.

### "siguientes-cambios" round (2026-12-19)
- Launcher launch steps without green or orange: theme blue with contrast ≥4.5:1.
- Two new GUI-only themes: **Bubblegum pink** and **Lime green** (the VODKA overlay keeps its 2 white/black themes).
- Christmas particles at 60 fps (accumulator, capped dt, pauses on hidden tab/blur/reduced-motion, no duplicate loops).
- Monitor: key warnings and errors classified, plus a troubleshooter with direct actions.
- **Suggestions** button next to "Close app" → https://discord.gg/uRyqwdjZH; Ko-fi button untouched.
- Direct mod install: ZIP, single file or whole folder.
- Export configuration to ZIP (`settings.ini`, `prefs.json`, `config.json`, `manifest.json`, no secrets or logs).
- Migrate configuration from VODKA or MioLauncherVI: automatic detection or chosen folder, preview, backup and idempotency.
- Invite friends: Discord `ACTIVITY_INVITE_USER` RPC with fallback to copying the room code.
- Verification: E2E 560/560, backend 71/71, frontend 222/222, regressions 135/135 online and 110/110 web mods.

### "Tequila→Bease" round (in progress)
- Adoption of the **Tequila v0.4.1** engine (GPL-3.0-or-later), renamed and redesigned as Bease.
- New appearance model: **mode** Light / Dark × **UI color** Pink (`#f26bd0`) / Green (`#83ff1f`) / Blue (default).
- New icons per color and mode (local SVGs, no CDN).
- Fade animation when switching themes (~150–250 ms, respects `prefers-reduced-motion`).
- Wizard with the selected option visually and accessibly marked.
- Fixed window: no maximize, no resize and no fullscreen.
- Christmas particles at 60 fps in the new engine.
- VODKA overlay untouched: `bease-dark` only in dark mode; `bease` otherwise.

## v0.3.7 - 2026-12-18 - VODKA included with Bease overlay, Mods, wizard, dark theme and performance
- VODKA bundled in Bease: install everything in one go (`vodka.exe` recompiled with the Bease-style overlay, runtimes and Series X / Series S launchers) from the wizard or from News.
- Bease-style VODKA overlay (option 2, embedded in `vodka.exe`): intro/splash when opening the F10 menu, "BEASE | Settings" window, rounded corners, pill-style selection band and slate dark theme with emboss, white glowing text and shiny golds.
- New Mods tab: `.asi`/`.dll` plugins and folders from VODKA's mods folder; enable/disable, install ZIP and delete while keeping a backup. Locked while VODKA is open.
- Save games in Backups: export to ZIP, import with an automatic backup of the current ones and open the folder.
- First-run wizard in 5 steps: game and VODKA folders, saves, theme/fonts/sound, PC components with estimated performance and recommended profile. Can be reopened from Settings.
- Slate dark theme with emboss and bloom, 4 font packs (Snow, Moderna, Clásica, Mono) and 3 sound packs (Snow, Cristal, Retro 8-bit) in Ambience and in the wizard.
- Estimated performance based on your real hardware (GPU, VRAM, CPU and RAM) for Series X and Series S at 1080p, 1440p and 4K.
- Recommended profiles Series X (the stable one in use, stream budget 2600) and Series S (the one used before, stream budget 3200), applicable in one click with a `settings.ini` backup.
- Bease and VODKA updates from the same manifest: Bease downloads, applies on close and reopens; VODKA updates keeping mods, settings and saves.
- Launchers no longer carry `LARP_OVERLAY_THEME`: Bease passes the overlay theme (`bease` or `bease-dark`) at launch.
- Window "Bease · VODKA Control 0.3.7". Online mode left for later.

## v1.0.0 - 2026-12-18 - Final portable edition (superseded by 0.3.7)
- Portable package: bundles embedded Python and everything needed; opens with a double-click on any Windows 10/11 without installing anything.
- Fixed taskbar icon: own icon at every size (16 to 256 px) and applied directly to the window.
- VODKA folder detected and configurable in Settings: works even if VODKA lives elsewhere.
- Rating popup on the 4th or 5th launch: "Are you enjoying Bease?" with Yes / No and an anonymous shared counter.
- Cleaner UI: unnecessary cards and texts removed; simpler News.
- Built-in updates against the official repository and log export for support.

## v0.2.0 - 2026-12-18 - Snow Edition: the window dresses for winter
- Custom title bar with native drag, minimize, maximize/restore and close; the window no longer uses the Windows frame.
- Bease's own icon (white snowflake on a blue square) in the window, taskbar and tab.
- Animated intro on open: spinning snowflake, BEASE letters, SNOW EDITION in animated gold and a loading bar; can be skipped with a click.
- Full Christmas mode: garland with bulbs and baubles, Santa hat, tree in the title bar, gifts, shooting star and golden sparkles; can be disabled.
- Different synthesized sounds for hover, click, tabs, switches, dropdowns, save, error, launch and stop; volume and sound test in the Ambience popover.
- Snow with depth, wind and golden flakes at Christmas, with an option to turn it off.
- Launch animation: veil with rings, steps (prepare, launch, wait for process), progress bar, confetti and success or error result.
- New Free config tab with VODKA's 126 F10-menu settings, search box, filters (All, F10 menu, Untested, Modified) and collapsible groups.
- Full-text `settings.ini` editor with validation, warnings about unknown keys or weird values and automatic backup.
- Custom dropdown menus with glass, 3D emboss, keyboard, type-ahead search and sound; native selects removed.
- Export logs to a ZIP in `Documentos\Bease exportaciones` with logs, `settings.ini`, launchers, preferences, version, status and system summary.
- Visual polish: thicker title font, SNOW EDITION in animated gold, 3D buttons, tabs with a sliding indicator, cards with light and gentle tilt.
- Updates against the `hgsx-frame/BEASE` repository with a `version.json` manifest and download button.

## v0.1.0 - 2026-12-18 - Bease's first snowfall
- Snow-themed UI: white, gray and strong blue, 3D buttons, animated tabs and moving snowflakes.
- Home: launch VODKA on Series X or Series S, stop the game and see live status (base fps, presented fps, VRAM and reflections).
- Settings: edit `settings.ini` with validation and automatic backup; locked while VODKA is open.
- Monitor: chart of fps, VRAM vs. budget, headroom, pressure level, DLSS, water reflections and errors.
- Backups: `settings.ini` backup history with one-click restore.
- News: changelog and update checks against a `version.json` manifest in a git repo.
