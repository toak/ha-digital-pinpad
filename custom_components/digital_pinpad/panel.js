/* Digital PIN Pad admin panel. No external assets, storage, or guest tokens. */
(() => {
  const esc = (x) => String(x ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const icon = (name) => `<ha-icon icon="mdi:${name}"></ha-icon>`;
  const styles = `
    :host { display:block; min-height:100%; color:var(--primary-text-color,#20252a);
      background:var(--primary-background-color,#f3f5f6); font-family:var(--paper-font-body1_-_font-family,system-ui,sans-serif);
      --accent:var(--primary-color,#008577); --line:var(--divider-color,#dce2e5);
      --muted:var(--secondary-text-color,#68727b); --card:var(--card-background-color,#fff);
      --good:var(--success-color,#16864e); --bad:var(--error-color,#c23a36); }
    * { box-sizing:border-box; }
    header { height:64px; display:flex; align-items:center; gap:12px; padding:0 24px;
      border-bottom:1px solid var(--line); background:var(--card); }
    header ha-menu-button { margin-left:-12px; }
    .brand { display:flex; gap:12px; align-items:center; font-size:19px; font-weight:650; }
    .brand-mark { width:36px;height:36px; border-radius:11px; display:grid;place-items:center; color:white;background:#167058; }
    header .right { margin-left:auto; display:flex;gap:8px;align-items:center; }
    main { max-width:1200px; margin:0 auto; padding:30px 28px 56px; }
    h1 { font-size:30px; letter-spacing:-.7px; font-weight:660; margin:0 0 5px; }
    h2 { font-size:19px; margin:0; font-weight:620;letter-spacing:-.2px; }
    p { margin:0; line-height:1.55; }
    .muted, small { color:var(--muted); }
    small { font-size:12px; }
    .overview { display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:22px 0; }
    .metric { padding:18px 20px;display:flex;align-items:center;gap:16px; }
    .metric .value { font-size:28px; font-weight:650; line-height:1.25; }
    .metric-icon { color:var(--accent);background:var(--primary-background-color,#f2f5f6);
      width:45px;height:45px;border-radius:13px;display:grid;place-items:center;flex:none; }
    .metric-text { flex:1; min-width:0; }
    .status { display:flex; align-items:center;gap:7px; font-size:15px; font-weight:600; }
    .dot { width:9px;height:9px;border-radius:50%;background:var(--good);display:inline-block;}
    .dot.off { background:var(--muted); }
    .card { background:var(--card);border:1px solid var(--line);border-radius:16px; }
    .layout { display:grid;grid-template-columns:minmax(0,1.8fr) minmax(0,1fr); gap:18px;align-items:start; }
    .column { display:grid;gap:18px;min-width:0; }
    .section { padding:20px;min-width:0; }
    .section-title { display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:16px; }
    .section-title p { font-size:13px;margin-top:3px; }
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
    .guest .actions { flex-wrap:wrap; }
    .guest { grid-template-columns:minmax(0,1fr) !important; }
    .list { margin:0 -20px; }
    .guest { display:grid;grid-template-columns:minmax(0,1fr) auto;gap:14px; align-items:center;padding:16px 20px;border-top:1px solid var(--line); }
    .guest-main { display:flex;align-items:center;gap:12px;min-width:0; }
    .avatar { display:grid;place-items:center;width:39px;height:39px;flex:none;background:var(--primary-background-color,#f4f6f7);color:var(--muted);border-radius:10px; }
    .guest-info { min-width:0; }
    .name { font-weight:650;overflow-wrap:anywhere; }
    .details { display:flex;flex-wrap:wrap;gap:5px 12px;color:var(--muted);font-size:12px;line-height:1.5;margin-top:4px; }
    .actions { display:flex;align-items:center;gap:6px; }
    .opener-label { display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:8px;font-size:12px;color:var(--muted); }
    .opener-choices { display:grid;gap:6px;min-width:0;margin:6px 0; }
    .opener-choice { display:flex;align-items:center;gap:8px;font-size:13px;font-weight:500;overflow-wrap:anywhere; }
    .opener-choice input[type=checkbox] { width:18px;height:18px;min-height:0;padding:0;flex:none;accent-color:var(--primary-color,#03a9f4); }
    .opener-editor { margin-top:8px;display:grid;gap:4px; }
    .opener-editor button { justify-self:start; }
    .alias-form { display:grid;gap:8px;margin:12px 0; }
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
    .guest-edit { grid-column:1/-1; padding:12px; border:1px solid var(--line); border-radius:12px; }
    .guest-edit h3 { margin:0; }
    .guest-state { font-size:11px; color:var(--muted); font-weight:500; }
    .schedule { display:grid; gap:9px; margin:0; border:1px solid var(--line); border-radius:9px; padding:10px; min-width:0; }
    .schedule legend { padding:0 6px; font-size:13px;font-weight:600; }
    .weekdays { display:flex; flex-wrap:wrap; gap:10px; }
    .guest .actions { flex-wrap:wrap; justify-content:flex-end; max-width:225px; }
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
    @media(max-width:850px) { .layout { grid-template-columns:1fr; } .column{display:contents;} .guest-section{order:0;} .create-section{order:1;} .qr-section{order:2;} .activity-section{order:3;} .settings-section{order:4;} }
    @media(max-width:560px) { header {padding:0 14px;height:56px;} .brand{font-size:17px;} main {padding:22px 14px 40px;}
      .overview{gap:9px;margin:18px 0;} .metric{padding:12px;gap:8px;} .metric-icon{display:none;}
      .metric .value{font-size:24px;} h1{font-size:25px;} h2{font-size:17px;} .section{padding:15px;}
      .list{margin:0 -15px;} .guest{padding:13px 15px;grid-template-columns:1fr;gap:9px;}
      .actions{padding-left:51px;justify-content:flex-start;flex-wrap:wrap;} .event{gap:7px;} .event time{max-width:100px;}
      .title-note{display:none;} .header-refresh-label{display:none;} .section-title{flex-wrap:wrap;} }
  `;
  const de = {"Share invitation":"Einladung teilen","Choose WhatsApp or Messenger in the share sheet.":"Wähle WhatsApp oder Messenger im Teilen-Menü.", "Create this guest PIN?":"Diese Gäste-PIN erstellen?","Enter a guest name.":"Gib einen Gästenamen ein.","Generated automatically":"Automatisch generiert","Entered manually":"Manuell eingegeben", "Replace existing PIN":"Bestehende PIN ersetzen","Replace the existing PIN for":"Bestehende PIN ersetzen für","PIN replaced":"PIN ersetzt", "Re-enter your six-digit PIN":"Sechsstellige PIN erneut eingeben", "Enter both schedule times.":"Gib beide Uhrzeiten für das Zeitfenster ein.", "Never expires": "Kein Ablauf", "Not configured": "Nicht konfiguriert", "Guest access": "Gästezugang", "Manage access PINs and share your guest keypad.": "Zugangs-PINs verwalten und den Gästezugang teilen.", "Active PINs": "Aktive PINs", "PIN access": "PIN-Zugang", "Enabled": "Aktiviert", "Disabled": "Deaktiviert", "Doorbell remains available": "Klingel bleibt verfügbar", "New PIN": "Neuer PIN", "Copy": "Kopieren", "Hide": "Ausblenden", "Guest PINs": "Gast-PINs", "Assign openers, reveal or revoke access codes.": "Öffner zuweisen, PINs anzeigen oder widerrufen.", "Revoke all": "Alle widerrufen", "No active PINs. Create a PIN to grant access.": "Keine gespeicherten PINs. Erstelle einen PIN für den Zugang.", "Recent activity": "Letzte Aktivitäten", "No activity yet.": "Noch keine Aktivitäten.", "Create a PIN": "PIN erstellen", "Guest name": "Gastname", "e.g. Family": "z. B. Familie", "Allowed openers": "Erlaubte Öffner", "Six-digit PIN": "Sechsstelliger PIN", "Leave blank to generate": "Leer lassen für zufälligen PIN", "Validity (days)": "Gültigkeit (Tage)", "0 = no expiry": "0 = kein Ablauf", "Max. openings": "Max. Öffnungen", "Shared across all selected openers; 0 = unlimited": "Für alle ausgewählten Öffner; 0 = unbegrenzt", "Create PIN": "PIN erstellen", "Guest QR code": "Gast-QR-Code", "QR code for the guest keypad": "QR-Code für den Gästezugang", "Print": "Drucken", "Open": "Öffnen", "Guests must join your local Wi-Fi before scanning.": "Gäste müssen vor dem Scannen mit deinem WLAN verbunden sein.", "Opener names": "Öffnernamen und Zustände", "Names guests see after entering a PIN. Leave blank for the Home Assistant name.": "Anzeigenamen für Gäste. Leer lassen für den Home-Assistant-Namen.", "Save name": "Namen speichern", "Settings": "Einstellungen", "Change the configured openers, bell, Wi-Fi name or HTTPS certificate in the integration settings. Hide the sidebar shortcut in your Home Assistant profile.": "Ändere Öffner, Klingel, WLAN, Benachrichtigungen oder HTTPS-Zertifikat in den Integrationseinstellungen. Der Sidebar-Eintrag lässt sich im Profil ausblenden.", "Integration settings": "Integrationseinstellungen", "Refresh": "Aktualisieren", "Loading…": "Lädt …", "Management unavailable": "Verwaltung nicht verfügbar", "Administrator access required": "Administratorzugriff erforderlich", "Check the integration, then refresh.": "Prüfe die Integration und aktualisiere.", "Sign in to Home Assistant with an administrator account.": "Melde dich als Home-Assistant-Administrator an.", "Unlimited openings": "Unbegrenzte Öffnungen", "Opens": "Öffnet", "None": "Keine", "Save openers": "Öffner speichern", "Access blocked until an opener is assigned.": "Kein Zugang, bis ein Öffner zugewiesen wird.", "Removed openers cannot be activated.": "Entfernte Öffner können nicht ausgelöst werden.", "Reveal": "Anzeigen", "PIN for": "PIN für", "Copy PIN": "PIN kopieren", "Created before recoverable PIN storage": "Vor der Speicherung wiederherstellbarer PINs erstellt", "Not recoverable": "Nicht wiederherstellbar", "Revoke PIN for": "PIN widerrufen für", "Revoke PIN": "PIN widerrufen", "Paused": "Pausiert", "Expired / exhausted": "Abgelaufen / aufgebraucht", "Outside access time": "Außerhalb des Zeitfensters", "Active": "Aktiv", "Edit": "Bearbeiten", "Pause": "Pausieren", "Resume": "Fortsetzen", "Edit PIN": "PIN bearbeiten", "New PIN (optional)": "Neuer PIN (optional)", "Leave blank to keep existing PIN": "Leer lassen, um PIN beizubehalten", "New validity (days from now)": "Neue Gültigkeit (Tage ab jetzt)", "New remaining openings": "Neue verbleibende Öffnungen", "Blank = unchanged; 0 = unlimited": "Leer = unverändert; 0 = unbegrenzt", "Save changes": "Änderungen speichern", "Cancel": "Abbrechen", "Access schedule": "Zugangszeiten", "Restrict access to selected days and hours": "Zugang auf ausgewählte Tage und Uhrzeiten beschränken", "Mon": "Mo", "Tue": "Di", "Wed": "Mi", "Thu": "Do", "Fri": "Fr", "Sat": "Sa", "Sun": "So", "From": "Von", "Until": "Bis", "Same start/end = entire selected day; overnight ends the following day.": "Gleiche Start-/Endzeit = ganzer ausgewählter Tag; bei Nachtfenstern endet der Zugang am Folgetag.", "Time zone": "Zeitzone", "Status source (optional)": "Zustandsquelle (optional)", "Automatic (cover / lock) or no feedback": "Automatisch (Tor / Schloss) oder keine Rückmeldung", "Save status source": "Zustandsquelle speichern", "Status source saved.": "Zustandsquelle gespeichert.", "Clear saved attempt limits": "Gespeicherte Versuchslimits zurücksetzen", "Clear persistent attempt limits? The short HTTP limit can remain active.": "Gespeicherte Versuchslimits zurücksetzen? Die kurze HTTP-Begrenzung kann weiter aktiv sein.", "Attempt limits cleared.": "Versuchslimits zurückgesetzt.", "PIN updated.": "PIN aktualisiert.", "PIN paused.": "PIN pausiert.", "PIN resumed.": "PIN fortgesetzt.", "Openers updated.": "Öffner aktualisiert.", "Display name saved.": "Anzeigename gespeichert.", "Guest PIN created.": "Gast-PIN erstellt.", "Door access updated.": "Zugang aktualisiert.", "Guest access revoked.": "Gastzugang widerrufen.", "All guest PINs revoked.": "Alle Gast-PINs widerrufen.", "PIN will hide automatically after 30 seconds.": "PIN wird nach 30 Sekunden ausgeblendet.", "Select at least one opener.": "Mindestens einen Öffner auswählen.", "Select at least one weekday.": "Mindestens einen Wochentag auswählen.", "Copied to clipboard.": "In die Zwischenablage kopiert.", "Clipboard unavailable. Select and copy the displayed value manually.": "Zwischenablage nicht verfügbar. Kopiere den Wert manuell.", "Could not complete the request. Refresh and check Home Assistant logs.": "Anfrage fehlgeschlagen. Aktualisiere und prüfe das HA-Protokoll.", "The change was saved, but refreshing failed. Use Refresh.": "Gespeichert, aber Aktualisierung fehlgeschlagen. Bitte aktualisieren.", "Revoke every guest PIN? This cannot be undone.": "Alle Gast-PINs widerrufen? Dies kann nicht rückgängig gemacht werden.", "PIN created": "PIN erstellt", "Opener changed": "Öffner geändert", "PIN revoked": "PIN widerrufen", "All PINs revoked": "Alle PINs widerrufen", "PIN access enabled": "PIN-Zugang aktiviert", "PIN access disabled": "PIN-Zugang deaktiviert", "Opening requested": "Öffnung angefordert", "Opening dispatched": "Öffnungsbefehl gesendet", "Opening failed": "Öffnung fehlgeschlagen", "Invalid PIN": "Ungültiger PIN", "PIN edited": "PIN bearbeitet", "PIN paused": "PIN pausiert", "PIN resumed": "PIN fortgesetzt", "Abuse detected": "Missbrauch erkannt", "Attempt limits reset": "Versuchslimits zurückgesetzt", "Unknown or inactive PIN": "Unbekannter oder inaktiver PIN", "Repeated rejected PINs": "Wiederholte abgelehnte PINs", "Admin": "Administrator", "state_open": "Offen", "state_closed": "Geschlossen", "state_opening": "Öffnet gerade", "state_closing": "Schließt gerade", "state_locked": "Verriegelt", "state_unlocked": "Entriegelt", "state_locking": "Verriegelt gerade", "state_unlocking": "Entriegelt gerade", "state_jammed": "Blockiert", "state_unknown": "Unbekannt", "state_unavailable": "Nicht verfügbar", "state_not_configured": "Keine Zustandsrückmeldung"};
  const enStates = {"state_open": "Open", "state_closed": "Closed", "state_opening": "Opening", "state_closing": "Closing", "state_locked": "Locked", "state_unlocked": "Unlocked", "state_locking": "Locking", "state_unlocking": "Unlocking", "state_jammed": "Jammed", "state_unknown": "Unknown", "state_unavailable": "Unavailable", "state_not_configured": "No status feedback"};
  Object.assign(de,{"All PINs": "Alle PINs", "All events": "Alle Ereignisse", "All openers": "Alle Öffner", "Valid from": "Gültig ab", "Valid until": "Gültig bis", "Scheduled": "Geplant", "Notify on PIN use": "Bei PIN-Nutzung benachrichtigen", "Greet guest by name": "Gast mit Namen begrüßen", "Your guest access": "Dein Gästezugang", "Connect to the local Wi-Fi.": "Verbinde dich mit dem lokalen WLAN.", "Remaining openings": "Verbleibende Öffnungen", "Copy the invitation including the PIN to the clipboard?": "Einladung einschließlich PIN in die Zwischenablage kopieren?", "Sharing unavailable.": "Teilen nicht möglich.", "Share": "Teilen", "Last use": "Letzte Nutzung", "Requests": "Anfragen", "Bell approval": "Klingelfreigabe", "Bell opening dispatched": "Öffnungsbefehl nach Klingeln gesendet", "Certificate expires": "Zertifikat gültig bis", "Check certificate and key": "Zertifikat und Schlüssel prüfen", "Create PIN": "PIN erstellen", "Print": "Drucken", "Open": "Öffnen", "Copy": "Kopieren", "Integration settings": "Integrationseinstellungen", "New validity (days from now)": "Neue Gültigkeit (Tage ab Beginn bzw. heute)", "New validity (days from start or now)": "Neue Gültigkeit (Tage ab Beginn bzw. heute)"});
  const events = {
    bell_approved:["bell-outline","Bell approval"],bell_dispatched:["door-open","Bell opening dispatched"],
    created:["account-plus-outline","PIN created"], opener_changed:["swap-horizontal","Opener changed"], revoked:["account-remove-outline","PIN revoked"],
    revoked_all:["account-multiple-remove-outline","All PINs revoked"], enabled:["lock-open-check-outline","PIN access enabled"],
    disabled:["lock-outline","PIN access disabled"], opening_requested:["door","Opening requested"],
    opening_dispatched:["door-open","Opening dispatched"], opening_failed:["alert-circle-outline","Opening failed"], invalid_pin:["alert-circle-outline","Invalid PIN"], pin_replaced:["key","PIN replaced"], edited:["pencil-outline","PIN edited"], paused:["pause-circle-outline","PIN paused"], resumed:["play-circle-outline","PIN resumed"], abuse_detected:["shield-alert-outline","Abuse detected"], limits_cleared:["shield-check-outline","Attempt limits reset"]
  };
  class DigitalPinpadPanel extends HTMLElement {
    constructor() {
      super(); this.attachShadow({mode:"open"}); this.data=null; this.busy=false;
      this.error=""; this.notice=""; this.secret=null; this.timer=null;
      this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this.filters={};this._started=false; this._generation=0; this.editing=null;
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
      this._generation++; this.busy=false; this.filters={};this.editing=null;this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this._render();
    }
    set hass(value) {
      const wasAdmin=this._hass?.user?.is_admin; this._hass=value;
      if (!value?.user?.is_admin) { this._generation++; this.data=null; this.secret=null; this.filters={};this.editing=null;this.draft={name:"",days:1,uses:0,openers:null,schedule:null}; this._started=false; this.busy=false; if(this.isConnected) this._render(); return; }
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
      const form=action==="create"&&!this.secret?this.shadowRoot.querySelector("#create-pin"):null;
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
        this.notice=this._t(success); this.editing=null;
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
          if(form && this.error && !this.notice && form===this.shadowRoot.querySelector("#create-pin") && !document.hidden){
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
      if(openers.length===guest.openers.length&&openers.every(o=>guest.openers.includes(o)))return;
      if(!window.confirm(this._hass?.locale?.language?.toLowerCase().startsWith("de")?`${guest.name} darf folgende Öffner auslösen: ${openers.map(o=>this._openerName(o)).join(", ")}. Alle Personen mit diesem PIN erhalten diese Berechtigungen. Bestätigen?`:`Allow ${guest.name} to open: ${openers.map(o=>this._openerName(o)).join(", ")}? Anyone with this PIN will have these permissions.`)){
        this._render();return;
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
    _invitation(g) {
      if(!this.secret||!g?.id||(this.secret.id??this.secret.createdId)!==g.id||!this._hass?.user?.is_admin)return "";
      const t=x=>this._t(x), d=this.data;
      const lines=[t("Your guest access"),d.wifi?"Wi-Fi · "+d.wifi:t("Connect to the local Wi-Fi."),d.url,"PIN · "+this.secret.pin,
        t("Opens")+" · "+g.openers.filter(id=>d.openers.some(o=>o.id===id)).map(id=>this._openerName(id)).join(", ")];
      if(g.starts)lines.push(t("Valid from")+" "+this._local(g.starts).replace("T"," "));
      lines.push(g.expires?t("Valid until")+" "+this._local(g.expires).replace("T"," "):t("Never expires"));
      if(g.remaining!==null)lines.push(t("Remaining openings")+" · "+g.remaining);
      if(g.schedule)lines.push(g.schedule.days.map(i=>t(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][i])).join(", ")+" · "+g.schedule.start+"–"+g.schedule.end);
      if(g.starts||g.expires||g.schedule)lines.push(d.timezone||"UTC");
      return lines.join("\n");
    }
    async _share(g) {
      const text=this._invitation(g);
      if(!text||g.paused||!g.opener_configured||g.remaining===0||(g.expires&&g.expires<=Date.now()/1000))return;
      if(!navigator.share){
        if(window.confirm(this._t("Copy the invitation including the PIN to the clipboard?")))await this._copy(text);
        return;
      }
      try{await navigator.share({text});}catch(e){if(e.name!=="AbortError"){this.error=this._t("Sharing unavailable.");this._render();}}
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
        <h3>${t("Edit PIN")}</h3>
        <label>${t("Guest name")}<input name="guest_display_name" autocomplete="off" autocorrect="off" spellcheck="false" value="${esc(g.name)}" required maxlength="60" ${disabled}></label>
        <label class="opener-choice"><input type="checkbox" name="replace_pin" ${disabled}>${t("Replace existing PIN")}</label>
        <label hidden data-replacement>${t("Six-digit PIN")}<input name="guest_access_code" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="new-password" required disabled></label>
        <div class="two"><label>${t("New validity (days from start or now)")}<input name="days" type="number" min="0" max="${esc(this.data.max_days)}" step="1" ${disabled}><small>${t("Blank = unchanged; 0 = unlimited")}</small></label>
        <label>${t("New remaining openings")}<input name="uses" type="number" min="0" max="500" step="1" ${disabled}><small>${t("Blank = unchanged; 0 = unlimited")}</small></label></div>
        ${this._preferences(g,disabled)}${this._scheduleFields(g.schedule,disabled)}
        <div class="links"><button class="primary" type="submit" ${disabled}>${t("Save changes")}</button><button type="button" data-action="cancel-edit">${t("Cancel")}</button></div></form>`;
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
      const state=g.paused?"Paused":g.starts>Date.now()/1000?"Scheduled":g.active===false?"Expired / exhausted":g.allowed_now===false?"Outside access time":"Active";
      const days=g.schedule?.days?.map(i=>t(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][i])).join(", ");
      return `<div class="guest"><div class="guest-main"><div class="avatar">${icon("account-outline")}</div>
        <div class="guest-info"><div class="name">${esc(g.name)} <span class="guest-state">${t(state)}</span></div><div class="details">${g.starts?`<span>${t("Valid from")} ${esc(this._local(g.starts).replace("T"," "))} ${esc(this.data.timezone)}</span>`:""}<span>${t("Requests")} · ${esc(g.use_count||0)}</span><span>${t("Last use")} · ${g.last_used?esc(this._date(g.last_used)):"—"}</span><span>${esc(this._date(g.expires))}</span><span>${esc(left)}</span></div>${g.schedule?`<small>${esc(days)} · ${esc(g.schedule.start)}–${esc(g.schedule.end)}</small>`:""}<div class="opener-label">${t("Opens")}: ${esc(g.openers.map(o=>this._openerName(o)).join(", ")||t("None"))}</div><form class="opener-editor" data-guest-openers="${esc(g.id)}"><div class="opener-choices">${this._openerCheckboxes(g.openers,this.busy?"disabled":"")}</div><button type="submit" ${this.busy?"disabled":""}>${t("Save openers")}</button></form>${g.opener_configured?"":`<small>${t("Access blocked until an opener is assigned.")}</small>`}${g.openers.some(id=>!this.data.openers.some(o=>o.id===id))?`<small>${t("Removed openers cannot be activated.")}</small>`:""}</div></div>
        <div class="actions"><button data-action="edit" data-id="${esc(g.id)}" ${this.busy?"disabled":""}>${t("Edit")}</button><button data-action="pause" data-id="${esc(g.id)}" ${this.busy?"disabled":""}>${t(g.paused?"Resume":"Pause")}</button>${g.recoverable?`<span class="pin">${visible?esc(this.secret.pin):"••••••"}</span>
        <button class="icon-button" data-action="${visible?"hide":"reveal"}" data-id="${esc(g.id)}" aria-label="${t(visible?"Hide":"Reveal")} ${t("PIN for")} ${esc(g.name)}" title="${t(visible?"Hide":"Reveal")} PIN" ${this.busy?"disabled":""}>${icon(visible?"eye-off-outline":"eye-outline")}</button>
        ${visible&&!g.paused&&g.opener_configured&&g.remaining!==0&&(!g.expires||g.expires>Date.now()/1000)?`<button data-action="share" data-id="${esc(g.id)}">${icon("share-variant")}${t("Share")}</button>`:""}
        ${visible?`<button class="icon-button" data-action="copy-pin" title="${t("Copy PIN")}" aria-label="${t("Copy PIN")}">${icon("content-copy")}</button>`:""}`:`<span class="legacy" title="${t("Created before recoverable PIN storage")}">${t("Not recoverable")}</span>`}
        <button class="icon-button danger" data-action="revoke" data-id="${esc(g.id)}" aria-label="${t("Revoke PIN for")} ${esc(g.name)}" title="${t("Revoke PIN")}" ${this.busy?"disabled":""}>${icon("delete-outline")}</button></div>${this.editing===g.id?this._editForm(g):""}</div>`;
    }
    _render() {
      const t=x=>this._t(x), d=this.data, ready=!!d&&this._hass?.user?.is_admin, disabled=this.busy?"disabled":"";
      const head=`<header><ha-menu-button></ha-menu-button><div class="brand"><div class="brand-mark">${icon("dialpad")}</div>Digital PIN Pad</div>
        <div class="right"><button data-action="refresh" ${disabled} title="${t("Refresh")}">${icon("refresh")}<span class="header-refresh-label">${t("Refresh")}</span></button></div></header>`;
      const message=this.error?`<div role="alert" class="notice error">${icon("alert-circle-outline")}<span>${esc(this.error)}</span></div>`:
        this.notice?`<div role="status" class="notice">${icon("check-circle-outline")}<span>${esc(this.notice)}</span></div>`:"";
      const created=ready&&this.secret?.createdId?d.guests.find(g=>g.id===this.secret.createdId):null;
      const content=!ready?`<div class="card state"><h2>${t(this._hass?.user?.is_admin?(this.busy?"Loading…":"Management unavailable"):"Administrator access required")}</h2><p class="muted" style="margin-top:8px">${t(this._hass?.user?.is_admin?"Check the integration, then refresh.":"Sign in to Home Assistant with an administrator account.")}</p></div>`:
        `<h1>${t("Guest access")}</h1><p class="muted title-note">${t("Manage access PINs and share your guest keypad.")}</p>
         <div class="overview"><div class="card metric"><div class="metric-icon">${icon("account-key-outline")}</div><div class="metric-text"><small>${t("Active PINs")}</small><div class="value">${d.guests.filter(g=>g.opener_configured&&g.active!==false&&!g.paused).length}</div></div></div>
         <div class="card metric"><div class="metric-icon">${icon("lock-outline")}</div><div class="metric-text"><small>${t("PIN access")}</small><div class="status"><span class="dot ${d.enabled?"":"off"}"></span>${t(d.enabled?"Enabled":"Disabled")}</div><small>${t("Doorbell remains available")}</small></div>
         <button class="switch ${d.enabled?"on":""}" role="switch" aria-label="${t("PIN access")}" aria-checked="${d.enabled}" data-action="toggle" ${disabled}><span></span></button></div></div>
         ${this.secret&&this.secret.id===null?`<div class="secret"><span>${t("New PIN")}</span><strong class="pin">${esc(this.secret.pin)}</strong><span class="spacer"></span>${created&&!created.paused&&created.opener_configured&&created.remaining!==0&&(!created.expires||created.expires>Date.now()/1000)?`<button class="primary" data-action="share" data-id="${esc(created.id)}">${icon("share-variant")}${t("Share invitation")}</button>`:""}<button data-action="copy-pin">${icon("content-copy")}${t("Copy")}</button><button data-action="hide">${t("Hide")}</button>${created&&typeof navigator!=="undefined"&&navigator.share?`<small style="flex-basis:100%">${esc(created.name)} · ${t("Choose WhatsApp or Messenger in the share sheet.")}</small>`:""}</div>`:""}
         <div class="layout"><div class="column">
          <section class="card section guest-section"><div class="section-title"><div><h2>${t("Guest PINs")}</h2><p class="muted">${t("Assign openers, reveal or revoke access codes.")}</p></div>
          <button class="danger" data-action="revoke-all" ${disabled||(!d.guests.length?"disabled":"")}>${t("Revoke all")}</button></div>
          <div class="list">${d.guests.length?d.guests.map(g=>this._guest(g)).join(""):`<div class="empty">${icon("account-key-outline")}<p>${t("No active PINs. Create a PIN to grant access.")}</p></div>`}</div></section>
          <section class="card section activity-section"><div class="section-title"><h2>${t("Recent activity")}</h2></div>${this._filters()}<div class="activity">
          ${d.activity.some(a=>this._matches(a))?d.activity.filter(a=>this._matches(a)).map(a=>{const [ic,label]=events[a.action]||["information-outline",a.action];return `<div class="event"><span class="event-mark ${["invalid_pin","abuse_detected"].includes(a.action)?"invalid":""}">${icon(ic)}</span><div class="event-text"><strong>${esc(t(label))}</strong><p class="muted">${esc(["invalid_pin","abuse_detected","limits_cleared"].includes(a.action)?t(a.name):a.name)}${a.opener?" · "+esc(this._openerName(a.opener)):a.openers?.length?" · "+esc(a.openers.map(o=>this._openerName(o)).join(", ")):""}</p></div><time>${esc(this._date(a.time))}</time></div>`;}).join(""):`<p class="muted">${t("No activity yet.")}</p>`}</div></section>
         </div><div class="column">
          <section class="card section create-section"><div class="section-title"><h2>${t("Create a PIN")}</h2><small>v0.5.3</small></div><form id="create-pin" autocomplete="off">
          <label>${t("Guest name")}<input name="guest_display_name" autocomplete="off" autocorrect="off" spellcheck="false" required maxlength="60" placeholder="${t("e.g. Family")}" value="${esc(this.draft.name)}" ${disabled}></label>
          <div><label>${t("Allowed openers")}</label><div class="opener-choices">${this._openerCheckboxes(this.draft.openers??[d.default_opener],disabled)}</div></div>
          <label>${t("Six-digit PIN")}<input name="guest_access_code" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="new-password" ${this.draft.manual?"required":""} placeholder="${this.draft.manual?t("Re-enter your six-digit PIN"):t("Leave blank to generate")}" ${disabled}></label>
          ${this.draft.manual?`<button type="button" id="use-generated">${t("Leave blank to generate")}</button>`:""}
          <div class="two"><label>${t("Validity (days)")}<input name="days" type="number" min="0" max="${esc(d.max_days)}" step="1" required value="${esc(this.draft.days)}" ${disabled}><small>${t("0 = no expiry")}</small></label>
          <label>${t("Max. openings")}<input name="uses" type="number" min="0" max="500" step="1" required value="${esc(this.draft.uses)}" ${disabled}><small>${t("Shared across all selected openers; 0 = unlimited")}</small></label></div>
          ${this._preferences(this.draft,disabled)}${this._scheduleFields(this.draft.schedule,disabled)}
          <div role="alert" hidden></div><button class="primary full" type="submit" ${disabled}>${icon("plus")}${t("Create PIN")}</button></form></section>
          <section class="card section qr-section"><div class="section-title"><h2>${t("Guest QR code")}</h2></div>
          <img class="qr" src="data:image/png;base64,${esc(d.qr)}" alt="${t("QR code for the guest keypad")}">
          <p class="url">${esc(d.url)}</p><div class="links"><a class="button" download="digital-pinpad-qr.png" href="data:image/png;base64,${esc(d.qr)}">${icon("download")}PNG</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/qr">${icon("printer-outline")}${t("Print")}</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/">${icon("open-in-new")}${t("Open")}</a></div>
          <p class="muted" style="font-size:12px;margin-top:14px;text-align:center">${t("Guests must join your local Wi-Fi before scanning.")}</p></section>
          <section class="card section settings-section"><div class="section-title"><h2>${t("Opener names")}</h2></div>
          <p class="muted">${t("Names guests see after entering a PIN. Leave blank for the Home Assistant name.")}</p>
          ${d.openers.map(o=>`<form class="alias-form" data-alias-opener="${esc(o.id)}"><label>${esc(o.id)}<input name="name" maxlength="80" value="${esc(o.alias||"")}" placeholder="${esc(o.name)}" ${disabled}></label><button type="submit" ${disabled}>${t("Save name")}</button></form><form class="alias-form" data-status-opener="${esc(o.id)}"><label>${t("Status source (optional)")}<select name="source" ${disabled}>${this._stateOptions(o)}</select></label><small>${esc(t("state_"+(o.state||"not_configured")))}</small><button type="submit" ${disabled}>${t("Save status source")}</button></form>`).join("")}</section>
          <section class="card section settings-section"><div class="section-title"><h2>${t("Settings")}</h2></div>
          ${d.tls_expiry?`<p class="muted">${t("Certificate expires")} · ${esc(this._date(d.tls_expiry))}</p>`:""}${d.tls_error?`<p role="alert">${t("Check certificate and key")}</p>`:""}
          <button data-action="clear-limits" ${disabled}>${t("Clear saved attempt limits")}</button>
          <p class="muted" style="font-size:13px;margin-bottom:12px">${t("Change the configured openers, bell, Wi-Fi name or HTTPS certificate in the integration settings. Hide the sidebar shortcut in your Home Assistant profile.")}</p>
          <a class="button" href="/config/integrations">${t("Integration settings")} ${icon("chevron-right")}</a></section>
         </div></div>`;
      this.shadowRoot.innerHTML=`<style>${styles}</style>${head}<main>${message}${content}</main>`;
      const menu=this.shadowRoot.querySelector("ha-menu-button");if(menu){menu.hass=this._hass;menu.narrow=this._narrow;}
      this.shadowRoot.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>this._action(b.dataset.action,b.dataset.id)));
      this.shadowRoot.querySelectorAll("[data-guest-openers]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._changeOpeners(form.dataset.guestOpeners,new FormData(form).getAll("openers"));}));
      this.shadowRoot.querySelectorAll("[data-alias-opener]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._mutate("set_opener_name",{opener:form.dataset.aliasOpener,name:new FormData(form).get("name")},"Display name saved.");}));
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
        try{fields.schedule=this._readSchedule(v);}catch(err){this.error=err.message;this._render();return;}
        for(const key of ["days","uses"])if(v.get(key)!=="")fields[key]=Number(v.get(key));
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
          if(!window.confirm(review.join("\n")))return;
          this._mutate("create",fields,"Guest PIN created.");
        });
      }
    }
    _action(action,id) {
      const g=this.data?.guests.find(item=>item.id===id);
      if(action==="refresh") {this._hideSecret(false);this.notice="";return this._load();}
      if(action==="hide") return this._hideSecret();
      if(action==="copy-pin"&&this.secret) return this._copy(this.secret.pin);
      if(this.busy||!this.data) return;
      if(action==="share"&&g)return this._share(g);
      if(action==="edit"&&g){this.editing=this.editing===id?null:id;this._render();return;}
      if(action==="cancel-edit"){this.editing=null;this._render();return;}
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
