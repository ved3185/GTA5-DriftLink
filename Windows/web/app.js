"use strict";

const byId = id => document.getElementById(id);
const controls = byId("controls");
const statusText = byId("status");
const setup = byId("setup");
const tuning = byId("tuning");
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const defaults = {range: 180, speed: 4, curve: 1, dead: 4, invert: false, haptics: true,
  handbrake: "rb", clutch: "lb", shiftDown: "x", shiftUp: "b"};
const labels = {up: "Up", down: "Down", left: "Left", right: "Right", menu: "Menu", view: "View",
  ls: "L3", rs: "R3", lb: "LB", rb: "RB", a: "A", b: "B", x: "X", y: "Y"};
const mappings = {...labels, lt: "LT", rt: "RT"};
const profiles = {street: {...defaults}, sim: {...defaults, range: 900, curve: 1.6, speed: 1.5},
  custom: {...defaults}};
const limits = {range: [30, 900], speed: [1.5, 12], curve: [0.7, 1.6], dead: [0, 20]};
let selectedProfile = "street";

function readProfile(data) {
  const result = {...defaults};
  for (const [key, fallback] of Object.entries(defaults)) {
    const value = data[key];
    if (typeof value !== typeof fallback) continue;
    if (typeof value === "number" && (!Number.isFinite(value) ||
        value < limits[key][0] || value > limits[key][1])) continue;
    if (key === "speed" && ![1.5, 4, 12].includes(value)) continue;
    if (key === "curve" && ![0.7, 1, 1.6].includes(value)) continue;
    if (typeof value === "string" && !Object.hasOwn(mappings, value)) continue;
    result[key] = value;
  }
  return result;
}

try {
  const saved = JSON.parse(localStorage.getItem("driftlink-profiles"));
  if (saved && Object.hasOwn(profiles, saved.selected)) {
    selectedProfile = saved.selected;
    for (const key of Object.keys(profiles)) profiles[key] = readProfile(saved.profiles[key]);
  }
} catch {}
let settings = profiles[selectedProfile];
let layout = "gamepad";
let token = "";
let pending = false;
let wakeLock;
let tilt = false;
let previousAngle = null;
let sensorAt = 0;
let degrees = 0;
let steer = 0;
let centered = true;
let tickAt = performance.now();
const touches = new Map();
const taps = new Map();

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  if (tag === "button") node.type = "button";
  return node;
}

function buzz() {
  if (settings.haptics) navigator.vibrate?.(16);
}

function capture(node, start, move, end) {
  node.addEventListener("pointerdown", event => {
    if (event.button !== 0 || touches.has(event.pointerId)) return;
    event.preventDefault();
    node.setPointerCapture(event.pointerId);
    const entry = {node, start: performance.now()};
    touches.set(event.pointerId, entry);
    node.classList.add("held");
    start(event, entry);
  });
  node.addEventListener("pointermove", event => {
    const entry = touches.get(event.pointerId);
    if (entry?.node === node) move?.(event, entry);
  });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
    node.addEventListener(type, event => {
      const entry = touches.get(event.pointerId);
      if (entry?.node !== node) return;
      touches.delete(event.pointerId);
      const stillHeld = [...touches.values()].some(other => other.node === node);
      if (!stillHeld) node.classList.remove("held");
      end?.(entry, event.type === "pointerup", stillHeld);
    });
  }
}

function button(label, key, haptic = false) {
  const node = element("button", label, "control");
  capture(node, (_, entry) => {
    entry.key = key;
    if (haptic) buzz();
  }, null, (entry, released) => {
    if (released && performance.now() - entry.start < 95) taps.set(key, entry.start + 95);
  });
  return node;
}

function stick(axis) {
  const node = element("div", "", "stick");
  node.setAttribute("aria-label", axis === "l" ? "Left stick" : "Right stick");
  const knob = element("span", "", "knob");
  node.append(knob);
  function update(event, entry) {
    const box = node.getBoundingClientRect();
    const radius = box.width * 0.43;
    const x = (event.clientX - box.x - box.width / 2) / radius;
    const y = (event.clientY - box.y - box.height / 2) / radius;
    const scale = Math.max(1, Math.hypot(x, y));
    Object.assign(entry, {axis, x: x / scale, y: -y / scale});
    knob.style.transform = `translate(${entry.x * 70}%, ${-entry.y * 70}%)`;
  }
  capture(node, update, update, (_, __, held) => { if (!held) knob.style.transform = ""; });
  return node;
}

function pedal(label, key) {
  if (key !== "lt" && key !== "rt") {
    const node = button(label, key);
    node.classList.add("pedal");
    return node;
  }
  const node = element("button", label, "control pedal");
  capture(node, (event, entry) => Object.assign(entry, {trigger: key, power: 1, y0: event.clientY}),
    (event, entry) => { entry.power = clamp(1 - (event.clientY - entry.y0) / 42, 0, 1); },
    (entry, released) => {
      if (released && entry.power === 1 && performance.now() - entry.start < 95) {
        taps.set(key, entry.start + 95);
      }
    });
  node.dataset.pedal = key;
  return node;
}

function group(className, ...children) {
  const node = element("div", "", className);
  node.append(...children);
  return node;
}
const row = (...children) => group("row", ...children);
const pad = (...children) => group("pad", ...children);

function clearInputs() {
  for (const {node} of touches.values()) node.classList.remove("held");
  touches.clear();
  controls.querySelectorAll(".knob").forEach(knob => { knob.style.transform = ""; });
  taps.clear();
  degrees = 0;
  previousAngle = null;
  sensorAt = 0;
  steer = 0;
}

function render(next) {
  clearInputs();
  layout = next;
  byId("gamepad").setAttribute("aria-pressed", String(next === "gamepad"));
  byId("drive").setAttribute("aria-pressed", String(next === "drive"));
  if (next === "gamepad") {
    controls.replaceChildren(
      group("column side",
        row(button("LT", "lt"), button("LB", "lb")),
        stick("l"), pad(button("↑", "up"), button("←", "left"), button("→", "right"), button("↓", "down")),
        row(button("L3", "ls"))),
      group("column", row(button("View", "view"), button("Menu", "menu"))),
      group("column side",
        row(button("RB", "rb"), button("RT", "rt")),
        pad(button("Y", "y"), button("X", "x"), button("B", "b"), button("A", "a")), stick("r"),
        row(button("R3", "rs"))));
    return;
  }
  const slider = element("div", "Drag to steer", "wheel stick");
  slider.setAttribute("aria-label", "Touch steering");
  function steerTouch(event, entry) {
    const rect = slider.getBoundingClientRect();
    entry.wheel = clamp((event.clientX - rect.left) / rect.width * 2 - 1, -1, 1);
  }
  capture(slider, steerTouch, steerTouch);
  const meter = element("meter");
  meter.id = "steering";
  meter.min = -1;
  meter.max = 1;
  meter.value = 0;
  meter.setAttribute("aria-label", "Steering position");
  const motion = element("button", tilt ? "Tilt on" : "Enable tilt");
  motion.setAttribute("aria-pressed", String(tilt));
  const recenter = element("button", "Center");
  const hint = element("p", "Touch steering ready", "caption");
  hint.id = "motionStatus";
  recenter.onclick = () => {
    degrees = 0;
    steer = 0;
    hint.textContent = "Steering centered";
    buzz();
  };
  motion.onclick = async () => {
    if (tilt) {
      tilt = false;
      clearInputs();
      motion.textContent = "Enable tilt";
      motion.setAttribute("aria-pressed", "false");
      hint.textContent = "Touch steering ready";
      return;
    }
    if (!window.isSecureContext || !window.DeviceOrientationEvent) {
      hint.textContent = "Tilt needs a motion-capable browser on trusted HTTPS";
      return;
    }
    try {
      if (typeof DeviceOrientationEvent.requestPermission === "function" &&
          await DeviceOrientationEvent.requestPermission() !== "granted") {
        hint.textContent = "Motion permission denied";
        return;
      }
      clearInputs();
      tilt = true;
      motion.textContent = "Tilt on";
      motion.setAttribute("aria-pressed", "true");
      hint.textContent = "Hold the phone upright and tilt left or right";
    } catch {
      hint.textContent = "Motion permission could not be enabled";
    }
  };
  controls.replaceChildren(
    group("column",
      pedal("Brake", "lt"), pedal("Clutch", settings.clutch),
      row(button("Shift −", settings.shiftDown, true)),
      row(button("Look back", "rs"), button("Menu", "menu"))),
    group("column", slider, meter, row(motion, recenter), hint),
    group("column",
      pedal("Throttle", "rt"), pedal("Handbrake", settings.handbrake),
      row(button("Shift +", settings.shiftUp, true)),
      row(button("Exit car", "y"), button("Camera", "view"))));
}

window.addEventListener("deviceorientation", event => {
  if (!tilt || layout !== "drive" || !Number.isFinite(event.beta) || !Number.isFinite(event.gamma)) return;
  const beta = event.beta * Math.PI / 180;
  const gamma = event.gamma * Math.PI / 180;
  const x = -Math.cos(beta) * Math.sin(gamma);
  const y = Math.sin(beta);
  if (Math.hypot(x, y) < 0.24) return;
  const angle = Math.atan2(x, y) * 180 / Math.PI;
  if (previousAngle !== null) {
    const delta = (angle - previousAngle + 540) % 360 - 180;
    degrees = clamp(degrees + delta, -settings.range / 2, settings.range / 2);
  }
  previousAngle = angle;
  sensorAt = performance.now();
  const hint = byId("motionStatus");
  if (hint) hint.textContent = "Tilt steering active";
});

function getFrame(now) {
  const frame = {lx: 0, ly: 0, rx: 0, ry: 0, lt: 0, rt: 0, buttons: []};
  const keys = new Set();
  let wheel;
  for (const entry of touches.values()) {
    if (entry.axis) {
      frame[entry.axis + "x"] = entry.x;
      frame[entry.axis + "y"] = entry.y;
    }
    if (entry.key) keys.add(entry.key);
    if (entry.trigger) frame[entry.trigger] = Math.max(frame[entry.trigger], entry.power);
    if (entry.wheel !== undefined) wheel = entry.wheel;
  }
  for (const [key, until] of taps) {
    if (until > now) keys.add(key);
    else taps.delete(key);
  }
  for (const key of keys) {
    if (key === "lt" || key === "rt") frame[key] = 1;
    else frame.buttons.push(key);
  }
  if (layout === "drive") {
    const fresh = tilt && now - sensorAt < 500 && previousAngle !== null;
    const raw = wheel ?? (fresh ? degrees / (settings.range / 2) * (settings.invert ? -1 : 1) : 0);
    const dead = settings.dead / 100;
    const desired = Math.sign(raw) * Math.pow(Math.max(0, (Math.abs(raw) - dead) / (1 - dead)), settings.curve);
    const step = settings.speed * Math.min(0.06, (now - tickAt) / 1000);
    steer += clamp(desired - steer, -step, step);
    frame.lx = steer;
    byId("steering").value = steer;
    const atCenter = Math.abs(steer) < 0.04;
    if (atCenter && !centered && fresh) buzz();
    centered = atCenter;
  }
  tickAt = now;
  return frame;
}

async function post(path, data, session = "") {
  const abort = new AbortController();
  const timeout = setTimeout(() => abort.abort(), 800);
  try {
    return await fetch(path, {method: "POST", headers: {"Content-Type": "application/json",
      "X-Session": session}, body: JSON.stringify(data), signal: abort.signal});
  } finally {
    clearTimeout(timeout);
  }
}

function status(message, connected = false) {
  statusText.textContent = message;
  statusText.classList.toggle("connected", connected);
}

async function keepAwake() {
  if (!token || document.hidden || (wakeLock && !wakeLock.released)) return;
  try { wakeLock = await navigator.wakeLock?.request("screen"); } catch {}
}

function release(message) {
  const session = token;
  token = "";
  clearInputs();
  wakeLock?.release().catch(() => {});
  if (session) void post("/release", {}, session).catch(() => {});
  status(message);
}

setInterval(async () => {
  if (document.hidden || setup.open) return;
  const frame = tuning.open
    ? {lx: 0, ly: 0, rx: 0, ry: 0, lt: 0, rt: 0, buttons: []}
    : getFrame(performance.now());
  if (!token || pending) return;
  const session = token;
  pending = true;
  try {
    const response = await post("/input", frame, session);
    if (!response.ok) throw new Error("Controller session ended");
  } catch {
    if (session === token) release("Disconnected · Pair again in Settings");
  } finally {
    pending = false;
  }
}, 25);

byId("pairing").onsubmit = async event => {
  event.preventDefault();
  const pin = byId("pin");
  const submit = event.submitter;
  submit.disabled = true;
  byId("pairError").textContent = "";
  try {
    const response = await post("/pair", {pin: pin.value});
    if (!response.ok) {
      byId("pairError").textContent = response.status === 429 ? "Wait a moment and try again." : "Check the code on your PC.";
      return;
    }
    const paired = await response.json();
    token = paired.token;
    pin.value = "";
    setup.close();
    status("Connected to PC", true);
    void keepAwake();
  } catch {
    byId("pairError").textContent = "PC unavailable. Check your Wi-Fi and keep Driftlink open.";
  } finally {
    submit.disabled = false;
  }
};

byId("preview").onclick = () => { setup.close(); status("Preview mode"); };
byId("gamepad").onclick = () => render("gamepad");
byId("drive").onclick = () => render("drive");
byId("settings").onclick = () => { clearInputs(); tuning.showModal(); };
byId("disconnect").onclick = () => { release("Ready to pair"); tuning.close(); setup.showModal(); };
byId("fullscreen").onclick = async event => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { event.target.textContent = "Fullscreen unavailable"; }
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) release("Paused · Pair again in Settings");
});
window.addEventListener("pagehide", () => release("Paused"));
window.addEventListener("orientationchange", clearInputs);
controls.addEventListener("contextmenu", event => event.preventDefault());

function saveProfiles() {
  try {
    localStorage.setItem("driftlink-profiles", JSON.stringify({selected: selectedProfile, profiles}));
  } catch {}
}

function showSettings() {
  byId("profile").value = selectedProfile;
  for (const [key, initial] of Object.entries(defaults)) {
    const field = byId(key);
    if (typeof initial === "boolean") field.checked = settings[key];
    else field.value = settings[key];
  }
  byId("rangeValue").value = `${settings.range}°`;
}

for (const [key, initial] of Object.entries(defaults)) {
  const field = byId(key);
  if (typeof initial === "string") {
    for (const [value, caption] of Object.entries(mappings)) field.add(new Option(caption, value));
  }
  field.addEventListener("input", () => {
    settings[key] = typeof initial === "boolean" ? field.checked :
      typeof initial === "number" ? Number(field.value) : field.value;
    byId("rangeValue").value = `${settings.range}°`;
    saveProfiles();
  });
}
byId("profile").onchange = event => {
  selectedProfile = event.target.value;
  settings = profiles[selectedProfile];
  showSettings();
  saveProfiles();
};
byId("exportProfile").onclick = () => {
  const blob = new Blob([JSON.stringify({app: "Driftlink", version: 1, settings}, null, 2)],
    {type: "application/json"});
  const url = URL.createObjectURL(blob);
  const link = element("a");
  link.href = url;
  link.download = `driftlink-${selectedProfile}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};
byId("importProfile").onclick = () => byId("profileFile").click();
byId("profileFile").onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 16384) throw new Error();
    const data = JSON.parse(await file.text());
    if (data?.app !== "Driftlink" || data.version !== 1 || !data.settings ||
        typeof data.settings !== "object" || Array.isArray(data.settings)) throw new Error();
    profiles.custom = readProfile(data.settings);
    selectedProfile = "custom";
    settings = profiles.custom;
    showSettings();
    saveProfiles();
    byId("profileMessage").textContent = "Profile loaded into Custom.";
  } catch {
    byId("profileMessage").textContent = "Choose a Driftlink profile JSON file.";
  } finally {
    event.target.value = "";
  }
};
showSettings();
tuning.addEventListener("close", () => render(layout));
render(layout);
setup.showModal();
