"""The control panel page (served by panel.py). Self-contained: no external files."""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CX300 panel</title>
<style>
:root {
  color-scheme: dark;
  --bg: #16191e;
  --surface: #1e2228;
  --raised: #272c33;
  --hover: #30363e;
  --line: #333941;
  --text: #e3e6ea;
  --muted: #8f98a2;
  --accent: #e9a645;          /* the presence light's amber */
  --accent-ink: #21170a;
  --lcd: #c3ceb5; --lcd-ink: #2b3527;
  --green: #4cc65b; --red: #f0503f; --orange: #f39a33; --yellow: #f4cd3c; --lime: #b2dc45;
  font-family: "Inter", "Noto Sans", "Cantarell", "DejaVu Sans", system-ui, sans-serif;
  font-size: 13.5px; line-height: 1.4; color: var(--text);
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); }
main { max-width: 1520px; margin: 0 auto; padding: 12px 14px 14px; min-height: 100vh;
  display: flex; flex-direction: column; }
h2, h3 { margin: 0; font-weight: 650; }
button, input, select { font: inherit; color: inherit; }
button {
  height: 28px; padding: 0 11px; border-radius: 6px; border: 1px solid var(--line);
  background: var(--raised); cursor: pointer; white-space: nowrap;
}
button:hover { background: var(--hover); }
button:disabled { opacity: .45; cursor: default; }
button.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); font-weight: 600; }
button.primary:hover { background: #f2b65e; }
input[type=text], select {
  height: 28px; padding: 0 8px; border-radius: 6px; border: 1px solid var(--line);
  background: var(--bg); width: 100%; min-width: 0;
}
input[type=text]::placeholder { color: #5f6770; }
input.cmd { font-family: "DejaVu Sans Mono", "Noto Sans Mono", monospace; font-size: 12.5px; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
.hint { color: var(--muted); font-size: 12px; margin: 0; }
.hint:empty { display: none; }
.saved { color: var(--muted); font-size: 12px; }

.banner { margin: 0 0 10px; padding: 8px 12px; border-radius: 8px; background: #3a201d;
  border: 1px solid #5e2c26; color: #ffb9ad; display: none; }
.banner.show { display: block; }

/* ---- status strip ---- */
.strip {
  display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
  background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 10px 12px;
}
.lcd {
  position: relative; width: 250px; flex: none; padding: 5px 12px; border-radius: 5px; overflow: hidden;
  background: var(--lcd); color: var(--lcd-ink); font: 16px/1.45 "DejaVu Sans", "Noto Sans", sans-serif;
  box-shadow: inset 0 1px 4px rgba(0,0,0,.35), 0 0 26px -8px rgba(195,206,181,.6);
}
.lcd::after {   /* pixel grid */
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background-image: linear-gradient(rgba(195,206,181,.3) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(195,206,181,.3) 1px, transparent 1px);
  background-size: 3px 3px;
}
.lcd div { white-space: pre; min-height: 1.45em; overflow: hidden; }
.lcd.off { background: #2a2f29; box-shadow: inset 0 1px 4px rgba(0,0,0,.5); }
.lcd.off::after { background-image: none; }
.dome {
  width: 30px; height: 30px; flex: none; border-radius: 50%; background: #3a4048;
  box-shadow: inset 0 -3px 6px rgba(0,0,0,.35), inset 0 3px 4px rgba(255,255,255,.12);
}
.dome.lit { box-shadow: inset 0 -3px 6px rgba(0,0,0,.25), inset 0 3px 4px rgba(255,255,255,.3), 0 0 16px var(--glow, transparent); }
.state { font-size: 15px; font-weight: 650; min-width: 150px; }
.lamps { display: flex; gap: 14px; }
.lamp { display: flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--muted); }
.lamp i { width: 8px; height: 8px; border-radius: 50%; background: #3d434b; }
.lamp.on { color: var(--text); }
.lamp.on i { background: var(--c); box-shadow: 0 0 7px var(--c); }
.vol { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: var(--muted); }
.meter { width: 90px; height: 4px; background: #373d45; border-radius: 2px; overflow: hidden; }
.meter b { display: block; height: 100%; width: 0; background: var(--text); transition: width .25s; }
.quick { margin-left: auto; display: flex; gap: 6px; }

/* ---- panels ---- */
.grid {
  flex: 1; display: grid; gap: 12px; margin-top: 12px;
  grid-template-columns: minmax(490px, 1.3fr) minmax(360px, 1fr) minmax(280px, .85fr);
  grid-template-rows: auto minmax(160px, 1fr);
  grid-template-areas: "keys set live" "log log live";
}
.keys-panel { grid-area: keys; } .set-panel { grid-area: set; }
.live-panel { grid-area: live; } .log-panel { grid-area: log; }
.panel { background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
  display: flex; flex-direction: column; min-width: 0; }
.panel > header { display: flex; align-items: center; gap: 10px; padding: 8px 10px 8px 12px;
  border-bottom: 1px solid var(--line); min-height: 45px; }
.panel > header h2 { font-size: 13.5px; }
.panel > header .end { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.body { padding: 12px; }
[hidden] { display: none !important; }

.tabs { display: flex; gap: 2px; padding: 2px; border-radius: 8px; background: var(--bg); }
.tabs button { height: 25px; padding: 0 10px; border: 0; border-radius: 6px; background: transparent; color: var(--muted); }
.tabs button:hover { color: var(--text); background: transparent; }
.tabs button[aria-selected=true] { background: var(--raised); color: var(--text); }

/* keys */
.mapper { display: grid; grid-template-columns: 216px 1fr; gap: 16px; align-items: start; }
.pad { display: grid; gap: 8px; }
.keys, .fkeys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; }
.key { position: relative; height: 32px; padding: 0 3px; border-radius: 7px; font-size: 11.5px;
  box-shadow: 0 1px 0 rgba(0,0,0,.45); }
.keys .key { height: 34px; font-size: 15px; }
.key[aria-pressed=true] { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
.key.mapped::after { content: ""; position: absolute; top: 4px; right: 5px; width: 5px; height: 5px;
  border-radius: 50%; background: var(--accent); }
.key.flash { animation: flash .9s ease-out; }
@keyframes flash { from { background: #6b5124; } }
.editor h3 { font-size: 14px; }
.erow { display: grid; grid-template-columns: 1fr auto; gap: 4px 6px; margin-top: 10px; }
.erow label { grid-column: 1 / -1; font-size: 12.5px; color: var(--muted); }
.erow label small { margin-left: 6px; color: #6c747d; font-size: 12px; }
.editor + .hint { margin-top: 14px; max-width: 60ch; }

/* settings */
.rows { display: grid; grid-template-columns: 96px 1fr; gap: 7px 10px; align-items: center; }
.rows > .lbl { color: var(--muted); font-size: 12.5px; }
.rows > .span { grid-column: 2; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.inline { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.sep { height: 1px; background: var(--line); margin: 6px 0; grid-column: 1 / -1; }
label.tog { display: flex; align-items: center; justify-content: space-between; gap: 14px; padding: 4px 0; cursor: pointer; }
input.sw { appearance: none; -webkit-appearance: none; margin: 0; flex: none; cursor: pointer;
  width: 30px; height: 17px; border-radius: 9px; background: #3b4149; position: relative; transition: background .15s; }
input.sw::after { content: ""; position: absolute; top: 2px; left: 2px; width: 13px; height: 13px;
  border-radius: 50%; background: #c3c9cf; transition: transform .15s; }
input.sw:checked { background: var(--accent); }
input.sw:checked::after { transform: translateX(13px); background: #fff; }
.swatches { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; margin-bottom: 8px; }
.swatch { height: auto; display: grid; justify-items: center; gap: 5px; padding: 7px 2px 6px;
  font-size: 11.5px; line-height: 1.2; color: var(--muted); background: transparent; border-color: transparent; white-space: normal; }
.swatch span.d { width: 22px; height: 22px; border-radius: 50%; background: #3a4048; }
.swatch[aria-pressed=true] { background: var(--raised); border-color: var(--line); color: var(--text); }
dl { display: grid; grid-template-columns: 96px 1fr; gap: 4px 10px; margin: 10px 0 0; font-size: 12.5px; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
dd .tag { margin-left: 6px; padding: 0 6px; border-radius: 4px; font-size: 11px; background: var(--raised); color: var(--muted); }
dd .tag.on { background: #4a3a1d; color: #f3c37a; }

/* live + log */
.fill { position: relative; flex: 1; min-height: 150px; padding: 0; }
.feed, pre.log { position: absolute; inset: 0; overflow: auto; margin: 0; }
.feed { list-style: none; padding: 4px 12px; }
.feed li { display: grid; grid-template-columns: 64px 1fr; padding: 5px 0; border-bottom: 1px solid #282d34; font-size: 12.5px; }
.feed li#feed-empty { display: block; color: var(--muted); border: 0; }
.feed time { color: var(--muted); font-variant-numeric: tabular-nums; }
.feed small { grid-column: 2; color: var(--muted); font-size: 11.5px; overflow-wrap: anywhere; }
pre.log { padding: 8px 12px; font: 11.5px/1.5 "DejaVu Sans Mono", "Noto Sans Mono", monospace;
  color: #b5bcc4; white-space: pre-wrap; }

@media (max-width: 1220px) {
  .grid { grid-template-columns: 1fr 1fr; grid-template-rows: auto auto 260px;
    grid-template-areas: "keys keys" "set live" "log log"; }
  .live-panel .fill { min-height: 260px; }
}
@media (max-width: 760px) {
  .grid { grid-template-columns: 1fr; grid-template-rows: none;
    grid-template-areas: "keys" "set" "live" "log"; }
  .grid > .panel .fill { min-height: 260px; }
  .mapper { grid-template-columns: 1fr; }
  .lcd { width: 100%; }
  .quick { margin-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .key.flash { animation: none; } .meter b, input.sw, input.sw::after { transition: none; }
}
</style>
</head>
<body>
<main>
  <div class="banner" id="banner" role="alert"></div>

  <section class="strip" aria-label="Phone status">
    <div class="lcd" id="lcd" aria-label="Display"><div id="l1"></div><div id="l2"></div></div>
    <div class="dome" id="dome" title="Presence light"></div>
    <div class="state" id="state">Connecting…</div>
    <div class="lamps">
      <span class="lamp" id="lamp-mute" style="--c: var(--orange)"><i></i>Mute</span>
      <span class="lamp" id="lamp-mic" style="--c: var(--green)"><i></i>Mic in use</span>
      <span class="lamp" id="lamp-msg" style="--c: var(--red)"><i></i>Message</span>
    </div>
    <div class="vol">Volume <div class="meter"><b id="vol"></b></div></div>
    <div class="quick">
      <button id="mute-btn">Mute</button>
      <button id="call-btn">Start call on speaker</button>
    </div>
  </section>

  <div class="grid">
    <section class="panel keys-panel" aria-labelledby="keys-h">
      <header>
        <h2 id="keys-h">Keys</h2>
        <div class="end"><span class="saved" id="keys-saved"></span><button class="primary" id="save-keys">Save mappings</button></div>
      </header>
      <div class="body mapper">
        <div class="pad">
          <div class="fkeys" id="fkeys"></div>
          <div class="keys" id="keypad"></div>
          <div class="fkeys" id="xkeys"></div>
        </div>
        <div>
          <div class="editor" id="editor"></div>
          <p class="hint">Pick a key, then type the command it runs, as you would in a terminal. A dot marks keys that do something.</p>
        </div>
      </div>
    </section>

    <section class="panel set-panel" aria-label="Settings">
      <header>
        <div class="tabs" role="tablist" id="settings-tabs" aria-label="Settings">
          <button role="tab" id="t-display" aria-controls="p-display">Display</button>
          <button role="tab" id="t-lights" aria-controls="p-lights">Lights</button>
          <button role="tab" id="t-audio" aria-controls="p-audio">Audio</button>
          <button role="tab" id="t-phone" aria-controls="p-phone">Phone</button>
        </div>
      </header>

      <div class="body" role="tabpanel" id="p-display" aria-labelledby="t-display">
        <div class="rows">
          <span class="lbl">Idle</span>
          <div class="pair"><input type="text" id="idle1" aria-label="Idle, top line"><input type="text" id="idle2" aria-label="Idle, bottom line"></div>
          <span class="lbl">In use</span>
          <div class="pair"><input type="text" id="act1" aria-label="In use, top line"><input type="text" id="act2" aria-label="In use, bottom line"></div>
          <p class="hint span">{device} becomes Handset, Speaker or Headset.</p>
          <div class="inline span"><button class="primary" id="save-display">Save texts</button><span class="saved" id="display-saved"></span></div>
          <div class="sep"></div>
          <span class="lbl">Show now</span>
          <div class="pair"><input type="text" id="now1" aria-label="Top line" placeholder="Top line"><input type="text" id="now2" aria-label="Bottom line" placeholder="Bottom line"></div>
          <div class="inline span"><button id="show-now">Show on phone</button><button id="restore">Back to normal</button></div>
        </div>
      </div>

      <div class="body" role="tabpanel" id="p-lights" aria-labelledby="t-lights">
        <div class="swatches" id="swatches"></div>
        <label class="tog">Red light on the 1 key <input type="checkbox" class="sw" id="msg-led"></label>
      </div>

      <div class="body" role="tabpanel" id="p-audio" aria-labelledby="t-audio">
        <label class="tog">Mute the phone while it's idle <input type="checkbox" class="sw" id="a-control"></label>
        <label class="tog">Also mute its speaker while idle <input type="checkbox" class="sw" id="a-hook"></label>
        <label class="tog">Keep the phone off the system defaults <input type="checkbox" class="sw" id="a-default"></label>
        <div class="rows" style="margin-top:8px">
          <label class="lbl" for="out-dev">System output</label><select id="out-dev"></select>
          <label class="lbl" for="in-dev">System input</label><select id="in-dev"></select>
          <p class="hint span">Where the rest of the computer plays and records.</p>
          <div class="sep"></div>
          <label class="lbl" for="route">Play on phone</label><input type="text" id="route" placeholder="Discord">
          <p class="hint span">Programs or tab titles, separated by commas. Their sound moves to the phone while it's in use and back when you hang up. For apps that ignore the device you pick, like Discord in Firefox.</p>
        </div>
        <dl id="audio-now"></dl>
      </div>

      <div class="body" role="tabpanel" id="p-phone" aria-labelledby="t-phone">
        <div class="rows">
          <label class="lbl" for="phone-sel">Phone</label><select id="phone-sel"></select>
          <label class="lbl" for="spk-sel">Phone speaker</label><select id="spk-sel"></select>
          <label class="lbl" for="mic-sel">Phone mic</label><select id="mic-sel"></select>
          <div class="inline span"><button id="reload-audio">Reconnect phone audio</button></div>
          <p class="hint span" id="card-hint"></p>
          <div class="sep"></div>
          <label class="lbl" for="lang">Language</label><select id="lang"></select>
        </div>
        <dl id="info"></dl>
      </div>
    </section>

    <section class="panel live-panel" aria-labelledby="live-h">
      <header><h2 id="live-h">Live</h2><span class="hint end">Everything the phone reports</span></header>
      <div class="fill"><ul class="feed" id="feed"><li id="feed-empty">Press a key or lift the handset.</li></ul></div>
    </section>

    <section class="panel log-panel" aria-labelledby="log-h">
      <header><h2 id="log-h">Daemon log</h2></header>
      <div class="fill"><pre class="log" id="log"></pre></div>
    </section>
  </div>
</main>

<script>
const TOKEN = location.hash.slice(1);
const $ = id => document.getElementById(id);
let S = null, loaded = false, inCall = false;

const LABELS = {
  hook_up: ["Handset lifted"], hook_down: ["Handset put down", "also when switching to speaker"],
  active_on: ["Audio starts", "handset, speaker or headset"], active_off: ["Audio stops"],
  speaker: ["Speaker turned on"], headset: ["Headset turned on"],
  mute_on: ["Mute on"], mute_off: ["Mute off"], hold: ["Hold key"], redial: ["Redial key"],
  delete: ["Delete key"], volume: ["Volume changed"],
  mic_open: ["An app opens the microphone"], mic_closed: ["No app uses the microphone"],
};
const KEYNAME = k => ({star: "*", hash: "#"}[k] || k);
function label(ev) {
  if (LABELS[ev]) return LABELS[ev];
  const m = ev.match(/^key_(.+?)(_long)?$/);
  return m ? [m[2] ? `Key ${KEYNAME(m[1])} held` : `Key ${KEYNAME(m[1])}`] : [ev];
}
const C = {g: "var(--green)", r: "var(--red)", o: "var(--orange)", y: "var(--yellow)", l: "var(--lime)", w: "#f29b38", v: "#f5c04a"};
const LED = {
  off: null, green: ["g","g"], red: ["r","r"], orange: ["o","o"], orange_red: ["o","r"],
  green_orange: ["g","o"], red_green: ["r","g"],
  fade_red_orange: ["r","o",1], fade_lime_yellow: ["l","y",1], fade_green_yellow: ["g","y",1],
  fade_orange_yellow: ["o","y",1], fade_warm: ["w","v",1],
};
function ledBg(name) {
  const s = LED[name]; if (!s) return "";
  return s[2] ? `linear-gradient(180deg, ${C[s[0]]}, ${C[s[1]]})`
              : `linear-gradient(90deg, ${C[s[0]]} 50%, ${C[s[1]]} 50%)`;
}
const pretty = n => n.replace(/_/g, " ").replace(/^fade /, "fade: ");

async function api(path, body) {
  const opt = {headers: {"X-CX300-Token": TOKEN}};
  if (body) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (r.status === 403) throw new Error("token");
  return r.json();
}
const act = body => api("/api/action", body).then(r => { if (!r.ok) banner(r.error); else banner(""); refresh(); return r; });
function banner(msg) { $("banner").textContent = msg; $("banner").classList.toggle("show", !!msg); }

const MAP = {};          // event -> command (edited here, saved with "Save mappings")
const TARGETS = {
  redial: ["Redial", ["redial"]], hold: ["Hold", ["hold"]], delete: ["Delete", ["delete"]],
  mute: ["Mute", ["mute_on", "mute_off"]], speaker: ["Speaker", ["speaker"]], headset: ["Headset", ["headset"]],
  handset: ["Handset", ["hook_up", "hook_down", "active_on", "active_off"]],
  volume: ["Volume", ["volume"]], mic: ["Microphone", ["mic_open", "mic_closed"]],
};
["1","2","3","4","5","6","7","8","9","star","0","hash"].forEach(k =>
  TARGETS["k" + k] = [KEYNAME(k), ["key_" + k, "key_" + k + "_long"]]);
const TARGET_OF = {};
Object.entries(TARGETS).forEach(([t, [, evs]]) => evs.forEach(e => TARGET_OF[e] = t));
let current = "k1";

function keyButton(t) {
  const b = document.createElement("button");
  b.className = "key"; b.dataset.target = t; b.textContent = TARGETS[t][0];
  b.onclick = () => { current = t; drawEditor(); markKeys(); };
  return b;
}
function buildKeys(events, keys) {
  Object.assign(MAP, keys);
  ["redial", "hold", "delete"].forEach(t => $("fkeys").appendChild(keyButton(t)));
  ["1","2","3","4","5","6","7","8","9","star","0","hash"].forEach(k => $("keypad").appendChild(keyButton("k" + k)));
  ["mute", "speaker", "headset", "handset", "volume", "mic"].forEach(t => $("xkeys").appendChild(keyButton(t)));
  drawEditor(); markKeys();
}
function markKeys() {
  document.querySelectorAll(".key").forEach(b => {
    const evs = TARGETS[b.dataset.target][1];
    b.classList.toggle("mapped", evs.some(e => MAP[e]));
    b.setAttribute("aria-pressed", b.dataset.target === current);
  });
}
function drawEditor() {
  const [name, evs] = TARGETS[current];
  const ed = $("editor");
  ed.innerHTML = `<h3>${esc(current.startsWith("k") ? "Key " + name : name)}</h3>`;
  evs.forEach(ev => {
    let [lbl, note] = label(ev);
    if (/^key_.+_long$/.test(ev)) [lbl, note] = ["Held for 1.5 s", "also runs the command above first"];
    else if (/^key_/.test(ev)) [lbl, note] = ["Pressed", ""];
    const row = document.createElement("div"); row.className = "erow";
    row.innerHTML = `<label for="cmd-${ev}">${esc(lbl)}${note ? `<small>${esc(note)}</small>` : ""}</label>
      <input type="text" class="cmd" id="cmd-${ev}" placeholder="Command to run">
      <button data-test="${ev}">Test</button>`;
    const inp = row.querySelector("input");
    inp.value = MAP[ev] || "";
    inp.oninput = () => { MAP[ev] = inp.value; markKeys(); $("keys-saved").textContent = "Not saved yet"; };
    ed.appendChild(row);
  });
}

function render(s) {
  S = s;
  const connected = s.connected;
  $("lcd").classList.toggle("off", !connected);
  $("l1").textContent = connected ? s.display[0] : "";
  $("l2").textContent = connected ? s.display[1] : "";
  const dome = $("dome"), bg = ledBg(s.presence);
  dome.style.background = bg || ""; dome.classList.toggle("lit", !!bg);
  dome.style.setProperty("--glow", bg ? C[LED[s.presence][0]] : "transparent");
  const where = {handset: "Handset in use", speaker: "Speaker in use", headset: "Headset in use"};
  $("state").textContent = !connected ? "Phone not connected" : (s.active ? (where[s.route] || "In use") : "Idle");
  $("lamp-mute").classList.toggle("on", s.muted);
  $("lamp-mic").classList.toggle("on", s.mic_open);
  $("lamp-msg").classList.toggle("on", s.message_led);
  $("vol").style.width = Math.round(s.volume * 100) + "%";
  inCall = s.active && s.route === "speaker";
  $("call-btn").textContent = inCall ? "End speaker call" : "Start call on speaker";
  $("call-btn").disabled = !connected || (s.active && !inCall);
  $("mute-btn").textContent = s.muted ? "Unmute" : "Mute";
  document.querySelectorAll(".swatch").forEach(b => b.setAttribute("aria-pressed", b.dataset.name === s.presence));
  $("msg-led").checked = s.message_led;
  const a = s.audio;
  $("audio-now").innerHTML = `<dt>Phone mic</dt><dd>${a.source ? (a.mic_muted ? "muted" : "live") : "not found"}</dd>
    <dt>Phone speaker</dt><dd>${a.sink ? (a.speaker_muted ? "muted" : "live") : "not found"}</dd>` +
    (a.streams || []).map(x => `<dt>${esc(x.app || "?")}</dt><dd>${esc(x.name)}<span class="tag${x.phone ? " on" : ""}">${x.phone ? "on the phone" : "on the computer"}</span></dd>`).join("");
  fillDevices($("out-dev"), a.sinks || [], a.default_sink, s.config.audio.keep_system_default);
  fillDevices($("in-dev"), a.sources || [], a.default_source, s.config.audio.keep_system_default);
  fillSelect($("phone-sel"), [["auto", "Automatic (first phone found)"],
    ...s.phones.map(p => [p.path, `${p.product || "CX300"} ${p.serial ? "#" + p.serial : ""} (${p.path})`])], s.phone_choice);
  fillSelect($("spk-sel"), [["auto", "Automatic"], ...(a.sinks || []).map(d => [d.name, d.description || d.name])], a.phone_sink);
  fillSelect($("mic-sel"), [["auto", "Automatic"], ...(a.sources || []).map(d => [d.name, d.description || d.name])], a.phone_source);
  $("card-hint").textContent = a.card ? (a.sink && a.source ? "" : "The sound card is there, but not in the sound server yet: press Reconnect phone audio.")
    : "The computer doesn't see the phone's sound card. Check the USB cable.";
  const i = s.info || {};
  const since = i.powered_on_at ? new Date(i.powered_on_at * 1000).toLocaleString() : "?";
  $("info").innerHTML = `<dt>Model</dt><dd>${i.product || "?"}</dd><dt>Serial</dt><dd>${i.serial || "?"}</dd>
    <dt>Firmware</dt><dd>${i.firmware || "?"}</dd><dt>On since</dt><dd>${since}</dd>`;
  if (!loaded) {
    loaded = true;
    buildKeys(s.events, s.config.keys);
    const d = s.config.display;
    $("idle1").value = d.idle[0] || ""; $("idle2").value = d.idle[1] || "";
    $("act1").value = d.active[0] || ""; $("act2").value = d.active[1] || "";
    $("a-control").checked = s.config.audio.control;
    $("a-hook").checked = s.config.audio.mute_sink_on_hook;
    $("a-default").checked = s.config.audio.keep_system_default;
    $("route").value = (s.audio.route_streams || []).join(", ");
    const sw = $("swatches");
    s.presence_names.forEach(n => {
      const b = document.createElement("button"); b.className = "swatch"; b.dataset.name = n;
      b.innerHTML = `<span class="d" style="background:${ledBg(n) || ""}"></span>${pretty(n)}`;
      b.onclick = () => act({action: "presence", name: n});
      sw.appendChild(b);
    });
    const sel = $("lang");
    let names = null;
    try { names = new Intl.DisplayNames(["en"], {type: "language"}); } catch (e) {}
    s.languages.map(c => [c, names ? names.of(c) : c]).sort((a, b) => a[1].localeCompare(b[1]))
      .forEach(([c, n]) => { const o = document.createElement("option"); o.value = c; o.textContent = `${n} (${c})`; sel.appendChild(o); });
    sel.value = s.language;
    render(s);
  }
}

function fillDevices(sel, devs, current, keepOff) {
  if (document.activeElement === sel) return;        // don't redraw while someone picks
  const sig = JSON.stringify([devs, current, keepOff]);
  if (sel.dataset.sig === sig) return;
  sel.dataset.sig = sig; sel.innerHTML = "";
  devs.forEach(d => {
    const o = document.createElement("option");
    o.value = d.name;
    o.textContent = (d.description || d.name) + (d.phone ? " (the phone)" : "");
    o.disabled = d.phone && keepOff;
    sel.appendChild(o);
  });
  if (!devs.some(d => d.name === current)) {
    const o = document.createElement("option"); o.value = current; o.textContent = current || "?"; sel.prepend(o);
  }
  sel.value = current;
}

function fillSelect(sel, items, current) {
  if (document.activeElement === sel) return;
  const sig = JSON.stringify([items, current]);
  if (sel.dataset.sig === sig) return;
  sel.dataset.sig = sig; sel.innerHTML = "";
  items.forEach(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; sel.appendChild(o); });
  if (!items.some(([v]) => v === current)) { const o = document.createElement("option"); o.value = o.textContent = current; sel.appendChild(o); }
  sel.value = current;
}

let pending = null;
function refresh() {
  clearTimeout(pending);
  pending = setTimeout(() => api("/api/state").then(render).catch(err), 120);
}
function err(e) {
  if (e.message === "token") banner("This page needs the key from the daemon. Open it with: cx300 panel");
  else if (e instanceof TypeError && /fetch/i.test(e.message)) banner("Can't reach cx300d. Start it with: systemctl --user start cx300d");
  else { banner("Panel error: " + e.message); console.error(e); }
}

function feed(html) {
  const ul = $("feed"); $("feed-empty")?.remove();
  const li = document.createElement("li"); li.innerHTML = html; ul.prepend(li);
  while (ul.children.length > 150) ul.lastChild.remove();
}
function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function addLog(line) { const p = $("log"); p.textContent += line + "\n"; p.scrollTop = p.scrollHeight; }

function listen() {
  const es = new EventSource("/api/events?token=" + encodeURIComponent(TOKEN));
  es.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.type === "event") {
      feed(`<time>${d.time}</time>${esc(label(d.name)[0])}${d.command ? `<small>runs: ${esc(d.command)}</small>` : ""}`);
      const key = document.querySelector(`.key[data-target="${TARGET_OF[d.name]}"]`);
      if (key) { key.classList.remove("flash"); void key.offsetWidth; key.classList.add("flash"); }
      refresh();
    } else if (d.type === "log") { addLog(d.line); }
    else { feed(`<time>${d.time}</time>${d.type === "connected" ? "Phone connected" : "Phone disconnected"}`); refresh(); }
  };
}

$("save-keys").onclick = () => {
  const keys = {};
  Object.entries(MAP).forEach(([e, v]) => { if (v && v.trim()) keys[e] = v.trim(); });
  act({action: "save", config: {keys}}).then(r => { if (r.ok) $("keys-saved").textContent = "Saved " + new Date().toLocaleTimeString(); });
};
document.addEventListener("click", e => {
  const ev = e.target.dataset?.test; if (!ev) return;
  const v = ($("cmd-" + ev)?.value || "").trim();
  if (v) act({action: "test_command", command: v}).then(() => feed(`<time>${new Date().toLocaleTimeString()}</time>Test: ${esc(v)}`));
});
$("save-display").onclick = () => act({action: "save", config: {display: {
  idle: [$("idle1").value, $("idle2").value], active: [$("act1").value, $("act2").value]}}})
  .then(r => { if (r.ok) $("display-saved").textContent = "Saved"; });
$("show-now").onclick = () => act({action: "display", top: $("now1").value, bottom: $("now2").value});
$("restore").onclick = () => act({action: "restore_display"});
$("msg-led").onchange = e => act({action: "message_led", on: e.target.checked});
["a-control", "a-hook", "a-default"].forEach(id => $(id).onchange = () => act({action: "save", config: {audio: {
  control: $("a-control").checked, mute_sink_on_hook: $("a-hook").checked, keep_system_default: $("a-default").checked}}}));
$("route").onchange = e => act({action: "save", config: {audio: {
  route_streams: e.target.value.split(",").map(x => x.trim()).filter(Boolean)}}});
$("out-dev").onchange = e => act({action: "set_default", kind: "sink", name: e.target.value});
$("in-dev").onchange = e => act({action: "set_default", kind: "source", name: e.target.value});
$("phone-sel").onchange = e => act({action: "select_phone", path: e.target.value});
$("spk-sel").onchange = e => act({action: "phone_audio", kind: "sink", name: e.target.value});
$("mic-sel").onchange = e => act({action: "phone_audio", kind: "source", name: e.target.value});
$("reload-audio").onclick = () => act({action: "reload_audio"}).then(r => { if (r.ok) feed(`<time>${new Date().toLocaleTimeString()}</time>Phone audio reconnected`); });
$("lang").onchange = e => act({action: "language", code: e.target.value}).then(r => {
  if (r.used && r.used !== e.target.value) banner(`The phone uses ${r.used} for ${e.target.value}.`); });
$("mute-btn").onclick = () => act({action: "mute", on: !(S && S.muted)});
$("call-btn").onclick = () => act({action: "call", on: !inCall});

document.querySelectorAll("[role=tablist]").forEach(list => {
  const tabs = [...list.querySelectorAll("[role=tab]")], key = "cx300-" + list.id;
  const pick = (t, focus) => {
    tabs.forEach(b => {
      const on = b === t, p = $(b.getAttribute("aria-controls"));
      b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; p.hidden = !on;
    });
    if (focus) t.focus();
    try { localStorage.setItem(key, t.id); } catch (e) {}
  };
  tabs.forEach((b, i) => {
    b.onclick = () => pick(b);
    b.onkeydown = e => { const d = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (d) pick(tabs[(i + d + tabs.length) % tabs.length], true); };
  });
  let saved = null; try { saved = localStorage.getItem(key); } catch (e) {}
  pick(tabs.find(b => b.id === saved) || tabs[0]);
});

api("/api/state").then(render).catch(err);
api("/api/log").then(r => r.lines.forEach(addLog)).catch(() => {});
listen();
setInterval(refresh, 3000);
</script>
</body>
</html>
"""
