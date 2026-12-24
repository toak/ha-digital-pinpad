"use strict";
const pin = document.querySelector("#pin"), open = document.querySelector("#open");
const bell = document.querySelector("#bell"), status = document.querySelector("#status");
const form = document.querySelector("#pin-form"), selection = document.querySelector("#opener-selection");
const choices = document.querySelector("#opener-buttons"), instruction = document.querySelector("#instruction");
const languagePicker = document.querySelector("#language");
const messages = {
  de: {title:"Digitales Pinpad", language:"Sprache", pin:"Zugangscode", keypad:"Ziffernblock", clear:"PIN löschen", backspace:"Letzte Ziffer löschen", next:"Weiter", bell:"Klingeln", or:"oder", back:"Zurück zum PIN Pad", enter:"Gib deinen Zugangscode ein.", choose:"Was möchtest du öffnen?", observe:"Zustand der Öffner", check:"Zugang wird geprüft …", sending:"Öffnungsbefehl wird gesendet …", dispatched:"Öffnungsbefehl gesendet.", invalid_pin:"Code ungültig oder derzeit nicht berechtigt.", rate_limit:"Zu viele Versuche. Bitte warte oder klingle.", busy:"Bitte versuche es erneut.", unavailable:"Zutritt derzeit nicht möglich. Bitte klingeln.", session_expired:"Sitzung abgelaufen. Bitte PIN erneut eingeben.", opener_failed:"Öffner derzeit nicht verfügbar.", bell_ok:"Klingel ausgelöst.", bell_failed:"Klingel derzeit nicht verfügbar.", ringing:"Klingeln …", connection:"Keine Verbindung. Bitte erneut versuchen oder klingeln.", error:"Anfrage konnte nicht verarbeitet werden.", state_open:"Offen", state_closed:"Geschlossen", state_opening:"Öffnet gerade …", state_closing:"Schließt gerade …", state_locked:"Verriegelt", state_unlocked:"Entriegelt", state_locking:"Verriegelt gerade …", state_unlocking:"Entriegelt gerade …", state_jammed:"Blockiert", state_unknown:"Zustand unbekannt", state_unavailable:"Zustand nicht verfügbar", state_not_configured:"Keine Zustandsrückmeldung", sent:"Befehl gesendet", action:"Öffnen"},
  en: {title:"Digital PIN Pad", language:"Language", pin:"Access code", keypad:"Keypad", clear:"Clear PIN", backspace:"Delete last digit", next:"Continue", bell:"Ring bell", or:"or", back:"Back to PIN pad", enter:"Enter your access code.", choose:"What would you like to open?", observe:"Opener status", check:"Checking access …", sending:"Sending opening command …", dispatched:"Opening command sent.", invalid_pin:"Invalid code or access not currently permitted.", rate_limit:"Too many attempts. Please wait or ring the bell.", busy:"Please try again.", unavailable:"Access currently unavailable. Please ring the bell.", session_expired:"Session expired. Enter your PIN again.", opener_failed:"Opener currently unavailable.", bell_ok:"Doorbell triggered.", bell_failed:"Doorbell currently unavailable.", ringing:"Ringing …", connection:"No connection. Please retry or ring the bell.", error:"The request could not be completed.", state_open:"Open", state_closed:"Closed", state_opening:"Opening …", state_closing:"Closing …", state_locked:"Locked", state_unlocked:"Unlocked", state_locking:"Locking …", state_unlocking:"Unlocking …", state_jammed:"Jammed", state_unknown:"Status unknown", state_unavailable:"Status unavailable", state_not_configured:"No status feedback", sent:"Command sent", action:"Open"}
};
let lang = (typeof navigator !== "undefined" && !navigator.language?.toLowerCase().startsWith("de")) ? "en" : "de";
let busy=false, session=null, expiryTimer=null, pollTimer=null, generation=0, currentOpeners=[];
let guestName="";
const brandName=document.querySelector("#page-title")?.dataset?.brand||"";
function welcome(){
  const el=document.querySelector("#greeting");
  if(el){el.hidden=!guestName;el.textContent=guestName?(lang==="de"?"Willkommen, ":"Welcome, ")+guestName+"!":"";}
}
if(typeof navigator!=="undefined"&&navigator.serviceWorker)navigator.serviceWorker.register("/sw.js").catch(()=>{});
let statusCode="", statusType="";
const sent=new Set();
const t=key=>messages[lang][key]||messages[lang].error;
function show(code,type="") {
  statusCode=code;statusType=type;
  status.textContent=code?t(code):"";status.className=type;
}
function setLanguage(value) {
  lang=value==="en"?"en":"de";
  if(languagePicker)languagePicker.value=lang;
  if(document.documentElement)document.documentElement.lang=lang;
  document.title=brandName||t("title");welcome();
  const labels={"#page-title":"title","#language-label":"language","#pin-label":"pin","#separator-label":"or","#bell-label":"bell","#back-to-pin":"back","#open":"next"};
  for(const [id,key] of Object.entries(labels)){const el=document.querySelector(id);if(el)el.textContent=key==="title"?document.title:t(key);}
  pin.setAttribute?.("aria-label",t("pin"));
  document.querySelector("#keypad").setAttribute?.("aria-label",t("keypad"));
  document.querySelector('[data-key="clear"]')?.setAttribute?.("aria-label",t("clear"));
  document.querySelector('[data-key="back"]')?.setAttribute?.("aria-label",t("backspace"));
  if(session)renderChoices(currentOpeners);else instruction.textContent=t("enter");
  show(statusCode,statusType);
}
languagePicker?.addEventListener("change",()=>setLanguage(languagePicker.value));
function resetSelection() {
  generation++;guestName="";welcome();session=null;currentOpeners=[];sent.clear();
  clearTimeout(expiryTimer);clearTimeout(pollTimer);
  choices.replaceChildren();selection.hidden=true;form.hidden=false;instruction.textContent=t("enter");
  pin.value="";update();
}
function renderChoices(openers) {
  currentOpeners=openers;
  choices.replaceChildren();
  for(const opener of openers) {
    const card=document.createElement("div");card.className="opener-card";
    const title=document.createElement("strong");title.textContent=opener.name;
    const state=document.createElement("span");
    state.className="opener-state"+(["opening","closing","locking","unlocking"].includes(opener.state)?" moving":"");
    state.textContent=t("state_"+(opener.state||"not_configured"));
    const button=document.createElement("button");button.type="button";button.className="primary opener-button";
    button.textContent=sent.has(opener.id)?t("sent"):t("action");
    button.disabled=busy||opener.can_open===false||sent.has(opener.id);
    button.addEventListener("click",()=>activateOpener(opener.id));
    card.append(title,state,button);choices.append(card);
  }
  form.hidden=true;selection.hidden=false;
  instruction.textContent=t(openers.some(o=>o.can_open!==false&&!sent.has(o.id))?"choose":"observe");
}
function armExpiry(seconds) {
  clearTimeout(expiryTimer);
  expiryTimer=setTimeout(()=>{resetSelection();show("session_expired");},Math.max(0,seconds)*1000);
}
function schedulePoll() {
  clearTimeout(pollTimer);
  if(!session)return;
  pollTimer=setTimeout(poll,2000);
}
async function poll() {
  if(!session)return;
  if(busy){schedulePoll();return;}
  const current=generation;
  try {
    const result=await post("/api/status",{token:session});
    if(current!==generation)return;
    if(busy){schedulePoll();return;}
    if(result.ok && Array.isArray(result.openers))renderChoices(result.openers);
    else if(result.code==="session_expired"){resetSelection();show("session_expired");return;}
    else if(result.code!=="busy"&&result.code!=="rate_limit")show("unavailable","error");
  } catch {if(current===generation)show("connection","error");}
  if(current===generation)schedulePoll();
}
async function activateOpener(opener) {
  if(!session||busy||sent.has(opener))return;
  busy=true;const current=generation;
  for(const button of choices.querySelectorAll("button"))button.disabled=true;
  show("sending");
  try {
    const result=await post("/api/open",{token:session,opener});
    if(current!==generation)return;
    if(result.ok && Array.isArray(result.openers) && result.openers.length){
      sent.add(opener);currentOpeners=result.openers;armExpiry(result.status_expires_in??60);
      show("dispatched","success");
    } else {
      resetSelection();show(result.code||"opener_failed","error");
    }
  } catch {
    if(current===generation){resetSelection();show("connection","error");}
  } finally {
    busy=false;update();
    if(session){renderChoices(currentOpeners);schedulePoll();}
  }
}
document.querySelector("#back-to-pin").addEventListener("click",()=>{resetSelection();show("");});
document.addEventListener("visibilitychange",()=>{if(document.hidden)resetSelection();});
window.addEventListener("pagehide",resetSelection);
const validPin=value=>/^(?:[0-9]{6}|[0-9]{8})$/.test(value);
function update(){open.disabled=busy||!validPin(pin.value);}
document.querySelector("#keypad").addEventListener("click",event=>{
  const button=event.target.closest("button[data-key]");if(!button||busy)return;
  const key=button.dataset.key;
  if(key==="clear")pin.value="";
  else if(key==="back")pin.value=pin.value.slice(0,-1);
  else if(pin.value.length<8)pin.value+=key;update();
});
pin.addEventListener("input",()=>{pin.value=pin.value.replace(/[^0-9]/g,"").slice(0,8);update();});
async function post(path,data) {
  const response=await fetch(path,{method:"POST",cache:"no-store",credentials:"omit",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  return response.json();
}
form.addEventListener("submit",async event=>{
  event.preventDefault();if(busy||!validPin(pin.value))return;
  busy=true;const current=generation;const code=pin.value;pin.value="";update();show("check");
  try {
    const result=await post("/api/check",{pin:code});
    if(current!==generation)return;
    if(result.ok&&typeof result.token==="string"&&Array.isArray(result.openers)&&result.openers.length){
      guestName=result.greeting||"";welcome();session=result.token;currentOpeners=result.openers;armExpiry(result.expires_in);show("");
    } else show(result.code||"invalid_pin","error");
  } catch {if(current===generation)show("connection","error");}
  finally {busy=false;update();if(session){renderChoices(currentOpeners);schedulePoll();}}
});
bell.addEventListener("click",async()=>{
  bell.disabled=true;show("ringing");
  try{const result=await post("/api/ring",{});show(result.code||(result.ok?"bell_ok":"bell_failed"),result.ok?"success":"error");}
  catch{show("bell_failed","error");}
  finally{setTimeout(()=>{bell.disabled=false;},10000);}
});
setLanguage(lang);update();
