"use strict";
const pin = document.querySelector("#pin");
const open = document.querySelector("#open");
const bell = document.querySelector("#bell");
const status = document.querySelector("#status");
let busy = false;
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
  const code = pin.value; pin.value = ""; update();
  show("Zugang wird geprüft …", "");
  try {
    const result = await post("/api/open", {pin: code});
    show(result.message, result.ok ? "success" : "error");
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
