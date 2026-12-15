"use strict";

function relayBase64(bytes) {
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function relayDecode(text) {
  if (typeof text !== "string" || !/^[A-Za-z0-9_-]+$/.test(text)) throw new Error("Invalid invitation");
  const standard = text.replace(/-/g, "+").replace(/_/g, "/");
  return Uint8Array.from(atob(standard + "=".repeat((4-standard.length%4)%4)), c => c.charCodeAt(0));
}

class DriftlinkRelay {
  constructor(invitation, callbacks) {
    const url = new URL(invitation.trim());
    if (url.username || url.password || url.search || url.pathname !== "/" ||
        (url.protocol !== "https:" && !(url.protocol === "http:" && ["127.0.0.1","localhost"].includes(url.hostname)))) {
      throw new Error("Use a trusted HTTPS relay invitation.");
    }
    const fragment = new URLSearchParams(url.hash.slice(1));
    this.room = fragment.get("room");
    const key = fragment.get("key");
    if (!this.room || !/^[A-Za-z0-9_-]{22}$/.test(this.room) || !key || relayDecode(key).length !== 32)
      throw new Error("The invitation is invalid or incomplete.");
    if (!window.crypto?.subtle) throw new Error("An encrypted relay needs a secure browser context.");
    this.keyPromise = crypto.subtle.importKey("raw", relayDecode(key), "AES-GCM", false, ["encrypt","decrypt"]);
    this.endpoint = (url.protocol === "https:" ? "wss:" : "ws:") + "//" + url.host +
      "/relay?room=" + this.room + "&role=phone";
    this.callbacks = callbacks;
    this.closed = false;
    this.ws = null;
    this.backoff = 350;
    this.reads = 0;
    this.pending = null;
    this.sending = false;
    this.phoneChallenge = "";
    this.seenChallenges = new Set();
    this.session = "";
    this.timer = null;
  }

  async encrypt(message) {
    const key = await this.keyPromise;
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const aad = new TextEncoder().encode(this.room + "|phone");
    const encrypted = new Uint8Array(await crypto.subtle.encrypt({
      name:"AES-GCM", iv, additionalData:aad
    },key,new TextEncoder().encode(JSON.stringify(message))));
    const packet = new Uint8Array(iv.length + encrypted.length);
    packet.set(iv);
    packet.set(encrypted,iv.length);
    return relayBase64(packet);
  }

  async decrypt(packet) {
    const bytes = relayDecode(packet);
    if (bytes.length < 28 || bytes.length > 8192) throw new Error("Invalid message");
    const key = await this.keyPromise;
    const plain = await crypto.subtle.decrypt({
      name:"AES-GCM", iv:bytes.slice(0,12), additionalData:new TextEncoder().encode(this.room + "|host")
    },key,bytes.slice(12));
    return JSON.parse(new TextDecoder().decode(plain));
  }

  open() {
    if (this.closed || this.ws?.readyState === WebSocket.OPEN || this.ws?.readyState === WebSocket.CONNECTING) return;
    clearTimeout(this.timer);
    this.callbacks.state("Connecting via relay…");
    let socket;
    try { socket = new WebSocket(this.endpoint); }
    catch (error) { this.closed = true; this.callbacks.failure(error.message); return; }
    this.ws = socket;
    const openingTimer = setTimeout(() => {
      if (socket.readyState === WebSocket.CONNECTING) socket.close();
    }, 6000);
    socket.onopen = () => {
      clearTimeout(openingTimer);
      this.callbacks.state("Waiting for PC…");
    };
    let queue = Promise.resolve();
    socket.onmessage = event => {
      if (this.closed || this.ws !== socket || typeof event.data !== "string") return;
      if (++this.reads > 32) { socket.close(); return; }
      queue = queue.then(async () => {
        try {
          if (!this.closed && this.ws === socket) await this.receive(socket,event.data);
        } catch {}
        finally { this.reads = Math.max(0,this.reads-1); }
      });
    };
    socket.onerror = () => socket.close();
    socket.onclose = () => {
      clearTimeout(openingTimer);
      if (this.closed || this.ws !== socket) return;
      this.ws = null;
      this.session = "";
      this.phoneChallenge = "";
      this.pending = null;
      this.reads = 0;
      this.callbacks.state("Reconnecting via relay…");
      const delay = this.backoff;
      this.backoff = Math.min(4000,this.backoff*1.5);
      this.timer = setTimeout(() => this.open(),delay);
    };
  }

  async receive(socket, packet) {
    if (packet.startsWith("{")) {
      const event = JSON.parse(packet).event;
      if (event === "peer-left") {
        this.session = "";
        this.phoneChallenge = "";
        this.pending = null;
        this.callbacks.state("Waiting for PC…");
      }
      return;
    }
    const message = await this.decrypt(packet);
    if (this.ws !== socket || this.closed) return;
    if (message.type === "challenge") {
      if (typeof message.challenge !== "string" || message.challenge.length !== 32 || this.seenChallenges.has(message.challenge)) return;
      if (this.seenChallenges.size >= 256) { this.callbacks.failure("Too many reconnects. Use a fresh invitation."); this.close(); return; }
      this.seenChallenges.add(message.challenge);
      this.session = "";
      this.phoneChallenge = relayBase64(crypto.getRandomValues(new Uint8Array(16)));
      this.callbacks.state("Authenticating…");
      await this.transmit(socket,{type:"hello",challenge:message.challenge,phoneChallenge:this.phoneChallenge,
                                  name:window.DriftlinkAndroid ? "Android relay" : "Browser relay"});
    } else if(message.type === "welcome" && !this.session && this.phoneChallenge && message.phoneChallenge === this.phoneChallenge &&
               typeof message.session === "string" && /^[A-Za-z0-9_-]{43}$/.test(message.session)) {
      this.session = message.session;
      this.phoneChallenge = "";
      this.backoff = 350;
      this.callbacks.welcome(message);
    } else if(message.type === "ack" && message.session === this.session) {
      this.callbacks.ack(message);
    } else if(message.type === "expired" && message.session === this.session) {
      this.callbacks.failure("This session ended. Connect again with an invitation.");
      this.close();
    }
  }

  async transmit(socket, message) {
    const packet = await this.encrypt(message);
    if (!this.closed && this.ws === socket && socket.readyState === WebSocket.OPEN) {
      socket.send(packet);
    }
  }

  offer(frame) {
    if (!this.session || this.closed || this.ws?.readyState !== WebSocket.OPEN) return;
    this.pending = {type:"input", session:this.session, frame};
    if (!this.sending) void this.drain();
  }

  async drain() {
    this.sending = true;
    try {
      while (this.pending && !this.closed) {
        const message = this.pending;
        this.pending = null;
        const socket = this.ws;
        if (!socket || socket.readyState !== WebSocket.OPEN) break;
        // Never queue a long train of stale controls into a saturated TCP link.
        if (socket.bufferedAmount > 16384) {
          if (socket.bufferedAmount > 65536) socket.close();
          break;
        }
        await this.transmit(socket,message);
      }
    } catch { this.ws?.close(); }
    finally {
      this.sending = false;
      if (this.pending && !this.closed) void this.drain();
    }
  }

  suspend(seq) {
    const socket = this.ws;
    this.pending = null;
    if (this.session && socket?.readyState === WebSocket.OPEN)
      void this.transmit(socket,{type:"suspend",session:this.session,frame:{seq}}).catch(()=>{});
  }

  reconnect() {
    if (this.ws && this.ws.readyState < WebSocket.CLOSING) this.ws.close();
    else this.open();
  }

  close() {
    this.closed = true;
    this.pending = null;
    this.session = "";
    clearTimeout(this.timer);
    this.ws?.close();
    this.ws = null;
  }
}
