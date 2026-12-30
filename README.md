# Digital PIN Pad for Home Assistant

Guest Wi-Fi access to a door opener and a doorbell, without an account or app for the guest. The custom integration runs a small separate **HTTPS server inside Home Assistant**, not a separate container or publicly registered Home Assistant route.

> **Experimental 0.7.0** — physical access is security-sensitive. First test with harmless helper scripts, keep a physical key and ordinary doorbell as fallbacks. This experimental release has not been independently security-audited or tested on a live Home Assistant instance. Do not expose it to the Internet.

## Features
- Includes a local keypad brand icon for Home Assistant 2026.3 and newer.
- Locally generated QR code in the Configure menu, with printable page and downloadable PNG; six-digit custom or random guest PINs (existing eight-digit grants remain usable).
- All IPv4 interfaces by default; optional private bind address and client-subnet restrictions, with detected values shown for reference.
- Admin-only management panel within Home Assistant, with native light/dark theme colors, responsive layout, PIN creation/reveal/revocation, activity history and locally rendered QR code. Sidebar shortcut can be hidden in the HA user profile.
- Configure multiple opening targets (e.g. entrance and garage), and assign one or more openers per PIN with custom guest-facing names. Change assignments in the administrator panel.
- Optional expiry (1–30 days or no expiry), optional usage limits and individual/bulk revocation.
- Separate **Klingeln** action without PIN.
- Optional notifications to one or more configured Home Assistant notify entities whenever a valid PIN is used to request an opening, plus optional alerts on rejected PINs.
- Requests accepted from private IPv4 source addresses, optionally restricted to one explicitly allowed subnet; no forwarded IP headers.
- Dedicated port, TLS required, no Home Assistant access tokens in the browser, no CORS, exact host allow-list and matching origin checks.
- Memory-hard PIN hashing; request limits before PIN verification; no PINs in the audit log.
- Audit log of guest access commands and checked, rejected PINs, not physical door state. Optional automation events.
- PIN access is enabled by default for new installations (no PINs exist until you create them). Existing on/off settings are retained. The bell is independent of the PIN access toggle.
- Guest access works locally without geolocation or external frontend assets. Optional mobile push delivery can depend on external services.

## Version 0.7.0

Open **Digital PIN Pad → Settings → Security review**. Check each guest, their assigned openers and any warnings. Open a guest to inspect their schedule or change access. A completed review records a timestamp. It does not remove individual risk indicators.

### Storage and sharing

- **Upgrades** preserve current PINs, permissions and reveal/share capability. No conversion is required.
- **New installations** show each PIN at creation and store only its verification digest by default. Share it immediately using **Share invitation**. The panel hides it after 30 seconds or when you leave. The Configure dialog also displays a newly created PIN once.
- To keep revealing and sharing saved codes, enable **Protection settings → Allow saved PIN reveal and sharing** before creating or replacing them. Each recoverable PIN has an encrypted copy and its key in the same HA store. Protect administrator accounts, config files, mobile devices and backups accordingly.
- Turning recovery off requires explicit confirmation. It deletes all saved display copies and the key from current storage. Existing PINs still open their assigned targets. Turning recovery back on only affects new and replaced PINs. It cannot recover old values. Historical backups and shared invitations remain sensitive.
- Optional **Require recent HA login** checks the original creation time of a normal HA login session when revealing or sharing a stored PIN, changing protection settings or starting/completing a review. Use a fresh browser sign-in within five minutes. A refreshed access token or app unlock does not qualify. Enable this only if you can sign in that way. Use the panel for protected reveals, since the Configure dialog lacks session evidence. It does not enforce a separate MFA challenge or protect an already displayed code. Ordinary guest editing and emergency revocation remain available to HA administrators.

### Restores and periodic reviews

1. Before restoring, isolate the guest listener at the firewall. Restoring a backup can bring back earlier credentials and settings, including previously revoked grants.
2. Select **Pause for restore review** immediately after restore. For unattended protection, opt into the startup hold before making backups. When saved guests exist, the hold disables PIN access and phone approvals on every restart or integration reload, including ordinary updates. A backup from before it was enabled cannot enforce this preference. There is no reliable restore-only signal here.
3. Reconcile all guests and permissions. Revoke outdated PINs and replace any exposed codes. Verify the configured scripts, phone approvals and network settings.
4. Choose **Review guest permissions → Confirm review**. Access remains disabled. Enable PIN access separately and restore local firewall access only when ready. The bell script remains available during a hold, so it must never perform an opening.

Reviews default to every 90 days. Set the interval to 0 to disable periodic reminders. The dashboard flags permanent and unlimited grants, grants covering all configured openers, codes unused for at least 90 days and legacy records without reliable usage dates. The **Security status** sensor exposes only an aggregate value. Use a Home Assistant state trigger on `review_due` or `review_required` for personal reminders. Other values are `attention` and `clear`. A clear status is not a security guarantee.

**Security history** is separate from the latest 200 activity entries. It retains up to 2,000 events for 1–365 days (default 90), pruned on startup, new events and every 15 minutes. CSV exports contain UTC timestamps, event types and opaque guest IDs. Sharing records indicate requests, not delivery. A visible share uses best-effort logging to preserve native tap handling. No event history is tamper-proof. Treat exports as private.

### Isolated guest Wi-Fi

For a separate guest VLAN, allow authenticated guest clients to reach only the HA listener IP and PIN Pad TCP port (default 8787), plus necessary infrastructure such as DNS and DHCP. Keep HA administration, other LAN devices and WAN forwarding blocked. Set the allowed subnet explicitly and keep the TLS hostname resolvable inside that network. A standard isolated FRITZ!Box guest network may require a separate firewall or VLAN-capable router to allow that single destination. Do not disable network isolation globally.

### Help improve the project

Try it with a harmless script and dummy guest. [Share feedback or report a bug](https://github.com/toak/ha-digital-pinpad/issues/new/choose). We especially welcome details about first-time setup, mobile invitation sharing and reviewing permissions. Use fictional names and remove all credentials, addresses and QR codes. See [SECURITY.md](SECURITY.md) for private reporting.

## Version 0.6.3

- Tap **Share** in guest details without revealing the PIN. The system sheet and outgoing invitation include the PIN. Choose the recipient carefully.
- Native sharing requires Web Share in the Companion App web view and a secure Home Assistant connection. If prompted, tap Share again within 15 seconds. Masked sharing never automatically copies or displays the PIN in the panel.
- If Web Share is unavailable, the masked PIN stays hidden. To use the manual selection menu, explicitly reveal it and then tap Share.

## Version 0.6.2

- **Share** requests the system share sheet. Use an HTTPS connection to the Home Assistant admin panel. An embedded browser may still lack Web Share.
- If sharing is unavailable, the panel selects the invitation for the device's text menu. It disappears when the PIN is hidden. Cancelling native sharing never copies the invitation.

## Version 0.6.1

- Use John as the guest name example in English and German.

## Version 0.6.0

- **PINs** lists guests with search and status filters. Sort by column on desktop. Tap a guest for details or use the three-dot menu for actions.
- **Activity** filters access history by guest, opener and event.
- **QR Code** previews, downloads, prints and shares the guest address without a PIN.
- **Settings** manages PIN access, opener names and state sources. Open Security for rate limits and bulk revocation.
- Create and edit forms open in centred desktop dialogs or full-screen mobile dialogs. Expand **Advanced options** for start time, schedule, notifications and greeting. Closing a changed form asks before discarding it.
- This is an admin panel update. Existing PINs, storage, guest keypad and access rules are unchanged.

## Version 0.5.3

- Use **Share invitation** immediately after creating a PIN in the panel. Choose WhatsApp, Messenger or another installed share target. The invitation includes the PIN and access details. Check the recipient before sending. If native sharing is unavailable, use the selection menu.

- Review the guest and selected openers before creating a PIN. Cancelling the panel prompt leaves the form intact.
- Dedicated guest field names and browser hints discourage credential autofill. Browsers and password managers may ignore these hints.
- In the Home Assistant options flow, enter the PIN on a separate confirmation screen.

## Version 0.5.2

- Duplicate PIN errors identify the saved guest in the admin panel. Expired, paused and exhausted entries still reserve their PINs.
- Replacing a PIN requires explicit confirmation. The activity log distinguishes replacements from other edits going forward.

- New PINs default to unlimited openings (0) in both creation forms. The default validity remains one day.
- Show submission errors next to the button, keep the masked input on rejected submissions when the form stays open, and omit unset optional schedule fields.

## Version 0.5.1

- Show missing opener and schedule errors next to the Create PIN button. Keep the entered PIN during local validation.
- After a form reset, ask for a previously typed PIN again before saving. Scroll to the new PIN or server error on submission.

## Version 0.5.0

Back up Home Assistant before updating. Check the primary HTTPS name, certificate validity and key pair first. Startup now requires the primary host in the certificate's subject alternative names, a matching key and current validity. Keep a working physical fallback. Update the integration through HACS, restart Home Assistant and refresh the admin panel.

### Guest invitations and history

- In **Create a PIN** or **Edit**, choose an optional **Valid from** date and time in the HA time zone. Nonexistent or ambiguous DST times are rejected. A day is 24 hours. Changing only the start preserves an existing expiry. Set the duration too if the new start would be after the previous expiry.
- **Notify on PIN use** defaults to on. Disabling it only suppresses that guest's ordinary usage alerts. **Greet guest by name** defaults to off. Enabling it reveals the guest label to anyone who enters that valid PIN.
- In recoverable mode, reveal a saved PIN with the eye icon and choose **Share**. Select WhatsApp or another recipient in the system share sheet. Without Web Share, use the selection menu on the invitation. It contains the PIN, local URL, optional SSID, assigned opener names, time and use limits. No Wi-Fi password is included. Check the recipient, chat history and clipboard sync before sharing. The integration never sends this message automatically.
- Request counters and last-use times start with this update. They count admitted PIN requests, including commands that subsequently fail, not measured physical movement. Filter activity by PIN, opener and event. Earlier entries without a stable guest ID and rejected PINs cannot be reliably associated with a guest.

### Doorbell approvals and quiet hours

Under **Settings → Devices & services → Digital PIN Pad → ⋮ → Reconfigure**, select trusted **Companion phones for doorbell alerts**. This list uses uniquely named mobile app registrations with a registered notification action, separate from ordinary PIN notification entities. With **Allow opening from these phones** empty, alerts have no opening action. Selecting a configured opener grants the selected phone accounts authority to request this opener when someone rings. Verify who is there first. Do not select shared or untrusted accounts.

The notification requests an unlocked device. Expand it to use the action. An already unlocked phone may require no additional biometric prompt. HA must be reachable by the Companion app. A new ring supersedes prior approvals. Actions expire in 60 seconds, are bound to the registration and its HA user, and all are consumed by the first accepted response. Disabling PIN access cancels approvals and leaves ordinary ringing available. A restart clears pending actions. Remote requests go through the Companion app, never a public guest port. No PIN uses are charged for bell approvals.

**Quiet hours** use HA local time (HH:MM), including overnight intervals. The normal bell action is skipped during this interval. Use a separate quiet script or leave the quiet action empty with phones selected for push only. Outside quiet hours, the original bell and the selected phones are both called. If the original script already notifies the same phones, use a chime-only script for the normal bell to avoid duplicate pushes. Never use an opening script as a bell. Test with a harmless helper before assigning physical equipment.

### Sensors, automation and TLS

Alongside Security status, four sensors expose the number of currently eligible scheduled PINs with a configured opener, last admitted PIN use, cumulative failed checks and certificate expiry. The PIN count is independent of the global switch and refreshes on changes and each minute. The rejected count excludes malformed and already throttled requests. No names or PINs are sensor attributes. The **PIN access** switch is administrator-controlled by default. To allow trusted automation contexts with a parent event and no user ID, enable **Allow automations to toggle PIN access**. Review all triggers before granting that permission.

The integration checks the local PEM files at startup and every 15 minutes, loads a renewed certificate for new TLS connections and keeps the last working context if a replacement fails validation. An HA persistent notification warns about problems or fewer than 14 days remaining. Expired certificates will still be rejected by browsers. Renewal, chain trust, revocation and all alternative DNS names remain the administrator's responsibility. The integration does not request certificates or forward any ports.

### Appearance and Home Screen

Set an optional guest title, accent color (#RRGGBB) and logo under **Reconfigure**. Place your own static PNG at `/config/digital_pinpad_logo.png` (maximum 1 MiB and 2048 pixels per side), then enable the logo option. Only use an image intended for anyone on the permitted network. On iPhone, open the trusted HTTPS URL in Safari and use **Share → Add to Home Screen**. The web app needs a live connection. Its service worker never queues commands or caches responses. Existing warning and garage-closing automations remain independent.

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
| Default opener | `script.guest_door_opener` (or a suitable button/lock/cover) |
| Additional openers (optional) | `cover.garage_door`, `button.side_door` |
| Doorbell | `script.guest_ring_bell` (or button) |
| PIN usage notification recipients (optional) | `notify.phone_one`, `notify.phone_two` |
| Notify on invalid or expired PINs | Off by default |
| IPv4 listen address (optional) | `0.0.0.0` (default; all IPv4 interfaces) |
| Allowed private IPv4 subnet (optional) | Blank (default; any private IPv4 source) |
| HTTPS port | `8787` |
| Guest URL | `https://door.example.net:8787` |
| Wi-Fi name (SSID, optional) | `Guest WiFi` (printed as an instruction; no password) |
| Additional allowed hostnames (optional) | `door2.example.net`, or leave blank |
| Certificate chain | `/ssl/fullchain.pem` |
| Private key | `/ssl/privkey.pem` |

New installations listen on `0.0.0.0` (all IPv4 interfaces) by default, so startup does not depend on HA's exact IP. Optionally enter a specific private IPv4 address. Leave the allowed subnet blank to permit requests from any RFC 1918 private IPv4 source (10/8, 172.16/12, 192.168/16); public, loopback, link-local, carrier-grade NAT and IPv6 source addresses are rejected. Set a specific CIDR, such as `192.168.30.0/24`, to restrict clients to a particular network. Home Assistant's detected address and network prefix are shown for reference. Existing installations retain their saved settings; use Reconfigure to change them. A DHCP reservation remains useful for stable DNS resolution.

Use the guest URL as the primary QR-code address. Additional exact hostnames are comma-separated, without scheme or port; the same configured HTTPS port is used. Each hostname must resolve to HA and be covered by the TLS certificate. A POST request must have an Origin matching the specific allowed Host through which it was opened. Wildcard hosts are not supported.

### PIN usage notifications

In the initial configuration or **Reconfigure**, select one or more **PIN usage notification recipients** (Home Assistant `notify.*` entities supporting `notify.send_message`). Leave the field empty to disable these notifications. Existing installations have notifications disabled until recipients are selected. No additional automation or script is required.

Each authorized opening request that consumes a PIN use triggers a background notification unless disabled in that PIN’s settings. The title is Digital PIN Pad; the message names the guest and the opener (using its custom display name when set), for example, “Family used a PIN to request opening: Entrance.” The actual PIN and session token are never included. Simply verifying a valid PIN or ringing the bell does not send this notification. Enable **Notify on invalid or expired PINs** to alert the same configured recipients whenever a well-formed PIN is checked and rejected because it is unknown, paused, outside its allowed time, expired, or exhausted. The message is generic and never contains the entered PIN, guest identity, or source IP. This setting defaults to off, including on upgrade. Malformed requests, disabled access, and requests blocked before PIN verification by the existing per-source/global rate limits do not send these alerts. Each requested opener produces its own alert, even if a physical command subsequently fails. Notification delivery is independent of the opener command and depends on the selected notify integration; an offline phone or failed notification must not prevent access. Existing doorbell notification scripts are unaffected.

### Multiple openers (e.g. entrance and garage)

In **Reconfigure**, keep your original door as the **Default opener** and select other entities in **Additional openers**. Each opener and the bell must be distinct. Supported opener actions are `button.press`, `lock.unlock`, `cover.open_cover` and `script.turn_on`. For a garage cover, Digital PIN Pad calls the explicit open action, never a toggle or close action. Choose a safe opening action and verify the door's normal safety protections. If your opener is a relay switch, use an existing tested momentary-opening script rather than leaving the switch energized.

In the management panel, check one or more **Allowed openers** when creating a PIN. For existing PINs, select the guest, choose **Allowed openers**, change the checkboxes, select **Save openers**, and confirm. The PIN, expiry and remaining uses are retained. Under **Settings → Opener names**, set a custom display name for each configured entity (e.g. `Haustüre` or `Garage`); a blank name uses the Home Assistant entity name. You can also set names in the integration's Configure options.

After entering a valid PIN, guests see buttons only for their permitted openers. They explicitly choose what to open. For up to 60 seconds, each assigned opener can be activated once before entering the PIN again. Every activation consumes one use from the PIN's shared limit, and the server rechecks current permissions and validity on every activation. The same QR code/URL works for all openers.

Existing single-opener assignments are preserved on upgrade, including PINs from versions that only used the default opener. Removing an opener blocks that target for every PIN; any other explicitly assigned and still configured openers remain available. Adding a new opener never assigns it to existing PINs; re-adding a previously assigned entity restores that explicit permission unless it was removed from the PIN. New opening events and activity entries include the specific opener entity; older entries may not.

The bell must be a separate action that **never opens any door**, e.g. a script that sends your phone a notification. You may also use an existing physical bell action if available.

If HA is installed in a container, use appropriate container networking for the dedicated port. An explicit bind address must exist within HA's network namespace. The default listener accepts TCP connections on all IPv4 interfaces; the application rejects disallowed source addresses before any page or action is served. Restrict connectivity using your firewall/router as well. Do not bind the HA administration port (8123).

### TLS, DNS and guest network

A trusted HTTPS certificate is mandatory even on the guest network. The certificate must match the name used by the phone, cover the full trust chain, and remain within its validity period. A publicly trusted certificate issued through a DNS challenge can work with an internal-only DNS record; no HTTP port forwarding is required. An internal CA only works for guests whose phones trust it. Do not ask guests to bypass browser certificate warnings. The integration does not issue or renew certificates; use your existing TLS setup and keep its certificate and key paths stable. The integration checks the files every 15 minutes. If you have no suitable domain/certificate, establish that first. Never send or commit your certificate private key.

- Configure local DNS so the HTTPS name resolves to your HA private IP for guest devices.
- Allow TCP **8787** only from the intended local network(s) to HA in your router/firewall.
- Block access to other HA ports and other LAN devices. Do not create a WAN port forward or reverse proxy/tunnel.
- Guest network isolation must allow this limited route; the web server sees the original client IPv4 address. A NAT or proxy that hides clients is not supported.
- If the guest Wi-Fi shares a subnet with other devices, the integration cannot distinguish them. Use a distinct guest VLAN/subnet if you need that separation. IPv6 is intentionally not supported for the guest server.
- With a blank subnet, private routed networks (including VPNs) may also reach the page. A private IP is not proof of physical proximity. Test from mobile data, and from unauthorized local networks when an explicit subnet is configured, to confirm rejection.

### FRITZ!Box: local HTTPS without an additional DNS server

If you use a FRITZ!Box and guests connect to your normal home Wi-Fi, a domain name pointing to the private IPv4 address of Home Assistant can be used for the PIN pad. You do not need to install an additional DNS server or change the DNS server distributed to your network. The following uses example values; substitute your own domain and IP address.

| Setting | Example |
|---|---|
| Home Assistant LAN IPv4 address | `192.168.178.20` |
| DNS name for the PIN pad | `door.example.net` |
| Dedicated PIN pad port | `8787` |
| Guest HTTPS URL | `https://door.example.net:8787` |

#### 1. Reserve the Home Assistant IP address

1. Open the FRITZ!Box administration interface at `http://fritz.box`.
2. Go to **Home Network → Network** (*Heimnetz → Netzwerk*).
3. In the network connections list, edit the Home Assistant host.
4. Enable the option to always assign the same IPv4 address to this network device (*Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen*) and save. This applies when the host uses DHCP.

If you already assign a fixed address on the HA host, keep it stable and avoid conflicts with the DHCP pool. See [FRITZ!Box DHCP reservation instructions](https://fritz.com/en/apps/knowledge-base/fritz-box-7590/201_configuring-the-fritz-box-to-always-assign-the-same-ip-address-to-a-network-device).

#### 2. Configure DNS and the certificate

In the DNS management panel of your domain provider, add an **A record** for the selected PIN pad hostname:

| Record type | Name | Value |
|---|---|---|
| A | `door.example.net` | `192.168.178.20` |

Use the host's actual **private LAN IP**, not the router's public IP. DNS records do not specify ports. If the record is published in public DNS, other people can also resolve the name to the private IP, but that does not make your LAN server reachable over the Internet. This approach discloses the internal address; a local-only DNS override is an alternative if you prefer not to publish it. Do not configure conflicting A or AAAA records.

Issue or update a trusted TLS certificate covering the hostname (for example via Let's Encrypt DNS-01 validation) and configure its certificate chain and private-key paths in Digital PIN Pad. DNS validation does not require opening an inbound Internet port. If you reuse an existing HA certificate, verify that it includes the PIN pad hostname as well.

#### 3. Add a DNS rebind protection exception

FRITZ!Box normally filters DNS answers that point back into the home network as a defense against DNS rebinding. Consequently, an online DNS propagation checker may show the correct A record while a phone or browser on the local network cannot resolve it.

1. Open **Home Network → Network → Network Settings** (*Heimnetz → Netzwerk → Netzwerkeinstellungen*).
2. On newer FRITZ!OS versions, open the advanced network settings (*Erweiterte Netzwerkeinstellungen ändern*).
3. Locate **DNS Rebind Protection** (*DNS-Rebind-Schutz*). Depending on FRITZ!OS, it may be a tab, a section within **DNS Filter**, or directly on the network settings page.
4. Add an exception for the exact PIN pad hostname, e.g. `door.example.net`. Enter just the hostname, not a URL, IP address, port, or wildcard.
5. Apply the change. Follow the FRITZ!Box restart procedure if needed for the change to take effect; restarting temporarily interrupts the network.

Keep DNS rebind protection enabled for every other hostname. See the manufacturer's [private-IP DNS resolution help](https://fritz.com/apps/knowledge-base/FRITZ-Box-4020/663_DNS-Auflosung-privater-IP-Adressen-nicht-moglich) and [DNS rebind protection configuration help](https://fritz.com/apps/knowledge-base/FRITZ-Box-6690-Cable/3565_fritz-box-meldet-der-dns-rebind-schutz-hat-ihre-anfrage-aus-sicherheitsgrunden-abgewiesen).

#### 4. Keep the PIN pad local

Do **not** create an Internet port-forwarding rule, exposed-host setting, public reverse proxy or tunnel for port `8787`. A guest on the home Wi-Fi connects directly to the private HA address. If you configure a subnet restriction in Digital PIN Pad, use the actual LAN subnet (for example `192.168.178.0/24`).

**Important:** FRITZ!Box's separate Wi-Fi guest access (*WLAN-Gastzugang*) normally isolates guest clients from all devices in the home network. The DNS exception does not remove that isolation. This setup works when the visitor is permitted to reach the HA server, e.g. on the normal home Wi-Fi. For an isolated guest network, a router/firewall that supports a narrowly scoped route to the PIN pad port is required. Do not disable guest isolation or expose the PIN pad to the Internet as a workaround. Guests on the normal Wi-Fi may also be able to reach other LAN devices; sharing it is not equivalent to network isolation. See [FRITZ!Box Wi-Fi guest access documentation](https://fritz.com/en/apps/knowledge-base/fritz-box-7590/294_setting-up-wi-fi-guest-access-in-the-fritz-box).

#### 5. Verify the setup

On a computer connected to the intended Wi-Fi, check the DNS response:

```sh
nslookup door.example.net
```

It should return the private HA address. If the result is missing, verify the record and FRITZ!Box exception, then reconnect to Wi-Fi or clear the client's DNS cache. Devices using a different DNS resolver, including encrypted DNS profiles, may have independent filtering policies.

Open `https://door.example.net:8787` on the same Wi-Fi and confirm the certificate is trusted. If DNS is correct but the page is unreachable, check the PIN pad listener, firewall, and permitted subnet. A certificate error is a separate issue: verify the hostname is included in the certificate and reload Digital PIN Pad after renewal. Finally, disconnect from Wi-Fi and test from mobile data; the PIN pad must not be reachable from the Internet.

### Manage guest access

Open **Settings → Devices & services → Digital PIN Pad → Configure** to launch the management panel, or select **Digital PIN Pad** in the sidebar. The direct Home Assistant path is `/digital-pinpad`. To hide the sidebar shortcut, open your HA profile and choose **Change the order and hide items from the sidebar**; use Configure or the direct path whenever you need the panel. This is included in the existing HACS integration and is not a separate Supervisor App. Older HA frontends may open the options menu instead; choose **Open management panel** there.

The panel communicates with Home Assistant's authenticated WebSocket API, which checks administrator access on every operation. The guest HTTPS server does not serve the management panel or its API. Recoverable PINs are masked by default, individually revealed on demand, and hidden again after 30 seconds or when leaving the page. A QR code is rendered locally even if the guest hostname is not accessible from the administrator's network; the printable guest page still requires local connectivity.

### Create and use a PIN

Use the management panel (or the original options dialog if the panel does not load):
1. **PINs → Create PIN**: choose a name and a personal six-digit PIN (including leading zeros), or leave the PIN blank for a random one. Avoid obvious codes. Select the assigned openers, duration and shared opening limit; 0 days means no expiry, and 0 openings means unlimited. Use both zeros for a PIN that remains valid until revoked. The PIN can be retrieved through the administrator interface. Previously created, hashed-only PINs cannot be retrieved. Active duplicate PINs are rejected.
2. **Settings → PIN access**: check or change whether PIN access is enabled. New installations are enabled by default; no one can open the door before an administrator creates a valid PIN.
3. **QR Code**: the QR code for your configured HTTPS URL is displayed in Home Assistant. Open the printable page or download the PNG. The QR code is just the HTTPS address, never a secret PIN. The printable page is also available at `/qr`, with the image at `/qr.png`, on the local PIN pad server. Both routes use the same network, TLS and host restrictions as the PIN pad. No external QR service is contacted.
4. Print the QR code. Set the optional Wi-Fi name (SSID) in the integration's **Reconfigure** dialog to include it in the sign. The printable page has the heading “Digitales Pinpad”, instructions and a black cut-out frame with rounded corners (80 mm wide). Use your browser's print command, preferably at 100% scale with browser headers and footers disabled. The QR image remains unchanged and contains only the guest URL, not a Wi-Fi password. Guests first join the indicated Wi-Fi, then scan the door URL.
5. The PIN is invalid after any configured expiry or exhaustion, when paused, outside its allowed schedule, or immediately when revoked. Doorbell remains available independently.

In recoverable mode, use the eye icon to reveal a saved PIN (or **View saved guest PINs** in the options dialog). The recent activity list shows up to 200 entries. Checked PINs rejected as unknown, expired or exhausted are also recorded as **Invalid PIN** with a timestamp and generic description, independently of notification settings. The entered PIN, IP and guest identity are not recorded for these events. Malformed or rate-limited requests and requests made while PIN access is disabled do not create an Invalid PIN entry. Refresh the management panel to see new entries. Individual revoke displays the expiry and uses remaining before revocation. Bulk revoke requires its confirmation checkbox. To change the configured openers, bell, Wi-Fi name, network or TLS settings, open the integration entry’s three-dot menu and select **Reconfigure**. Current settings are prefilled and detected network values are shown for reference. Review any changes before saving; the existing entry and PINs are retained. Removing the integration stops the server and deletes its local credentials.

### Edit, pause and schedule PINs

In **PINs**, select a guest and choose **Edit**. Select **Replace existing PIN** to change the code. Change its name, PIN, validity in days, remaining openings, or access schedule. Leave new PIN/days/openings blank to preserve those fields; zero days/openings means unlimited. A new duration starts at the later of saving or the scheduled start. Existing PINs can be paused/resumed without changing the credential. Expired and exhausted entries remain visible and can be edited; up to 50 saved PINs fit in the list. Revoke entries that are no longer needed. Changing or pausing a PIN invalidates its outstanding sessions.

An optional weekly schedule uses the Home Assistant timezone, Monday through Sunday. The beginning is inclusive and the end exclusive. An overnight interval belongs to its starting weekday (e.g. Monday 22:00–06:00 includes early Tuesday); identical start/end times allow the whole selected day. The server verifies the schedule both at PIN entry and before opening.

### Door, gate and garage feedback

For a `cover` or `lock`, state is automatically read from the opener. Under **Settings → Opener names**, optionally choose another cover, lock or binary sensor to report state for a button or script. For a binary sensor, verify that `on` truly means open and `off` means closed. With no source, the page explicitly shows no status feedback rather than assuming an open door.

After PIN verification the guest sees only assigned openers and their states. While sending a command the page shows a progress message; it polls the reported HA state every two seconds (subject to network and device availability). A garage can show **Opening…**, then **Open**. A sent command does not mean the door is physically open. When PIN uses are exhausted, the used opener remains visible for up to 60 seconds after dispatch, with opening disabled. Pausing, revocation or expiry also ends this status access.

### Languages

The guest page and printable QR page support German and English, selected by browser language or manually. The administrator panel follows the Home Assistant interface language (German/English; English fallback). Under **Reconfigure**, select the separate notification language; existing installations keep English unless changed. User-defined names and external doorbell scripts are not automatically translated.

### Troubleshooting setup

If Home Assistant reports that setup failed, check the integration error in Settings → Devices & services or Settings → System → Logs. Version 0.1.3 reports which startup stage failed and includes OS error details for certificate or HTTPS listener failures. Check the bind address, port conflicts and TLS certificate/key files as applicable. Existing network settings can be corrected via **Reconfigure**. The generic custom-integration warning from Home Assistant does not itself indicate a startup failure.

If public DNS resolves the guest hostname to the correct private address, but the hostname fails to resolve on your Wi-Fi, see [FRITZ!Box: local HTTPS without an additional DNS server](#fritzbox-local-https-without-an-additional-dns-server).

## Automation events
- `digital_pinpad_opening` with `guest`, `opener` (entity ID) and `dispatched` (boolean): issued/failed door command; not a physical confirmation.
- `digital_pinpad_bell` with `dispatched` (boolean): results of bell action.
  
Create automations such as sending a mobile notification; do not make an event trigger a second door opening. The selected, authorized opener is called by the integration itself.

## Security model and limitations
This is supplementary guest access, not a certified access-control system. Anyone on the permitted network can see the keypad and ring; the PIN is the door credential. Guest PINs are verified against scrypt derivations. In recoverable mode, new PINs additionally have a recoverable encrypted copy for administrators. The encryption key is stored in the same private HA storage, so anyone with access to that storage or a backup can recover these PINs. Older hashed-only PINs cannot be displayed. Newly created PINs have six digits; older eight-digit PINs remain usable until expiry, exhaustion or revocation. Chosen six-digit PINs and permanent grants increase guessing and long-term exposure risks; use random PINs and limited duration/uses whenever possible. A salt and current hashes live in private HA storage, so protect HA backups and administrator accounts; a stolen storage file could still support an offline attack. Short PINs do not replace strong credentials for general accounts.

Six PIN submissions per source IP and 18 total in five minutes; twelve opening requests per source and 36 total per minute; two bell submissions per source and four total per minute. Successful PIN verification issues a random 256-bit in-memory token limited to 60 seconds, the original source IP and host, and explicitly permitted targets. The token is kept in browser memory only, never persistent browser storage or a URL, and is not written to disk. Revocation, changing assignments, disabling access, and reloading invalidate affected sessions; every opening rechecks the grant and current configured targets. HTTP request budgets include successes to bound exposure and reset upon HA restart. A separate bounded failed-PIN budget persists across restarts: after three failed checks from the same source, a 60-second cooldown applies; six failures per source or 18 across all sources in five minutes, or 30 total within one hour, block additional checks until the relevant budget expires. The activity log records abuse thresholds and configured notification recipients receive an abuse warning even if individual invalid-PIN notifications are off. An administrator can clear the persisted failed-check budget in the management panel; the shorter HTTP limiter may remain active. A guest on the network could deliberately cause a temporary lockout; keep a physical fallback. An opening use is reserved to storage before dispatch; failed or uncertain commands may also consume a use. A successful response means HA accepted the configured command, not that the physical door opened. A configured HA cover/lock or contact sensor provides reported state, not independent proof of physical movement. After an admitted request the guest can observe the authorized opener for up to another 60 seconds, even after the last allowed use, without receiving another opening permission. No PIN, raw IP, or location is recorded in the activity log. The bounded failed-check budget stores keyed source hashes and timestamps in private HA storage, not in the activity log; only checks in the last hour count. Recent log retention is 200 entries. The management API and integration settings require authenticated HA administrator access; the sidebar requirement is not the security boundary. The guest page has no access to the management commands. A guest receives no HA account or HA authentication token.

## Pre-use checklist
- [ ] Use a test script that toggles a harmless helper before selecting the real opener.
- [ ] Confirm public/mobile-data clients cannot use the page and that the router does not forward port 8787. If a custom subnet is configured, verify other private subnets are also rejected.
- [ ] Check the same address works with no HTTPS warning on an iPhone and Android phone in guest Wi-Fi.
- [ ] Verify disabled access, correct and incorrect PIN, expiry, usage limit, revocation, restart, and repeated bell presses. Verify each PIN lists and activates only its assigned openers, that removed targets cannot be opened, and that session expiry and revocation prevent further activations.
- [ ] Verify bell action never opens the door and that door action pulses rather than latches.
- [ ] Keep ordinary access/egress and a fallback key working if power, Wi-Fi or HA fails.

## Development
Python standard library, Home Assistant's aiohttp, cryptography, Pillow and probatio (voluptuous on older installations); no added runtime packages. QR encoding uses the bundled [Project Nayuki QR Code generator v1.8.0](https://github.com/nayuki/QR-Code-generator/tree/v1.8.0) (MIT license; original notices are retained in `vendor/qrcodegen.py`). Core and web API tests can run outside HA with `python -m unittest discover -s tests -v` (requires aiohttp, cryptography and Pillow). Run the dependency-free JavaScript logic test with `node tests/test_panel_logic.cjs`. Run the optional browser smoke test with Playwright and a working Chromium installation (`CHROMIUM_PATH=/path/to/chromium node tests/test_panel.cjs`). Real HA installation and the custom panel/config flow must still be verified before operational use. No real credentials or configuration belong in this repository.
