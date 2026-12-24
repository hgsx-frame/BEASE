# ❓ Frequently asked questions

🌐 **English** · [Español](FAQ.es.md)

> ⚠️ **VODKA has been withdrawn** following a copyright (DMCA) claim and can no longer be downloaded. Bease does not include or install it. Other launchers (Larp More Better, Tequila, VIctory Bogdy) can be installed from the **Launchers** page; a VODKA copy you already have installed keeps working.

### 🧊 What is Bease?
The ultimate launcher: a free desktop app for Windows 10/11 (x64) with its own UI to launch your game with ready-made profiles, tune the image, monitor fps and VRAM, manage mods and saves, backups, online play with Menyoo DX12 and friends — all in one place. It is migrating its engine to **Tequila v0.4.1** (renamed and redesigned as Bease).

### 💸 Is it free?
Yes. Bease is free with no paid features. The Ko-fi tip is completely optional.

### ⚠️ Why does Windows warn me when opening the `.exe`?
Because the `.exe` is **unsigned**: there is no commercial code-signing certificate. Windows SmartScreen warns about new executables without reputation. Click **"More info" → "Run anyway"** only if you downloaded it from the official GitHub Releases. A signature does not guarantee that a program is safe; always download from the official repo.

### 📦 When will the single `.exe` be available?
The agreed format is a single unsigned `Bease.exe` downloaded from GitHub Releases. It is still in preparation (the "bease-exe" round); meanwhile version 0.3.7 ships as a portable ZIP with `Abrir Bease.cmd`. See [`BUILD_EXE.md`](BUILD_EXE.md).

### 🔄 How does Bease update?
From **News → Check for updates**: Bease reads `version.json` from this repository and shows the Bease release notes. In the ZIP version, the update is applied when Bease closes and Bease reopens itself. With the single `.exe`, the updater will download the new executable from GitHub Releases and apply it without reinstalling anything.

### 🎮 Does Bease include the game?
No. Bease **does not include** game files, code, assets or save games. You need your own copy of the game. It is not affiliated with the game's developers or publishers either.

### 🍾 What happened to VODKA?
It was withdrawn following a copyright (DMCA) claim and can no longer be downloaded. Bease does not include or install it. You can install Larp More Better, Tequila or VIctory Bogdy from the **Launchers** page. A VODKA copy you already have installed keeps working.

### 🧩 What is Tequila and what changes?
**Tequila v0.4.1** is a D3D12 runtime and its own launcher (GPL-3.0-or-later) that Bease is adopting as its new engine, renamed and redesigned as Bease. It also brings a new appearance model (Light/Dark × Pink `#f26bd0` / Green `#83ff1f` / default Blue), new icons per color and mode, a fade animation when switching themes, a visibly marked selection in the wizard and a fixed window with no maximize or fullscreen. This adoption is **in progress** in the "Tequila→Bease" round.

### 🎨 What themes does Bease have?
Right now: **Light**, **Dark**, **Bubblegum pink** and **Lime green**. With the Tequila→Bease redesign it will move to two axes: **mode** Light / Dark and **UI color** Pink / Green / Blue (default).

### 🌐 How do I play online?
From the **Online** tab (Menyoo): you need a **Discord account** and **Menyoo DX12 4.3.1** installed (Bease installs it into `mods` from News/Online). Create or join a room with a code. To invite a friend, use **Invite friends** (sends the invite through Discord or copies the room code). In **Friends** you can add Bease friends (`bease1.…`) and create private rooms.

### 👥 Does inviting friends work?
The invite is sent through Discord RPC (`ACTIVITY_INVITE_USER`) and, if that fails, Bease copies the room code so you can share it by hand. It is verified with mocks and automated tests; the real test with two Discord accounts is pending user confirmation.

### 🧩 Can I install mods that are not ZIP files?
Yes. In **Mods** you can install a **ZIP**, a **single file** (`.asi`, `.dll`, `.ini`…) or a whole **folder** with subfolders. You can also browse the ViceMods and PortWatch catalogs; if a download is not allowed, only a preview or link is shown.

### 💾 Can I take my settings with me or switch from another launcher?
Yes. In Settings you can **export the configuration** to a ZIP (`settings.ini`, `prefs.json`, `config.json`, `manifest.json`, no secrets or tokens) and **migrate the configuration** from VODKA or MioLauncherVI (automatic detection or by choosing the folder). A preview is shown and only valid values are applied, with a prior backup.

### 🖥️ What PC do I need?
Windows 10/11 x64, WebView2, a DirectX 12 GPU (minimum NVIDIA RTX or AMD RX 6000+ with 8 GB+ VRAM), 16 GB RAM (32 GB ideal) and disk space. On the verification machine (RTX 4060 8 GB, Ryzen 7 5800X, 32 GB), Bease's estimate and the real performance are in [`PERFORMANCE.md`](PERFORMANCE.md).

### 🔊 Is there any telemetry?
No. Bease only uses the network for what it needs: updates (GitHub), Discord (login/invites), Menyoo relays and authorized web-mod catalogs. The rating survey on the 4th/5th launch only adds 1 to an anonymous counter, with no personal data.

### 💬 Where do I suggest ideas or report bugs?
- 💡 Suggestions and feedback: https://discord.gg/uRyqwdjZH (also the **Suggestions** button in the app footer)
- 🐞 Bugs: https://github.com/hgsx-frame/BEASE/issues
