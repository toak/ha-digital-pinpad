"use strict";
const pin = document.querySelector("#pin");
const open = document.querySelector("#open");
const bell = document.querySelector("#bell");
const status = document.querySelector("#status");
let busy = false;
let session = null, expiryTimer = null, generation = 0;
const form = document.querySelector("#pin-form");
const selection = document.querySelector("#opener-selection");
const choices = document.querySelector("#opener-buttons");
const instruction = document.querySelector("#instruction");

function resetSelection() {
  generation++;
  session = null;
  clearTimeout(expiryTimer);
  choices.replaceChildren();
  selection.hidden = true;
  form.hidden = false;
  instruction.textContent = "Gib deinen Zugangscode ein.";
  pin.value = "";
  update();
}
function renderChoices(openers) {
  choices.replaceChildren();
  for (const opener of openers) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "primary opener-button";
    button.textContent = opener.name;
    button.addEventListener("click", () => activateOpener(opener.id));
    choices.append(button);
  }
  form.hidden = true;
  selection.hidden = false;
  instruction.textContent = "Was möchtest du öffnen?";
}
async function activateOpener(opener) {
  if (!session || busy) return;
  busy = true;
  const current = generation;
  for (const button of choices.querySelectorAll("button")) button.disabled = true;
  show("Öffner wird ausgelöst …", "");
  try {
    const result = await post("/api/open", {token: session, opener});
    if (current !== generation) return;
    if (result.ok && Array.isArray(result.openers) && result.openers.length) {
      renderChoices(result.openers);
    } else {
      resetSelection();
    }
    show(result.message, result.ok ? "success" : "error");
  } catch {
    if (current === generation) {
      resetSelection();
      show("Keine Verbindung. Bitte erneut versuchen oder klingeln.", "error");
    }
  } finally { busy = false; update(); }
}
document.querySelector("#back-to-pin").addEventListener("click", () => {resetSelection();show("", "");});
document.addEventListener("visibilitychange", () => {if (document.hidden) resetSelection();});
window.addEventListener("pagehide", resetSelection);
// New PINs have six digits. Existing eight-digit grants remain usable.
const validPin = value => /^(?:[0-9]{6}|[0-9]{8})$/.test(value);
function update() {
  open.disabled = busy || !validPin(pin.value);
}
function show(message, type) {
  status.textContent = message;
  status.className = type;
}
document.querySelector("#keypad").addEventListener("click", event => {
  const button = event.target.closest("button[data-key]");
  if (!button || busy) return;
  const key = button.dataset.key;
  if (key === "clear") pin.value = "";
  else if (key === "back") pin.value = pin.value.slice(0, -1);
  else if (pin.value.length < 8) pin.value += key;
  update();
});
pin.addEventListener("input", () => {
  pin.value = pin.value.replace(/[^0-9]/g, "").slice(0, 8);
  update();
});
async function post(path, data) {
  const opts = { method: "POST", cache: "no-store", credentials: "omit",
                 headers: {"Content-Type": "application/json"}, body: JSON.stringify(data) };
  const response = await fetch(path, opts);
  return response.json();
}
document.querySelector("#pin-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy || !validPin(pin.value)) return;
  busy = true;
  const current = generation;
  const code = pin.value; pin.value = ""; update();
  show("Zugang wird geprüft …", "");
  try {
    const result = await post("/api/check", {pin: code});
    if (current !== generation) return;
    if (result.ok && typeof result.token === "string" && Array.isArray(result.openers) && result.openers.length) {
      session = result.token;
      renderChoices(result.openers);
      expiryTimer = setTimeout(() => {resetSelection();show("Sitzung abgelaufen. Bitte PIN erneut eingeben.", "");}, result.expires_in * 1000);
      show("", "");
    } else {
      show(result.message || "Zutritt derzeit nicht möglich.", "error");
    }
  } catch {
    show("Keine Verbindung. Bitte erneut versuchen oder klingeln.", "error");
  } finally { busy = false; update(); }
});
bell.addEventListener("click", async () => {
  bell.disabled = true;
  show("Klingeln …", "");
  try {
    const result = await post("/api/ring", {});
    show(result.message, result.ok ? "success" : "error");
  } catch {
    show("Klingel derzeit nicht erreichbar.", "error");
  } finally {
    setTimeout(() => { bell.disabled = false; }, 10000);
  }
});
update();
