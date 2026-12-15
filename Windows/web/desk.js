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
const rumbleButton = document.getElementById("testRumble");
const testStatus = document.getElementById("testStatus");
const motorMeters = [
  [document.getElementById("deepMotor"), document.getElementById("deepValue")],
  [document.getElementById("lightMotor"), document.getElementById("lightValue")]
];
rumbleButton.onclick = async () => {
  rumbleButton.disabled = true;
  testStatus.textContent = "Sending…";
  try {
    const response = await fetch("/rumble-test", {method:"POST", headers:{"Content-Type":"application/json"}, body:"{}"});
    if (!response.ok) throw new Error();
    testStatus.textContent = "Test sent to phone.";
  } catch {
    testStatus.textContent = "Connect the phone and try again.";
  }
};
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
const vpnAddress = document.getElementById("vpnAddress");
const copyVPN = document.getElementById("copyVPN");
const relayStatus = document.getElementById("relayStatus");
const relayDetails = document.getElementById("relayDetails");
const relayInvitation = document.getElementById("relayInvitation");
const relayQR = document.getElementById("relayQR");
const copyRelay = document.getElementById("copyRelay");
let vpnLink = "";
let currentInvite = "";
async function copyText(button, value) {
  try {
    await navigator.clipboard.writeText(value);
    const before = button.textContent;
    button.textContent = "Copied";
    setTimeout(() => { button.textContent = before; }, 1000);
  } catch {
    if (button === copyRelay) relayInvitation.select();
    else vpnAddress.textContent = vpnLink;
  }
}
copyVPN.onclick = () => void copyText(copyVPN, vpnLink);
copyRelay.onclick = () => void copyText(copyRelay, relayInvitation.value);
relayQR.onerror = () => { relayQR.hidden = true; };
function showConnectionOptions(data) {
  const vpn = data.tailscale_ip || "";
  vpnLink = data.urls.find(url => {
    try { return vpn && new URL(url).hostname === vpn; } catch { return false; }
  }) || "";
  vpnAddress.textContent = vpnLink || "Start Tailscale on both devices, then restart the receiver.";
  copyVPN.hidden = !vpnLink;
  relayStatus.textContent = data.relay_status || "Off";
  const invite = data.relay_invite || "";
  relayDetails.hidden = !invite;
  if (currentInvite !== invite) {
    currentInvite = invite;
    relayInvitation.value = invite;
    if (invite) {
      relayQR.hidden = false;
      relayQR.src = "/qr/relay";
    } else relayQR.removeAttribute("src");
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
    showConnectionOptions(data);
    rumbleButton.disabled = !data.paired;
    motorMeters.forEach(([meter, value], i) => {
      const motor = data.rumble?.[i] || 0;
      meter.value = motor;
      value.textContent = Math.round(motor*100/255)+"%";
    });
    if (!data.paired) testStatus.textContent = "Connect a phone to test vibration.";
    else if (testStatus.textContent === "Connect a phone to test vibration.")
      testStatus.textContent = data.rumble_available ? "Xbox game vibration ready." : "Phone vibration test available.";
    indicators.forEach(({meter, value}, index) => {
      meter.value = data.frame[index];
      value.textContent = data.frame[index].toFixed(2);
    });
    const pressed = Object.entries(bits).filter(([, bit]) => data.frame[6] & bit).map(([name]) => name);
    buttons.textContent = pressed.length ? `Pressed: ${pressed.join(", ")}` : "No buttons pressed";
  } catch {
    statusNode.textContent = "PC companion offline";
    statusNode.classList.remove("connected");
    rumbleButton.disabled = true;
    code.textContent = "—";
    showConnectionOptions({urls:[]});
  } finally {
    setTimeout(refresh, 120);
  }
}
void refresh();
