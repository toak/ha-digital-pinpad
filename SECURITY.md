# Security and deployment notes

Use a maintained Home Assistant Core release. The guest listener is for private networks only. Keep the port closed to the Internet and prefer an explicit subnet and firewall rules. A shared LAN is not a trusted identity or proof of proximity. Retain independent physical entry and exit. Protect HA administrator accounts, backups, scripts, notification targets and mobile devices.

## Version 0.7.0

Read the [storage and restore instructions](README.md#version-070) before upgrading. Existing installations remain in recoverable mode unless explicitly changed. Keep encrypted backups and the emergency kit in separate secure locations. A readable backup can expose recoverable credentials. Rotate them after suspected disclosure.

Review unsupported or outdated Core versions before deployment. Scheduled CI runs isolated regressions and verifies the bundled QR source digest. Dependabot monitors GitHub Actions and test dependency manifests, which mirror selected Core packages at release time. These checks do not inspect an installed HA environment. Review Core advisories and upstream QR releases separately. No CI manifest is installed by HACS.

## Historical review for 0.5.0 — 2026-12-24

The review covered guest and administrator boundaries, PIN lifecycle and schedules, opening authorization, notification action re-use and expiry, plaintext disclosure, TLS rotation, new entity permissions, and direct dependencies. It used isolated tests with simulated HA services and local HTTPS certificates. It was not an independent penetration test, an audit of every transitive package or a test of a particular HA installation.

| Component | Check |
| --- | --- |
| Bundled QR generator | Python source matches [Nayuki v1.8.0](https://github.com/nayuki/QR-Code-generator/blob/v1.8.0/python/qrcodegen.py) byte for byte. License retained. |
| Core-managed packages | [HA Core 2026.12.3 pins](https://github.com/home-assistant/core/blob/2026.12.3/requirements.txt) include aiohttp 3.14.5, cryptography 50.0.2, Pillow 13.0.0 and probatio 0.13.0. Older Core versions differ. The app does not override them or download packages at runtime. |
| Advisory review | Checked [aiohttp](https://github.com/aio-libs/aiohttp/security/advisories), [cryptography](https://github.com/pyca/cryptography/security/advisories), [Pillow](https://github.com/python-pillow/Pillow/security/advisories), and [HA](https://github.com/home-assistant/core/security/advisories). The two November aiohttp advisories GHSA-jm3w-gw2p-xjfj and GHSA-5pv8-vvhc-h7jv list affected versions through 3.14.3. Pillow GHSA-xvh5-g6gv-559v lists versions through 12.3.0. This is a point-in-time comparison, not a clean bill of health. |
| Frontend | Local static JavaScript and CSS, no third-party CDN or tracking scripts. Playwright is a development-only browser test dependency. |

## Important residual risks

- In recoverable mode, a recoverable PIN and its decryption key reside in the same private HA storage. Anyone who obtains a readable copy can recover stored PINs. Restrict backups and rotate guest codes after suspected disclosure.
- A PIN invitation contains a real credential. Sharing moves it outside HA. Use limited validity and revoke it if misdirected. Never post credentials or action identifiers in issues.
- Bell approvals trust the configured Companion user, device registration and HA event context. Device unlock is requested by the client, not independently attested by HA. A notification alone cannot identify the visitor. Keep this option off unless appropriate.
- Script contents, aliases and automations are controlled by HA. Verify that every bell script is harmless and every opener only operates the intended target. A contact or cover state can be delayed or inaccurate.
- Global throttling can temporarily lock out legitimate guests. An administrator can clear persistent attempt counters; short HTTP limits remain. A physical fallback is essential.
- The certificate checker validates local key pairing, validity dates and primary SAN. It does not replace browser trust checking. Use only a trusted local logo and keep HA updated.

Report suspected issues privately to the repository owner, with redacted reproduction details. Avoid testing against an occupied or operational access point.
