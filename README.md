# Bease

**English** · [Español](README.es.md)

Bease is a free desktop launcher for Windows 10 and 11 (x64). From one window you start your game, set up graphics and controls, manage mods and saves, and play online. It comes in two designs, Snow and Solid, in Spanish and English.

**Download:** [Bease-Setup.exe](https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease-Setup.exe) · [all releases](https://github.com/hgsx-frame/BEASE/releases)

Bease contains no game files. You need your own copy of the game.

## What it does

- **Play** with Series X or Series S presets, stop the game and follow its status. Open or close the game from a controller (hold L1+R1+L2+R2, or LB+RB+LT+RT, for 5 seconds).
- **BEngine**, Bease's own engine, is included from 1.0.7. It is a modified version of Darner (GPL-3.0), works with Menyoo and only starts while Bease is running.
- **Other launchers:** install Larp More Better, Tequila or VIctory Bogdy from their authors' own releases.
- **Settings:** graphics editor, the full settings list, profiles and backups.
- **Controls:** keyboard, mouse and controller bindings for BEngine.
- **Mods:** install a ZIP, a file or a folder, turn mods on and off, delete them with a backup, and browse online mod catalogues.
- **Online:** Menyoo Online rooms with or without cheats, friends and invites (Discord sign-in), the SixM server list and AmericasM. SixM and AmericasM need a launcher they support; AmericasM does not work with BEngine.
- **Performance:** hardware detection, an estimate for your PC, a live monitor, a troubleshooter and a list of open apps you can close.
- **Saves and settings** backup and restore.
- **Look:** light and dark themes, colours, animated backgrounds, sounds.

## Install

1. Download `Bease-Setup.exe` from the [latest release](https://github.com/hgsx-frame/BEASE/releases/latest).
2. Run it and accept the licence. The default folder is `Bease` on your Desktop; you can choose another. No administrator rights are needed.
3. If the Microsoft Visual C++ 2015-2022 x64 runtime is missing, the setup offers to open [Microsoft's download](https://aka.ms/vs/17/release/vc_redist.x64.exe). BEngine needs it.
4. Open Bease and follow the first-run assistant. To use BEngine, open **Launchers** (in the Snow design it is a section of the **Update** page) and press **Use** on its card, then **Download DLSS** (NVIDIA) or **Download FSR** (AMD). Those files are not included.

**Already on 0.7?** Do not run the setup: update from inside Bease, on the update page. Bease closes, applies the update and opens again.

## The Windows SmartScreen warning

Bease is **not signed**: there is no code-signing certificate. Windows therefore cannot tell who published the file and may show "Windows protected your PC". The warning does not mean that the file is harmful, and it does not mean that it is safe.

If you decide to run it: check that you downloaded it from `github.com/hgsx-frame/BEASE`, compare the SHA-256, then choose **More info** and **Run anyway**. Do not turn off your antivirus.

## Check the SHA-256

Every release publishes `SHA256SUMS.txt`. In PowerShell, in your download folder:

```powershell
Get-FileHash .\Bease-Setup.exe -Algorithm SHA256
```

The value must match the line for `Bease-Setup.exe`. If it does not, do not run the file.

## Requirements

- Windows 10 or 11, 64-bit.
- A DirectX 12 graphics card with mesh shaders: NVIDIA RTX or AMD Radeon RX 6000 or newer, with 8 GB of video memory or more. NVIDIA RTX is the tested configuration.
- 16 GB of RAM or more.
- Your own copy of the game.
- WebView2 (part of Windows 11 and of up-to-date Windows 10). Without it Bease opens in Edge or Chrome.

## What Bease connects to

- GitHub and the authors' servers: updates and launcher downloads. DLSS and FSR files when you ask for them, and Menyoo files.
- If you turn on Frame Warp with another launcher, NVIDIA's `nvngx_latewarp.dll` is downloaded from a third-party GitHub release and checked by SHA-256.
- Discord, Menyoo, SixM and the mod catalogues when you use those features.
- An anonymous counter (`abacus.jasoncameron.dev`) that adds 1 each time Bease starts, and 1 if you answer the "Are you enjoying Bease?" question.
- A friends status server: it receives whether you are in the launcher, in story mode or online, and the room name, under an identifier derived from your friend card.
- When you host a room, Bease can add a Windows firewall rule and open the port on your router (UPnP).

## Where your files are

Bease keeps its settings in the `datos` folder inside the folder where it is installed. BEngine keeps your saves, settings and mods in `%LOCALAPPDATA%\BeaseEngine`, which updating or uninstalling Bease does not remove.

## VODKA

Bease does not include or download VODKA. A copy you already installed stays listed and you can still use or remove it. Bease does not include "VODKA Continued" either: there are warnings of possible viruses and we cannot verify that it is safe.

## Licence

**The Bease launcher is closed source** from version 1.0.7. It is free to use under [LICENSE.txt](LICENSE.txt). Versions up to 0.7 were published under the MIT licence and remain under it.

**BEngine is open source** under GPL-3.0-or-later: its source code is at [hgsx-frame/BEngine](https://github.com/hgsx-frame/BEngine).

Third-party components keep their own licences: see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

Bease is not affiliated with or endorsed by the game's developer or publisher, NVIDIA, AMD, Intel or Microsoft. All trademarks belong to their owners. Use it at your own risk.

## Community

[Discord](https://discord.gg/uRyqwdjZH) · [Optional tip on Ko-fi](https://ko-fi.com/S2P42COIXY)
