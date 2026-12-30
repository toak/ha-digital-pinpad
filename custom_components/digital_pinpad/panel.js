/* Digital PIN Pad admin panel. No external assets, storage, or guest tokens. */
(() => {
  const esc = (x) => String(x ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const icon = (name) => `<ha-icon icon="mdi:${name}"></ha-icon>`;
  const shareIcon = () => icon(typeof navigator!=="undefined"&&(/iPhone|iPad|iPod/.test(navigator.userAgent)||navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1)?"export-variant":"share-variant");
  const styles = `
    .manual-share {flex-basis:100%;margin-top:12px}
    .manual-share pre {font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;user-select:text;-webkit-user-select:text;background:var(--base);padding:12px;border-radius:10px}
    .manual-share small {display:block;margin-bottom:8px}
    :host {display:block;height:100%;overflow:auto;--accent:var(--primary-color,#0288d1);--ink:var(--primary-text-color,#20252a);
      color:var(--ink);font:var(--ha-font-size-m,14px)/1.45 var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif);
      --line:var(--divider-color,#dce2e5);--muted:var(--secondary-text-color,#667580);--card:var(--card-background-color,#fff);
      --base:var(--primary-background-color,#f6f7f8);background:var(--base);
      --good:var(--success-color,#16864e);--bad:var(--error-color,#c23a36)}
    * {box-sizing:border-box;min-width:0}
    [hidden]{display:none!important}
    header,nav,.toolbar,.modal-head,.who,.foot,.counts {display:flex;align-items:center;gap:12px}
    header,nav {background:var(--card);padding:0 24px}
    header {height:60px;font-size:20px;font-weight:500;justify-content:space-between}
    .right {margin-left:auto}
    .toolbar .create {flex:none}
    .targets,.who b {overflow-wrap:anywhere;max-width:100%}
    .two {align-items:start}
    input,select {scroll-margin-block:100px}
    .section h2+small {display:block;margin-top:6px}
    nav {border-bottom:1px solid var(--line);justify-content:center;gap:0;position:sticky;top:0;z-index:2}
    main {max-width:1120px;padding:24px 24px 100px;margin:auto}
    h2,h3,p {margin:0;overflow-wrap:anywhere}
    h2 {font-size:19px;font-weight:550}
    h3 {font-size:16px}
    .muted,small,.counts,.expiry,.targets,.event time {color:var(--muted)}
    small,.counts {font-size:13px;font-weight:400}
    .card {border:1px solid var(--line);background:var(--card);border-radius:14px;overflow:hidden}
    .section {padding:20px}
    .section-title {display:flex;align-items:center;justify-content:space-between}
    .section p,.section details,.section .actions,.section a,.counts,.filters {margin-top:14px}
    .section p,.section summary,.event,.actions,.guest-main {overflow-wrap:anywhere}
    .split,.column {display:grid;align-items:start;gap:16px}
    .split {grid-template-columns:repeat(2,minmax(0,1fr))}
    .qr-page {align-items:center}
    .qr-page img {width:min(100%,310px);margin:auto}
    .qr-page .links {justify-content:flex-start}
    .qr-page .url {text-align:left}
    button, a.button { appearance:none; border:1px solid var(--line);background:var(--card);color:var(--primary-text-color,#20252a);
      border-radius:9px;font:inherit;font-weight:600;font-size:13px; min-height:39px;padding:8px 12px;cursor:pointer;
      display:inline-flex;align-items:center;justify-content:center;gap:7px;text-decoration:none; white-space:nowrap; }
    button:hover:not(:disabled),a.button:hover { border-color:var(--accent); }
    button.primary { background:var(--accent);color:var(--text-primary-color,#fff);border-color:var(--accent); }
    button.danger { color:var(--bad); }
    button:disabled { opacity:.45;cursor:not-allowed; }
    button:focus-visible, a:focus-visible,input:focus-visible,select:focus-visible { outline:2px solid var(--accent);outline-offset:3px; }
    button ha-icon,a.button ha-icon { --mdc-icon-size:18px; }
    .icon-button { padding:8px; min-width:39px; }
    .switch { min-width:48px;display:inline-flex;align-items:center; padding:4px; background:var(--muted);
      border:0;border-radius:24px;min-height:28px;justify-content:flex-start; }
    .switch.on { background:var(--good);justify-content:flex-end; }
    .switch span { width:20px;height:20px;background:#fff;border-radius:50%;display:block; }
    .filters { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }
    .filters select { min-width:110px; flex:1; }
    .guest-info { min-width:0; }
    .name { font-weight:650;overflow-wrap:anywhere; }
    .details { display:flex;flex-wrap:wrap;gap:5px 12px;color:var(--muted);font-size:12px;line-height:1.5;margin-top:4px; }
    .actions { display:flex;align-items:center;gap:6px; }
    .opener-label { display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:8px;font-size:12px;color:var(--muted); }
    .opener-choices { display:grid;gap:6px;min-width:0;margin:6px 0; }
    .opener-choice { display:flex;align-items:center;gap:8px;font-size:13px;font-weight:500;overflow-wrap:anywhere; }
    .opener-choice input[type=checkbox] { width:18px;height:18px;min-height:0;padding:0;flex:none;accent-color:var(--primary-color,#03a9f4); }
    .setting-row {padding:16px 0;border-top:1px solid var(--line);margin-top:16px;overflow-wrap:anywhere}
    .setting-row small {display:block}
    .section .setting-row .actions {grid-template-columns:repeat(2,minmax(0,1fr))}
    .section .setting-row:last-child {padding-bottom:0}
    .modal-head h2 {max-height:4.5em;overflow:auto}
    .pin { letter-spacing:2px;font-family:ui-monospace,monospace;font-size:15px;font-weight:650; }
    .legacy { color:var(--muted);font-size:11px;text-align:right; }
    .empty { text-align:center;padding:32px 16px;color:var(--muted); }
    form { display:grid;gap:13px; }
    label { display:grid;gap:6px;font-size:13px;font-weight:550; }
    input, select { min-width:0;width:100%;border:1px solid var(--line);border-radius:9px;padding:11px 12px;min-height:43px;
      font:inherit;font-size:14px;background:var(--card);color:var(--primary-text-color,#20252a); }
    form label, fieldset {min-width:0;}
    input[type=time],input[type=datetime-local] {max-width:100%;appearance:none;}
    input::placeholder { color:var(--muted); }
    .two { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px; }
    .full { width:100%; }
    .qr { background:#fff;border-radius:10px;padding:5px;width:min(100%,210px);height:auto;display:block;margin:4px auto 16px; }
    .url { font-family:ui-monospace,monospace;font-size:12px;overflow-wrap:anywhere;text-align:center;margin-bottom:15px;color:var(--muted); }
    .links { display:flex;gap:8px;flex-wrap:wrap;justify-content:center; }
    .activity { display:grid;gap:0; }
    .event { padding:12px 0;display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:10px;align-items:center;border-top:1px solid var(--line); }
    .event:first-child { border-top:0; }
    .event-mark { color:var(--muted); }
    .guest-state { font-size:11px; color:var(--muted); font-weight:500; }
    .schedule { display:grid; gap:9px; margin:0; border:1px solid var(--line); border-radius:9px; padding:10px; min-width:0; }
    .schedule legend { padding:0 6px; font-size:13px;font-weight:600; }
    .weekdays { display:flex; flex-wrap:wrap; gap:10px; }
    .event-mark.invalid { color:var(--bad); }
    .event-text { font-size:13px;overflow-wrap:anywhere; }
    .event time { font-size:12px;color:var(--muted);text-align:right; }
    .notice { margin:0 0 18px;padding:12px 15px;border-radius:10px;border:1px solid var(--line);background:var(--card);display:flex;gap:10px;align-items:center; }
    .error { border-color:var(--bad);color:var(--bad); }
    .notice>span { flex:1;min-width:0; }
    .secret { margin:0 0 18px;padding:13px 15px;border:1px solid var(--good);border-radius:10px;background:var(--card);display:flex;gap:12px;align-items:center;flex-wrap:wrap; }
    .secret .pin { font-size:20px; }
    .secret .spacer { flex:1; }
    .state { margin:28px auto;max-width:560px;padding:32px;text-align:center; }
    input,select {font-size:16px;max-width:100%}
    button,a.button{min-height:44px;white-space:normal;overflow-wrap:anywhere;font-size:14px;font-weight:500}
    button.icon-button,nav button,button.row-main,.headings button {border:0;background:transparent;color:inherit}
    button.icon-button {min-width:44px;border-radius:50%}
    button.icon-button:hover,.guest:hover,.headings button:hover {background:var(--secondary-background-color,var(--base))}
    nav button {border-radius:0;min-width:128px;border-bottom:3px solid transparent;color:var(--muted);height:50px}
    nav button[aria-current=page]{border-color:var(--accent);color:var(--accent);font-weight:600}
    nav button:hover:not(:disabled){color:var(--accent)}
    .toolbar {margin-bottom:16px}
    .search {position:relative;flex:1}
    .search ha-icon {position:absolute;left:12px;top:10px;color:var(--muted)}
    .search input {padding-left:44px}
    #status {width:190px}
    .create {border-radius:24px;padding:10px 20px}
    .guest {display:flex;align-items:center;border-top:1px solid var(--line);padding-right:10px}
    button.row-main,.headings {display:grid;grid-template-columns:1.2fr 1.4fr 1.1fr 1fr;gap:14px;text-align:left;align-items:center;padding:14px 18px;justify-items:start}
    button.row-main {flex:1;border-radius:0;overflow-wrap:anywhere}
    .headings {margin-right:54px;padding-block:2px;color:var(--muted)}
    .headings button {padding:4px 0}
    .avatar {display:grid;place-items:center;flex:none;width:36px;height:36px;border-radius:50%;background:var(--base);color:var(--accent)}
    .targets,.expiry {font-size:13px;font-weight:400}
    .badge {font-size:12px;color:var(--muted);font-weight:600}
    .badge.active {color:var(--good)}
    .badge.paused {color:var(--warning-color,#a66400)}
    .counts {justify-content:flex-end}
    .toolbar input,.toolbar select {min-height:46px}
    .activity {padding:0 16px}
    .event {grid-template-columns:28px 1.4fr 1fr 1fr 1fr;min-height:58px}
    .actions {flex-wrap:wrap;gap:10px}
    .section .actions {display:grid}
    dialog {color:inherit;background:var(--card);padding:0;border:0;border-radius:18px;width:min(560px,94vw);max-width:100%;
      max-height:90vh;overflow:auto;overscroll-behavior:contain;box-shadow:0 16px 70px #0004}
    dialog::backdrop {background:rgba(0,0,0,.53)}
    .modal-head,.foot {position:sticky;background:var(--card);z-index:1}
    .modal-head {top:0;border-bottom:1px solid var(--line);padding:10px 14px}
    .modal-body {padding:18px 22px}
    .foot {bottom:0;padding:12px 0;justify-content:flex-end;border-top:1px solid var(--line);flex-wrap:wrap}
    .modal-body form {gap:18px}
    .modal-body [role=alert] {scroll-margin-block:110px}
    .modal-body label {font-size:14px}
    .opener-choice {min-height:36px}
    .guest-tools {margin-top:16px;display:grid;grid-template-columns:1fr 1fr}
    .guest-info {margin-bottom:16px}
    .guest-info .details {display:grid;gap:7px;font-size:14px}
    .guest-info .name {font-size:16px}
    .guest-info .guest-state,.opener-label {font-size:14px}
    summary {cursor:pointer;font-weight:550;padding:10px 0}
    details.advanced {border-top:1px solid var(--line)}
    .advanced>div {display:grid;gap:10px}
    [role=alert] {color:var(--bad);overflow-wrap:anywhere}
    button:focus-visible {outline-offset:-3px}
    @media(max-width:720px) {
      header {height:54px;padding:0 12px;font-size:18px}
      main {padding:16px 12px calc(105px + env(safe-area-inset-bottom,0px))}
      nav {padding:0}
      nav button {min-width:0;flex:1;padding:6px 1px;flex-direction:column;gap:3px;height:62px;font-size:12px}
      .split {grid-template-columns:1fr}
      .toolbar {gap:8px}
      #status {width:38%;font-size:14px;padding-inline:6px}
      .toolbar .create {position:fixed;bottom:calc(18px + env(safe-area-inset-bottom,0px));right:16px;box-shadow:0 3px 12px #0003;z-index:1;min-height:52px}
      .headings,.expiry,.header-refresh-label {display:none}
      .guest {padding-right:2px}
      .guest:first-child {border-top:0}
      button.row-main {grid-template-columns:minmax(0,1fr) auto;gap:3px 6px;padding:14px 0 14px 12px}
      .who {gap:9px;position:relative;padding-left:41px;min-height:21px}
      .avatar {position:absolute;left:0;top:3px;width:32px;height:32px}
      .targets {grid-column:1;grid-row:2;padding-left:41px;font-size:12px}
      .badge {grid-column:2;grid-row:1/3;max-width:84px;font-size:11px}
      .filters {display:grid;grid-template-columns:1fr 1fr}
      .filters select {min-width:0;font-size:14px}
      .filters select:last-child {grid-column:1/-1}
      .activity {padding:0 10px}
      .event {grid-template-columns:26px minmax(0,1fr) auto;gap:2px 6px;font-size:13px}
      .event span:not(.event-mark) {grid-column:2}
      .event time {grid-area:1/3/3/4;max-width:90px}
      dialog {width:100%;height:100%;height:100dvh;max-height:100%;max-width:100%;border-radius:0;margin:0}
      .modal-head {padding:calc(6px + env(safe-area-inset-top,0px)) 10px 6px}
      .modal-body {padding:16px;padding-bottom:calc(18px + env(safe-area-inset-bottom,0px))}
      .foot {padding-bottom:calc(12px + env(safe-area-inset-bottom,0px))}
      .foot button.primary {flex:1}
      .section {padding:16px}
      .qr-page .links {justify-content:center}
    }
    @media(max-width:360px) {
      .two,.guest-tools {grid-template-columns:1fr}
      .avatar {display:none}
      .who,.targets {padding-left:0}
      nav button {font-size:11px}
    }
  `;
  const de = {"Refresh guest details before sharing.":"Aktualisiere die Gastdaten vor dem Teilen.","Tap Share again to open the system share sheet.":"Tippe erneut auf Teilen, um das Teilen-Menü zu öffnen.","Use an HTTPS server URL in Companion App settings to enable system sharing.":"Verwende in der Companion App eine HTTPS-Serveradresse zum Teilen.","System sharing is unavailable in this view. Reveal the PIN first to select the invitation manually.":"Teilen ist in dieser Ansicht nicht verfügbar. Zeige die PIN an, um die Einladung manuell auszuwählen.","Select invitation":"Einladung auswählen","Open Home Assistant over HTTPS for system sharing.":"Öffne Home Assistant über HTTPS, um das Teilen-Menü zu nutzen.","System sharing unavailable. Try opening the panel in your browser.":"Teilen nicht verfügbar. Öffne das Panel im Browser.","Select the text, then choose Share or Copy if available.":"Text auswählen und im Menü Teilen oder Kopieren wählen, falls verfügbar.","Edit name":"Name ändern","Status source":"Statusquelle","Activity":"Aktivität","QR Code":"QR-Code","Openers":"Öffner","All statuses":"Alle Status","Validity":"Gültigkeit","Advanced options":"Erweiterte Optionen","Close":"Schließen","Security":"Sicherheit","Discard unsaved changes?":"Ungespeicherte Änderungen verwerfen?","No matching guests":"Keine passenden Gäste","Search PINs":"PINs suchen","Actions":"Aktionen","Revoke":"Widerrufen","Details":"Details", "Share invitation":"Einladung teilen","Choose WhatsApp or Messenger in the share sheet.":"Wähle WhatsApp oder Messenger im Teilen-Menü.", "Create this guest PIN?":"Diese Gäste-PIN erstellen?","Enter a guest name.":"Gib einen Gästenamen ein.","Generated automatically":"Automatisch generiert","Entered manually":"Manuell eingegeben", "Replace existing PIN":"Bestehende PIN ersetzen","Replace the existing PIN for":"Bestehende PIN ersetzen für","PIN replaced":"PIN ersetzt", "Re-enter your six-digit PIN":"Sechsstellige PIN erneut eingeben", "Enter both schedule times.":"Gib beide Uhrzeiten für das Zeitfenster ein.", "Never expires": "Kein Ablauf", "Not configured": "Nicht konfiguriert", "Guest access": "Gästezugang", "Manage access PINs and share your guest keypad.": "Zugangs-PINs verwalten und den Gästezugang teilen.", "Active PINs": "Aktive PINs", "PIN access": "PIN-Zugang", "Enabled": "Aktiviert", "Disabled": "Deaktiviert", "Doorbell remains available": "Klingel bleibt verfügbar", "New PIN": "Neuer PIN", "Copy": "Kopieren", "Hide": "Ausblenden", "Guest PINs": "Gast-PINs", "Assign openers, reveal or revoke access codes.": "Öffner zuweisen, PINs anzeigen oder widerrufen.", "Revoke all": "Alle widerrufen", "No active PINs. Create a PIN to grant access.": "Keine gespeicherten PINs. Erstelle einen PIN für den Zugang.", "Recent activity": "Letzte Aktivitäten", "No activity yet.": "Noch keine Aktivitäten.", "Create a PIN": "PIN erstellen", "Guest name": "Gastname", "e.g. John": "z. B. John", "Allowed openers": "Erlaubte Öffner", "Six-digit PIN": "Sechsstelliger PIN", "Leave blank to generate": "Leer lassen für zufälligen PIN", "Validity (days)": "Gültigkeit (Tage)", "0 = no expiry": "0 = kein Ablauf", "Max. openings": "Max. Öffnungen", "Shared across all selected openers; 0 = unlimited": "Für alle ausgewählten Öffner; 0 = unbegrenzt", "Create PIN": "PIN erstellen", "Guest QR code": "Gast-QR-Code", "QR code for the guest keypad": "QR-Code für den Gästezugang", "Print": "Drucken", "Open": "Öffnen", "Guests must join your local Wi-Fi before scanning.": "Gäste müssen vor dem Scannen mit deinem WLAN verbunden sein.", "Opener names": "Öffnernamen und Zustände", "Names guests see after entering a PIN. Leave blank for the Home Assistant name.": "Anzeigenamen für Gäste. Leer lassen für den Home-Assistant-Namen.", "Save name": "Namen speichern", "Settings": "Einstellungen", "Change the configured openers, bell, Wi-Fi name or HTTPS certificate in the integration settings. Hide the sidebar shortcut in your Home Assistant profile.": "Ändere Öffner, Klingel, WLAN, Benachrichtigungen oder HTTPS-Zertifikat in den Integrationseinstellungen. Der Sidebar-Eintrag lässt sich im Profil ausblenden.", "Integration settings": "Integrationseinstellungen", "Refresh": "Aktualisieren", "Loading…": "Lädt …", "Management unavailable": "Verwaltung nicht verfügbar", "Administrator access required": "Administratorzugriff erforderlich", "Check the integration, then refresh.": "Prüfe die Integration und aktualisiere.", "Sign in to Home Assistant with an administrator account.": "Melde dich als Home-Assistant-Administrator an.", "Unlimited openings": "Unbegrenzte Öffnungen", "Opens": "Öffnet", "None": "Keine", "Save openers": "Öffner speichern", "Access blocked until an opener is assigned.": "Kein Zugang, bis ein Öffner zugewiesen wird.", "Removed openers cannot be activated.": "Entfernte Öffner können nicht ausgelöst werden.", "Reveal": "Anzeigen", "PIN for": "PIN für", "Copy PIN": "PIN kopieren", "Created before recoverable PIN storage": "Vor der Speicherung wiederherstellbarer PINs erstellt", "Not recoverable": "Nicht wiederherstellbar", "Revoke PIN for": "PIN widerrufen für", "Revoke PIN": "PIN widerrufen", "Paused": "Pausiert", "Expired / exhausted": "Abgelaufen / aufgebraucht", "Outside access time": "Außerhalb des Zeitfensters", "Active": "Aktiv", "Edit": "Bearbeiten", "Pause": "Pausieren", "Resume": "Fortsetzen", "Edit PIN": "PIN bearbeiten", "New PIN (optional)": "Neuer PIN (optional)", "Leave blank to keep existing PIN": "Leer lassen, um PIN beizubehalten", "New validity (days from now)": "Neue Gültigkeit (Tage ab jetzt)", "New remaining openings": "Neue verbleibende Öffnungen", "Blank = unchanged; 0 = unlimited": "Leer = unverändert; 0 = unbegrenzt", "Save changes": "Änderungen speichern", "Cancel": "Abbrechen", "Access schedule": "Zugangszeiten", "Restrict access to selected days and hours": "Zugang auf ausgewählte Tage und Uhrzeiten beschränken", "Mon": "Mo", "Tue": "Di", "Wed": "Mi", "Thu": "Do", "Fri": "Fr", "Sat": "Sa", "Sun": "So", "From": "Von", "Until": "Bis", "Same start/end = entire selected day; overnight ends the following day.": "Gleiche Start-/Endzeit = ganzer ausgewählter Tag; bei Nachtfenstern endet der Zugang am Folgetag.", "Time zone": "Zeitzone", "Status source (optional)": "Zustandsquelle (optional)", "Automatic (cover / lock) or no feedback": "Automatisch (Tor / Schloss) oder keine Rückmeldung", "Save status source": "Zustandsquelle speichern", "Status source saved.": "Zustandsquelle gespeichert.", "Clear saved attempt limits": "Gespeicherte Versuchslimits zurücksetzen", "Clear persistent attempt limits? The short HTTP limit can remain active.": "Gespeicherte Versuchslimits zurücksetzen? Die kurze HTTP-Begrenzung kann weiter aktiv sein.", "Attempt limits cleared.": "Versuchslimits zurückgesetzt.", "PIN updated.": "PIN aktualisiert.", "PIN paused.": "PIN pausiert.", "PIN resumed.": "PIN fortgesetzt.", "Openers updated.": "Öffner aktualisiert.", "Display name saved.": "Anzeigename gespeichert.", "Guest PIN created.": "Gast-PIN erstellt.", "Door access updated.": "Zugang aktualisiert.", "Guest access revoked.": "Gastzugang widerrufen.", "All guest PINs revoked.": "Alle Gast-PINs widerrufen.", "PIN will hide automatically after 30 seconds.": "PIN wird nach 30 Sekunden ausgeblendet.", "Select at least one opener.": "Mindestens einen Öffner auswählen.", "Select at least one weekday.": "Mindestens einen Wochentag auswählen.", "Copied to clipboard.": "In die Zwischenablage kopiert.", "Clipboard unavailable. Select and copy the displayed value manually.": "Zwischenablage nicht verfügbar. Kopiere den Wert manuell.", "Could not complete the request. Refresh and check Home Assistant logs.": "Anfrage fehlgeschlagen. Aktualisiere und prüfe das HA-Protokoll.", "The change was saved, but refreshing failed. Use Refresh.": "Gespeichert, aber Aktualisierung fehlgeschlagen. Bitte aktualisieren.", "Revoke every guest PIN? This cannot be undone.": "Alle Gast-PINs widerrufen? Dies kann nicht rückgängig gemacht werden.", "PIN created": "PIN erstellt", "Opener changed": "Öffner geändert", "PIN revoked": "PIN widerrufen", "All PINs revoked": "Alle PINs widerrufen", "PIN access enabled": "PIN-Zugang aktiviert", "PIN access disabled": "PIN-Zugang deaktiviert", "Opening requested": "Öffnung angefordert", "Opening dispatched": "Öffnungsbefehl gesendet", "Opening failed": "Öffnung fehlgeschlagen", "Invalid PIN": "Ungültiger PIN", "PIN edited": "PIN bearbeitet", "PIN paused": "PIN pausiert", "PIN resumed": "PIN fortgesetzt", "Abuse detected": "Missbrauch erkannt", "Attempt limits reset": "Versuchslimits zurückgesetzt", "Unknown or inactive PIN": "Unbekannter oder inaktiver PIN", "Repeated rejected PINs": "Wiederholte abgelehnte PINs", "Admin": "Administrator", "state_open": "Offen", "state_closed": "Geschlossen", "state_opening": "Öffnet gerade", "state_closing": "Schließt gerade", "state_locked": "Verriegelt", "state_unlocked": "Entriegelt", "state_locking": "Verriegelt gerade", "state_unlocking": "Entriegelt gerade", "state_jammed": "Blockiert", "state_unknown": "Unbekannt", "state_unavailable": "Nicht verfügbar", "state_not_configured": "Keine Zustandsrückmeldung"};
  const enStates = {"state_open": "Open", "state_closed": "Closed", "state_opening": "Opening", "state_closing": "Closing", "state_locked": "Locked", "state_unlocked": "Unlocked", "state_locking": "Locking", "state_unlocking": "Unlocking", "state_jammed": "Jammed", "state_unknown": "Unknown", "state_unavailable": "Unavailable", "state_not_configured": "No status feedback"};
  Object.assign(enStates, {
    share_visible:"Share requested from visible PIN", share:"Saved PIN share requested", reveal:"PIN reveal requested",
    policy_changed:"Protection settings changed", startup_hold:"Startup hold", review_started:"Review started",
    reviewed:"Review confirmed", network_changed:"Network settings changed", alias_changed:"Opener renamed",
    source_changed:"Status source changed"
  });
  Object.assign(de,{"All PINs": "Alle PINs", "All events": "Alle Ereignisse", "All openers": "Alle Öffner", "Valid from": "Gültig ab", "Valid until": "Gültig bis", "Scheduled": "Geplant", "Notify on PIN use": "Bei PIN-Nutzung benachrichtigen", "Greet guest by name": "Gast mit Namen begrüßen", "Your guest access": "Dein Gästezugang", "Connect to the local Wi-Fi.": "Verbinde dich mit dem lokalen WLAN.", "Remaining openings": "Verbleibende Öffnungen", "Copy the invitation including the PIN to the clipboard?": "Einladung einschließlich PIN in die Zwischenablage kopieren?", "Sharing unavailable.": "Teilen nicht möglich.", "Share": "Teilen", "Last use": "Letzte Nutzung", "Requests": "Anfragen", "Bell approval": "Klingelfreigabe", "Bell opening dispatched": "Öffnungsbefehl nach Klingeln gesendet", "Certificate expires": "Zertifikat gültig bis", "Check certificate and key": "Zertifikat und Schlüssel prüfen", "Create PIN": "PIN erstellen", "Print": "Drucken", "Open": "Öffnen", "Copy": "Kopieren", "Integration settings": "Integrationseinstellungen", "New validity (days from now)": "Neue Gültigkeit (Tage ab Beginn bzw. heute)", "New validity (days from start or now)": "Neue Gültigkeit (Tage ab Beginn bzw. heute)"});
  const events = {
    bell_approved:["bell-outline","Bell approval"],bell_dispatched:["door-open","Bell opening dispatched"],
    created:["account-plus-outline","PIN created"], opener_changed:["swap-horizontal","Opener changed"], revoked:["account-remove-outline","PIN revoked"],
    revoked_all:["account-multiple-remove-outline","All PINs revoked"], enabled:["lock-open-check-outline","PIN access enabled"],
    disabled:["lock-outline","PIN access disabled"], opening_requested:["door","Opening requested"],
    opening_dispatched:["door-open","Opening dispatched"], opening_failed:["alert-circle-outline","Opening failed"], invalid_pin:["alert-circle-outline","Invalid PIN"], pin_replaced:["key","PIN replaced"], edited:["pencil-outline","PIN edited"], paused:["pause-circle-outline","PIN paused"], resumed:["play-circle-outline","PIN resumed"], abuse_detected:["shield-alert-outline","Abuse detected"], limits_cleared:["shield-check-outline","Attempt limits reset"]
  };
  Object.assign(enStates, {
    share_visible:"Share requested from visible PIN", share:"Saved PIN share requested", reveal:"PIN reveal requested",
    policy_changed:"Protection settings changed", startup_hold:"Startup hold", review_started:"Review started",
    reviewed:"Review confirmed", network_changed:"Network settings changed", alias_changed:"Opener renamed",
    source_changed:"Status source changed"
  });
  Object.assign(de,{
    "Security review": "Sicherheitsprüfung",
    "Review required": "Prüfung erforderlich",
    "No subnet restriction": "Keine Subnetzbeschränkung",
    "All IPv4 interfaces": "Alle IPv4-Schnittstellen",
    "Recoverable PIN storage": "PINs können wieder angezeigt werden",
    "Check TLS certificate": "TLS-Zertifikat prüfen",
    "Phone approval enabled": "Freigabe per Smartphone aktiv",
    "Access review due": "Zugangsprüfung fällig",
    "All openers": "Alle Öffner",
    "Usage age unknown": "Nutzungszeitpunkt unbekannt",
    "Unused for 90 days": "Seit 90 Tagen ungenutzt",
    "Last review": "Letzte Prüfung",
    "Review guest permissions": "Gastberechtigungen prüfen",
    "Confirm review": "Prüfung bestätigen",
    "Pause for restore review": "Nach Wiederherstellung zur Prüfung sperren",
    "Security history": "Sicherheitsverlauf",
    "Export CSV": "CSV exportieren",
    "Protection settings": "Schutzeinstellungen",
    "Allow saved PIN reveal and sharing": "Gespeicherte PINs anzeigen und teilen",
    "When off, share only at creation. Re-enabling applies to new or replaced PINs.": "Wenn deaktiviert, nur beim Erstellen teilen. Erneutes Aktivieren gilt für neue oder ersetzte PINs.",
    "Require recent HA login for saved PINs and security changes": "Neue HA-Anmeldung für gespeicherte PINs und Sicherheitsänderungen verlangen",
    "Use a new browser login within five minutes. App sessions may be older.": "Innerhalb von fünf Minuten nach einer neuen Browser-Anmeldung verwenden. App-Sitzungen können älter sein.",
    "Pause access after each restart or reload for review": "Nach jedem Neustart oder Neuladen bis zur Prüfung sperren",
    "Security history in days (1–365)": "Sicherheitsverlauf in Tagen (1–365)",
    "Review interval in days (0 = off)": "Prüfintervall in Tagen (0 = aus)",
    "Erase all saved PIN display copies permanently? PINs keep working. Existing backups are unaffected.": "Alle anzeigbaren PIN-Kopien endgültig löschen? Die PINs funktionieren weiterhin. Alte Sicherungen bleiben unverändert.",
    "Security settings saved.": "Sicherheitseinstellungen gespeichert.",
    "Pause PIN access and bell approvals now?": "PIN-Zugang und Klingelfreigaben jetzt sperren?",
    "Reviewed all permissions? Paused access stays off until enabled separately.": "Alle Berechtigungen geprüft? Gesperrter Zugang muss separat aktiviert werden.",
    "Review updated.": "Prüfung aktualisiert.",
    "Refresh before confirming.": "Vor der Bestätigung aktualisieren.",
    "Share now. This PIN cannot be revealed later.": "Jetzt teilen. Diese PIN kann später nicht angezeigt werden.",
    "No events": "Keine Ereignisse",
    "Review due in Settings": "Prüfung in den Einstellungen fällig",
    "share_visible": "Teilen angefordert",
    "policy_changed": "Schutzeinstellungen geändert",
    "startup_hold": "Start-Sperre",
    "review_started": "Prüfung begonnen",
    "reviewed": "Prüfung abgeschlossen",
    "network_changed": "Netzwerk geändert",
    "alias_changed": "Öffnername geändert",
    "source_changed": "Statusquelle geändert",
    "reveal": "Anzeige angefordert",
    "share": "Teilen angefordert"
});
  class DigitalPinpadPanel extends HTMLElement {
    constructor() {
      super(); this.attachShadow({mode:"open"}); this.data=null; this.busy=false;
      this.error=""; this.notice=""; this.secret=null; this.timer=null;
      this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this._resetUI();this._started=false;this._generation=0;
      this.shadowRoot.addEventListener?.("click",event=>{
        const button=event.target.closest?.("[data-action]");
        if(button&&!button.disabled)this._action(button.dataset.action,button.dataset.id);
      });
      this._onVisibility=()=>{ if (document.hidden) this._hideSecret(); };
    }
    connectedCallback() {
      document.addEventListener("visibilitychange",this._onVisibility);
      this._render();
      if(this._hass && !this._started) this._load();
    }
    disconnectedCallback() {
      document.removeEventListener("visibilitychange",this._onVisibility);
      clearTimeout(this.timer); this.secret=null; this.data=null; this._started=false;
      this._generation++; this.busy=false; this._resetUI();this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this._render();
    }
    set hass(value) {
      const wasAdmin=this._hass?.user?.is_admin; this._hass=value;
      if (!value?.user?.is_admin) { this._generation++; this.data=null; this.secret=null; this._resetUI();this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this._started=false; this.busy=false; if(this.isConnected) this._render(); return; }
      if(wasAdmin===false) this._started=false;
      if(this.isConnected && !this._started) this._load();
      const menu=this.shadowRoot.querySelector("ha-menu-button");
      if(menu){ menu.hass=value; menu.narrow=this._narrow; }
    }
    set narrow(value) { this._narrow=value;const menu=this.shadowRoot.querySelector("ha-menu-button");if(menu) menu.narrow=value; }
    async _call(action, fields={}) {
      if(!this._hass?.user?.is_admin) throw new Error("Administrator access is required.");
      return this._hass.callWS({type:"digital_pinpad/admin",action,...fields});
    }
    _t(value) { return this._hass?.locale?.language?.toLowerCase().startsWith("de") ? (de[value]||enStates[value]||value) : (enStates[value]||value); }
    _date(value) {
      if(value===null) return this._t("Never expires");
      return new Date(value*1000).toLocaleString(this._hass?.locale?.language || undefined,{dateStyle:"medium",timeStyle:"short"});
    }
    _safeError(error) {
      const german=this._hass?.locale?.language?.toLowerCase().startsWith("de");
      if(error?.code==="duplicate_pin"){
        const id=error.message?.match(/\[([a-zA-Z0-9_-]+)\]$/)?.[1];
        const guest=id&&this.data?.guests?.find(g=>g.id===id);
        const owner=guest?" ("+guest.name+")":"";
        return german
          ?"Diese PIN ist bereits vergeben"+owner+". Wähle eine andere PIN oder bearbeite den vorhandenen Eintrag."
          :"This PIN already belongs to a saved guest"+owner+". Choose a different PIN or edit the existing entry.";
      }
      if(error?.code==="fresh_login")return this._t("Use a new browser login within five minutes. App sessions may be older.");
      if(error?.code==="review_required")return this._t("Review required");
      if(error?.code==="review_changed")return this._t("Refresh before confirming.");
      if(error?.code==="invalid_format")return german?"Home Assistant hat das Formular abgelehnt. Panel neu laden und Version prüfen.":"Home Assistant rejected the form. Reload the panel and check its version.";
      const known=["unauthorized","not_running","not_found","not_recoverable","invalid_guest","invalid_pin","invalid_opener","invalid_name","confirmation_required","invalid_setting","operation_failed"];
      if(this._hass?.locale?.language?.toLowerCase().startsWith("de")){
        const errors={unauthorized:"Administratorzugriff erforderlich.",not_running:"Digital PIN Pad läuft nicht.",not_found:"Dieser PIN wurde nicht gefunden.",not_recoverable:"PIN kann nicht angezeigt werden.",invalid_guest:"Prüfe Name, Gültigkeit, Öffnungen und Zeitfenster.",invalid_pin:"Gib genau sechs Ziffern ein oder lasse das Feld leer.",invalid_opener:"Wähle mindestens einen konfigurierten Öffner.",invalid_name:"Gib maximal 80 Zeichen ein.",confirmation_required:"Bestätige die Änderung.",invalid_setting:"Prüfe die Einstellung."};
        return errors[error?.code]||this._t("Could not complete the request. Refresh and check Home Assistant logs.");
      }
      return known.includes(error?.code) && error.message ? error.message : this._t("Could not complete the request. Refresh and check Home Assistant logs."); }
    async _load() {
      this._started=true;
      if(!this._hass?.user?.is_admin || this.busy) return;
      const generation=++this._generation; this.busy=true;this.error="";this._render();
      try { const data=await this._call("get"); if(this.isConnected&&generation===this._generation) this.data=data; }
      catch(e){if(this.isConnected&&generation===this._generation){this.data=null;this.error=this._safeError(e);}}
      finally {if(generation===this._generation){this.busy=false;this._render();}}
    }
    async _mutate(action,fields,success) {
      if(this.busy) return;
      const generation=++this._generation;
      const form=action==="create"&&!this.secret?this.shadowRoot.querySelector("#create-pin"):
        action==="edit"?this.shadowRoot.querySelector("[data-edit-guest]"):null;
      this.busy=true;this.error="";this.notice="";this._hideSecret(false);
      if(form){
        // Keep the masked input in its original DOM node while awaiting HA.
        form.inert=true;
        const feedback=form.querySelector("[role=alert]");
        feedback.hidden=false;
        feedback.textContent=this._t("Loading…");
      }else this._render();
      try {
        const response=await this._call(action,fields);
        if(!this.isConnected||generation!==this._generation) return;
        this.notice=this._t(success);
        this.dirty=false;
        if(action==="edit"||action==="set_openers")this.modal={kind:"details",id:fields.guest_id};
        if(["create","revoke","revoke_all","set_paused","set_opener_name","set_state_source"].includes(action))this.modal=null;
        if(action==="create"){this.query="";this.status="";}
        if(action==="create"){this.draft={name:"",days:1,uses:0,openers:null,schedule:null};if(!document.hidden)this._showSecret(response.pin,null,response.guest_id);}
        if(action==="reveal"){if(!document.hidden)this._showSecret(response.pin,fields.guest_id);}
        else {
          try {const data=await this._call("get");if(this.isConnected&&generation===this._generation)this.data=data;}
          catch(e){if(this.isConnected&&generation===this._generation){this.data=null;this.error=this._t("The change was saved, but refreshing failed. Use Refresh.");}}
        }
      } catch(e){if(this.isConnected&&generation===this._generation)this.error=this._safeError(e);}
      finally {
        if(generation===this._generation){
          this.busy=false;
          if(form && this.error && !this.notice && form===this.shadowRoot.querySelector(action==="edit"?"[data-edit-guest]":"#create-pin") && !document.hidden){
            form.inert=false;
            const feedback=form.querySelector("[role=alert]");
            feedback.textContent=this.error;
            feedback.scrollIntoView?.({block:"center"});
          }else{
            this._render();
            if(action==="create")this._showCreateResult();
          }
        }
      }
    }
    _showCreateResult() {
      const target=this.shadowRoot.querySelector(this.error||!this.secret?".notice":".secret");
      if(this.error&&!this.notice){
        const feedback=this.shadowRoot.querySelector("#create-pin [role=alert]");
        if(feedback){feedback.hidden=false;feedback.textContent=this.error;}
      }
      target?.scrollIntoView?.({block:"center"});
    }
    _showSecret(pin,id,createdId=null) {
      clearTimeout(this.timer); this.secret={pin,id,createdId};
      this.timer=setTimeout(()=>this._hideSecret(),30000);
    }
    _hideSecret(render=true) {
      if(this._pendingShare){
        this._clearShare();this.notice="";
        if(render&&this.isConnected)this._render();
      }
      clearTimeout(this.timer); if(!this.secret) return; this.secret=null;
      if(render&&this.isConnected)this._render();
    }
    async _copy(text) {
      try { await navigator.clipboard.writeText(text);this.notice=this._t("Copied to clipboard."); }
      catch {this.notice=this._t("Clipboard unavailable. Select and copy the displayed value manually.");}
      this._render();
    }
    _openerName(id) {
      return this.data?.openers?.find(x=>x.id===id)?.name || id || this._t("Not configured");
    }
    _openerCheckboxes(selected, disabled="") {
      const openers=this.data?.openers||[];
      return openers.map(o=>`<label class="opener-choice"><input type="checkbox" name="openers" value="${esc(o.id)}" ${selected.includes(o.id)?"checked":""} ${disabled}>${esc(o.name)}</label>`).join("");
    }
    async _changeOpeners(id,openers) {
      const guest=this.data?.guests.find(item=>item.id===id);
      if(!guest||this.busy)return;
      if(!openers.length){this.error=this._t("Select at least one opener.");this._render();return;}
      if(openers.length===guest.openers.length&&openers.every(o=>guest.openers.includes(o))){
        this.dirty=false;
        return this._navigate("pins",{kind:"details",id});
      }
      if(openers.length>1&&openers.length===this.data.openers.length&&!window.confirm("⚠ "+this._t("All openers")))return;
      if(!window.confirm(this._hass?.locale?.language?.toLowerCase().startsWith("de")?`${guest.name} darf folgende Öffner auslösen: ${openers.map(o=>this._openerName(o)).join(", ")}. Alle Personen mit diesem PIN erhalten diese Berechtigungen. Bestätigen?`:`Allow ${guest.name} to open: ${openers.map(o=>this._openerName(o)).join(", ")}? Anyone with this PIN will have these permissions.`)){
        return;
      }
      return this._mutate("set_openers",{guest_id:id,openers,confirm:true},"Openers updated.");
    }
    _scheduleFields(schedule, disabled="") {
      const t=x=>this._t(x), days=schedule?.days||[0,1,2,3,4,5,6];
      return `<fieldset class="schedule"><legend>${t("Access schedule")}</legend>
        <label class="opener-choice"><input type="checkbox" name="restrict" ${schedule?"checked":""} ${disabled}>${t("Restrict access to selected days and hours")}</label>
        <div class="weekdays">${["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map((day,i)=>`<label class="opener-choice"><input type="checkbox" name="weekday" value="${i}" ${days.includes(i)?"checked":""} ${disabled}>${t(day)}</label>`).join("")}</div>
        <div class="two"><label>${t("From")}<input type="time" name="start" value="${esc(schedule?.start||"08:00")}" ${disabled}></label><label>${t("Until")}<input type="time" name="end" value="${esc(schedule?.end||"17:00")}" ${disabled}></label></div>
        <small>${t("Same start/end = entire selected day; overnight ends the following day.")}</small><small>${t("Time zone")}: ${esc(this.data?.timezone||"")}</small></fieldset>`;
    }
    _readSchedule(v) {
      if(!v.has("restrict"))return null;
      const days=v.getAll("weekday").map(Number);
      if(!days.length)throw Error(this._t("Select at least one weekday."));
      if(!v.get("start")||!v.get("end"))throw Error(this._t("Enter both schedule times."));
      return {days,start:v.get("start"),end:v.get("end")};
    }
    _local(stamp) {
      if(!stamp)return "";
      const options={timeZone:this.data.timezone||"UTC",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"};
      const fields=Object.fromEntries(new Intl.DateTimeFormat("en-GB",options).formatToParts(new Date(stamp*1000)).map(x=>[x.type,x.value]));
      return fields.year+"-"+fields.month+"-"+fields.day+"T"+fields.hour+":"+fields.minute;
    }
    _preferences(g,disabled) {
      const t=x=>this._t(x);
      return `<label>${t("Valid from")} (${esc(this.data.timezone||"UTC")})<input type="datetime-local" name="starts" value="${esc(g.startInput??this._local(g.starts))}" ${disabled}></label>
        <label class="opener-choice"><input type="checkbox" name="notify_usage" ${g.notify_usage!==false?"checked":""} ${disabled}>${t("Notify on PIN use")}</label>
        <label class="opener-choice"><input type="checkbox" name="greet" ${g.greet?"checked":""} ${disabled}>${t("Greet guest by name")}</label>`;
    }
    _prefs(v) {return {starts:v.get("starts")||"",greet:v.has("greet"),notify_usage:v.has("notify_usage")};}
    _invitation(g,credential=this.secret) {
      if(!credential||!g?.id||(credential.id??credential.createdId)!==g.id||!this._hass?.user?.is_admin)return "";
      const t=x=>this._t(x), d=this.data;
      const lines=[t("Your guest access"),d.wifi?"Wi-Fi · "+d.wifi:t("Connect to the local Wi-Fi."),d.url,"PIN · "+credential.pin,
        t("Opens")+" · "+g.openers.filter(id=>d.openers.some(o=>o.id===id)).map(id=>this._openerName(id)).join(", ")];
      if(g.starts)lines.push(t("Valid from")+" "+this._local(g.starts).replace("T"," "));
      lines.push(g.expires?t("Valid until")+" "+this._local(g.expires).replace("T"," "):t("Never expires"));
      if(g.remaining!==null)lines.push(t("Remaining openings")+" · "+g.remaining);
      if(g.schedule)lines.push(g.schedule.days.map(i=>t(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][i])).join(", ")+" · "+g.schedule.start+"–"+g.schedule.end);
      if(g.starts||g.expires||g.schedule)lines.push(d.timezone||"UTC");
      return lines.join("\n");
    }
    _clearShare(){
      clearTimeout(this._shareTimer);
      this._pendingShare=null;
    }
    _shareHint(){
      return this._t(window.isSecureContext===false
        ?"Use an HTTPS server URL in Companion App settings to enable system sharing."
        :"System sharing is unavailable in this view. Reveal the PIN first to select the invitation manually.");
    }
    async _shareMasked(g){
      if(this.modal?.kind!=="details"||this.modal.id!==g.id||this.secret||!g.recoverable||
        !this._hass?.user?.is_admin||document.hidden||this.busy)return;
      if(typeof navigator.share!=="function"){
        this.error=this._shareHint();this._render();return;
      }
      const previous=this._pendingShare;
      if(previous&&!previous.retry)return;
      const retry=previous?.id===g.id&&previous.until>Date.now();
      this._clearShare();
      const request={id:g.id};
      this._pendingShare=request;
      const current=()=>this._pendingShare===request&&this.modal?.id===g.id&&this.isConnected&&
        this._hass?.user?.is_admin&&!document.hidden&&this.data?.guests.includes(g);
      this.error="";this.notice="";
      try{
        // Never mount the PIN, place it on the clipboard, or pass it in a URL.
        const payload=retry?previous.payload:await this._call("share",{guest_id:g.id});
        if(!current())return;
        if(payload.id!==g.id||payload.name!==g.name||!payload.pin||
          (payload.expires!=null&&payload.expires<=Date.now()/1000)){
          this.error=this._t("Refresh guest details before sharing.");return;
        }
        const text=this._invitation(payload,payload);
        if(!text||(navigator.canShare&&!navigator.canShare({text}))){
          this.error=this._shareHint();return;
        }
        try{
          await navigator.share({text});
        }catch(error){
          if(!current()||error?.name==="AbortError")return;
          if(!retry&&error?.name==="NotAllowedError"){
            // A delayed HA response can consume iOS user activation. A second
            // tap calls Web Share synchronously with a short-lived snapshot.
            this._pendingShare={id:g.id,retry:true,payload,until:Date.now()+15000};
            this.notice=this._t("Tap Share again to open the system share sheet.");
            this._shareTimer=setTimeout(()=>{
              this._clearShare();this.notice="";this._render();
            },15000);
            this._render();return;
          }
          this.error=this._shareHint();
        }
      }catch(error){
        if(current())this.error=error?.code==="fresh_login"?this._safeError(error):this._t("Refresh guest details before sharing.");
      }finally{
        if(current()){
          this._clearShare();
          this._render();
        }
      }
    }
    async _share(g) {
      if(g.paused||!g.opener_configured||g.remaining===0||(g.expires&&g.expires<=Date.now()/1000))return;
      if(!this.secret)return this._shareMasked(g);
      const text=this._invitation(g);
      if(!text)return;
      const secret=this.secret;
      if(this.data.security)this._call("share_visible",{guest_id:g.id}).catch(()=>{});
      try{
        if(typeof navigator.share==="function"&&(!navigator.canShare||navigator.canShare({text}))){
          // This call must stay in the original tap handler for mobile browsers.
          await navigator.share({text});
          return;
        }
      }catch(e){
        if(e?.name==="AbortError")return;
      }
      if(this.secret!==secret||document.hidden||!this._hass?.user?.is_admin)return;
      secret.manual=true;
      this.notice="";this.error="";
      this._render();
      this._selectInvitation();
    }
    _manualShare(g){
      if(!g||!this.secret?.manual)return "";
      const text=this._invitation(g);
      if(!text)return "";
      const hint=window.isSecureContext===false?"Open Home Assistant over HTTPS for system sharing.":"Sharing unavailable.";
      return `<section class="manual-share"><small>${this._t(hint)} ${this._t("Select the text, then choose Share or Copy if available.")}</small>
        <pre tabindex="0" dir="auto">${esc(text)}</pre>
        <button data-action="select-invitation">${this._t("Select invitation")}</button></section>`;
    }
    _selectInvitation(){
      const node=this.shadowRoot.querySelector(".manual-share pre");
      if(!node||!this.secret?.manual)return;
      node.scrollIntoView({block:"nearest"});
      const selection=this.shadowRoot.getSelection?.()||window.getSelection?.();
      if(!selection)return;
      const range=document.createRange();
      range.selectNodeContents(node);
      selection.removeAllRanges();
      selection.addRange(range);
    }
    _filters() {
      const rows=this.data.activity, t=x=>this._t(x);
      const guests=new Map(this.data.guests.map(g=>[g.id,g.name]));
      const ops=new Set(), actions=new Set();
      for(const row of rows){
        if(row.guest_id&&!guests.has(row.guest_id))guests.set(row.guest_id,row.name);
        if(row.opener)ops.add(row.opener);
        for(const id of row.openers||[])ops.add(id);
        actions.add(row.action);
      }
      const select=(key,label,values)=>`<select data-filter="${key}" aria-label="${t(label)}"><option value="">${t(label)}</option>${values.map(([id,text])=>`<option value="${esc(id)}" ${this.filters[key]===id?"selected":""}>${esc(text)}</option>`).join("")}</select>`;
      return `<div class="filters">${select("guest","All PINs",[...guests])}${select("opener","All openers",[...ops].map(id=>[id,this._openerName(id)]))}${select("action","All events",[...actions].map(a=>[a,t(events[a]?.[1]||a)]))}</div>`;
    }
    _matches(row) {
      const {guest,opener,action}=this.filters;
      return (!guest||guest===row.guest_id)&&(!opener||opener===row.opener||row.openers?.includes(opener))&&(!action||action===row.action);
    }
    _editForm(g) {
      const t=x=>this._t(x), disabled=this.busy?"disabled":"";
      return `<form autocomplete="off" class="guest-edit" data-edit-guest="${esc(g.id)}">
        <div role="alert" hidden></div>
        <label>${t("Guest name")}<input name="guest_display_name" autocomplete="off" autocorrect="off" spellcheck="false" value="${esc(g.name)}" required maxlength="60" ${disabled}></label>
        <label class="opener-choice"><input type="checkbox" name="replace_pin" ${disabled}>${t("Replace existing PIN")}</label>
        <label hidden data-replacement>${t("Six-digit PIN")}<input name="guest_access_code" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="new-password" required disabled></label>
        <div class="two"><label>${t("New validity (days from start or now)")}<input name="days" type="number" min="0" max="${esc(this.data.max_days)}" step="1" ${disabled}><small>${t("Blank = unchanged; 0 = unlimited")}</small></label>
        <label>${t("New remaining openings")}<input name="uses" type="number" min="0" max="500" step="1" ${disabled}><small>${t("Blank = unchanged; 0 = unlimited")}</small></label></div>
        <details class="advanced" ${g.schedule||g.starts?"open":""}><summary>${t("Advanced options")}</summary><div>${this._preferences(g,disabled)}${this._scheduleFields(g.schedule,disabled)}</div></details>
        <div class="foot"><button class="primary" type="submit" ${disabled}>${t("Save changes")}</button><button type="button" data-action="cancel-edit">${t("Cancel")}</button></div></form>`;
    }
    _stateOptions(opener) {
      const source=opener.state_source||"", options=this.data.status_entities||[];
      return `<option value="">${this._t("Automatic (cover / lock) or no feedback")}</option>`+
        (source&&!options.some(o=>o.id===source)?`<option value="${esc(source)}" selected>${esc(source)}</option>`:"")+
        options.map(o=>`<option value="${esc(o.id)}" ${source===o.id?"selected":""}>${esc(o.name)} (${esc(o.id)})</option>`).join("");
    }
    _guest(g) {
      const t=x=>this._t(x), visible=this.secret?.id===g.id;
      const german=this._hass?.locale?.language?.toLowerCase().startsWith("de");
      const left=g.remaining===null?t("Unlimited openings"):german?`${g.remaining} Öffnungen übrig`:`${g.remaining} opening${g.remaining===1?"":"s"} left`;
      const state=this._status(g);
      const days=g.schedule?.days?.map(i=>t(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][i])).join(", ");
      return `<div class="guest-main"><div class="guest-info"><div class="name"><span class="guest-state">${t(state)}</span></div><div class="details">${g.starts?`<span>${t("Valid from")} ${esc(this._local(g.starts).replace("T"," "))} ${esc(this.data.timezone)}</span>`:""}<span>${t("Requests")} · ${esc(g.use_count||0)}</span><span>${t("Last use")} · ${g.last_used?esc(this._date(g.last_used)):"—"}</span><span>${esc(this._date(g.expires))}</span><span>${esc(left)}</span></div>${g.schedule?`<small>${esc(days)} · ${esc(g.schedule.start)}–${esc(g.schedule.end)}</small>`:""}<div class="opener-label">${t("Opens")}: ${esc(g.openers.map(o=>this._openerName(o)).join(", ")||t("None"))}</div>${g.opener_configured?"":`<small>${t("Access blocked until an opener is assigned.")}</small>`}${g.openers.some(id=>!this.data.openers.some(o=>o.id===id))?`<small>${t("Removed openers cannot be activated.")}</small>`:""}</div></div>
        <div class="actions">${g.recoverable?`<span class="pin">${visible?esc(this.secret.pin):"••••••"}</span>
        <button class="icon-button" data-action="${visible?"hide":"reveal"}" data-id="${esc(g.id)}" aria-label="${t(visible?"Hide":"Reveal")} ${t("PIN for")} ${esc(g.name)}" title="${t(visible?"Hide":"Reveal")} PIN" ${this.busy?"disabled":""}>${icon(visible?"eye-off-outline":"eye-outline")}</button>
        ${!g.paused&&g.opener_configured&&g.remaining!==0&&(!g.expires||g.expires>Date.now()/1000)?`<button data-action="share" data-id="${esc(g.id)}">${shareIcon()}${t("Share")}</button>`:""}
        ${visible?`<button class="icon-button" data-action="copy-pin" title="${t("Copy PIN")}" aria-label="${t("Copy PIN")}">${icon("content-copy")}</button>`:""}`:`<span class="legacy" title="${t("Not recoverable")}">${t("Not recoverable")}</span>`}
        </div>${this._manualShare(g)}`;
    }
    _resetUI(){
      this._clearShare();
      this.tab="pins"; this.modal=null; this.dirty=false; this.query=""; this.status="";
      this.sortKey="name"; this.reverse=false; this.filters={}; this.notice=""; this.error="";
    }
    _navigate(tab,modal=null){
      if(this.busy||!this.data)return;
      if(this.dirty&&!window.confirm(this._t("Discard unsaved changes?")))return;
      this._hideSecret(false);
      this.dirty=false; this.modal=modal; this.tab=tab; this.error=""; this.notice="";
      this.draft={name:"",days:1,uses:0,openers:null,schedule:null};
      this._render();
    }
    _status(g){
      if(g.paused)return "Paused";
      if(!g.opener_configured)return "Not configured";
      if(g.remaining===0||(g.expires!=null&&g.expires<=Date.now()/1000))return "Expired / exhausted";
      if(g.starts>Date.now()/1000)return "Scheduled";
      if(g.active===false)return "Expired / exhausted";
      return g.allowed_now===false?"Outside access time":"Active";
    }
    _rows(){
      const t=x=>this._t(x), openers=g=>g.openers.map(id=>this._openerName(id)).join(", ");
      const query=this.query.trim().toLocaleLowerCase();
      const list=this.data.guests.filter(g=>(!this.status||this._status(g)===this.status)&&
        [g.name,openers(g)].some(x=>x.toLocaleLowerCase().includes(query)));
      const value=g=>({name:g.name,openers:openers(g),expires:g.expires??Infinity,status:t(this._status(g))})[this.sortKey];
      list.sort((a,b)=>(this.reverse?-1:1)*(this.sortKey==="expires"?value(a)-value(b):
        value(a).localeCompare(value(b),undefined,{numeric:true,sensitivity:"base"})));
      return list.map(g=>{
        const state=this._status(g);
        return `<div class="guest">
          <button class="row-main" data-action="details" data-id="${esc(g.id)}">
            <span class="who"><span class="avatar">${icon("account-outline")}</span><b>${esc(g.name)}</b></span>
            <span class="targets">${esc(openers(g)||t("None"))}</span>
            <span class="expiry">${esc(this._date(g.expires))}</span>
            <span class="badge ${state==="Active"?"active":state==="Paused"?"paused":""}">${t(state)}</span>
          </button>
          <button class="icon-button more" data-action="options" data-id="${esc(g.id)}" aria-label="${t("Actions")} · ${esc(g.name)}">${icon("dots-vertical")}</button>
        </div>`;
      }).join("")||`<div class="empty">${t(this.data.guests.length?"No matching guests":"No active PINs. Create a PIN to grant access.")}</div>`;
    }
    _pins(){
      const t=x=>this._t(x), d=this.data;
      const states=["Active","Scheduled","Paused","Outside access time","Expired / exhausted","Not configured"];
      return `<div class="toolbar">
        <label class="search">${icon("magnify")}<input type="search" autocomplete="off" aria-label="${t("Search PINs")}" placeholder="${t("Search PINs")}" value="${esc(this.query)}"></label>
        <select id="status" aria-label="${t("Status")}"><option value="">${t("All statuses")}</option>${states.map(state=>`<option value="${state}" ${state===this.status?"selected":""}>${t(state)}</option>`).join("")}</select>
        <button class="primary create" data-action="new">${icon("plus")}${t("Create PIN")}</button>
      </div>
      <section class="card roster" aria-label="${t("Guest PINs")}">
        <div class="headings">${[["name","Name"],["openers","Openers"],["expires","Validity"],["status","Status"]].map(([key,title])=>
          `<button data-action="sort" data-id="${key}">${t(title)} ${this.sortKey===key?icon(this.reverse?"arrow-down":"arrow-up"):""}</button>`).join("")}</div>
        <div id="rows">${this._rows()}</div>
      </section>
      <div class="counts">${t("Guest PINs")} · ${d.guests.length} &nbsp; / &nbsp; ${t("Active PINs")} · ${d.guests.filter(g=>this._status(g)==="Active").length}</div>`;
    }
    _activity(){
      const t=x=>this._t(x);
      return `<h2>${t("Recent activity")}</h2>${this._filters()}
        <section class="card activity">${this.data.activity.filter(a=>this._matches(a)).map(a=>{
          const [ic,label]=events[a.action]||["information-outline",a.action];
          const target=a.opener?this._openerName(a.opener):(a.openers||[]).map(id=>this._openerName(id)).join(", ");
          return `<div class="event"><span class="event-mark ${["invalid_pin","abuse_detected"].includes(a.action)?"invalid":""}">${icon(ic)}</span>
            <strong>${esc(t(label))}</strong><span>${esc(["invalid_pin","abuse_detected","limits_cleared"].includes(a.action)?t(a.name):a.name)}</span>
            <span class="muted">${esc(target)}</span><time>${esc(this._date(a.time))}</time></div>`;
        }).join("")||`<div class="empty">${t("No activity yet.")}</div>`}</section>`;
    }
    _qr(){
      const t=x=>this._t(x), d=this.data;
      return `<section class="card section split qr-page">
        <img class="qr" src="data:image/png;base64,${esc(d.qr)}" alt="${t("QR code for the guest keypad")}">
        <div><h2>${t("Guest QR code")}</h2><p>${t("Guests must join your local Wi-Fi before scanning.")}</p>
          ${d.wifi?`<p>Wi-Fi · <b>${esc(d.wifi)}</b></p>`:""}<p class="url">${esc(d.url)}</p>
          <div class="links"><a class="button" download="digital-pinpad-qr.png" href="data:image/png;base64,${esc(d.qr)}">${icon("download")}PNG</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/qr">${icon("printer-outline")}${t("Print")}</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/">${icon("open-in-new")}${t("Open")}</a>
          <button data-action="share-qr">${shareIcon()}${t("Share")}</button></div>
        </div></section>`;
    }
    _security(){
      const s=this.data.security;
      if(!s||this.modal)return "";
      const p=s.policy,t=x=>esc(this._t(x));
      const option=(key,label)=>`<label class="actions"><input type="checkbox" name="${key}" ${p[key]?"checked":""}> ${t(label)}</label>`;
      return `<section class="card section" style="overflow-wrap:anywhere">
        <h2>${t("Security review")}</h2>
        ${s.warnings.map(x=>`<p>• ${t(x)}</p>`).join("")}
        <small>${t("Last review")} · ${s.reviewed?esc(this._date(s.reviewed)):"—"}</small>
        <details><summary>${t("Review guest permissions")} (${s.grants.length})</summary>
          ${s.grants.map(r=>{
            const g=this.data.guests.find(x=>x.id===r.id);
            return g?`<p><button data-action="details" data-id="${esc(g.id)}">${esc(g.name)}</button> · ${t(this._status(g))}<br>
              ${esc(g.openers.map(o=>this._openerName(o)).join(", "))}<br><small>${r.flags.map(t).join(" · ")}</small></p>`:"";
          }).join("")}
          <button data-action="finish_review">${t("Confirm review")}</button>
        </details>
        <div class="actions">${s.hold?"":`<button data-action="start_review">${t("Pause for restore review")}</button>`}
          <button data-action="audit">${t("Security history")}</button>
          <button data-action="csv">${t("Export CSV")}</button></div>
        <details><summary>${t("Protection settings")}</summary>
          <form id="protection" style="display:grid;gap:12px;min-width:0">
          ${option("recoverable","Allow saved PIN reveal and sharing")}
          <small>${t("When off, share only at creation. Re-enabling applies to new or replaced PINs.")}</small>
          ${option("recent_login","Require recent HA login for saved PINs and security changes")}
          <small>${t("Use a new browser login within five minutes. App sessions may be older.")}</small>
          ${option("startup_hold","Pause access after each restart or reload for review")}
          <label>${t("Security history in days (1–365)")}<input type="number" required min="1" max="365" name="retention" value="${p.retention}"></label>
          <label>${t("Review interval in days (0 = off)")}<input type="number" required min="0" max="365" name="interval" value="${p.interval}"></label>
          <button class="primary" type="submit">${t("Save")}</button></form></details>
        <div id="audit-results" aria-live="polite"></div></section>`;
    }
    async _audit(exportFile){
      const target=this.shadowRoot.querySelector("#audit-results");
      if(!target)return;
      try{
        const {events:history}=await this._call("audit");
        if(!target.isConnected||document.hidden||!this._hass?.user?.is_admin)return;
        if(exportFile){
          const rows=history.map(e=>[new Date(e.time*1000).toISOString(),e.action,e.guest_id].map(x=>/^[a-zA-Z0-9][a-zA-Z0-9_.:T-]*$/.test(x)?x:"").join(","));
          const a=document.createElement("a");
          a.href=URL.createObjectURL(new Blob([["time_utc,event,guest_id",...rows].join("\r\n")],{type:"text/csv"}));
          a.download="pinpad-security.csv";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
        }else{
          target.style.cssText="max-height:22rem;overflow:auto;white-space:pre-line";
          target.textContent=history.map(e=>{
            const guest=this.data.guests.find(g=>g.id===e.guest_id);
            return [this._date(e.time),this._t(events[e.action]?.[1]||e.action),guest?.name||e.guest_id].filter(Boolean).join(" · ");
          }).join("\n")||this._t("No events");
        }
      }catch(e){target.textContent=this._safeError(e);}
    }
    _settings(){
      const t=x=>this._t(x), d=this.data, disabled=this.busy?"disabled":"";
      return `<div class="split"><div class="column">
        <section class="card section"><div class="section-title"><h2>${t("PIN access")}</h2>
          <button class="switch ${d.enabled?"on":""}" role="switch" aria-label="${t("PIN access")}" aria-checked="${d.enabled}" data-action="toggle" ${disabled}><span></span></button></div>
          <b>${t(d.enabled?"Enabled":"Disabled")}</b><p class="muted">${t("Doorbell remains available")}</p></section>
        <section class="card section"><h2>${t("Settings")}</h2><small>Digital PIN Pad · v0.7.0</small>
          ${d.tls_expiry?`<p class="muted">${t("Certificate expires")} · ${esc(this._date(d.tls_expiry))}</p>`:""}${d.tls_error?`<p role="alert">${t("Check certificate and key")}</p>`:""}
          <p class="muted" style="font-size:13px;margin-bottom:12px">${t("Change the configured openers, bell, Wi-Fi name or HTTPS certificate in the integration settings. Hide the sidebar shortcut in your Home Assistant profile.")}</p>
          <a class="button" href="/config/integrations">${t("Integration settings")} ${icon("chevron-right")}</a>
        </section>
        ${this._security()}
        <details class="card section"><summary>${t("Security")}</summary><div class="actions">
          <button data-action="clear-limits" ${disabled}>${t("Clear saved attempt limits")}</button>
          <button class="danger" data-action="revoke-all" ${disabled||(!d.guests.length?"disabled":"")}>${t("Revoke all")}</button></div></details>
        </div><section class="card section"><h2>${t("Opener names")}</h2>
          <p class="muted">${t("Names guests see after entering a PIN. Leave blank for the Home Assistant name.")}</p>
          ${d.openers.map(o=>`<div class="setting-row">
            <strong>${esc(o.name)}</strong>
            <small>${esc(o.id)} · ${esc(t("state_"+(o.state||"not_configured")))}</small>
            <div class="actions">
              <button data-action="alias" data-id="${esc(o.id)}">${icon("pencil-outline")}${t("Edit name")}</button>
              <button data-action="source" data-id="${esc(o.id)}">${icon("access-point")}${t("Status source")}</button>
            </div></div>`).join("")}
        </section></div>`;
    }
    _dialog(){
      if(!this.modal)return "";
      const {kind,id}=this.modal, d=this.data, t=x=>this._t(x), disabled=this.busy?"disabled":"";
      const g=d.guests.find(item=>item.id===id);
      const opener=(kind==="alias"||kind==="source")&&d.openers.find(o=>o.id===id);
      if(kind!=="new"&&!g&&!opener)return "";
      const title=opener?opener.name:kind==="new"?t("Create a PIN"):kind==="edit"?t("Edit PIN")+" · "+g.name:g.name;
      let body;
      if(kind==="new")body=`<form id="create-pin" autocomplete="off">
          <label>${t("Guest name")}<input name="guest_display_name" autocomplete="off" autocorrect="off" spellcheck="false" required maxlength="60" placeholder="${t("e.g. John")}" value="${esc(this.draft.name)}" ${disabled}></label>
          <div><label>${t("Allowed openers")}</label><div class="opener-choices">${this._openerCheckboxes(this.draft.openers??[d.default_opener],disabled)}</div></div>
          <label>${t("Six-digit PIN")}<input name="guest_access_code" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="new-password" ${this.draft.manual?"required":""} placeholder="${this.draft.manual?t("Re-enter your six-digit PIN"):t("Leave blank to generate")}" ${disabled}></label>
          ${this.draft.manual?`<button type="button" id="use-generated">${t("Leave blank to generate")}</button>`:""}
          <div class="two"><label>${t("Validity (days)")}<input name="days" type="number" min="0" max="${esc(d.max_days)}" step="1" required value="${esc(this.draft.days)}" ${disabled}><small>${t("0 = no expiry")}</small></label>
          <label>${t("Max. openings")}<input name="uses" type="number" min="0" max="500" step="1" required value="${esc(this.draft.uses)}" ${disabled}><small>${t("Shared across all selected openers; 0 = unlimited")}</small></label></div>
          <details class="advanced" ><summary>${t("Advanced options")}</summary><div>${this._preferences(this.draft,disabled)}${this._scheduleFields(this.draft.schedule,disabled)}</div></details>
          <div role="alert" hidden></div><div class="foot"><button class="primary full" type="submit" ${disabled}>${icon("plus")}${t("Create PIN")}</button></div></form>`;
      else if(kind==="alias")body=`<form data-alias-opener="${esc(id)}" autocomplete="off">
        <label>${esc(id)}<input name="opener_alias" maxlength="80" value="${esc(opener.alias||"")}" placeholder="${esc(opener.name)}" ${disabled}></label>
        <div class="foot"><button class="primary" type="submit" ${disabled}>${t("Save name")}</button></div></form>`;
      else if(kind==="source")body=`<form data-status-opener="${esc(id)}">
        <label>${t("Status source (optional)")}<select name="source" ${disabled}>${this._stateOptions(opener)}</select></label>
        <div class="foot"><button class="primary" type="submit" ${disabled}>${t("Save status source")}</button></div></form>`;
      else if(kind==="edit")body=this._editForm(g);
      else if(kind==="openers")body=`<form data-guest-openers="${esc(id)}"><h3>${t("Allowed openers")}</h3>
        <div class="opener-choices">${this._openerCheckboxes(g.openers,disabled)}</div>
        <div class="foot"><button class="primary" type="submit" ${disabled}>${t("Save openers")}</button></div></form>`;
      else {
        const action=(key,ic,label)=>`<button data-action="${key}" data-id="${esc(id)}" ${disabled}>${icon(ic)}${t(label)}</button>`;
        body=`${kind==="details"?this._guest(g):""}
          <div class="actions guest-tools">
            ${kind==="options"?action("details","account-outline","Details"):""}
            ${action("edit","pencil-outline","Edit")}
            ${action("openers","door-open","Allowed openers")}
            ${action("pause",g.paused?"play-circle-outline":"pause-circle-outline",g.paused?"Resume":"Pause")}
            <button class="danger" data-action="revoke" data-id="${esc(id)}" aria-label="${t("Revoke PIN for")} ${esc(g.name)}" ${disabled}>${icon("delete-outline")}${t("Revoke")}</button>
          </div>`;
      }
      return `<dialog aria-labelledby="modal-heading"><div class="modal-head"><button class="icon-button" data-action="close" aria-label="${t("Close")}">${icon("close")}</button>
        <h2 id="modal-heading">${esc(title)}</h2></div>
        <div class="modal-body">${this.error?`<div role="alert" class="notice error">${esc(this.error)}</div>`:this.notice?`<div role="status" class="notice">${esc(this.notice)}</div>`:""}${body}</div></dialog>`;
    }
    _render(){
      const t=x=>this._t(x), d=this.data, ready=!!d&&this._hass?.user?.is_admin, disabled=this.busy?"disabled":"";
      const head=`<header><ha-menu-button></ha-menu-button><div class="brand">Digital PIN Pad</div>
        <div class="right"><button class="icon-button" data-action="refresh" ${disabled} aria-label="${t("Refresh")}">${icon("refresh")}</button></div></header>`;
      const nav=`<nav aria-label="Digital PIN Pad">${[["pins","key-outline","PINs"],["activity","history","Activity"],["qr","qrcode","QR Code"],["settings","cog-outline","Settings"]].map(([key,ic,title])=>
        `<button data-action="tab" data-id="${key}" aria-current="${this.tab===key?"page":"false"}">${icon(ic)}${t(title)}</button>`).join("")}</nav>`;
      const message=this.error?`<div role="alert" class="notice error">${icon("alert-circle-outline")}<span>${esc(this.error)}</span></div>`:
        this.notice?`<div role="status" class="notice">${icon("check-circle-outline")}<span>${esc(this.notice)}</span></div>`:"";
      const created=ready&&this.secret?.createdId?d.guests.find(g=>g.id===this.secret.createdId):null;
      const content=!ready?`<div class="card state"><h2>${t(this._hass?.user?.is_admin?(this.busy?"Loading…":"Management unavailable"):"Administrator access required")}</h2><p>${t(this._hass?.user?.is_admin?"Check the integration, then refresh.":"Sign in to Home Assistant with an administrator account.")}</p></div>`:
        this.tab==="pins"?`${d.security&&(d.security.hold||d.security.warnings.includes("Access review due"))?`<button data-action="tab" data-id="settings">${t("Review due in Settings")}</button>`:""}${!d.enabled?`<div class="notice">${t("PIN access")} · ${t("Disabled")}</div>`:""}
         ${this.secret&&this.secret.id===null?`<div class="secret"><span>${t("New PIN")}</span>${d.security&&!d.security.policy.recoverable?`<small>${t("Share now. This PIN cannot be revealed later.")}</small>`:""}<strong class="pin">${esc(this.secret.pin)}</strong><span class="spacer"></span>${created&&!created.paused&&created.opener_configured&&created.remaining!==0&&(!created.expires||created.expires>Date.now()/1000)?`<button class="primary" data-action="share" data-id="${esc(created.id)}">${shareIcon()}${t("Share invitation")}</button>`:""}<button data-action="copy-pin">${icon("content-copy")}${t("Copy")}</button><button data-action="hide">${t("Hide")}</button>${this._manualShare(created)}${created&&!this.secret.manual&&typeof navigator!=="undefined"&&navigator.share?`<small style="flex-basis:100%">${esc(created.name)} · ${t("Choose WhatsApp or Messenger in the share sheet.")}</small>`:""}</div>`:""}
          ${this._pins()}`:this.tab==="activity"?this._activity():this.tab==="qr"?this._qr():this._settings();
      const root=this.shadowRoot;
      root.innerHTML=`<style>${styles}</style>${head}${ready?nav:""}<main>${ready&&this.modal?"":message}${content}</main>${ready?this._dialog():""}`;
      const dialog=root.querySelector("dialog");
      if(dialog){
        dialog.showModal();
        dialog.addEventListener("cancel",e=>{e.preventDefault();this._action("close");});
        dialog.addEventListener("input",()=>this.dirty=true);
        dialog.addEventListener("change",()=>this.dirty=true);
      }
      const search=root.querySelector(".search input");
      if(search)search.addEventListener("input",()=>{
        this.query=search.value;
        root.querySelector("#rows").innerHTML=this._rows();
      });
      root.querySelector("#protection")?.addEventListener("submit",e=>{
        e.preventDefault();
        const v=new FormData(e.target);
        const policy={recoverable:v.has("recoverable"),recent_login:v.has("recent_login"),startup_hold:v.has("startup_hold"),retention:Number(v.get("retention")),interval:Number(v.get("interval"))};
        const erase=d.security.policy.recoverable&&!policy.recoverable;
        if(erase&&!window.confirm(t("Erase all saved PIN display copies permanently? PINs keep working. Existing backups are unaffected.")))return;
        this._mutate("set_policy",{policy,erase,confirm:true,revision:d.security.revision},"Security settings saved.");
      });
      const status=root.querySelector("#status");
      if(status)status.addEventListener("change",()=>{
        this.status=status.value;
        root.querySelector("#rows").innerHTML=this._rows();
      });
      root.querySelectorAll("details.advanced").forEach(el=>{
        el.addEventListener("invalid",()=>el.open=true,true);
      });
      const menu=this.shadowRoot.querySelector("ha-menu-button");if(menu){menu.hass=this._hass;menu.narrow=this._narrow;}
      this.shadowRoot.querySelectorAll("[data-guest-openers]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._changeOpeners(form.dataset.guestOpeners,new FormData(form).getAll("openers"));}));
      this.shadowRoot.querySelectorAll("[data-alias-opener]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._mutate("set_opener_name",{opener:form.dataset.aliasOpener,name:new FormData(form).get("opener_alias")},"Display name saved.");}));
      this.shadowRoot.querySelectorAll("[data-status-opener]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._mutate("set_state_source",{opener:form.dataset.statusOpener,state_source:new FormData(form).get("source")},"Status source saved.");}));
      this.shadowRoot.querySelectorAll("[data-edit-guest]").forEach(form=>{
        const toggle=form.querySelector("[name=replace_pin]");
        const replacement=form.querySelector("[name=guest_access_code]");
        toggle.addEventListener("change",()=>{
          replacement.value="";
          replacement.disabled=!toggle.checked;
          form.querySelector("[data-replacement]").hidden=!toggle.checked;
        });
        form.addEventListener("submit",e=>{
        e.preventDefault();
        const v=new FormData(form);
        const fields={...this._prefs(v),guest_id:form.dataset.editGuest,name:v.get("guest_display_name"),confirm:true};
        if(toggle.checked){
          const guest=d.guests.find(g=>g.id===fields.guest_id);
          if(!guest||!window.confirm(t("Replace the existing PIN for")+" "+guest.name+"?"))return;
          fields.replace_pin=true;
          fields.pin=v.get("guest_access_code");
        }
        try{fields.schedule=this._readSchedule(v);}catch(err){const alert=form.querySelector("[role=alert]");alert.hidden=false;alert.textContent=err.message;alert.scrollIntoView({block:"center"});return;}
        for(const key of ["days","uses"])if(v.get(key)!=="")fields[key]=Number(v.get(key));
        const alerts=[fields.days===0?t("Never expires"):"",fields.uses===0?t("Unlimited openings"):""].filter(Boolean);
        if(alerts.length&&!window.confirm("⚠ "+alerts.join(" · ")))return;
        this._mutate("edit",fields,"PIN updated.");
        });
      });
      this.shadowRoot.querySelectorAll("[data-filter]").forEach(el=>el.addEventListener("change",()=>{this.filters[el.dataset.filter]=el.value;this._render();}));
      const form=this.shadowRoot.querySelector("#create-pin");
      if(form) {
        const updateDraft=(event)=>{
          const v=new FormData(form);
          // Keep only the choice of manual entry, never the PIN, across renders.
          const manual=!!v.get("guest_access_code")||(!!this.draft.manual&&event?.target?.name!=="guest_access_code");
          if(event?.target?.name==="guest_access_code")event.target.required=manual;
          this.draft={manual,...this._prefs(v),startInput:v.get("starts"),name:v.get("guest_display_name"),days:v.get("days"),uses:v.get("uses"),openers:v.getAll("openers"),schedule:v.has("restrict")?{days:v.getAll("weekday").map(Number),start:v.get("start"),end:v.get("end")}:null};};
        this.shadowRoot.querySelector("#use-generated")?.addEventListener("click",()=>{
          if(this.busy)return;
          const input=form.querySelector("[name=guest_access_code]");
          input.value="";
          input.placeholder=this._t("Leave blank to generate");
          updateDraft({target:input});
          input.focus();
        });
        form.addEventListener("input",updateDraft); form.addEventListener("change",updateDraft);
        form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);const fields={...this._prefs(v),name:v.get("guest_display_name"),pin:v.get("guest_access_code"),days:Number(v.get("days")),uses:Number(v.get("uses")),openers:v.getAll("openers")};
          updateDraft();
          try {
            fields.name=fields.name.trim();
            if(!fields.name)throw Error(t("Enter a guest name."));
            if(!fields.openers.length)throw Error(this._t("Select at least one opener."));
            if(this.draft.manual&&!fields.pin)throw Error(this._t("Re-enter your six-digit PIN"));
            fields.schedule=this._readSchedule(v);
          } catch(err) {
            const alert=form.querySelector("[role=alert]");
            alert.textContent=err.message;
            alert.hidden=false;
            alert.scrollIntoView?.({block:"nearest"});
            return;
          }
          if(fields.schedule===null)delete fields.schedule;
          if(!fields.starts)delete fields.starts;
          const review=[
            t("Create this guest PIN?"),"",
            t("Guest name")+" · "+fields.name,
            t("Allowed openers")+" · "+fields.openers.map(id=>this._openerName(id)).join(", "),
            t("Six-digit PIN")+" · "+t(fields.pin?"Entered manually":"Generated automatically")
          ];
          if(fields.days===0)review.push("⚠ "+t("Never expires"));
          if(fields.uses===0)review.push("⚠ "+t("Unlimited openings"));
          if(fields.openers.length===d.openers.length&&d.openers.length>1)review.push("⚠ "+t("All openers"));
          if(d.security&&!d.security.policy.recoverable)review.push(t("Share now. This PIN cannot be revealed later."));
          if(!window.confirm(review.join("\n")))return;
          this._mutate("create",fields,"Guest PIN created.");
        });
      }
    }
    async _shareQR(){
      const url=this.data.url;
      if(!navigator.share)return this._copy(url);
      try{
        const file=new File([Uint8Array.from(atob(this.data.qr),c=>c.charCodeAt(0))],"digital-pinpad.png",{type:"image/png"});
        const payload={files:[file]};
        await navigator.share(navigator.canShare?.(payload)?payload:{url});
      }catch(e){if(e.name!=="AbortError"){this.error=this._t("Sharing unavailable.");this._render();}}
    }
    _action(action,id) {
      const g=this.data?.guests.find(item=>item.id===id);
      if(this.busy)return;
      if(action==="refresh"&&this.modal)return;
      if(action==="refresh") {this._hideSecret(false);this.notice="";return this._load();}
      if(action==="hide") return this._hideSecret();
      if(action==="select-invitation")return this._selectInvitation();
      if(action==="copy-pin"&&this.secret) return this._copy(this.secret.pin);
      if(!this.data) return;
      if(action==="audit"||action==="csv")return this._audit(action==="csv");
      if(action==="start_review"||action==="finish_review"){
        if(window.confirm(this._t(action==="start_review"?"Pause PIN access and bell approvals now?":"Reviewed all permissions? Paused access stays off until enabled separately.")))
          return this._mutate(action,{confirm:true,revision:this.data.security.revision},"Review updated.");
        return;
      }
      if(action==="share"&&g)return this._share(g);
      if(action==="tab")return this._navigate(id);
      if(action==="alias"||action==="source")return this._navigate("settings",{kind:action,id});
      if(action==="new")return this._navigate("pins",{kind:"new"});
      if(action==="close"||action==="cancel-edit")return this._navigate(this.tab);
      if(["details","options","edit","openers"].includes(action)&&g)return this._navigate("pins",{kind:action,id});
      if(action==="sort"){
        this.reverse=this.sortKey===id&&!this.reverse;
        this.sortKey=id;
        this._render();
        return;
      }
      if(action==="share-qr")return this._shareQR();
      if(action==="pause"&&g) return this._mutate("set_paused",{guest_id:id,paused:!g.paused,confirm:true},g.paused?"PIN resumed.":"PIN paused.");
      if(action==="clear-limits"&&window.confirm(this._t("Clear persistent attempt limits? The short HTTP limit can remain active.")))return this._mutate("clear_limits",{confirm:true},"Attempt limits cleared.");
      if(action==="reveal"&&g) return this._mutate("reveal",{guest_id:id},"PIN will hide automatically after 30 seconds.");
      if(action==="toggle") return this._mutate("set_enabled",{enabled:!this.data.enabled},"Door access updated.");
      if(action==="revoke"&&g&&window.confirm(this._hass?.locale?.language?.toLowerCase().startsWith("de")?`PIN für ${g.name} widerrufen?`:`Revoke the PIN for ${g.name}?`)) return this._mutate("revoke",{guest_id:id},"Guest access revoked.");
      if(action==="revoke-all"&&window.confirm(this._t("Revoke every guest PIN? This cannot be undone."))) return this._mutate("revoke_all",{confirm:true},"All guest PINs revoked.");
    }
  }
  if(!customElements.get("digital-pinpad-panel")) customElements.define("digital-pinpad-panel",DigitalPinpadPanel);
})();
