# Digital PIN Pad for Home Assistant

Guest Wi-Fi access to a door opener and a doorbell, without an account or app for the guest. The custom integration runs a small separate **HTTPS server inside Home Assistant**, not a separate container or publicly registered Home Assistant route.

> **Experimental 0.1.3** — physical access is security-sensitive. First test with harmless helper scripts, keep a physical key and ordinary doorbell as fallbacks. This experimental release has not been independently security-audited or tested on a live Home Assistant instance. Do not expose it to the Internet.

## Features
- Permanent guest URL for a printed QR code; eight-digit random guest PINs.
- Automatic detection of the local IPv4 address and subnet during initial setup, with editable values.
- Configuration and administration from the Home Assistant integration's Configure menu.
- Expiry (1–720 hours), usage limits and individual/bulk revocation.
- Separate **Klingeln** action without PIN.
- Guest page only reachable from the explicitly allowed private IPv4 subnet; no forwarded IP headers.
- Dedicated port, TLS required, no access tokens in the browser, no CORS, exact host and origin checks.
- Memory-hard PIN hashing; request limits before PIN verification; no PINs in the audit log.
- Audit log of guest access commands, not physical door state. Optional automation events.
- PIN access starts disabled. Bell is independent of the PIN access toggle.
- No geolocation, public website, additional server, cloud dependency, or external frontend assets.

## Installation

### HACS
1. Open HACS → three-dot menu → Custom repositories.
2. Add `https://github.com/toak/ha-digital-pinpad` as **Integration**.
3. Download Digital PIN Pad and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration → Digital PIN Pad**.

If HACS installation is unavailable, copy the folder `custom_components/digital_pinpad` from this repository into `/config/custom_components/` and restart HA.

### Example configuration — review the detected addresses and replace other examples with your own

| Field | Example |
|---|---|
| Door opener | `script.guest_door_opener` (or a suitable button/lock) |
| Doorbell | `script.guest_ring_bell` (or button) |
| HA bind IP (auto-filled) | `192.168.10.20` |
| Allowed local IPv4 subnet (auto-filled) | `192.168.10.0/24` |
| HTTPS port | `8787` |
| Guest URL | `https://door.example.net:8787` |
| Certificate chain | `/ssl/fullchain.pem` |
| Private key | `/ssl/privkey.pem` |

During initial setup, Digital PIN Pad uses Home Assistant's enabled network adapters to suggest a private IPv4 address and its actual subnet (including its network prefix). It prefers a unique default-route address. Review the prefilled values before submitting; either can be overridden. If there is no suitable unambiguous interface, enter both manually. For a separate guest Wi-Fi/VLAN, override the allowed subnet with the guest subnet. The confirmed configuration is stored, not silently changed on restart. A DHCP reservation for HA is recommended. Existing installations retain their saved network settings.

If your opener is a relay switch, use an existing tested momentary-opening script as the target rather than leaving the switch energized. The bell must be a different action that **never opens the door**, e.g. a script that sends your phone a notification. You may also use an existing physical bell action if available.

If HA is installed in a container, the specified private IP must exist within HA's network namespace or the dedicated port needs appropriate container networking; avoid binding all interfaces. HA OS commonly uses host networking. Do not bind the HA administration port (8123).

### TLS, DNS and guest network

A trusted HTTPS certificate is mandatory even on the guest network. The certificate must match the name used by the phone, cover the full trust chain, and remain within its validity period. A publicly trusted certificate issued through a DNS challenge can work with an internal-only DNS record; no HTTP port forwarding is required. An internal CA only works for guests whose phones trust it. Do not ask guests to bypass browser certificate warnings. The integration does not issue or renew certificates; use your existing TLS setup and restart/reload Digital PIN Pad after renewal. If you have no suitable domain/certificate, establish that first. Never send or commit your certificate private key.

- Configure local DNS so the HTTPS name resolves to your HA private IP for guest devices.
- Allow TCP **8787** from the guest subnet to HA's exact private IP in your router/firewall.
- Block access to other HA ports and other LAN devices. Do not create a WAN port forward or reverse proxy/tunnel.
- Guest network isolation must allow this limited route; the web server sees the original client IPv4 address. A NAT or proxy that hides clients is not supported.
- If the guest Wi-Fi shares a subnet with other devices, the integration cannot distinguish them. Use a distinct guest VLAN/subnet if you need that separation. IPv6 is intentionally not supported for the guest server.
- Access is reachable only while connected to the appropriate Wi-Fi. Test from mobile data and other subnets to confirm rejection.

### Create and use a PIN

Open the integration's **Configure** menu:
1. **Create guest PIN**: choose a name, duration and opening limit. Copy the generated PIN when shown (it cannot be displayed again).
2. **Enable / disable door access**: turn PIN access on when ready.
3. **URL for QR code**: copy the URL and generate a static QR code using a trusted offline QR generator. The QR code is just the HTTPS address, never a secret PIN.
4. Print the QR code. Guests first join guest Wi-Fi (optionally print a separate Wi-Fi QR), then scan the door URL. They see the keypad and doorbell button.
5. The PIN is invalid after expiry/exhaustion or immediately when revoked. Doorbell remains available independently.

Use the activity menu to view the recent operations. Individual revoke displays the expiry and uses remaining before revocation. Bulk revoke requires its confirmation checkbox. To change the door opener, bell, network or TLS settings, open the integration entry’s three-dot menu and select **Reconfigure**. Current settings are prefilled and detected network values are shown for reference. Review any changes before saving; the existing entry and PINs are retained. Removing the integration stops the server and deletes its local credentials.

### Troubleshooting setup

If Home Assistant reports that setup failed, check the integration error in Settings → Devices & services or Settings → System → Logs. Version 0.1.3 reports which startup stage failed and includes OS error details for certificate or HTTPS listener failures. Check the bind address, port conflicts and TLS certificate/key files as applicable. Existing network settings can be corrected via **Reconfigure**. The generic custom-integration warning from Home Assistant does not itself indicate a startup failure.

## Automation events
- `digital_pinpad_opening` with `guest` and `dispatched` (boolean): issued/failed door command; not a physical confirmation.
- `digital_pinpad_bell` with `dispatched` (boolean): results of bell action.
  
Create automations such as sending a mobile notification; do not make an event trigger a second door opening. The door opener is called by the integration itself.

## Security model and limitations
This is supplementary guest access, not a certified access-control system. Anyone on the permitted network can see the keypad and ring; the PIN is the door credential. An eight-digit random PIN is stored as a scrypt derivation, never plaintext. A salt and current hashes live in private HA storage, so protect HA backups and administrator accounts; a stolen storage file could still support an offline attack. Short PINs do not replace strong credentials for general accounts.

Six PIN submissions per source IP and 18 total in five minutes; two bell submissions per source and four total per minute. Limits include successes to bound exposure, are in-memory and reset upon HA restart; a guest on the network could temporarily block the keypad. An opening use is reserved to storage before dispatch; failed or uncertain commands may also consume a use. A successful response means HA accepted the configured command, not that the physical door opened. Only a separate door contact could confirm the latter. No PIN, IP, or location is recorded in the activity log. Recent log retention is 200 entries. Configuration and PIN management use HA's administrator settings. A guest receives no HA account or token.

## Pre-use checklist
- [ ] Use a test script that toggles a harmless helper before selecting the real opener.
- [ ] Confirm forbidden source subnet and mobile-data clients cannot access port 8787; disable any public port forwarding.
- [ ] Check the same address works with no HTTPS warning on an iPhone and Android phone in guest Wi-Fi.
- [ ] Verify disabled access, correct and incorrect PIN, expiry, usage limit, revocation, restart, and repeated bell presses.
- [ ] Verify bell action never opens the door and that door action pulses rather than latches.
- [ ] Keep ordinary access/egress and a fallback key working if power, Wi-Fi or HA fails.

## Development
Python standard library, Home Assistant's aiohttp and voluptuous; no added runtime packages. Core and web API tests can run outside HA with `python -m unittest discover -s tests -v` (requires aiohttp). Real HA installation and its config flow must still be verified before operational use. No real credentials or configuration belong in this repository.
