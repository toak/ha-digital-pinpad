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
    input::placeholder { color:var(--muted); }
    .two { display:grid;grid-template-columns:1fr 1fr;gap:12px; }
    .full { width:100%; }
    .qr { background:#fff;border-radius:10px;padding:5px;width:min(100%,210px);height:auto;display:block;margin:4px auto 16px; }
    .url { font-family:ui-monospace,monospace;font-size:12px;overflow-wrap:anywhere;text-align:center;margin-bottom:15px;color:var(--muted); }
    .links { display:flex;gap:8px;flex-wrap:wrap;justify-content:center; }
    .activity { display:grid;gap:0; }
    .event { padding:12px 0;display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:10px;align-items:center;border-top:1px solid var(--line); }
    .event:first-child { border-top:0; }
    .event-mark { color:var(--muted); }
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
  const events = {
    created:["account-plus-outline","PIN created"], opener_changed:["swap-horizontal","Opener changed"], revoked:["account-remove-outline","PIN revoked"],
    revoked_all:["account-multiple-remove-outline","All PINs revoked"], enabled:["lock-open-check-outline","PIN access enabled"],
    disabled:["lock-outline","PIN access disabled"], opening_requested:["door","Opening requested"],
    opening_dispatched:["door-open","Opening dispatched"], opening_failed:["alert-circle-outline","Opening failed"], invalid_pin:["alert-circle-outline","Invalid PIN"]
  };
  class DigitalPinpadPanel extends HTMLElement {
    constructor() {
      super(); this.attachShadow({mode:"open"}); this.data=null; this.busy=false;
      this.error=""; this.notice=""; this.secret=null; this.timer=null;
      this.draft={name:"",days:1,uses:20,openers:null}; this._started=false; this._generation=0;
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
      this._generation++; this.busy=false; this.draft={name:"",days:1,uses:20,openers:null}; this._render();
    }
    set hass(value) {
      const wasAdmin=this._hass?.user?.is_admin; this._hass=value;
      if (!value?.user?.is_admin) { this._generation++; this.data=null; this.secret=null; this._started=false; this.busy=false; if(this.isConnected) this._render(); return; }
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
    _date(value) {
      if(value===null) return "Never expires";
      return new Date(value*1000).toLocaleString(this._hass?.locale?.language || undefined,{dateStyle:"medium",timeStyle:"short"});
    }
    _safeError(error) { const known=["unauthorized","not_running","not_found","not_recoverable","invalid_guest","invalid_pin","duplicate_pin","invalid_opener","invalid_name","confirmation_required","invalid_setting","operation_failed"];
      return known.includes(error?.code) ? error.message : "Could not complete the request. Refresh and check Home Assistant logs."; }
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
      const generation=++this._generation;this.busy=true;this.error="";this.notice="";this._hideSecret(false);this._render();
      try {
        const response=await this._call(action,fields);
        if(!this.isConnected||generation!==this._generation) return;
        this.notice=success;
        if(action==="create"){this.draft={name:"",days:1,uses:20,openers:null};if(!document.hidden)this._showSecret(response.pin,null);}
        if(action==="reveal"){if(!document.hidden)this._showSecret(response.pin,fields.guest_id);}
        else {
          try {const data=await this._call("get");if(this.isConnected&&generation===this._generation)this.data=data;}
          catch(e){if(this.isConnected&&generation===this._generation){this.data=null;this.error="The change was saved, but refreshing failed. Use Refresh.";}}
        }
      } catch(e){if(this.isConnected&&generation===this._generation)this.error=this._safeError(e);}
      finally {if(generation===this._generation){this.busy=false;this._render();}}
    }
    _showSecret(pin,id) {
      clearTimeout(this.timer); this.secret={pin,id};
      this.timer=setTimeout(()=>this._hideSecret(),30000);
    }
    _hideSecret(render=true) {
      clearTimeout(this.timer); if(!this.secret) return; this.secret=null;
      if(render&&this.isConnected)this._render();
    }
    async _copy(text) {
      try { await navigator.clipboard.writeText(text);this.notice="Copied to clipboard."; }
      catch {this.notice="Clipboard unavailable. Select and copy the displayed value manually.";}
      this._render();
    }
    _openerName(id) {
      return this.data?.openers?.find(x=>x.id===id)?.name || id || "Not configured";
    }
    _openerCheckboxes(selected, disabled="") {
      const openers=this.data?.openers||[];
      return openers.map(o=>`<label class="opener-choice"><input type="checkbox" name="openers" value="${esc(o.id)}" ${selected.includes(o.id)?"checked":""} ${disabled}>${esc(o.name)}</label>`).join("");
    }
    async _changeOpeners(id,openers) {
      const guest=this.data?.guests.find(item=>item.id===id);
      if(!guest||this.busy)return;
      if(!openers.length){this.error="Select at least one opener.";this._render();return;}
      if(openers.length===guest.openers.length&&openers.every(o=>guest.openers.includes(o)))return;
      if(!window.confirm(`Allow ${guest.name} to open: ${openers.map(o=>this._openerName(o)).join(", ")}? Anyone with this PIN will have these permissions.`)){
        this._render();return;
      }
      return this._mutate("set_openers",{guest_id:id,openers,confirm:true},"Openers updated.");
    }
    _guest(g) {
      const visible=this.secret?.id===g.id;
      const left=g.remaining===null?"Unlimited openings":`${g.remaining} opening${g.remaining===1?"":"s"} left`;
      return `<div class="guest"><div class="guest-main"><div class="avatar">${icon("account-outline")}</div>
        <div class="guest-info"><div class="name">${esc(g.name)}</div><div class="details"><span>${esc(this._date(g.expires))}</span><span>${esc(left)}</span></div><div class="opener-label">Opens: ${esc(g.openers.map(o=>this._openerName(o)).join(", ")||"None")}</div><form class="opener-editor" data-guest-openers="${esc(g.id)}"><div class="opener-choices">${this._openerCheckboxes(g.openers,this.busy?"disabled":"")}</div><button type="submit" ${this.busy?"disabled":""}>Save openers</button></form>${g.opener_configured?"":'<small>Access blocked until an opener is assigned.</small>'}${g.openers.some(id=>!this.data.openers.some(o=>o.id===id))?'<small>Removed openers cannot be activated.</small>':""}</div></div>
        <div class="actions">${g.recoverable?`<span class="pin">${visible?esc(this.secret.pin):"••••••"}</span>
        <button class="icon-button" data-action="${visible?"hide":"reveal"}" data-id="${esc(g.id)}" aria-label="${visible?"Hide":"Reveal"} PIN for ${esc(g.name)}" title="${visible?"Hide":"Reveal"} PIN" ${this.busy?"disabled":""}>${icon(visible?"eye-off-outline":"eye-outline")}</button>
        ${visible?`<button class="icon-button" data-action="copy-pin" title="Copy PIN" aria-label="Copy PIN">${icon("content-copy")}</button>`:""}`:`<span class="legacy" title="Created before recoverable PIN storage">Not recoverable</span>`}
        <button class="icon-button danger" data-action="revoke" data-id="${esc(g.id)}" aria-label="Revoke PIN for ${esc(g.name)}" title="Revoke PIN" ${this.busy?"disabled":""}>${icon("delete-outline")}</button></div></div>`;
    }
    _render() {
      const d=this.data, ready=!!d&&this._hass?.user?.is_admin, disabled=this.busy?"disabled":"";
      const head=`<header><ha-menu-button></ha-menu-button><div class="brand"><div class="brand-mark">${icon("dialpad")}</div>Digital PIN Pad</div>
        <div class="right"><button data-action="refresh" ${disabled} title="Refresh">${icon("refresh")}<span class="header-refresh-label">Refresh</span></button></div></header>`;
      const message=this.error?`<div role="alert" class="notice error">${icon("alert-circle-outline")}<span>${esc(this.error)}</span></div>`:
        this.notice?`<div role="status" class="notice">${icon("check-circle-outline")}<span>${esc(this.notice)}</span></div>`:"";
      const content=!ready?`<div class="card state"><h2>${this._hass?.user?.is_admin?(this.busy?"Loading…":"Management unavailable"):"Administrator access required"}</h2><p class="muted" style="margin-top:8px">${this._hass?.user?.is_admin?"Check the integration, then refresh.":"Sign in to Home Assistant with an administrator account."}</p></div>`:
        `<h1>Guest access</h1><p class="muted title-note">Manage access PINs and share your guest keypad.</p>
         <div class="overview"><div class="card metric"><div class="metric-icon">${icon("account-key-outline")}</div><div class="metric-text"><small>Active PINs</small><div class="value">${d.guests.filter(g=>g.opener_configured).length}</div></div></div>
         <div class="card metric"><div class="metric-icon">${icon("lock-outline")}</div><div class="metric-text"><small>PIN access</small><div class="status"><span class="dot ${d.enabled?"":"off"}"></span>${d.enabled?"Enabled":"Disabled"}</div><small>Doorbell remains available</small></div>
         <button class="switch ${d.enabled?"on":""}" role="switch" aria-label="PIN access" aria-checked="${d.enabled}" data-action="toggle" ${disabled}><span></span></button></div></div>
         ${this.secret&&this.secret.id===null?`<div class="secret"><span>New PIN</span><strong class="pin">${esc(this.secret.pin)}</strong><span class="spacer"></span><button data-action="copy-pin">${icon("content-copy")}Copy</button><button data-action="hide">Hide</button></div>`:""}
         <div class="layout"><div class="column">
          <section class="card section guest-section"><div class="section-title"><div><h2>Guest PINs</h2><p class="muted">Assign openers, reveal or revoke access codes.</p></div>
          <button class="danger" data-action="revoke-all" ${disabled||(!d.guests.length?"disabled":"")}>Revoke all</button></div>
          <div class="list">${d.guests.length?d.guests.map(g=>this._guest(g)).join(""):`<div class="empty">${icon("account-key-outline")}<p>No active PINs. Create a PIN to grant access.</p></div>`}</div></section>
          <section class="card section activity-section"><div class="section-title"><h2>Recent activity</h2></div><div class="activity">
          ${d.activity.length?d.activity.map(a=>{const [ic,label]=events[a.action]||["information-outline",a.action];return `<div class="event"><span class="event-mark ${a.action==="invalid_pin"?"invalid":""}">${icon(ic)}</span><div class="event-text"><strong>${esc(label)}</strong><p class="muted">${esc(a.name)}${a.opener?" · "+esc(this._openerName(a.opener)):a.openers?.length?" · "+esc(a.openers.map(o=>this._openerName(o)).join(", ")):""}</p></div><time>${esc(this._date(a.time))}</time></div>`;}).join(""):`<p class="muted">No activity yet.</p>`}</div></section>
         </div><div class="column">
          <section class="card section create-section"><div class="section-title"><h2>Create a PIN</h2></div><form id="create-pin">
          <label>Guest name<input name="name" required maxlength="60" placeholder="e.g. Family" value="${esc(this.draft.name)}" ${disabled}></label>
          <div><label>Allowed openers</label><div class="opener-choices">${this._openerCheckboxes(this.draft.openers??[d.default_opener],disabled)}</div></div>
          <label>Six-digit PIN<input name="pin" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off" placeholder="Leave blank to generate" ${disabled}></label>
          <div class="two"><label>Validity (days)<input name="days" type="number" min="0" max="${esc(d.max_days)}" step="1" required value="${esc(this.draft.days)}" ${disabled}><small>0 = no expiry</small></label>
          <label>Max. openings<input name="uses" type="number" min="0" max="500" step="1" required value="${esc(this.draft.uses)}" ${disabled}><small>Shared across all selected openers; 0 = unlimited</small></label></div>
          <button class="primary full" type="submit" ${disabled}>${icon("plus")}Create PIN</button></form></section>
          <section class="card section qr-section"><div class="section-title"><h2>Guest QR code</h2></div>
          <img class="qr" src="data:image/png;base64,${esc(d.qr)}" alt="QR code for the guest keypad">
          <p class="url">${esc(d.url)}</p><div class="links"><a class="button" download="digital-pinpad-qr.png" href="data:image/png;base64,${esc(d.qr)}">${icon("download")}PNG</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/qr">${icon("printer-outline")}Print</a>
          <a class="button" target="_blank" rel="noopener noreferrer" href="${esc(d.url)}/">${icon("open-in-new")}Open</a></div>
          <p class="muted" style="font-size:12px;margin-top:14px;text-align:center">Guests must join your local Wi-Fi before scanning.</p></section>
          <section class="card section settings-section"><div class="section-title"><h2>Opener names</h2></div>
          <p class="muted">Names guests see after entering a PIN. Leave blank for the Home Assistant name.</p>
          ${d.openers.map(o=>`<form class="alias-form" data-alias-opener="${esc(o.id)}"><label>${esc(o.id)}<input name="name" maxlength="80" value="${esc(o.alias||"")}" placeholder="${esc(o.name)}" ${disabled}></label><button type="submit" ${disabled}>Save name</button></form>`).join("")}</section>
          <section class="card section settings-section"><div class="section-title"><h2>Settings</h2></div>
          <p class="muted" style="font-size:13px;margin-bottom:12px">Change the configured openers, bell, Wi-Fi name or HTTPS certificate in the integration settings. Hide the sidebar shortcut in your Home Assistant profile.</p>
          <a class="button" href="/config/integrations">Integration settings ${icon("chevron-right")}</a></section>
         </div></div>`;
      this.shadowRoot.innerHTML=`<style>${styles}</style>${head}<main>${message}${content}</main>`;
      const menu=this.shadowRoot.querySelector("ha-menu-button");if(menu){menu.hass=this._hass;menu.narrow=this._narrow;}
      this.shadowRoot.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>this._action(b.dataset.action,b.dataset.id)));
      this.shadowRoot.querySelectorAll("[data-guest-openers]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._changeOpeners(form.dataset.guestOpeners,new FormData(form).getAll("openers"));}));
      this.shadowRoot.querySelectorAll("[data-alias-opener]").forEach(form=>form.addEventListener("submit",e=>{e.preventDefault();this._mutate("set_opener_name",{opener:form.dataset.aliasOpener,name:new FormData(form).get("name")},"Display name saved.");}));
      const form=this.shadowRoot.querySelector("#create-pin");
      if(form) {
        const updateDraft=()=>{const v=new FormData(form);this.draft={name:v.get("name"),days:v.get("days"),uses:v.get("uses"),openers:v.getAll("openers")};};
        form.addEventListener("input",updateDraft); form.addEventListener("change",updateDraft);
        form.addEventListener("submit",e=>{e.preventDefault();const v=new FormData(form);const fields={name:v.get("name"),pin:v.get("pin"),days:Number(v.get("days")),uses:Number(v.get("uses")),openers:v.getAll("openers")};if(!fields.openers.length){this.error="Select at least one opener.";this._render();return;}this._mutate("create",fields,"Guest PIN created.");});
      }
    }
    _action(action,id) {
      const g=this.data?.guests.find(item=>item.id===id);
      if(action==="refresh") {this._hideSecret(false);this.notice="";return this._load();}
      if(action==="hide") return this._hideSecret();
      if(action==="copy-pin"&&this.secret) return this._copy(this.secret.pin);
      if(this.busy||!this.data) return;
      if(action==="reveal"&&g) return this._mutate("reveal",{guest_id:id},"PIN will hide automatically after 30 seconds.");
      if(action==="toggle") return this._mutate("set_enabled",{enabled:!this.data.enabled},"Door access updated.");
      if(action==="revoke"&&g&&window.confirm(`Revoke the PIN for ${g.name}?`)) return this._mutate("revoke",{guest_id:id},"Guest access revoked.");
      if(action==="revoke-all"&&window.confirm("Revoke every guest PIN? This cannot be undone.")) return this._mutate("revoke_all",{confirm:true},"All guest PINs revoked.");
    }
  }
  if(!customElements.get("digital-pinpad-panel")) customElements.define("digital-pinpad-panel",DigitalPinpadPanel);
})();
