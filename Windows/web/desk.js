"use strict";
const statusNode = document.getElementById("status");
const connections = document.getElementById("connections");
const code = document.getElementById("code");
const axes = document.getElementById("axes");
const buttons = document.getElementById("buttons");
const axisNames = ["Left X", "Left Y", "Right X", "Right Y", "Brake / LT", "Throttle / RT"];
const bits = {Up: 1, Down: 2, Left: 4, Right: 8, Menu: 16, View: 32, L3: 64, R3: 128,
  LB: 256, RB: 512, A: 4096, B: 8192, X: 16384, Y: 32768};
const indicators = axisNames.map((name, index) => {
  const row = document.createElement("p");
  const label = document.createElement("label");
  const meter = document.createElement("meter");
  meter.id = `axis-${index}`;
  label.htmlFor = meter.id;
  label.textContent = name;
  meter.min = index < 4 ? -1 : 0;
  meter.max = 1;
  const value = document.createElement("output");
  row.append(label, meter, value);
  axes.append(row);
  return {meter, value};
});
let previous = "";
function showLinks(urls) {
  connections.replaceChildren();
  for (const [index, url] of urls.entries()) {
    const card = document.createElement("div");
    const image = document.createElement("img");
    image.alt = "Scan to open the phone controller";
    image.onerror = () => image.remove();
    image.src = `/qr/${index}`;
    const link = document.createElement("a");
    link.href = url;
    link.textContent = url;
    card.append(image, link);
    connections.append(card);
  }
}
async function refresh() {
  try {
    const reply = await fetch("/status", {signal: AbortSignal.timeout(1500)});
    if (!reply.ok) throw new Error();
    const data = await reply.json();
    const links = JSON.stringify(data.urls);
    if (previous !== links) {
      showLinks(data.urls);
      previous = links;
    }
    statusNode.textContent = `${data.demo ? "Preview" : (data.output === "wheel" ? "vJoy output" : "Xbox output")} · ${data.paired ? "Phone connected" : "Waiting for phone"}`;
    statusNode.classList.toggle("connected", data.paired);
    code.textContent = data.pin;
    indicators.forEach(({meter, value}, index) => {
      meter.value = data.frame[index];
      value.textContent = data.frame[index].toFixed(2);
    });
    const pressed = Object.entries(bits).filter(([, bit]) => data.frame[6] & bit).map(([name]) => name);
    buttons.textContent = pressed.length ? `Pressed: ${pressed.join(", ")}` : "No buttons pressed";
  } catch {
    statusNode.textContent = "PC companion offline";
    statusNode.classList.remove("connected");
  } finally {
    setTimeout(refresh, 120);
  }
}
void refresh();
