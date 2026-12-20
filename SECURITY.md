# 🔐 Security

🌐 **English** · [Español](SECURITY.es.md)

## Supported versions

| Version | Support |
|---|---|
| 0.4.0 (current, portable ZIP) | ✅ |
| Older (0.1.x, 0.2.0, 1.0.0) | ❌ superseded |

## 📣 How to report a security issue

- Use **GitHub Security Advisories** (private report) at https://github.com/hgsx-frame/BEASE/security/advisories/new.
- If you can't, let us know on the project's Discord: https://discord.gg/uRyqwdjZH (do not post exploitable details in public channels).
- Include: Bease version, steps to reproduce, impact and evidence (logs/screenshots without tokens or personal data).

Do not disclose vulnerabilities publicly until they have been fixed.

## 🛡️ Security model and honest notes

- **Bease is free and unsigned:** the single `.exe` (when published) and the binaries in the ZIP carry no Authenticode signature. Windows SmartScreen may warn. Always download from https://github.com/hgsx-frame/BEASE/releases and compare the SHA-256 published with each Release.
- **Network:** Bease should only contact GitHub (updates), Discord (login/invites), Menyoo relays and authorized web-mod catalogs (ViceMods, PortWatch). Any other external connection is a bug.
- **Secrets:** Bease contains no tokens, passwords or keys. Configuration/log exports must not contain `online_settings.json`, tokens or friend identities.
- **Local data:** preferences and backups live in `%LOCALAPPDATA%\Bease`. The repo must never contain `settings.ini`, `prefs.json`, saves, logs or real identities.
- **Scope:** vulnerabilities in VODKA, Tequila or Menyoo should also be reported to their upstream projects (see [`CREDITS.md`](CREDITS.md)).
