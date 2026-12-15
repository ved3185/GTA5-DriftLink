"use strict";

const byId = id => document.getElementById(id);
const android = window.DriftlinkAndroid;
const controls = byId("controls");
const pinScreen = byId("screenPin");
const connect = byId("connect");
let endpoint = "";
let outputMode = "";
let rtt = 0;
let telemetryAt = 0;
let locked = false;
const networkDelay = byId("networkDelay");
let requestId = 0;
const androidRequests = new Map();
let diagram = [];
let arranging = false;
let positions = {};
try { positions = JSON.parse(localStorage.getItem("driftlink-layouts-v21")) || {}; } catch {}
const statusText = byId("status");
const setup = byId("setup");
const tuning = byId("tuning");
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
const defaults = {range: 180, speed: 4, curve: 1, dead: 4, stickDead: 5, invert: false, haptics: true, gameVibration: true, rumblePower: 75, rumbleFrequency: 18, wheelSensitivity: 125,
  throttle: "rt", brake: "lt", camera: "view", handbrake: "rb", clutch: "lb", shiftDown: "x", shiftUp: "b"};
const labels = {up: "Up", down: "Down", left: "Left", right: "Right", menu: "Menu", view: "View",
  ls: "L3", rs: "R3", lb: "LB", rb: "RB", a: "A", b: "B", x: "X", y: "Y"};
const mappings = {...labels, lt: "LT", rt: "RT"};
const profiles = Object.assign(Object.create(null), {street: {...defaults}, sim: {...defaults, range: 900, curve: 1.6, speed: 1.5},
  custom: {...defaults}});
const builtIn = new Set(Object.keys(profiles));
const limits = {range: [30, 900], speed: [1.5, 12], curve: [0.7, 1.6], dead: [0, 20], stickDead: [0, 20], rumblePower: [0, 100], rumbleFrequency: [6, 30], wheelSensitivity: [50, 250]};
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
  if (saved?.profiles) {
    for (const [key, value] of Object.entries(saved.profiles).slice(0, 30)) {
      if (key.length <= 28 && value && typeof value === "object") profiles[key] = readProfile(value);
    }
    if (Object.hasOwn(profiles, saved.selected)) selectedProfile = saved.selected;
  }
} catch {}
let settings = profiles[selectedProfile];
let layout = "gamepad";
let token = "";
let pending = null;
let generation = 0;
let sequence = 0;
let suspended = false;
let udp = false;
let udpStarted = 0;
let lastUdpAck = 0;
let lastContact = 0;
let retryAt = 0;
let lastDiagram = null;
let diagramSentAt = 0;
let displayAt = 0;
let connectionLabel = "";
let relayLink = null;
let smartInvite = "";
let lastRumbleRevision = -1;
let rumbleValues = [0, 0, 0];
let rumbleSupported = false;
let nativeMotorKey = "";
let nativeMotorAt = 0;
const rumbleIndicator = byId("rumbleIndicator");
const sentFrames = new Map();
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

function buzz(duration = 16) {
  if (!settings.haptics) return;
  if (android) android.buzz(duration);
  else navigator.vibrate?.(duration);
}

function stopGameRumble() {
  if (nativeMotorKey) android?.gameRumble?.(0, 0, 0, settings.rumbleFrequency);
  nativeMotorKey = "";
  nativeMotorAt = 0;
  rumbleIndicator.hidden = true;
  controls.classList.remove("rumbling");
}

function acceptRumble(motors) {
  if (!Array.isArray(motors) || motors.length !== 3 ||
      !Number.isSafeInteger(motors[2]) || motors[2] < lastRumbleRevision ||
      motors.slice(0, 2).some(value => !Number.isInteger(value) || value < 0 || value > 255)) return;
  lastRumbleRevision = motors[2];
  rumbleValues = motors;
  if (!settings.gameVibration || !settings.rumblePower || suspended || (!motors[0] && !motors[1])) {
    stopGameRumble();
    return;
  }
  rumbleIndicator.hidden = false;
  controls.classList.add("rumbling");
  // Refresh the finite native vibration envelope even when the motor levels
  // have not changed. No vibration can continue after acknowledgements stop.
  const key = motors[0] + ":" + motors[1] + ":" + settings.rumblePower + ":" + settings.rumbleFrequency;
  const now = performance.now();
  if (key !== nativeMotorKey || now - nativeMotorAt >= 65) {
    android?.gameRumble?.(motors[0], motors[1], settings.rumblePower, settings.rumbleFrequency);
    nativeMotorKey = key;
    nativeMotorAt = now;
  }
}

function capture(node, start, move, end) {
  node.addEventListener("pointerdown", event => {
    if (arranging || event.button !== 0 || touches.has(event.pointerId)) return;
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
  node.dataset.input = key;
  capture(node, (_, entry) => {
    entry.key = key;
    buzz(haptic ? 16 : 8);
  }, null, (entry, released) => {
    if (released && performance.now() - entry.start < 95) taps.set(key, entry.start + 95);
  });
  return node;
}

function stick(axis) {
  const node = element("div", "", "stick");
  node.setAttribute("aria-label", axis === "l" ? "Left stick" : "Right stick");
  node.dataset.input = axis === "l" ? "LS" : "RS";
  const knob = element("span", "", "knob");
  node.append(knob);
  function update(event, entry) {
    const box = node.getBoundingClientRect();
    const radius = box.width * 0.43;
    const x = (event.clientX - box.x - box.width / 2) / radius;
    const y = (event.clientY - box.y - box.height / 2) / radius;
    const length = Math.hypot(x, y);
    const scale = Math.max(1, length);
    const deadZone = settings.stickDead / 100;
    const adjusted = length <= deadZone ? 0 : Math.min(1, (length - deadZone) / (1 - deadZone)) / length;
    Object.assign(entry, {axis, x: x * adjusted, y: -y * adjusted});
    knob.style.translate = `${x / scale * 73}% ${y / scale * 73}%`;
  }
  capture(node, update, update, (_, __, held) => { if (!held) knob.style.translate = ""; });
  return node;
}

function pedal(label, key, channel = "") {
  if (!channel && key !== "lt" && key !== "rt") {
    const node = button(label, key);
    node.classList.add("pedal");
    return node;
  }
  const node = element("button", "", "control pedal");
  node.setAttribute("aria-label", label);
  const caption = element("span", label, "pedal-label");
  const level = channel ? element("span", "0%", "pedal-level") : null;
  node.append(caption);
  if (level) node.append(level);
  function paint(power) {
    node.style.setProperty("--pedal-fill", `${Math.round(power * 100)}%`);
    if (level) level.textContent = `${Math.round(power * 100)}%`;
  }
  capture(node, (event, entry) => {
    Object.assign(entry, {trigger: key, channel, power: 1, y0: event.clientY});
    buzz(8);
    paint(1);
  }, (event, entry) => {
    entry.power = clamp(1 - (event.clientY - entry.y0) / 42, 0, 1);
    paint(entry.power);
  }, (entry, released, held) => {
    if (!held) paint(0);
    if (released && entry.power === 1 && performance.now() - entry.start < 95) {
      taps.set(channel ? channel + ":" + key : key, entry.start + 95);
    }
  });
  node.dataset.pedal = key;
  node.dataset.input = channel || key;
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
  controls.querySelectorAll(".pedal").forEach(pedal => {
    pedal.style.removeProperty("--pedal-fill");
    const level = pedal.querySelector(".pedal-level");
    if (level) level.textContent = "0%";
  });
  controls.querySelectorAll(".knob").forEach(knob => { knob.style.translate = ""; });
  taps.clear();
  degrees = 0;
  previousAngle = null;
  sensorAt = 0;
  steer = 0;
}

function applyPositions() {
  const bounds = controls.getBoundingClientRect();
  if (!bounds.width || !bounds.height) return;
  const items = controls.querySelectorAll(".control, .stick");
  items.forEach((node, index) => {
    const key = String(index);
    const saved = positions[layout]?.[key] || [0, 0];
    function move(dx, dy) {
      node.style.translate = `${dx * bounds.width}px ${dy * bounds.height}px`;
    }
    move(saved[0], saved[1]);
    node.onpointerdown = event => {
      if (!arranging || event.button !== 0) return;
      event.preventDefault();
      node.setPointerCapture(event.pointerId);
      const box = node.getBoundingClientRect();
      const baseX = box.left - saved[0] * bounds.width;
      const baseY = box.top - saved[1] * bounds.height;
      const startX = event.clientX;
      const startY = event.clientY;
      let x = saved[0];
      let y = saved[1];
      node.onpointermove = drag => {
        if (drag.pointerId !== event.pointerId) return;
        const viewport = controls.getBoundingClientRect();
        x = clamp(saved[0] + (drag.clientX - startX) / bounds.width,
          (viewport.left - baseX) / bounds.width, (viewport.right - baseX - box.width) / bounds.width);
        y = clamp(saved[1] + (drag.clientY - startY) / bounds.height,
          (viewport.top - baseY) / bounds.height, (viewport.bottom - baseY - box.height) / bounds.height);
        move(x, y);
      };
      node.onlostpointercapture = () => {
        node.onpointermove = null;
        saved[0] = x;
        saved[1] = y;
        (positions[layout] ??= {})[key] = saved;
        try { localStorage.setItem("driftlink-layouts-v21", JSON.stringify(positions)); } catch {}
        updateDiagram();
      };
    };
  });
  updateDiagram();
}

function updateDiagram() {
  const bounds = controls.getBoundingClientRect();
  if (!bounds.width || !bounds.height) return;
  diagram = [...controls.querySelectorAll(".control, .stick")].map(node => {
    const box = node.getBoundingClientRect();
    const units = (value, span) => Math.round(clamp(value / span, 0, 1) * 1000);
    return [(node.getAttribute("aria-label") || node.textContent).slice(0, 22), node.dataset.input || "",
      units(box.left - bounds.left, bounds.width), units(box.top - bounds.top, bounds.height),
      units(box.width, bounds.width), units(box.height, bounds.height)];
  });
}

function render(next) {
  clearInputs();
  layout = next;
  controls.dataset.layout = next;
  if (android && next === "gamepad") android.motion(false);
  if (android && next !== "gamepad" && tilt) android.motion(true);
  byId("wheel").setAttribute("aria-pressed", String(next === "wheel"));
  byId("gamepad").setAttribute("aria-pressed", String(next === "gamepad"));
  byId("drive").setAttribute("aria-pressed", String(next === "drive"));
  if (next === "gamepad") {
    controls.replaceChildren(
      group("grip grip-left",
        group("shoulders", pedal("LT", "lt"), button("LB", "lb")),
        group("thumb-zone left-zone", stick("l"),
          pad(button("↑", "up"), button("←", "left"), button("→", "right"), button("↓", "down"))),
        group("stick-click", button("L3", "ls"))),
      group("gamepad-center",
        group("system-keys", button("View", "view"), button("Menu", "menu")),
        element("img", "", "control-emblem"),
        element("span", selectedProfileLabel(), "active-profile")),
      group("grip grip-right",
        group("shoulders", button("RB", "rb"), pedal("RT", "rt")),
        group("thumb-zone right-zone",
          pad(button("Y", "y"), button("X", "x"), button("B", "b"), button("A", "a")), stick("r")),
        group("stick-click", button("R3", "rs"))));
    const emblem = controls.querySelector(".control-emblem");
    emblem.src = "/icon.svg";
    emblem.alt = "";
    applyPositions();
    return;
  }
  const slider = element("div", "", "wheel stick");
  const wheelFace = element("div", "", next === "wheel" ? "wheel-face" : "wheel-strip");
  if (next === "wheel") {
    const hub = element("span", "", "wheel-hub");
    wheelFace.append(hub);
  } else {
    wheelFace.append(element("span", "Touch steer"));
  }
  slider.append(wheelFace);
  const angleReadout = element("output", "0°", "angle");
  angleReadout.id = "angle";
  slider.setAttribute("aria-label", "Touch steering");
  slider.dataset.input = "steer";
  function steerTouch(event, entry) {
    const rect = slider.getBoundingClientRect();
    entry.wheel = clamp((event.clientX - rect.left) / rect.width * 2 - 1, -1, 1);
  }
  if (next === "wheel") {
    function wheelAngle(event) {
      const box = slider.getBoundingClientRect();
      return Math.atan2(event.clientY - box.top - box.height / 2,
        event.clientX - box.left - box.width / 2) * 180 / Math.PI;
    }
    capture(slider, (event, entry) => {
      entry.rotation = wheelAngle(event);
      entry.wheel = steer;
    }, (event, entry) => {
      const angle = wheelAngle(event);
      const delta = (angle - entry.rotation + 540) % 360 - 180;
      entry.wheel = clamp(entry.wheel + delta / (settings.range / 2) * settings.wheelSensitivity / 100, -1, 1);
      entry.rotation = angle;
    });
  } else {
    capture(slider, steerTouch, steerTouch);
  }

  const meter = element("div", "", "steer-axis");
  meter.id = "steering";
  meter.setAttribute("role", "meter");
  meter.setAttribute("aria-valuemin", "-100");
  meter.setAttribute("aria-valuemax", "100");
  meter.setAttribute("aria-valuenow", "0");
  meter.append(element("span", "", "steer-marker"));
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
      if (android) android.motion(false);
      clearInputs();
      motion.textContent = "Enable tilt";
      motion.setAttribute("aria-pressed", "false");
      hint.textContent = "Touch steering ready";
      return;
    }
    if (android && !android.motionAvailable()) {
      hint.textContent = "No motion sensor detected";
      return;
    }
    if (!android && (!window.isSecureContext || !window.DeviceOrientationEvent)) {
      hint.textContent = "Tilt needs a motion-capable browser on trusted HTTPS";
      return;
    }
    try {
      if (!android && typeof DeviceOrientationEvent.requestPermission === "function" &&
          await DeviceOrientationEvent.requestPermission() !== "granted") {
        hint.textContent = "Motion permission denied";
        return;
      }
      clearInputs();
      tilt = true;
      if (android) android.motion(true);
      motion.textContent = "Tilt on";
      motion.setAttribute("aria-pressed", "true");
      hint.textContent = "Hold the phone upright and tilt left or right";
    } catch {
      hint.textContent = "Motion permission could not be enabled";
    }
  };
  controls.replaceChildren(
    group("drive-grip drive-left",
      group("shift-row", button("Shift −", settings.shiftDown, true)),
      group("pedal-bank", pedal("Clutch", settings.clutch, "clutch"),
        pedal("Brake", settings.brake, "brake")),
      group("accessory-row", button("Look back", "rs"), button("Menu", "menu"))),
    group("drive-center",
      group("steer-display", angleReadout, meter), slider,
      group("motion-keys", motion, recenter), hint),
    group("drive-grip drive-right",
      group("shift-row", button("Shift +", settings.shiftUp, true)),
      group("pedal-bank", pedal("Throttle", settings.throttle, "throttle"),
        pedal("Handbrake", settings.handbrake, "handbrake")),
      group("accessory-row", button("Exit car", "y"), button("Camera", settings.camera))));
  applyPositions();
}

window.addEventListener("deviceorientation", event => {
  if (android || !tilt || layout === "gamepad" || !Number.isFinite(event.beta) || !Number.isFinite(event.gamma)) return;
  const beta = event.beta * Math.PI / 180;
  const gamma = event.gamma * Math.PI / 180;
  const x = -Math.cos(beta) * Math.sin(gamma);
  const y = Math.sin(beta);
  if (Math.hypot(x, y) < 0.24) return;
  receiveAngle(Math.atan2(x, y) * 180 / Math.PI);
});

function receiveAngle(angle) {
  if (!tilt || layout === "gamepad" || !Number.isFinite(angle)) return;
  if (performance.now() - sensorAt > 500) {
    previousAngle = null;
    degrees = 0;
    steer = 0;
  }
  if (previousAngle !== null) {
    const delta = (angle - previousAngle + 540) % 360 - 180;
    const sensitivity = layout === "wheel" ? settings.wheelSensitivity / 100 : 1;
    const lock = settings.range / 2 / sensitivity;
    degrees = clamp(degrees + delta, -lock, lock);
  }
  previousAngle = angle;
  sensorAt = performance.now();
  const hint = byId("motionStatus");
  if (hint && hint.textContent !== "Tilt steering active")
    hint.textContent = "Tilt steering active";
}
window.driftlinkAngle = receiveAngle;

function neutralFrame() {
  return {lx: 0, ly: 0, rx: 0, ry: 0, lt: 0, rt: 0, clutch: 0, handbrake: 0,
    brake: 0, throttle: 0, layout, rtt, diagram, buttons: []};
}

function getFrame(now) {
  const frame = neutralFrame();
  if (arranging) return frame;
  const keys = new Set();
  let wheel;
  function addPedal(channel, key, power) {
    if (channel) frame[channel] = Math.max(frame[channel], power);
    if (outputMode === "wheel" && channel) return;
    if (key === "lt" || key === "rt") frame[key] = Math.max(frame[key], power);
    else if (power >= 0.2) keys.add(key);
  }
  for (const entry of touches.values()) {
    if (entry.axis) {
      frame[entry.axis + "x"] = entry.x;
      frame[entry.axis + "y"] = entry.y;
    }
    if (entry.key) keys.add(entry.key);
    if (entry.trigger) addPedal(entry.channel, entry.trigger, entry.power);
    if (entry.wheel !== undefined) wheel = entry.wheel;
  }
  for (const [key, until] of taps) {
    if (until <= now) taps.delete(key);
    else if (key.includes(":")) {
      const [channel, mapping] = key.split(":");
      addPedal(channel, mapping, 1);
    } else keys.add(key);
  }
  for (const key of keys) {
    if (key === "lt" || key === "rt") frame[key] = 1;
    else frame.buttons.push(key);
  }
  if (layout !== "gamepad") {
    const fresh = tilt && now - sensorAt < 500 && previousAngle !== null;
    const sensitivity = layout === "wheel" ? settings.wheelSensitivity / 100 : 1;
    const raw = wheel ?? (fresh ? clamp(degrees / (settings.range / 2) * sensitivity * (settings.invert ? -1 : 1), -1, 1) : 0);
    const dead = settings.dead / 100;
    const desired = Math.sign(raw) * Math.pow(Math.max(0, (Math.abs(raw) - dead) / (1 - dead)), settings.curve);
    // Adaptive smoothing: fine movements stay steady, deliberate turns respond immediately.
    // An exponential filter is independent of the actual timer cadence.
    const elapsed = clamp((now - tickAt) / 1000, 0, 0.09);
    const timeConstant = settings.speed === 1.5 ? 0.075 : settings.speed === 12 ? 0.010 : 0.022;
    const gain = 1 + Math.min(2, Math.abs(desired - steer) * 3);
    const blend = -Math.expm1(-elapsed * gain / timeConstant);
    steer += (desired - steer) * blend;
    if (Math.abs(desired - steer) < 0.0005) steer = desired;
    if (tilt && wheel === undefined && !fresh) steer = 0;
    frame.lx = steer;
    if (now - displayAt >= 16) {
      const axis = byId("steering");
      axis.style.setProperty("--steering", `${50 + steer * 50}%`);
      axis.setAttribute("aria-valuenow", String(Math.round(steer * 100)));
      const displayAngle = Math.round(steer * settings.range / 2);
      byId("angle").textContent = `${displayAngle}°`;
      if (layout === "wheel") controls.querySelector(".wheel-face").style.rotate = `${displayAngle}deg`;
      displayAt = now;
    }
    const atCenter = Math.abs(steer) < 0.04;
    if (atCenter && !centered && fresh) buzz();
    centered = atCenter;
  }
  tickAt = now;
  return frame;
}

window.driftlinkResponse = (id, status, body) => {
  const resolve = androidRequests.get(id);
  if (resolve) resolve(status, body);
};

async function post(path, data, session = "") {
  if (android) {
    const id = ++requestId;
    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        androidRequests.delete(id);
        reject(new Error("Receiver timeout"));
      }, 1900);
      androidRequests.set(id, (status, body) => {
        androidRequests.delete(id);
        clearTimeout(timeout);
        if (!status) reject(new Error("Receiver unavailable"));
        else resolve({ok: status >= 200 && status < 300, status, json: async () => JSON.parse(body)});
      });
      android.request(id, endpoint, path, JSON.stringify(data), session);
    });
  }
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
  if (connectionLabel === message) return;
  connectionLabel = message;
  networkDelay.hidden = !connected;
  if (!connected) networkDelay.textContent = "";
  statusText.textContent = message;
  statusText.classList.toggle("connected", connected);
}

async function keepAwake() {
  if (android || !token || document.hidden || (wakeLock && !wakeLock.released)) return;
  try { wakeLock = await navigator.wakeLock?.request("screen"); } catch {}
}

function release(message) {
  const session = token;
  const previousRelay = relayLink;
  relayLink = null;
  if (previousRelay) previousRelay.close();
  smartInvite = "";
  token = "";
  stopGameRumble();
  lastRumbleRevision = -1;
  rumbleSupported = false;
  generation++;
  pending = null;
  udp = false;
  sentFrames.clear();
  android?.closeInput?.();
  clearInputs();
  wakeLock?.release().catch(() => {});
  if (session && !previousRelay) void post("/release", {}, session).catch(() => {});
  status(message);
}

function suspend() {
  if (suspended) return;
  suspended = true;
  stopGameRumble();
  clearInputs();
  wakeLock?.release().catch(() => {});
  if (!token) return;
  const seq = ++sequence;
  if (relayLink) {
    relayLink.suspend(seq);
    status("Paused · will reconnect");
    return;
  }
  if (udp) {
    const frame = neutralFrame();
    delete frame.diagram;
    android.sendInput(JSON.stringify({...frame, driftlink: 22, session: token, seq}));
  }
  // Retain pairing, but set a sequence barrier so a delayed input cannot undo the pause.
  void post("/suspend", {seq}, token).catch(() => {});
  status("Paused · will reconnect");
}

function resume() {
  if (!suspended || document.hidden) return;
  suspended = false;
  retryAt = 0;
  lastUdpAck = 0;
  lastContact = performance.now();
  udpStarted = lastContact;
  if (relayLink) relayLink.open();
  if (token) {
    status("Reconnecting…");
    void keepAwake();
  }
}

function contact(transport, started) {
  if (!token || suspended) return;
  const now = performance.now();
  lastContact = now;
  rtt = Math.max(0, Math.round(now - started));
  status("Connected · " + transport, true);
  if (now - telemetryAt >= 160) {
    networkDelay.textContent = `${rtt} ms`;
    telemetryAt = now;
  }
}

window.driftlinkAck = (channelGeneration, ack, motors) => {
  if (!token || !udp || channelGeneration !== generation || suspended) return;
  const started = sentFrames.get(ack);
  if (started === undefined) return;
  lastUdpAck = performance.now();
  for (const key of sentFrames.keys()) if (key <= ack) sentFrames.delete(key);
  contact("UDP", started);
  acceptRumble(motors);
};

function currentFrame(now) {
  const frame = tuning.open ? neutralFrame() : getFrame(now);
  // Round analog values to keep frequent packets compact. Retransmit layout metadata
  // occasionally so losing a single packet cannot permanently desync the PC preview.
  for (const key of ["lx", "ly", "rx", "ry", "lt", "rt", "clutch", "handbrake", "brake", "throttle"])
    frame[key] = Math.round(frame[key] * 10000) / 10000;
  frame.seq = ++sequence;
  if (diagram !== lastDiagram || now - diagramSentAt >= 1000) {
    lastDiagram = diagram;
    diagramSentAt = now;
  } else {
    delete frame.diagram;
  }
  return frame;
}

function recordSent(frame, now) {
  sentFrames.set(frame.seq, now);
  while (sentFrames.size > 160) sentFrames.delete(sentFrames.keys().next().value);
}

function activateRelay(invitation) {
  // The browser controller must run on its relay's trusted HTTPS origin.
  // The native controller uses its own packaged secure origin instead.
  if (!android) {
    try {
      const url = new URL(invitation.trim());
      if (url.protocol !== "https:" && !(url.protocol === "http:" && ["127.0.0.1","localhost"].includes(url.hostname)))
        throw new Error("Use an HTTPS invitation.");
      if (url.origin !== location.origin) {
        const parts = new URLSearchParams(url.hash.slice(1));
        if (url.username || url.password || url.search || url.pathname !== "/" ||
            !/^[A-Za-z0-9_-]{22}$/.test(parts.get("room") || "") ||
            !/^[A-Za-z0-9_-]{43}$/.test(parts.get("key") || "")) throw new Error("Invalid invitation.");
        release("Opening relay controller…");
        location.href = url.href;
        return true;
      }
    } catch(error) {
      byId("pairError").textContent = error.message;
      return false;
    }
  }
  release("Connecting via relay…");
  let link;
  try {
    link = new DriftlinkRelay(invitation, {
      state(message) {
        if (relayLink !== link) return;
        token = "";
        sentFrames.clear();
        stopGameRumble();
        status(message);
        if (setup.open) byId("pairError").textContent = message;
      },
      welcome(message) {
        if (relayLink !== link) return;
        clearInputs();
        suspended = document.hidden;
        token = message.session;
        sequence = 0;
        generation++;
        lastRumbleRevision = -1;
        rumbleValues = [0,0,0];
        rumbleSupported = Boolean(message.rumble_available);
        outputMode = message.output || "xbox";
        lastDiagram = null;
        lastContact = performance.now();
        sentFrames.clear();
        if (setup.open) setup.close();
        status("Connected · Relay",true);
        android?.setImmersive?.(true);
        if (outputMode === "wheel" && layout === "gamepad") render("drive");
        void keepAwake();
      },
      ack(message) {
        if (relayLink !== link || token !== message.session || suspended) return;
        const started = sentFrames.get(message.seq);
        if (started === undefined) return;
        for (const seq of sentFrames.keys()) if (seq <= message.seq) sentFrames.delete(seq);
        contact("Relay",started);
        acceptRumble(message.rumble);
      },
      failure(message) {
        if (relayLink !== link) return;
        release("Relay disconnected");
        if (!setup.open) setup.showModal();
        byId("pairError").textContent = message;
      }
    });
    relayLink = link;
    link.open();
    byId("pairError").textContent = "Waiting for the PC to authenticate…";
    return true;
  } catch(error) {
    byId("pairError").textContent = error.message || "Invalid invitation.";
    if (!setup.open) setup.showModal();
    return false;
  }
}

async function pumpInput() {
  if (document.hidden || suspended || setup.open) return;
  const now = performance.now();
  if (!token) {
    if (!tuning.open && now - displayAt >= 16) getFrame(now);
    return;
  }
  const session = token;
  const activeGeneration = generation;
  const frame = currentFrame(now);
  if (relayLink) {
    recordSent(frame,now);
    relayLink.offer(frame);
    if (now - lastContact > 450) {
      status("Reconnecting via relay…");
      stopGameRumble();
    }
    if (now - lastContact > 2200) relayLink.reconnect();
    return;
  }
  if (smartInvite && now - lastContact > 1800) {
    const invitation = smartInvite;
    activateRelay(invitation);
    return;
  }
  if (udp) {
    const packet = JSON.stringify({...frame, driftlink: 22, session});
    const offered = android.sendInput(packet);
    if (offered) {
      recordSent(frame,now);
      if (now - (lastUdpAck || udpStarted) < 350) return;
    }
  }
  // HTTP is retained as a fallback, including browsers and HTTPS connections.
  // Never queue old input frames behind a stalled HTTP request.
  if (now - lastContact > 450) {
    status("Reconnecting…");
    if (!rumbleIndicator.hidden) stopGameRumble();
  }
  if (pending || now < retryAt) return;
  pending = {generation: activeGeneration};
  const inFlight = pending;
  try {
    const response = await post("/input", frame, session);
    if (session !== token || activeGeneration !== generation || suspended) return;
    if (response.status === 401) {
      // A recent UDP acknowledgement means a newer session is still working.
      if (!lastUdpAck || performance.now() - lastUdpAck > 350) release("Session expired · Connect again");
    } else if (response.ok) {
      if (!lastUdpAck || performance.now() - lastUdpAck >= 350) {
        contact("HTTP", now);
        // In fallback mode, HTTP replies carry exactly the same rumble feedback.
        const payload = await response.json();
        if (session === token && activeGeneration === generation && !suspended)
          acceptRumble(payload.rumble);
      }
    } else {
      retryAt = performance.now() + 100;
    }
  } catch {
    if (session === token && activeGeneration === generation) retryAt = performance.now() + 100;
  } finally {
    if (pending === inFlight) pending = null;
  }
}

setInterval(() => { void pumpInput(); }, android ? 8 : 16);

byId("pairing").onsubmit = async event => {
  event.preventDefault();
  const pin = byId("pin");
  const submit = event.submitter;
  submit.disabled = true;
  byId("pairError").textContent = "";
  const mode = byId("connectionMode").value;
  const invitation = byId("relayInvite").value.trim();
  if (mode === "relay" || (mode === "smart" && invitation && !pin.value)) {
    activateRelay(invitation);
    submit.disabled = false;
    return;
  }
  try {
    if (android) {
      const raw = byId("pcAddress").value.trim();
      const parsed = new URL(raw.includes("://") ? raw : "http://" + raw);
      if (!/^\d+\.\d+\.\d+\.\d+$/.test(parsed.hostname) || parsed.pathname !== "/" ||
          parsed.username || parsed.password || parsed.search || parsed.hash ||
          !["http:", "https:"].includes(parsed.protocol)) throw new Error("Use the PC's local IPv4 address.");
      endpoint = parsed.protocol + "//" + parsed.hostname + ":" + (parsed.port || "8765");
      const isVpnAddress = /^100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\./.test(parsed.hostname);
      android.setVpnMode?.(mode === "vpn" || (mode === "smart" && isVpnAddress));
    }
    const response = await post("/pair", {pin: pin.value, name: android ? "Android" : "Browser"});
    if (!response.ok) {
      byId("pairError").textContent = response.status === 429 ? "Wait a moment and try again." : "Check the code on your PC.";
      return;
    }
    const paired = await response.json();
    token = paired.token;
    smartInvite = mode === "smart" ? invitation : "";
    lastRumbleRevision = -1;
    rumbleValues = [0, 0, 0];
    rumbleSupported = Boolean(paired.rumble_available);
    generation++;
    sequence = 0;
    pending = null;
    suspended = false;
    retryAt = 0;
    sentFrames.clear();
    lastUdpAck = 0;
    lastContact = performance.now();
    udpStarted = lastContact;
    lastDiagram = null;
    udp = Boolean(android?.openInput && paired.udp_port &&
      android.openInput(endpoint, paired.udp_port, generation));
    outputMode = paired.output || "xbox";
    if (android) {
      try { localStorage.setItem("driftlink-pc", endpoint); } catch {}
    }
    pin.value = "";
    setup.close();
    status("Connected", true);
    android?.setImmersive?.(true);
    if (outputMode === "wheel" && layout === "gamepad") render("drive");
    void keepAwake();
  } catch {
    if (mode === "smart" && invitation) activateRelay(invitation);
    else byId("pairError").textContent = "PC unavailable. Check your Wi-Fi or choose VPN / Internet relay.";
  } finally {
    submit.disabled = false;
  }
};

byId("preview").onclick = () => {
  if (relayLink) release("Preview mode");
  setup.close();
  status("Preview mode");
  android?.setImmersive?.(true);
};
function setArranging(active) {
  arranging = active;
  byId("arrange").setAttribute("aria-pressed", String(arranging));
  byId("arrange").textContent = arranging ? "Done arranging" : "Arrange";
  byId("arrangeTools").hidden = !arranging;
}

function selectLayout(next) {
  setArranging(false);
  render(next);
}

byId("gamepad").onclick = () => selectLayout("gamepad");
byId("drive").onclick = () => selectLayout("drive");
byId("wheel").onclick = () => selectLayout("wheel");
const arrangeButton = byId("arrange");
function toggleArrange() {
  setArranging(!arranging);
  render(layout);
}
// A touch following a captured drag can have its synthesized click suppressed.
arrangeButton.addEventListener("pointerup", event => {
  if (event.pointerType === "touch") toggleArrange();
});
arrangeButton.onclick = event => {
  if (event.pointerType !== "touch") toggleArrange();
};
byId("controlLock").onclick = () => {
  locked = !locked;
  const button = byId("controlLock");
  button.setAttribute("aria-pressed", String(locked));
  button.textContent = locked ? "Unlock layout" : "Lock layout";
  button.setAttribute("aria-label", button.textContent);
  if (arranging) byId("arrange").click();
  for (const id of ["arrange", "gamepad", "drive", "wheel", "connect", "settings"]) byId(id).disabled = locked;
};
byId("resetLayout").onclick = () => {
  delete positions[layout];
  try { localStorage.setItem("driftlink-layouts-v21", JSON.stringify(positions)); } catch {}
  render(layout);
};
window.addEventListener("resize", () => {
  if (!arranging && !touches.size) applyPositions();
});
byId("settings").onclick = () => { clearInputs(); showSettings(); tuning.showModal(); };
byId("disconnect").onclick = () => { release("Ready to pair"); tuning.close(); setup.showModal(); };
byId("fullscreen").onclick = async event => {
  if (android) { android.immersive(); return; }
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { event.target.textContent = "Fullscreen unavailable"; }
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden) suspend();
  else resume();
});
window.addEventListener("pagehide", suspend);
window.driftlinkPause = suspend;
window.driftlinkResume = resume;
function updateConnectionMode() {
  const mode = byId("connectionMode").value;
  const useRelay = mode === "relay";
  byId("nativeConnect").hidden = !android || useRelay;
  byId("pinFields").hidden = useRelay;
  byId("pin").required = mode !== "relay" && mode !== "smart";
  byId("pin").disabled = useRelay;
  byId("relayFields").hidden = !(useRelay || mode === "smart");
  byId("discover").hidden = mode === "vpn";
  byId("connectionHelp").textContent = useRelay
    ? "Paste the invitation copied from the PC connection options."
    : mode === "vpn" ? "Connect both devices to your trusted private VPN. Enter the PC's 100.x address."
    : mode === "smart" ? "Try the local or VPN address first. Add an invitation for automatic relay recovery."
    : "Use the pairing code and local Wi-Fi, hotspot or USB address shown on your PC.";
}

byId("connectionMode").onchange = updateConnectionMode;
function loadInvitationFromHash() {
  const fragment = new URLSearchParams(location.hash.slice(1));
  if (!fragment.has("room") || !fragment.has("key")) return;
  byId("relayInvite").value = location.href;
  byId("connectionMode").value = "relay";
  if (!android) history.replaceState(null,"",location.pathname);
  updateConnectionMode();
  if (!setup.open && token) {
    release("Ready to pair");
    setup.showModal();
  }
}
loadInvitationFromHash();
window.addEventListener("hashchange",loadInvitationFromHash);
updateConnectionMode();
if (!android) {
  for (const option of byId("connectionMode").options) {
    if (["vpn","smart"].includes(option.value)) option.hidden = true;
  }
  // Browser controllers can re-open pairing rather than forcing a reload.
  connect.hidden = false;
  connect.onclick = () => { release("Ready to pair"); setup.showModal(); };
}

if (android) {
  updateConnectionMode();
  connect.hidden = false;
  pinScreen.hidden = false;
  pinScreen.onclick = () => android.screenPin();
  try { byId("pcAddress").value = localStorage.getItem("driftlink-pc") || ""; } catch {}
  connect.onclick = () => { release("Ready to pair"); setup.showModal(); };
  let scanId = 0;
  byId("discover").onclick = () => {
    byId("discoveryStatus").textContent = "Searching your local network…";
    byId("discover").disabled = true;
    android.discover(++scanId);
  };
  window.driftlinkDiscovery = (id, results) => {
    if (id !== scanId) return;
    byId("discover").disabled = false;
    const items = results.map(pc => {
      const choice = element("button", pc.name);
      choice.onclick = () => { byId("pcAddress").value = pc.address; byId("pin").focus(); };
      return choice;
    });
    byId("pcList").replaceChildren(...items);
    byId("discoveryStatus").textContent = items.length ? "Choose your PC, then enter its pairing code."
      : "No PC found. Enter the address shown in the Windows app.";
    if (results.length === 1) byId("pcAddress").value = results[0].address;
  };
}
window.addEventListener("orientationchange", clearInputs);
controls.addEventListener("contextmenu", event => event.preventDefault());

function saveProfiles() {
  try {
    localStorage.setItem("driftlink-profiles", JSON.stringify({selected: selectedProfile, profiles}));
  } catch {}
}

function profileLabel(key) {
  const names = {street: "Street", sim: "Simulator", custom: "Custom"};
  return Object.hasOwn(names, key) ? names[key] : key;
}

function selectedProfileLabel() {
  return profileLabel(selectedProfile);
}

function showSettings() {
  const profileField = byId("profile");
  profileField.replaceChildren(...Object.keys(profiles).map(key =>
    new Option(profileLabel(key), key)));
  byId("deleteProfile").disabled = builtIn.has(selectedProfile);
  byId("profile").value = selectedProfile;
  for (const [key, initial] of Object.entries(defaults)) {
    const field = byId(key);
    if (typeof initial === "boolean") field.checked = settings[key];
    else field.value = settings[key];
  }
  byId("rangeValue").value = `${settings.range}°`;
  byId("rumbleValue").value = `${settings.rumblePower}%`;
  byId("rumbleFrequencyValue").value = `${settings.rumbleFrequency} Hz`;
  byId("wheelSensitivityValue").value = `${settings.wheelSensitivity}%`;
  byId("vibrationInfo").textContent = android?.vibrationAvailable?.() === false
    ? "Your device does not have a vibrator."
    : !android?.gameRumble ? "Game vibration is available in the installed Android app."
    : token && rumbleSupported ? "Game vibration ready."
    : "Game vibration requires Xbox output. Test the phone here.";
  if (!settings.gameVibration || !settings.rumblePower) stopGameRumble();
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
    byId("rumbleValue").value = `${settings.rumblePower}%`;
    byId("rumbleFrequencyValue").value = `${settings.rumbleFrequency} Hz`;
    byId("wheelSensitivityValue").value = `${settings.wheelSensitivity}%`;
    if (key === "gameVibration" || key === "rumblePower" || key === "rumbleFrequency") {
      if (!settings.gameVibration || !settings.rumblePower) stopGameRumble();
      else if (token && performance.now() - lastContact < 250) acceptRumble(rumbleValues);
    }
    saveProfiles();
  });
}
byId("testVibration").onclick = () => {
  if (settings.rumblePower <= 0) {
    byId("vibrationInfo").textContent = "Increase vibration strength to test.";
    return;
  }
  if (android?.testVibration) android.testVibration(settings.rumblePower, settings.rumbleFrequency);
  else navigator.vibrate?.([90, 45, 150]);
};
byId("profile").onchange = event => {
  selectedProfile = event.target.value;
  settings = profiles[selectedProfile];
  showSettings();
  saveProfiles();
};
byId("createProfile").onclick = () => {
  const field = byId("profileName");
  const name = field.value.trim();
  if (!name || Object.hasOwn(profiles, name) || name.length > 28 || Object.keys(profiles).length >= 30) {
    byId("profileMessage").textContent = "Choose a new profile name (up to 30 profiles).";
    return;
  }
  selectedProfile = name;
  settings = profiles[name] = {...settings};
  field.value = "";
  showSettings();
  saveProfiles();
  byId("profileMessage").textContent = "Profile saved.";
};
byId("deleteProfile").onclick = () => {
  if (builtIn.has(selectedProfile)) return;
  delete profiles[selectedProfile];
  selectedProfile = "street";
  settings = profiles.street;
  showSettings();
  saveProfiles();
};
byId("exportProfile").onclick = () => {
  const content = JSON.stringify({app: "Driftlink", version: 1, settings}, null, 2);
  const filename = "driftlink-" + selectedProfile.replace(/[^a-z0-9_-]/gi, "-") + ".json";
  if (android) { android.saveProfile(filename, content); return; }
  const blob = new Blob([content],
    {type: "application/json"});
  const url = URL.createObjectURL(blob);
  const link = element("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};
byId("importProfile").onclick = () => android ? android.openProfile() : byId("profileFile").click();
window.driftlinkProfileError = () => { byId("profileMessage").textContent = "Could not open the profile file."; };
window.driftlinkProfile = text => {
  try {
    const data = JSON.parse(text);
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
  }
};
byId("profileFile").onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 16384) throw new Error();
    window.driftlinkProfile(await file.text());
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
