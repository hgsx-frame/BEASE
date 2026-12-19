MENYOO ONLINE (v4.3.1) - Standalone Server Browser & Dedicated Server
=======================================================================

WHAT IS INSIDE:
- menyoo-online-launcher.exe  Desktop Server Browser, Character & Host Launcher
- menyoo-server.exe           Dedicated Multiplayer Server (SQLite + Lua 5.4)
- bins\online\dxgi.dll        Online-Only client DLL (zero trainer cheats)
- Update-Menyoo-Online.cmd    1-click updater (preserves profile, server.toml, DB & Lua resources)
- resources\freeroam-core\    Example freeroam Lua resource (/tp, /car, /pay, /inv)
- resources\rp-starter\       Example roleplay Lua resource (paycheck, /shop, /buy, /me)
- docs\DEDICATED_SERVERS.md   Dedicated server setup, server.toml & SQLite guide
- docs\LUA_SCRIPTING.md       Lua 5.4 server scripting reference

QUICK START (PLAYERS):
1. Extract this entire folder anywhere on your PC.
2. Open menyoo-online-launcher.exe.
3. In the Settings tab, select your DirectX 12 runner .exe (and choose
   dxgi.dll or ersion.dll coexistence if you already use another DXGI mod).
4. Open the Servers tab, pick a server, and click Join.

QUICK START (SERVER HOSTS):
- Windows (GUI): Open the Host tab inside menyoo-online-launcher.exe and click Start Server.
- Windows (CLI): Run .\menyoo-server.exe once to generate server.toml, edit it, and run again.
- Ubuntu Linux:  Run sudo bash scripts/deploy-server-ubuntu.sh (see docs\DEDICATED_SERVERS.md).

Community & support: https://discord.gg/P5yrCNCDFT
