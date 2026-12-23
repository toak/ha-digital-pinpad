# Digital PIN Pad for Home Assistant

Guest Wi-Fi access to a door opener and a doorbell, without an account or app for the guest. The custom integration runs a small separate **HTTPS server inside Home Assistant**, not a separate container or publicly registered Home Assistant route.

> **Experimental 0.1.8** — physical access is security-sensitive. First test with harmless helper scripts, keep a physical key and ordinary doorbell as fallbacks. This experimental release has not been independently security-audited or tested on a live Home Assistant instance. Do not expose it to the Internet.

## Features
- Includes a local keypad brand icon for Home Assistant 2026.3 and newer.
- Locally generated QR code in the Configure menu, with printable page and downloadable PNG; six-digit custom or random guest PINs (existing eight-digit grants remain usable).
- All IPv4 interfaces by default; optional private bind address and client-subnet restrictions, with detected values shown for reference.
- Admin-only management panel within Home Assistant, with native light/dark theme colors, responsive layout, PIN creation/reveal/revocation, activity history and locally rendered QR code. Sidebar shortcut can be hidden in the HA user profile.
- Optional expiry (1–30 days or no expiry), optional usage limits and individual/bulk revocation.
- Separate **Klingeln** action without PIN.
- Requests accepted from private IPv4 source addresses, optionally restricted to one explicitly allowed subnet; no forwarded IP headers.
- Dedicated port, TLS required, no access tokens in the browser, no CORS, exact host allow-list and matching origin checks.
- Memory-hard PIN hashing; request limits before PIN verification; no PINs in the audit log.
- Audit log of guest access commands, not physical door state. Optional automation events.
- PIN access is enabled by default for new installations (no PINs exist until you create them). Existing on/off settings are retained. The bell is independent of the PIN access toggle.
- No geolocation, public website, additional server, cloud dependency, or external frontend assets.

## Installation

### HACS
1. Open HACS → three-dot menu → Custom repositories.
2. Add `https://github.com/toak/ha-digital-pinpad` as **Integration**.
3. Download Digital PIN Pad and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration → Digital PIN Pad**.

If HACS installation is unavailable, copy the folder `custom_components/digital_pinpad` from this repository into `/config/custom_components/` and restart HA.

### Example configuration — replace the examples with your own values

| Field | Example |
|---|---|
| Door opener | `script.guest_door_opener` (or a suitable button/lock) |
| Doorbell | `script.guest_ring_bell` (or button) |
| IPv4 listen address (optional) | `0.0.0.0` (default; all IPv4 interfaces) |
| Allowed private IPv4 subnet (optional) | Blank (default; any private IPv4 source) |
| HTTPS port | `8787` |
| Guest URL | `https://door.example.net:8787` |
| Additional allowed hostnames (optional) | `door2.example.net`, or leave blank |
| Certificate chain | `/ssl/fullchain.pem` |
| Private key | `/ssl/privkey.pem` |

New installations listen on `0.0.0.0` (all IPv4 interfaces) by default, so startup does not depend on HA's exact IP. Optionally enter a specific private IPv4 address. Leave the allowed subnet blank to permit requests from any RFC 1918 private IPv4 source (10/8, 172.16/12, 192.168/16); public, loopback, link-local, carrier-grade NAT and IPv6 source addresses are rejected. Set a specific CIDR, such as `192.168.30.0/24`, to restrict clients to a particular network. Home Assistant's detected address and network prefix are shown for reference. Existing installations retain their saved settings; use Reconfigure to change them. A DHCP reservation remains useful for stable DNS resolution.

Use the guest URL as the primary QR-code address. Additional exact hostnames are comma-separated, without scheme or port; the same configured HTTPS port is used. Each hostname must resolve to HA and be covered by the TLS certificate. A POST request must have an Origin matching the specific allowed Host through which it was opened. Wildcard hosts are not supported.

If your opener is a relay switch, use an existing tested momentary-opening script as the target rather than leaving the switch energized. The bell must be a different action that **never opens the door**, e.g. a script that sends your phone a notification. You may also use an existing physical bell action if available.

If HA is installed in a container, use appropriate container networking for the dedicated port. An explicit bind address must exist within HA's network namespace. The default listener accepts TCP connections on all IPv4 interfaces; the application rejects disallowed source addresses before any page or action is served. Restrict connectivity using your firewall/router as well. Do not bind the HA administration port (8123).

### TLS, DNS and guest network

A trusted HTTPS certificate is mandatory even on the guest network. The certificate must match the name used by the phone, cover the full trust chain, and remain within its validity period. A publicly trusted certificate issued through a DNS challenge can work with an internal-only DNS record; no HTTP port forwarding is required. An internal CA only works for guests whose phones trust it. Do not ask guests to bypass browser certificate warnings. The integration does not issue or renew certificates; use your existing TLS setup and restart/reload Digital PIN Pad after renewal. If you have no suitable domain/certificate, establish that first. Never send or commit your certificate private key.

- Configure local DNS so the HTTPS name resolves to your HA private IP for guest devices.
- Allow TCP **8787** only from the intended local network(s) to HA in your router/firewall.
- Block access to other HA ports and other LAN devices. Do not create a WAN port forward or reverse proxy/tunnel.
- Guest network isolation must allow this limited route; the web server sees the original client IPv4 address. A NAT or proxy that hides clients is not supported.
- If the guest Wi-Fi shares a subnet with other devices, the integration cannot distinguish them. Use a distinct guest VLAN/subnet if you need that separation. IPv6 is intentionally not supported for the guest server.
- With a blank subnet, private routed networks (including VPNs) may also reach the page. A private IP is not proof of physical proximity. Test from mobile data, and from unauthorized local networks when an explicit subnet is configured, to confirm rejection.

### Manage guest access

Open **Settings → Devices & services → Digital PIN Pad → Configure** to launch the management panel, or select **Digital PIN Pad** in the sidebar. The direct Home Assistant path is `/digital-pinpad`. To hide the sidebar shortcut, open your HA profile and choose **Change the order and hide items from the sidebar**; use Configure or the direct path whenever you need the panel. This is included in the existing HACS integration and is not a separate Supervisor App. Older HA frontends may open the options menu instead; choose **Open management panel** there.

The panel communicates with Home Assistant's authenticated WebSocket API, which checks administrator access on every operation. The guest HTTPS server does not serve the management panel or its API. Saved PINs are masked by default, individually revealed on demand, and hidden again after 30 seconds or when leaving the page. A QR code is rendered locally even if the guest hostname is not accessible from the administrator's network; the printable guest page still requires local connectivity.

### Create and use a PIN

Use the management panel (or the original options dialog if the panel does not load):
1. **Create guest PIN**: choose a name and a personal six-digit PIN (including leading zeros), or leave the PIN blank for a random one. Avoid obvious codes. Choose duration and opening limit; 0 days means no expiry, and 0 openings means unlimited. Use both zeros for a PIN that remains valid until revoked. The PIN can be retrieved through the administrator interface. Previously created, hashed-only PINs cannot be retrieved. Active duplicate PINs are rejected.
2. **Enable / disable door access**: check or change whether PIN access is enabled. New installations are enabled by default; no one can open the door before an administrator creates a valid PIN.
3. **Show / download QR code**: the QR code for your configured HTTPS URL is displayed in Home Assistant. Open the printable page or download the PNG. The QR code is just the HTTPS address, never a secret PIN. The printable page is also available at `/qr`, with the image at `/qr.png`, on the local PIN pad server. Both routes use the same network, TLS and host restrictions as the PIN pad. No external QR service is contacted.
4. Print the QR code. Guests first join guest Wi-Fi (optionally print a separate Wi-Fi QR), then scan the door URL. They see the keypad and doorbell button.
5. The PIN is invalid after any configured expiry or exhaustion, or immediately when revoked. Doorbell remains available independently.

Use the eye icon to reveal a saved PIN (or **View saved guest PINs** in the options dialog). The recent activity list shows up to 50 entries. Individual revoke displays the expiry and uses remaining before revocation. Bulk revoke requires its confirmation checkbox. To change the door opener, bell, network or TLS settings, open the integration entry’s three-dot menu and select **Reconfigure**. Current settings are prefilled and detected network values are shown for reference. Review any changes before saving; the existing entry and PINs are retained. Removing the integration stops the server and deletes its local credentials.

### Troubleshooting setup

If Home Assistant reports that setup failed, check the integration error in Settings → Devices & services or Settings → System → Logs. Version 0.1.3 reports which startup stage failed and includes OS error details for certificate or HTTPS listener failures. Check the bind address, port conflicts and TLS certificate/key files as applicable. Existing network settings can be corrected via **Reconfigure**. The generic custom-integration warning from Home Assistant does not itself indicate a startup failure.

If a public DNS A record points to a private LAN address but fails to resolve inside the LAN, your router may be filtering private-IP DNS answers (DNS rebind protection). For a FRITZ!Box, add an exception for the exact guest hostname under the router's DNS-Rebind-Schutz settings, not for the entire domain, and retain general protection. No WAN port forward is required.

## Automation events
- `digital_pinpad_opening` with `guest` and `dispatched` (boolean): issued/failed door command; not a physical confirmation.
- `digital_pinpad_bell` with `dispatched` (boolean): results of bell action.
  
Create automations such as sending a mobile notification; do not make an event trigger a second door opening. The door opener is called by the integration itself.

## Security model and limitations
This is supplementary guest access, not a certified access-control system. Anyone on the permitted network can see the keypad and ring; the PIN is the door credential. Guest PINs are verified against scrypt derivations. New PINs additionally have a recoverable encrypted copy for administrators. The encryption key is stored in the same private HA storage, so anyone with access to that storage or a backup can recover these PINs. Older hashed-only PINs cannot be displayed. Newly created PINs have six digits; older eight-digit PINs remain usable until expiry, exhaustion or revocation. Chosen six-digit PINs and permanent grants increase guessing and long-term exposure risks; use random PINs and limited duration/uses whenever possible. A salt and current hashes live in private HA storage, so protect HA backups and administrator accounts; a stolen storage file could still support an offline attack. Short PINs do not replace strong credentials for general accounts.

Six PIN submissions per source IP and 18 total in five minutes; two bell submissions per source and four total per minute. Limits include successes to bound exposure, are in-memory and reset upon HA restart; a guest on the network could temporarily block the keypad. An opening use is reserved to storage before dispatch; failed or uncertain commands may also consume a use. A successful response means HA accepted the configured command, not that the physical door opened. Only a separate door contact could confirm the latter. No PIN, IP, or location is recorded in the activity log. Recent log retention is 200 entries. The management API and integration settings require authenticated HA administrator access; the sidebar requirement is not the security boundary. The guest page has no access to the management commands. A guest receives no HA account or token.

## Pre-use checklist
- [ ] Use a test script that toggles a harmless helper before selecting the real opener.
- [ ] Confirm public/mobile-data clients cannot use the page and that the router does not forward port 8787. If a custom subnet is configured, verify other private subnets are also rejected.
- [ ] Check the same address works with no HTTPS warning on an iPhone and Android phone in guest Wi-Fi.
- [ ] Verify disabled access, correct and incorrect PIN, expiry, usage limit, revocation, restart, and repeated bell presses.
- [ ] Verify bell action never opens the door and that door action pulses rather than latches.
- [ ] Keep ordinary access/egress and a fallback key working if power, Wi-Fi or HA fails.

## Development
Python standard library, Home Assistant's aiohttp, voluptuous and cryptography; no added runtime packages. QR encoding uses the bundled [Project Nayuki QR Code generator v1.8.0](https://github.com/nayuki/QR-Code-generator/tree/v1.8.0) (MIT license; original notices are retained in `vendor/qrcodegen.py`). Core and web API tests can run outside HA with `python -m unittest discover -s tests -v` (requires aiohttp and cryptography). Run the dependency-free JavaScript logic test with `node tests/test_panel_logic.cjs`. Run the optional browser smoke test with Playwright and a working Chromium installation (`CHROMIUM_PATH=/path/to/chromium node tests/test_panel.cjs`). Real HA installation and the custom panel/config flow must still be verified before operational use. No real credentials or configuration belong in this repository.
