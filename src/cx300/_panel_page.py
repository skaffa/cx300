"""The control panel page (served by panel.py). Self-contained: no external files."""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CX300 panel</title>
<style>
:root {
  --desk: #bfc4c8;       /* phone plastic */
  --panel: #e7e9eb;
  --ink: #2e3236;
  --soft: #5d646b;
  --line: #a9afb4;
  --lcd: #d3dbcb;
  --lcd-ink: #44503f;
  --green: #39b54a; --red: #e0392b; --orange: #f08a24; --yellow: #f2c230; --lime: #a6d23a;
  --radius: 6px;
  font-family: "Atkinson Hyperlegible", "Noto Sans", "DejaVu Sans", system-ui, sans-serif;
  color: var(--ink);
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--desk); font-size: 15px; line-height: 1.45; }
main { max-width: 1180px; margin: 0 auto; padding: 20px 20px 48px; }
h2 { font-size: 18px; margin: 0 0 10px; font-weight: 700; }
p.hint { color: var(--soft); margin: 4px 0 12px; font-size: 13.5px; max-width: 70ch; }
button, input, select { font: inherit; color: inherit; }
button {
  border: 1px solid var(--line); background: #f6f7f8; border-radius: var(--radius);
  padding: 6px 12px; cursor: pointer;
}
button:hover { background: #fff; }
button:disabled { opacity: .5; cursor: default; }
button.primary { background: var(--ink); color: #f6f7f8; border-color: var(--ink); }
button.primary:hover { background: #454b51; }
input[type=text], select {
  border: 1px solid var(--line); background: #fbfbfc; border-radius: var(--radius);
  padding: 6px 8px; width: 100%;
}
input.cmd { font-family: "DejaVu Sans Mono", "Noto Sans Mono", monospace; font-size: 13.5px; }
:focus-visible { outline: 3px solid #2f6fb5; outline-offset: 2px; }

/* ---- the phone ---- */
.phone {
  background: linear-gradient(#cdd1d4, #b9bec2); border-radius: 22px;
  box-shadow: inset 0 1px 0 #e9ebec, inset 0 -2px 0 #9ea4a9, 0 10px 24px -14px #4b5157;
  padding: 22px 26px; display: grid; gap: 22px;
  grid-template-columns: minmax(280px, 1fr) auto auto; align-items: center;
}
.lcd {
  position: relative; background: var(--lcd); border-radius: 4px; padding: 14px 18px;
  box-shadow: inset 0 2px 6px #9aa492; min-height: 92px;
  font-family: "DejaVu Sans", "Noto Sans", sans-serif; color: var(--lcd-ink);
  font-size: 22px; line-height: 1.5; overflow: hidden;
}
.lcd::after {   /* pixel grid */
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background-image: linear-gradient(rgba(211,219,203,.55) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(211,219,203,.55) 1px, transparent 1px);
  background-size: 3px 3px;
}
.lcd div { white-space: pre; min-height: 1.5em; }
.lcd.off { color: #9aa492; }
.dome {
  width: 74px; height: 74px; border-radius: 50%; border: 5px solid #8d949a;
  box-shadow: inset 0 -6px 10px rgba(0,0,0,.18), inset 0 6px 8px rgba(255,255,255,.35);
  background: #9aa1a6;
}
.dome.lit { box-shadow: inset 0 -6px 10px rgba(0,0,0,.18), inset 0 6px 8px rgba(255,255,255,.45), 0 0 18px -2px var(--glow, transparent); }
.status { display: grid; gap: 8px; min-width: 210px; }
.state { font-size: 20px; font-weight: 700; }
.lamps { display: flex; gap: 16px; }
.lamp { display: flex; align-items: center; gap: 6px; font-size: 13.5px; color: var(--soft); }
.lamp i { width: 11px; height: 11px; border-radius: 50%; background: #8d949a; display: inline-block; }
.lamp.on i { background: var(--c); box-shadow: 0 0 8px var(--c); }
.meter { height: 6px; background: #a3a9ae; border-radius: 3px; overflow: hidden; }
.meter b { display: block; height: 100%; background: var(--ink); width: 0; transition: width .25s; }
.banner { margin: 0 0 14px; padding: 10px 14px; border-radius: var(--radius); background: #f3dcd8; color: #6b231b; display: none; }
.banner.show { display: block; }

/* ---- layout below the phone ---- */
.grid { display: grid; grid-template-columns: 1fr 320px; gap: 22px; margin-top: 22px; }
.sheet { background: var(--panel); border-radius: var(--radius); padding: 18px 20px; }
.row4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 22px; margin-top: 22px; }

.mapper { display: grid; grid-template-columns: 300px 1fr; gap: 26px; align-items: start; }
.pad { display: grid; gap: 14px; }
.keys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.fkeys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.key {
  position: relative; padding: 10px 6px; border-radius: 10px; border: 1px solid #9ea4a9;
  background: linear-gradient(#f4f5f6, #dfe2e4); box-shadow: 0 2px 0 #9ea4a9; font-size: 15px;
}
.keys .key { font-size: 20px; padding: 8px 6px; }
.key[aria-pressed=true] { background: var(--ink); color: #f6f7f8; border-color: var(--ink); box-shadow: 0 2px 0 #15181a; }
.key.mapped::after {
  content: ""; position: absolute; top: 6px; right: 7px; width: 7px; height: 7px;
  border-radius: 50%; background: #2f6fb5;
}
.key.flash { animation: flash 1s ease-out; }
@keyframes flash { from { background: #ffe58a; } }
.editor h3 { font-size: 17px; margin: 0 0 4px; }
.erow { display: grid; grid-template-columns: 1fr auto; gap: 6px; margin: 12px 0 0; }
.erow label { grid-column: 1 / -1; font-size: 14px; }
.erow label small { color: var(--soft); margin-left: 6px; }
.actions { display: flex; gap: 10px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
.saved { color: var(--soft); font-size: 13.5px; }

.feed { list-style: none; margin: 0; padding: 0; max-height: 640px; overflow: auto; font-size: 14px; }
.feed li { padding: 6px 0; border-bottom: 1px solid #d3d7da; }
.feed time { color: var(--soft); font-size: 12.5px; margin-right: 8px; }
.feed small { display: block; color: var(--soft); }

.swatches { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.swatch { display: grid; justify-items: center; gap: 4px; padding: 8px 4px; font-size: 12px; }
.swatch span.d { width: 30px; height: 30px; border-radius: 50%; border: 3px solid #8d949a; background: #9aa1a6; }
.swatch[aria-pressed=true] { border-color: var(--ink); background: #fff; }
label.tog { display: flex; gap: 8px; align-items: flex-start; margin: 8px 0; }
label.tog input { margin-top: 4px; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 4px 12px; margin: 8px 0 0; font-size: 14px; }
dt { color: var(--soft); }
dd { margin: 0; overflow-wrap: anywhere; }
.two { display: grid; gap: 6px; margin-bottom: 10px; }
pre.log { max-height: 260px; overflow: auto; background: #f4f5f6; padding: 10px; border-radius: var(--radius); font-size: 12.5px; margin: 0; white-space: pre-wrap; }

@media (max-width: 900px) {
  .phone { grid-template-columns: 1fr; justify-items: start; }
  .grid, .mapper { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) { .key.flash { animation: none; } .meter b { transition: none; } }
</style>
</head>
<body>
<main>
  <div class="banner" id="banner" role="alert"></div>

  <section class="phone" aria-label="Phone">
    <div class="lcd" id="lcd" aria-label="Display"><div id="l1"></div><div id="l2"></div></div>
    <div class="dome" id="dome" title="Presence light"></div>
    <div class="status">
      <div class="state" id="state">Connecting…</div>
      <div class="lamps">
        <span class="lamp" id="lamp-mute" style="--c: var(--orange)"><i></i>Mute</span>
        <span class="lamp" id="lamp-mic" style="--c: var(--green)"><i></i>Mic in use</span>
        <span class="lamp" id="lamp-msg" style="--c: var(--red)"><i></i>Message</span>
      </div>
      <div><div class="meter" title="Volume"><b id="vol"></b></div></div>
    </div>
  </section>

  <div class="grid">
    <section class="sheet">
      <h2>Key mappings</h2>
      <p class="hint">Pick a key, then type the command it should run, as you would in a terminal. A blue dot marks keys that do something.</p>
      <div class="mapper">
        <div class="pad">
          <div class="fkeys" id="fkeys"></div>
          <div class="keys" id="keypad"></div>
          <div class="fkeys" id="xkeys"></div>
        </div>
        <div class="editor" id="editor"></div>
      </div>
      <div class="actions">
        <button class="primary" id="save-keys">Save mappings</button>
        <span class="saved" id="keys-saved"></span>
      </div>
    </section>
    <section class="sheet">
      <h2>Live</h2>
      <p class="hint">Everything the phone reports, newest first.</p>
      <ul class="feed" id="feed"><li id="feed-empty">Press a key or lift the handset.</li></ul>
    </section>
  </div>

  <div class="row4">
    <section class="sheet">
      <h2>Display</h2>
      <div class="two">
        <strong>Idle</strong>
        <input type="text" id="idle1" aria-label="Idle, top line">
        <input type="text" id="idle2" aria-label="Idle, bottom line">
      </div>
      <div class="two">
        <strong>In use</strong>
        <input type="text" id="act1" aria-label="In use, top line">
        <input type="text" id="act2" aria-label="In use, bottom line">
      </div>
      <p class="hint">{device} becomes Handset, Speaker or Headset.</p>
      <div class="actions"><button class="primary" id="save-display">Save texts</button><span class="saved" id="display-saved"></span></div>
      <div class="two" style="margin-top:18px">
        <strong>Show something now</strong>
        <input type="text" id="now1" aria-label="Top line">
        <input type="text" id="now2" aria-label="Bottom line">
      </div>
      <div class="actions"><button id="show-now">Show on phone</button><button id="restore">Back to normal</button></div>
    </section>

    <section class="sheet">
      <h2>Lights</h2>
      <div class="swatches" id="swatches"></div>
      <label class="tog"><input type="checkbox" id="msg-led"> Red light on the 1 key</label>
    </section>

    <section class="sheet">
      <h2>Audio</h2>
      <label class="tog"><input type="checkbox" id="a-control"> <span>Let the daemon mute the phone while it's idle</span></label>
      <label class="tog"><input type="checkbox" id="a-hook"> <span>Also mute the phone's speaker while idle</span></label>
      <label class="tog"><input type="checkbox" id="a-default"> <span>Keep the phone off the system default devices</span></label>
      <div class="two" style="margin-top:12px">
        <label for="out-dev"><strong>System output</strong></label>
        <select id="out-dev"></select>
        <label for="in-dev"><strong>System input</strong></label>
        <select id="in-dev"></select>
      </div>
      <p class="hint">Where everything else on the computer plays and records. Apps like Discord can still use the phone when you pick it there.</p>
      <dl id="audio-now"></dl>
    </section>

    <section class="sheet">
      <h2>Phone</h2>
      <div class="two">
        <label for="phone-sel"><strong>Phone</strong></label>
        <select id="phone-sel"></select>
        <label for="spk-sel"><strong>Phone speaker in the sound server</strong></label>
        <select id="spk-sel"></select>
        <label for="mic-sel"><strong>Phone microphone in the sound server</strong></label>
        <select id="mic-sel"></select>
      </div>
      <div class="actions"><button id="reload-audio">Reconnect phone audio</button></div>
      <p class="hint" id="card-hint"></p>
      <div class="two">
        <strong>Language of the phone's own screens</strong>
        <select id="lang"></select>
      </div>
      <div class="actions">
        <button id="mute-btn">Mute</button>
        <button id="call-btn">Start call on speaker</button>
      </div>
      <dl id="info"></dl>
    </section>
  </div>

  <section class="sheet" style="margin-top:22px">
    <h2>Daemon log</h2>
    <pre class="log" id="log"></pre>
  </section>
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
      <input type="text" class="cmd" id="cmd-${ev}" placeholder="for example: xdg-open https://claude.ai">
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
  $("audio-now").innerHTML = `<dt>Phone microphone</dt><dd>${a.source ? (a.mic_muted ? "muted" : "live") : "not found"}</dd>
    <dt>Phone speaker</dt><dd>${a.sink ? (a.speaker_muted ? "muted" : "live") : "not found"}</dd>`;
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
  $("info").innerHTML = `<dt>Phone</dt><dd>${i.product || "?"}</dd><dt>Serial</dt><dd>${i.serial || "?"}</dd>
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

api("/api/state").then(render).catch(err);
api("/api/log").then(r => r.lines.forEach(addLog)).catch(() => {});
listen();
setInterval(refresh, 3000);
</script>
</body>
</html>
"""
