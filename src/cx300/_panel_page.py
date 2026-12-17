"""The control panel page (served by panel.py). Self-contained: no external files."""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CX300</title>
<style>
:root {
  color-scheme: dark;
  --bg: #0b0c0e;
  --panel: #111317;
  --raised: #171a1f;
  --hover: #1e2228;
  --field: #0d0f12;
  --line: rgba(255,255,255,.07);
  --line-2: rgba(255,255,255,.12);
  --text: #ededf0;
  --muted: #8b919b;
  --faint: #5c626c;
  --accent: #3ddc97;
  --accent-dim: rgba(61,220,151,.16);
  --green: #3ddc97; --red: #ff5d52; --orange: #ff9a3c; --yellow: #f4d03f; --lime: #b5e35a;
  --mono: "JetBrains Mono", "DejaVu Sans Mono", "Noto Sans Mono", ui-monospace, monospace;
  font: 13px/1.45 "Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Cantarell, "Noto Sans", sans-serif;
  color: var(--text);
  -webkit-font-smoothing: antialiased;
}
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); }
[hidden] { display: none !important; }
h1, h2, h3 { margin: 0; font-weight: 600; letter-spacing: -.01em; }
p { margin: 0; }
button, input, select { font: inherit; color: inherit; }
:focus-visible { outline: none; box-shadow: 0 0 0 3px var(--accent-dim); border-color: var(--accent) !important; }

button {
  height: 32px; padding: 0 12px; border-radius: 7px; border: 1px solid var(--line-2);
  background: var(--raised); cursor: pointer; white-space: nowrap; font-weight: 500;
  transition: background .12s, border-color .12s;
}
button:hover { background: var(--hover); }
button:disabled { opacity: .4; cursor: default; }
button.primary { background: var(--text); border-color: transparent; color: var(--bg); }
button.primary:hover { background: #fff; }
button.quiet { background: transparent; border-color: transparent; color: var(--muted); height: 26px; padding: 0 8px; }
button.quiet:hover { color: var(--text); background: var(--raised); }
input[type=text], select {
  height: 32px; padding: 0 10px; border-radius: 7px; border: 1px solid var(--line-2);
  background: var(--field); width: 100%; min-width: 0; transition: border-color .12s;
}
input[type=text]:hover, select:hover { border-color: rgba(255,255,255,.2); }
input[type=text]::placeholder { color: var(--faint); }
select { appearance: none; -webkit-appearance: none; padding-right: 30px; cursor: pointer;
  background: var(--field) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%238b919b' stroke-width='1.5'/%3E%3C/svg%3E") no-repeat right 11px center; }
option { background: var(--panel); }
input.cmd { font-family: var(--mono); font-size: 12px; }
.hint { color: var(--muted); font-size: 12px; }
.hint:empty { display: none; }
.saved { color: var(--faint); font-size: 12px; }
.saved:empty { display: none; }
code { font: 12px var(--mono); padding: 1px 5px; border-radius: 4px; background: var(--raised); color: var(--text); }

/* ---- shell ---- */
.app { display: grid; grid-template-rows: auto 1fr; height: 100vh; }
.top { display: flex; align-items: center; gap: 14px; height: 52px; padding: 0 20px; border-bottom: 1px solid var(--line); }
.brand { display: flex; align-items: center; gap: 10px; }
.mark { width: 22px; height: 22px; border-radius: 6px; border: 1px solid var(--line-2); position: relative;
  background: linear-gradient(180deg, #1d2126, #121418); }
.mark::before { content: ""; position: absolute; left: 4px; right: 4px; top: 5px; height: 5px; border-radius: 1.5px; background: #b7c3a4; opacity: .9; }
.mark::after { content: ""; position: absolute; left: 5px; top: 13px; width: 10px; height: 3px;
  background: radial-gradient(circle, var(--faint) 1px, transparent 1.4px) 0 0 / 3.4px 3px; }
.brand h1 { font-size: 14px; }
.brand span { color: var(--faint); font-size: 13px; }
.conn { margin-left: auto; display: inline-flex; align-items: center; gap: 8px; height: 26px; padding: 0 10px;
  border: 1px solid var(--line); border-radius: 999px; color: var(--muted); font-size: 12px; }
.conn i { width: 6px; height: 6px; border-radius: 50%; background: var(--faint); }
.conn.on i { background: var(--green); box-shadow: 0 0 0 3px rgba(61,220,151,.15); }
.conn.on { color: var(--text); }

.layout { display: grid; grid-template-columns: 340px minmax(0, 1fr); min-height: 0; }
.side { display: flex; flex-direction: column; min-height: 0; border-right: 1px solid var(--line); }
.main { display: flex; flex-direction: column; min-height: 0; min-width: 0; }

.banner { margin: 16px 28px 0; padding: 9px 12px; border-radius: 8px; font-size: 12.5px;
  background: rgba(255,93,82,.08); border: 1px solid rgba(255,93,82,.25); color: #ffb3ad; display: none; }
.banner.show { display: block; }

/* ---- device ---- */
.device { padding: 20px; display: grid; gap: 18px; border-bottom: 1px solid var(--line); }
.bezel { padding: 6px; border-radius: 10px; background: #1a1c1f; border: 1px solid #2f3338;
  box-shadow: inset 0 2px 5px rgba(0,0,0,.6); }
.lcd { padding: 8px 12px; border-radius: 3px; background: linear-gradient(180deg, #f7f9fd, #e6ebf3);
  color: #3b4a7a; font: 400 17px/1.45 "DejaVu Sans", "Noto Sans", "Verdana", sans-serif; letter-spacing: .01em;
  box-shadow: inset 0 0 0 1px rgba(0,0,0,.18), inset 0 2px 5px rgba(0,0,0,.15), 0 0 22px -6px rgba(220,230,255,.45); }
.lcd div { white-space: pre; min-height: 1.45em; overflow: hidden; }
.lcd.off { background: #22252a; color: transparent; box-shadow: inset 0 2px 6px rgba(0,0,0,.6); }
.status { display: flex; align-items: center; gap: 12px; }
.dome { width: 14px; height: 14px; flex: none; border-radius: 50%; background: #2a2e35;
  box-shadow: inset 0 1px 1px rgba(255,255,255,.08); }
.dome.lit { box-shadow: 0 0 0 4px rgba(255,255,255,.04), 0 0 14px var(--glow, transparent); }
.state { font-size: 16px; font-weight: 600; letter-spacing: -.015em; }
.sub { color: var(--muted); font-size: 12px; }
.lamps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.lamp { display: flex; align-items: center; gap: 7px; height: 30px; padding: 0 9px; border-radius: 7px;
  border: 1px solid var(--line); color: var(--faint); font-size: 12px; transition: color .15s, border-color .15s; }
.lamp i { width: 6px; height: 6px; border-radius: 50%; background: #2a2e35; flex: none; }
.lamp.on { color: var(--text); border-color: var(--line-2); }
.lamp.on i { background: var(--c); box-shadow: 0 0 8px var(--c); }
.vol { display: grid; gap: 7px; }
.vol > div:first-child { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }
.vol span { font-family: var(--mono); font-size: 11.5px; color: var(--text); }
.meter { height: 4px; background: #1f2329; border-radius: 2px; overflow: hidden; }
.meter b { display: block; height: 100%; width: 0; background: var(--text); border-radius: 2px; transition: width .25s; }
.actions { display: grid; grid-template-columns: 1fr 1.6fr; gap: 8px; }

/* ---- live feed ---- */
.live { flex: 1; display: flex; flex-direction: column; min-height: 0; }
.live > header { display: flex; align-items: center; justify-content: space-between; padding: 14px 20px 6px; }
.live h2 { font-size: 12px; font-weight: 600; color: var(--muted); }
.feedwrap { position: relative; flex: 1; min-height: 0; }
.feed { position: absolute; inset: 0; overflow: auto; list-style: none; margin: 0; padding: 0 20px 16px; }
.feed li { display: grid; grid-template-columns: 62px 1fr; gap: 0 4px; padding: 8px 0; border-bottom: 1px solid var(--line); }
.feed li:first-child { animation: in .5s ease-out; }
@keyframes in { from { background: var(--accent-dim); } }
.feed li#feed-empty { display: block; color: var(--faint); border: 0; animation: none; padding-top: 6px; }
.feed time { color: var(--faint); font: 11.5px/1.6 var(--mono); }
.feed small { grid-column: 2; color: var(--muted); font: 11.5px/1.5 var(--mono); overflow-wrap: anywhere; }

/* ---- tabs ---- */
.nav { display: flex; gap: 2px; padding: 0 20px; height: 52px; align-items: stretch; border-bottom: 1px solid var(--line);
  overflow-x: auto; scrollbar-width: none; }
.nav button { height: auto; border: 0; border-radius: 0; background: none; padding: 0 12px; color: var(--muted); position: relative; }
.nav button:hover { color: var(--text); background: none; }
.nav button[aria-selected=true] { color: var(--text); }
.nav button[aria-selected=true]::after { content: ""; position: absolute; left: 12px; right: 12px; bottom: -1px; height: 2px;
  background: var(--text); border-radius: 2px 2px 0 0; }
.nav button:focus-visible { box-shadow: inset 0 0 0 2px var(--accent-dim); }
.pane { flex: 1; overflow: auto; padding: 28px; min-height: 0; }
.pane > .wrap { max-width: 780px; }
.pane-h { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 22px; }
.pane-h h2 { font-size: 18px; letter-spacing: -.02em; }
.pane-h p { color: var(--muted); margin-top: 4px; max-width: 60ch; }
.pane-h .end { display: flex; align-items: center; gap: 10px; flex: none; }

.group { margin-bottom: 30px; }
.group > h3 { font-size: 13px; margin-bottom: 4px; }
.group > .hint { margin-bottom: 10px; }
.field { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 16px; align-items: center;
  padding: 12px 0; border-top: 1px solid var(--line); }
.field > label, .field > .lbl { color: var(--muted); }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
label.tog { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 13px 0;
  border-top: 1px solid var(--line); cursor: pointer; }
label.tog small { display: block; color: var(--muted); font-size: 12px; margin-top: 2px; }
input.sw { appearance: none; -webkit-appearance: none; margin: 0; flex: none; cursor: pointer;
  width: 32px; height: 18px; border-radius: 9px; background: #2a2e35; position: relative; transition: background .15s; }
input.sw::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px;
  border-radius: 50%; background: #9aa0a9; transition: transform .15s, background .15s; }
input.sw:checked { background: var(--accent); }
input.sw:checked::after { transform: translateX(14px); background: #fff; }
dl { display: grid; grid-template-columns: 170px minmax(0, 1fr); margin: 0; }
dt, dd { padding: 10px 0; border-top: 1px solid var(--line); }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tag { padding: 1px 7px; border-radius: 999px; font-size: 11px; border: 1px solid var(--line-2); color: var(--muted); white-space: nowrap; }
.tag.on { border-color: rgba(61,220,151,.35); color: var(--accent); background: rgba(61,220,151,.07); }

/* ---- keys ---- */
.mapper { display: grid; grid-template-columns: 318px minmax(0, 1fr); gap: 40px; align-items: start; }
/* The CX300 itself: handset on the left, slate face with pillow keys (see the photos in the README). */
.phone { display: flex; align-items: stretch; width: 318px; border-radius: 20px; padding: 14px 16px 16px 10px;
  background: linear-gradient(160deg, #50555b, #44494f 45%, #3d4247);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.12), inset 0 -2px 0 rgba(0,0,0,.25), 0 18px 40px -18px rgba(0,0,0,.9); }
.cradle { width: 62px; flex: none; margin-right: 12px; display: flex; }
.handset { flex: 1; height: auto; padding: 0; border-radius: 16px 16px 14px 14px; border: 1px solid #2c3035;
  background: linear-gradient(90deg, #3c4146, #484d53 55%, #3a3f44); position: relative;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.1), 4px 6px 12px -4px rgba(0,0,0,.6);
  transition: transform .25s, box-shadow .25s; }
.handset:hover { background: linear-gradient(90deg, #40454a, #4d5258 55%, #3e4348); }
.handset::before { content: ""; position: absolute; left: 12px; right: 12px; top: 34%; height: 25%; border-radius: 10px;
  background: repeating-linear-gradient(0deg, #2b2f33 0 3px, transparent 3px 6px),
              repeating-linear-gradient(90deg, #2b2f33 0 3px, #3a3e43 3px 6px);
  box-shadow: inset 0 0 0 3px #3f444a, inset 0 2px 6px rgba(0,0,0,.5); }
.handset::after { content: ""; position: absolute; left: 8px; right: 8px; top: 30%; bottom: 18%; border-radius: 12px;
  box-shadow: inset 0 2px 5px rgba(0,0,0,.45), inset 0 -1px 0 rgba(255,255,255,.06); }
.handset.up { transform: translate(-5px, -9px) rotate(-3deg); box-shadow: inset 0 1px 0 rgba(255,255,255,.1), 10px 16px 22px -6px rgba(0,0,0,.75); }
.face { flex: 1; display: grid; gap: 14px; align-content: start; position: relative; padding-left: 14px; }
.face::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 8px; border-radius: 3px; opacity: .55;
  background: repeating-linear-gradient(0deg, rgba(0,0,0,.35) 0 1px, transparent 1px 5px),
              repeating-linear-gradient(90deg, rgba(0,0,0,.35) 0 1px, transparent 1px 4px); }
.keys, .fkeys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 9px 10px; }
.key { position: relative; height: 34px; padding: 0; border-radius: 9px; color: #e4e7ea;
  border: 1px solid #2b2f34; background: linear-gradient(180deg, #43484e, #373b41);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.09), 0 2px 0 #25282c, 0 4px 8px -2px rgba(0,0,0,.45);
  display: grid; place-items: center; transition: transform .06s, box-shadow .06s, color .2s; }
.key:hover { background: linear-gradient(180deg, #484d53, #3b4046); }
.key:active { transform: translateY(1px); box-shadow: inset 0 1px 0 rgba(255,255,255,.06), 0 1px 0 #25282c, 0 2px 4px -2px rgba(0,0,0,.45); }
.key svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.keys .key { height: 50px; }
.keys .key b { position: absolute; left: 10px; top: 5px; font-size: 21px; font-weight: 400; line-height: 1.1; }
.keys .key small { position: absolute; right: 8px; bottom: 5px; font-size: 9px; letter-spacing: .02em; color: #cfd3d8; line-height: 1; }
.keys .key small svg { width: 14px; height: 8px; stroke-width: 1.3; }
.keys .key.sym b { left: 0; right: 0; text-align: center; top: 11px; }
.key.lit { color: #ffb84d; }
.key.lit svg { filter: drop-shadow(0 0 4px rgba(255,170,60,.9)); }
.key.msgon small { color: #ff4436; }
.key.msgon small svg { stroke: #ff4436; stroke-width: 1.7; filter: drop-shadow(0 0 3px rgba(255,60,45,.95)) drop-shadow(0 0 8px rgba(255,60,45,.6)); }
.vkey { grid-column: 1 / -1; height: 30px; border-radius: 9px; display: flex; align-items: center; justify-content: space-between;
  padding: 0 12px; font-size: 15px; }
.vkey svg { width: 120px; height: 14px; stroke-width: 1.3; }
.key[aria-pressed=true] { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-dim), 0 2px 0 #25282c; }
.handset[aria-pressed=true] { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-dim); }
.cradle { flex-direction: column; gap: 10px; }
.presence { height: 50px; display: grid; place-items: center; }
.presence svg { width: 50px; height: 50px; }
.presence .plate-edge { fill: #2b2e33; }
.presence .plate { fill: #393d42; }
.presence .arc { fill: none; stroke: #4a4f55; stroke-width: 3.6; stroke-linecap: round; }
.presence .head { fill: #4a4f55; stroke: #4a4f55; stroke-width: 1; stroke-linejoin: round; }
.presence.lit .arc { stroke: var(--lc); }
.presence.lit .head { fill: var(--lc); stroke: var(--lc); }
.presence.lit .arrows { filter: drop-shadow(0 0 3px var(--glow, transparent)); }
.badge { position: absolute; top: -6px; right: -6px; width: 16px; height: 16px; border-radius: 50%; z-index: 2;
  background: var(--accent) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M9 2.5L4.5 9h3l-.8 4.5L11.5 7h-3z' fill='%230b0c0e'/%3E%3C/svg%3E") center / 12px no-repeat;
  box-shadow: 0 0 0 2px var(--bg), 0 2px 6px rgba(0,0,0,.5); display: none; pointer-events: none; }
.mapped > .badge { display: block; }
/* keypad keys: morse, a dot for a tap command and a dash for a held command */
.badge.morse { width: auto; min-width: 16px; padding: 0 4px; border-radius: 8px; background-image: none;
  align-items: center; justify-content: center; gap: 3px; }
.mapped > .badge.morse { display: flex; }
.badge .dot { width: 4px; height: 4px; border-radius: 50%; background: #0b0c0e; }
.badge .dash { width: 9px; height: 3px; border-radius: 2px; background: #0b0c0e; }
.legend .badge.morse { display: flex; }
.handset > .badge { top: -6px; right: -6px; }
.legend { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 14px; margin-top: 12px; color: var(--faint); font-size: 12px; }
.legend > span { display: inline-flex; align-items: center; gap: 6px; }
.legend .badge { position: static; display: block; box-shadow: none; flex: none; }
.extra { display: flex; align-items: center; gap: 8px; margin-top: 14px; color: var(--faint); font-size: 12px; }
.extra .key { height: 28px; padding: 0 12px; font-size: 12px; color: var(--muted); }
.key.flash, .handset.flash { animation: flash .9s ease-out; }
@keyframes flash { from { background: #2f6b53; } }
.editor h3 { font-size: 20px; letter-spacing: -.02em; margin-bottom: 4px; }
.erow { display: grid; grid-template-columns: 1fr auto; gap: 6px 8px; padding: 14px 0; border-top: 1px solid var(--line); }
.erow:first-of-type { margin-top: 14px; }
.erow label { grid-column: 1 / -1; font-weight: 500; }
.erow label small { margin-left: 8px; color: var(--faint); font-size: 12px; font-weight: 400; }
.editor + .hint { margin-top: 14px; max-width: 60ch; }

/* ---- lights ---- */
.swatches { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 8px; margin-bottom: 18px; }
.swatch { height: auto; display: flex; align-items: center; gap: 10px; padding: 10px 12px; text-align: left;
  font-size: 12px; line-height: 1.25; color: var(--muted); background: transparent; border-color: var(--line); white-space: normal; }
.swatch:hover { color: var(--text); }
.swatch span.d { width: 16px; height: 16px; border-radius: 50%; background: #2a2e35; flex: none; }
.swatch[aria-pressed=true] { border-color: var(--accent); color: var(--text); box-shadow: 0 0 0 3px var(--accent-dim); background: var(--raised); }

/* ---- log ---- */
.pane.logpane { padding: 0; position: relative; }
.log { position: absolute; inset: 0; overflow: auto; padding: 18px 28px; font: 12px/1.7 var(--mono); color: var(--muted); }
.log div { white-space: pre-wrap; overflow-wrap: anywhere; padding-left: 74px; text-indent: -74px; }
.log .ts { color: var(--faint); display: inline-block; width: 74px; text-indent: 0; }
.log .ev { color: var(--text); }

@media (max-width: 1000px) {
  .app { height: auto; min-height: 100vh; }
  .layout { grid-template-columns: 1fr; }
  .side { border-right: 0; border-bottom: 1px solid var(--line); }
  .feedwrap { height: 220px; flex: none; }
  .pane { overflow: visible; }
  .pane.logpane { height: 70vh; }
  .device { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; }
  .device > .bezel, .device > .status { grid-column: 1; }
  .device > .lamps, .device > .vol, .device > .actions { grid-column: 2; }
  .device > .bezel { grid-row: 1 / span 2; }
}
@media (max-width: 680px) {
  .top, .device, .nav { padding-left: 16px; padding-right: 16px; }
  .live > header, .feed { padding-left: 16px; padding-right: 16px; }
  .pane { padding: 22px 16px; }
  .log { padding: 14px 16px; }
  .banner { margin: 12px 16px 0; }
  .device { grid-template-columns: 1fr; }
  .device > * { grid-column: 1 !important; grid-row: auto !important; }
  .brand span { display: none; }
  .mapper { grid-template-columns: 1fr; gap: 22px; }
  .pad { max-width: 300px; }
  .field, dl { grid-template-columns: 1fr; gap: 6px; }
  .field { padding: 12px 0; }
  dd { border-top: 0; padding-top: 0; }
  .pane-h { flex-direction: column; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
</head>
<body>
<div class="app">
  <header class="top">
    <div class="brand"><div class="mark" aria-hidden="true"></div><h1>CX300</h1><span>Polycom handset</span></div>
    <div class="conn" id="conn"><i></i><span id="conn-text">Connecting</span></div>
  </header>

  <div class="layout">
    <aside class="side">
      <section class="device" aria-label="Phone status">
        <div class="bezel"><div class="lcd off" id="lcd" aria-label="Display"><div id="l1"></div><div id="l2"></div></div></div>
        <div class="status">
          <div class="dome" id="dome" title="Presence light"></div>
          <div><div class="state" id="state">Connecting…</div><div class="sub" id="presence-name"></div></div>
        </div>
        <div class="lamps">
          <span class="lamp" id="lamp-mute" style="--c: var(--orange)"><i></i>Mute</span>
          <span class="lamp" id="lamp-mic" style="--c: var(--green)"><i></i>Mic</span>
          <span class="lamp" id="lamp-msg" style="--c: var(--red)"><i></i>Message</span>
        </div>
        <div class="vol"><div>Handset volume <span id="vol-n">–</span></div><div class="meter"><b id="vol"></b></div></div>
        <div class="actions">
          <button id="mute-btn">Mute</button>
          <button id="call-btn">Start call on speaker</button>
        </div>
      </section>
      <section class="live" aria-labelledby="live-h">
        <header><h2 id="live-h">Live</h2><button class="quiet" id="feed-clear">Clear</button></header>
        <div class="feedwrap"><ul class="feed" id="feed"><li id="feed-empty">Press a key or lift the handset.</li></ul></div>
      </section>
    </aside>

    <main class="main">
      <nav class="nav" role="tablist" id="main-tabs" aria-label="Sections">
        <button role="tab" id="t-keys" aria-controls="p-keys">Keys</button>
        <button role="tab" id="t-display" aria-controls="p-display">Display</button>
        <button role="tab" id="t-lights" aria-controls="p-lights">Lights</button>
        <button role="tab" id="t-audio" aria-controls="p-audio">Audio</button>
        <button role="tab" id="t-phone" aria-controls="p-phone">Phone</button>
        <button role="tab" id="t-log" aria-controls="p-log">Log</button>
      </nav>
      <div class="banner" id="banner" role="alert"></div>

      <section class="pane" role="tabpanel" id="p-keys" aria-labelledby="t-keys">
        <div class="wrap">
          <div class="pane-h">
            <div><h2>Keys</h2><p>Click a key on the phone, then type the command it runs, as you would in a terminal.</p></div>
            <div class="end"><span class="saved" id="keys-saved"></span><button class="primary" id="save-keys">Save</button></div>
          </div>
          <div class="mapper">
            <div>
              <div class="phone">
                <div class="cradle" id="cradle">
                  <span class="presence" id="presence-icon" title="Presence light">
                    <svg viewBox="0 0 40 40" aria-hidden="true">
                      <defs><linearGradient id="led-grad" gradientUnits="userSpaceOnUse" x1="0" y1="6" x2="0" y2="34">
                        <stop id="led-a" offset="0"/><stop id="led-b" offset="1"/></linearGradient></defs>
                      <g class="plate-edge"><circle cx="20" cy="20" r="17.2"/><circle cx="27" cy="8.6" r="6.6"/><circle cx="13" cy="31.4" r="6.6"/></g>
                      <g class="plate"><circle cx="20" cy="20" r="16.2"/><circle cx="27" cy="8.6" r="5.6"/><circle cx="13" cy="31.4" r="5.6"/></g>
                      <g class="arrows">
                        <g id="arrow-l"><path class="arc" d="M11.8 25.7A10 10 0 0 1 20 10H24"/><path class="head" d="M23.5 5.6L29.5 10L23.5 14.4Z"/></g>
                        <g id="arrow-r"><path class="arc" d="M28.2 14.3A10 10 0 0 1 20 30H16"/><path class="head" d="M16.5 25.6L10.5 30L16.5 34.4Z"/></g>
                      </g>
                    </svg></span>
                </div>
                <div class="face">
                  <div class="fkeys" id="fkeys"></div>
                  <div class="keys" id="keypad"></div>
                  <div class="fkeys" id="xkeys"></div>
                  <div class="fkeys" id="vrow"></div>
                </div>
              </div>
              <div class="legend" aria-label="Badges">
                <span><span class="badge morse"><i class="dot"></i></span>Tap</span>
                <span><span class="badge morse"><i class="dash"></i></span>Hold</span>
                <span><span class="badge morse"><i class="dot"></i><i class="dash"></i></span>Both</span>
                <span><span class="badge"></span>Other keys</span>
              </div>
              <div class="extra" id="extra">Not a key:</div>
            </div>
            <div class="editor" id="editor"></div>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-display" aria-labelledby="t-display">
        <div class="wrap">
          <div class="pane-h"><div><h2>Display</h2><p>What the screen shows. <code>{device}</code> becomes Handset, Speaker or Headset.</p></div></div>
          <div class="group">
            <div class="field"><span class="lbl">Idle</span>
              <div class="pair"><input type="text" id="idle1" aria-label="Idle, top line" placeholder="Top line"><input type="text" id="idle2" aria-label="Idle, bottom line" placeholder="Bottom line"></div></div>
            <div class="field"><span class="lbl">In use</span>
              <div class="pair"><input type="text" id="act1" aria-label="In use, top line" placeholder="Top line"><input type="text" id="act2" aria-label="In use, bottom line" placeholder="Bottom line"></div></div>
            <div class="field"><span></span><div class="row"><button class="primary" id="save-display">Save texts</button><span class="saved" id="display-saved"></span></div></div>
          </div>
          <div class="group">
            <h3>Show a message now</h3>
            <p class="hint">Stays until the phone changes state, or until you go back to normal.</p>
            <div class="field"><span class="lbl">Text</span>
              <div class="pair"><input type="text" id="now1" aria-label="Top line" placeholder="Top line"><input type="text" id="now2" aria-label="Bottom line" placeholder="Bottom line"></div></div>
            <div class="field"><span></span><div class="row"><button id="show-now">Show on phone</button><button class="quiet" id="restore">Back to normal</button></div></div>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-lights" aria-labelledby="t-lights">
        <div class="wrap">
          <div class="pane-h"><div><h2>Lights</h2><p>The round presence light, and the red light on the 1 key.</p></div></div>
          <div class="swatches" id="swatches"></div>
          <label class="tog"><span>Red light on the 1 key<small>For example as a voicemail or "busy" sign</small></span><input type="checkbox" class="sw" id="msg-led"></label>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-audio" aria-labelledby="t-audio">
        <div class="wrap">
          <div class="pane-h"><div><h2>Audio</h2><p>While the handset is down and the speaker is off, nothing passes through the phone. The rest of the computer is left alone.</p></div></div>
          <div class="group">
            <label class="tog"><span>Mute the phone while it's idle<small>Its microphone is off unless the handset, speaker or headset is in use</small></span><input type="checkbox" class="sw" id="a-control"></label>
            <label class="tog"><span>Also mute its speaker while idle</span><input type="checkbox" class="sw" id="a-hook"></label>
            <label class="tog"><span>Keep the phone off the system defaults<small>So muting the idle phone never silences other programs</small></span><input type="checkbox" class="sw" id="a-default"></label>
            <label class="tog"><span>Send browser sound to the phone<small>Makes Discord in Firefox play on the phone; the computer's sound pauses for 2 s when a sound device comes or goes</small></span><input type="checkbox" class="sw" id="a-teach"></label>
          </div>
          <div class="group">
            <h3>Computer</h3>
            <p class="hint">Where the rest of the computer plays and records.</p>
            <div class="field"><label for="out-dev">Output</label><select id="out-dev"></select></div>
            <div class="field"><label for="in-dev">Input</label><select id="in-dev"></select></div>
          </div>
          <div class="group">
            <h3>Play on the phone</h3>
            <p class="hint">Programs or tab titles, separated by commas. Their sound moves to the phone while it's in use and back when you hang up.</p>
            <div class="field"><label for="route">Names</label><input type="text" id="route" placeholder="Discord"></div>
          </div>
          <div class="group">
            <h3>Right now</h3>
            <dl id="audio-now"></dl>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-phone" aria-labelledby="t-phone">
        <div class="wrap">
          <div class="pane-h"><div><h2>Phone</h2><p>Which phone the daemon uses, and its own settings.</p></div></div>
          <div class="group">
            <div class="field"><label for="phone-sel">Phone</label><select id="phone-sel"></select></div>
            <div class="field"><label for="spk-sel">Phone speaker</label><select id="spk-sel"></select></div>
            <div class="field"><label for="mic-sel">Phone mic</label><select id="mic-sel"></select></div>
            <div class="field"><span></span><div class="row"><button id="reload-audio">Reconnect phone audio</button><p class="hint" id="card-hint"></p></div></div>
            <div class="field"><label for="lang">Language</label><select id="lang"></select></div>
          </div>
          <div class="group"><h3>Device</h3><dl id="info"></dl></div>
        </div>
      </section>

      <section class="pane logpane" role="tabpanel" id="p-log" aria-labelledby="t-log">
        <div class="log" id="log"></div>
      </section>
    </main>
  </div>
</div>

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
const LETTERS = {"2": "ABC", "3": "DEF", "4": "GHI", "5": "JKL", "6": "MNO", "7": "PQRS", "8": "TUV", "9": "WXYZ", "0": "+"};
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
function pretty(n) {          // fade_green_yellow -> "Green → yellow", orange_red -> "Orange / red"
  if (n === "fade_warm") return "Warm glow";
  const fade = n.startsWith("fade_"), p = n.replace(/^fade_/, "").split("_");
  const t = p.join(fade ? " → " : " / ");
  return t[0].toUpperCase() + t.slice(1);
}

async function api(path, body) {
  const opt = {headers: {"X-CX300-Token": TOKEN}};
  if (body) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (r.status === 403) throw new Error("token");
  return r.json();
}
const act = body => api("/api/action", body).then(r => { if (!r.ok) banner(r.error); else banner(""); refresh(); return r; });
function banner(msg) { $("banner").textContent = msg; $("banner").classList.toggle("show", !!msg); }

const MAP = {};          // event -> command (edited here, saved with "Save")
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

const ICON = {
  redial: '<svg viewBox="0 0 24 24"><g fill="currentColor" stroke="none"><circle cx="4" cy="5" r="1.2"/><circle cx="8" cy="5" r="1.2"/><circle cx="12" cy="5" r="1.2"/><circle cx="4" cy="9" r="1.2"/><circle cx="8" cy="9" r="1.2"/><circle cx="12" cy="9" r="1.2"/><circle cx="4" cy="13" r="1.2"/><circle cx="8" cy="13" r="1.2"/></g><path d="M20 15.5a4.5 4.5 0 1 1-4.5-4.5h2"/><path d="M16 9l2 2-2 2"/></svg>',
  hold: '<svg viewBox="0 0 24 24"><path d="M4.5 4.5l3-.5 1.6 4-2 1.3c.8 2.2 2.6 4 4.8 4.8l1.3-2 4 1.6-.5 3C14 17.5 5.5 11.5 4.5 4.5z"/><path d="M17 4v6M20.5 4v6"/></svg>',
  delete: '<svg viewBox="0 0 24 24"><path d="M8.5 6H19a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 19 18H8.5L3.5 12z"/><path d="M11.5 9.5l5 5M16.5 9.5l-5 5"/></svg>',
  speaker: '<svg viewBox="0 0 24 24"><path d="M5 9.5h3l5-4.5v14l-5-4.5H5z"/></svg>',
  headset: '<svg viewBox="0 0 24 24"><path d="M5 14.5V12a7 7 0 0 1 14 0v2.5"/><rect x="4" y="13.5" width="3.4" height="5.5" rx="1.4"/><rect x="16.6" y="13.5" width="3.4" height="5.5" rx="1.4"/><path d="M18.3 19c0 1.6-1.8 2.5-4.8 2.5"/></svg>',
  mute: '<svg viewBox="0 0 24 24"><rect x="9.5" y="3" width="5" height="10.5" rx="2.5"/><path d="M6.5 11a5.5 5.5 0 0 0 11 0M12 16.5V20M9 20.5h6M5 3.5l14 17"/></svg>',
};
const VOICEMAIL = '<svg viewBox="0 0 14 8"><circle cx="3.5" cy="4" r="2.3"/><circle cx="10.5" cy="4" r="2.3"/><path d="M3.5 6.3h7"/></svg>';
function keyButton(t, cls) {
  const b = document.createElement("button");
  b.className = cls || "key"; b.dataset.target = t;
  const name = TARGETS[t][0];
  if (t.startsWith("k")) {
    const sym = name === "*" || name === "#";
    if (sym) b.classList.add("sym");
    b.innerHTML = `<b>${esc(name === "*" ? "∗" : name)}</b>` +
      (name === "1" ? `<small>${VOICEMAIL}</small>` : LETTERS[name] ? `<small>${LETTERS[name]}</small>` : "");
  } else if (ICON[t]) b.innerHTML = ICON[t];
  else if (t === "volume") b.innerHTML = '<span>−</span><svg viewBox="0 0 120 14"><path d="M3 12L117 2v10z"/></svg><span>+</span>';
  else if (t !== "handset") b.textContent = name;
  b.setAttribute("aria-label", t.startsWith("k") ? "Key " + name : name);
  b.insertAdjacentHTML("beforeend", '<span class="badge"></span>');
  b.onclick = () => { current = t; drawEditor(); markKeys(); };
  return b;
}
function buildKeys(events, keys) {
  Object.assign(MAP, keys);
  $("cradle").prepend(keyButton("handset", "handset"));
  ["redial", "hold", "delete"].forEach(t => $("fkeys").appendChild(keyButton(t)));
  ["1","2","3","4","5","6","7","8","9","star","0","hash"].forEach(k => $("keypad").appendChild(keyButton("k" + k)));
  ["speaker", "headset", "mute"].forEach(t => $("xkeys").appendChild(keyButton(t)));
  $("vrow").appendChild(keyButton("volume", "key vkey"));
  $("extra").appendChild(keyButton("mic"));
  drawEditor(); markKeys();
}
function markKeys() {
  document.querySelectorAll("[data-target]").forEach(b => {
    const evs = TARGETS[b.dataset.target][1];
    const mapped = evs.some(e => MAP[e]);
    b.classList.toggle("mapped", mapped);
    let what = mapped ? "runs a command" : "";
    if (b.dataset.target.startsWith("k")) {          // keypad: show tap and/or hold
      const tap = !!MAP[evs[0]], hold = !!MAP[evs[1]], badge = b.querySelector(".badge");
      badge.className = "badge morse";
      badge.innerHTML = (tap ? '<i class="dot"></i>' : "") + (hold ? '<i class="dash"></i>' : "");
      what = tap && hold ? "tap and hold run commands" : tap ? "tap runs a command" : hold ? "hold runs a command" : "";
    }
    b.title = (b.getAttribute("aria-label") || "") + (what ? " · " + what : "");
    b.setAttribute("aria-pressed", b.dataset.target === current);
  });
}
function phoneLights(s) {          // mirror the phone's own lights on the drawn phone
  const q = t => document.querySelector(`[data-target="${t}"]`);
  if (!q("speaker")) return;
  const on = s.connected && s.active;
  q("speaker").classList.toggle("lit", on && s.route === "speaker");
  q("headset").classList.toggle("lit", on && s.route === "headset");
  q("mute").classList.toggle("lit", s.connected && s.muted);
  q("handset").classList.toggle("up", on && s.route === "handset");
  q("k1").classList.toggle("msgon", s.connected && s.message_led);
  const led = LED[s.presence], icon = $("presence-icon");
  icon.classList.toggle("lit", s.connected && !!led);
  if (led) {
    const [c1, c2] = [C[led[0]], C[led[1]]], fade = !!led[2];
    // two-colour patterns: left arrow one colour, right arrow the other; fades: top to bottom
    $("led-a").style.stopColor = c1; $("led-b").style.stopColor = c2;
    $("arrow-l").style.setProperty("--lc", fade ? "url(#led-grad)" : c1);
    $("arrow-r").style.setProperty("--lc", fade ? "url(#led-grad)" : c2);
    icon.style.setProperty("--glow", c1);
  }
}
function drawEditor() {
  const [name, evs] = TARGETS[current];
  const ed = $("editor");
  const n = evs.filter(e => MAP[e]).length;
  ed.innerHTML = `<h3>${esc(current.startsWith("k") ? "Key " + name : name)}</h3>
    <p class="hint">${n ? `${n} of ${evs.length} action${evs.length > 1 ? "s" : ""} set` : "Does nothing yet"}</p>`;
  evs.forEach(ev => {
    let [lbl, note] = label(ev);
    if (/^key_.+_long$/.test(ev)) [lbl, note] = ["Held for 1.5 s", "when set, Pressed runs on release instead, so holding runs only this"];
    else if (/^key_/.test(ev)) [lbl, note] = ["Pressed", ""];
    const row = document.createElement("div"); row.className = "erow";
    row.innerHTML = `<label for="cmd-${ev}">${esc(lbl)}${note ? `<small>${esc(note)}</small>` : ""}</label>
      <input type="text" class="cmd" id="cmd-${ev}" placeholder="Command to run" spellcheck="false">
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
  $("conn").classList.toggle("on", connected);
  $("conn-text").textContent = connected ? "Connected" : "Not connected";
  $("lcd").classList.toggle("off", !connected);
  $("l1").textContent = connected ? s.display[0] : "";
  $("l2").textContent = connected ? s.display[1] : "";
  const dome = $("dome"), bg = ledBg(s.presence);
  dome.style.background = bg || ""; dome.classList.toggle("lit", !!bg);
  dome.style.setProperty("--glow", bg ? C[LED[s.presence][0]] : "transparent");
  $("presence-name").textContent = bg ? "Presence light · " + pretty(s.presence) : "Presence light off";
  const where = {handset: "Handset in use", speaker: "Speaker in use", headset: "Headset in use"};
  $("state").textContent = !connected ? "Not connected" : (s.active ? (where[s.route] || "In use") : "Idle");
  $("lamp-mute").classList.toggle("on", s.muted);
  $("lamp-mic").classList.toggle("on", s.mic_open);
  $("lamp-msg").classList.toggle("on", s.message_led);
  phoneLights(s);
  const v = Math.round((s.volume || 0) * 100);
  $("vol").style.width = v + "%"; $("vol-n").textContent = connected ? v + "%" : "–";
  inCall = s.active && s.route === "speaker";
  $("call-btn").textContent = inCall ? "End speaker call" : "Start call on speaker";
  $("call-btn").disabled = !connected || (s.active && !inCall);
  $("mute-btn").textContent = s.muted ? "Unmute" : "Mute";
  $("mute-btn").disabled = !connected;
  document.querySelectorAll(".swatch").forEach(b => b.setAttribute("aria-pressed", b.dataset.name === s.presence));
  $("msg-led").checked = s.message_led;
  const a = s.audio;
  const st = (found, muted) => found ? `<span class="tag${muted ? "" : " on"}">${muted ? "muted" : "live"}</span>` : `<span class="tag">not found</span>`;
  $("audio-now").innerHTML = `<dt>Phone mic</dt><dd>${st(a.source, a.mic_muted)}</dd>
    <dt>Phone speaker</dt><dd>${st(a.sink, a.speaker_muted)}</dd>` +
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
  $("info").innerHTML = `<dt>Model</dt><dd>${esc(i.product || "?")}</dd><dt>Serial</dt><dd>${esc(i.serial || "?")}</dd>
    <dt>Firmware</dt><dd>${esc(i.firmware || "?")}</dd><dt>On since</dt><dd>${since}</dd>`;
  if (!loaded) {
    loaded = true;
    buildKeys(s.events, s.config.keys);
    const d = s.config.display;
    $("idle1").value = d.idle[0] || ""; $("idle2").value = d.idle[1] || "";
    $("act1").value = d.active[0] || ""; $("act2").value = d.active[1] || "";
    $("a-control").checked = s.config.audio.control;
    $("a-hook").checked = s.config.audio.mute_sink_on_hook;
    $("a-default").checked = s.config.audio.keep_system_default;
    $("a-teach").checked = s.config.audio.teach_browsers !== false;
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
$("feed-clear").onclick = () => { $("feed").innerHTML = '<li id="feed-empty">Press a key or lift the handset.</li>'; };
function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function addLog(line) {
  const box = $("log"), atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  const m = line.match(/^(?:\d{4}-\d\d-\d\d )?(\d\d:\d\d:\d\d) ?(.*)$/);
  const div = document.createElement("div");
  const ts = document.createElement("span"); ts.className = "ts"; ts.textContent = m ? m[1] : "";
  const body = document.createElement("span"); body.textContent = m ? m[2] : line;
  if (/^(\[|cx300d|Connected|Connection|Control panel)/.test(body.textContent)) body.className = "ev";
  div.append(ts, body); box.appendChild(div);
  while (box.children.length > 2000) box.firstChild.remove();
  if (atEnd) box.scrollTop = box.scrollHeight;
}

function listen() {
  const es = new EventSource("/api/events?token=" + encodeURIComponent(TOKEN));
  es.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.type === "event") {
      feed(`<time>${d.time}</time><span>${esc(label(d.name)[0])}</span>${d.command ? `<small>${esc(d.command)}</small>` : ""}`);
      const key = document.querySelector(`[data-target="${TARGET_OF[d.name]}"]`);
      if (key) { key.classList.remove("flash"); void key.offsetWidth; key.classList.add("flash"); }
      refresh();
    } else if (d.type === "log") { addLog(d.line); }
    else { feed(`<time>${d.time}</time><span>${d.type === "connected" ? "Phone connected" : "Phone disconnected"}</span>`); refresh(); }
  };
}

const now = () => new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false});
$("save-keys").onclick = () => {
  const keys = {};
  Object.entries(MAP).forEach(([e, v]) => { if (v && v.trim()) keys[e] = v.trim(); });
  act({action: "save", config: {keys}}).then(r => { if (r.ok) { $("keys-saved").textContent = "Saved " + now(); drawEditor(); } });
};
document.addEventListener("click", e => {
  const ev = e.target.dataset?.test; if (!ev) return;
  const v = ($("cmd-" + ev)?.value || "").trim();
  if (v) act({action: "test_command", command: v}).then(() => feed(`<time>${now()}</time><span>Test</span><small>${esc(v)}</small>`));
});
$("save-display").onclick = () => act({action: "save", config: {display: {
  idle: [$("idle1").value, $("idle2").value], active: [$("act1").value, $("act2").value]}}})
  .then(r => { if (r.ok) $("display-saved").textContent = "Saved " + now(); });
$("show-now").onclick = () => act({action: "display", top: $("now1").value, bottom: $("now2").value});
$("restore").onclick = () => act({action: "restore_display"});
$("msg-led").onchange = e => act({action: "message_led", on: e.target.checked});
["a-control", "a-hook", "a-default", "a-teach"].forEach(id => $(id).onchange = () => act({action: "save", config: {audio: {
  control: $("a-control").checked, mute_sink_on_hook: $("a-hook").checked,
  keep_system_default: $("a-default").checked, teach_browsers: $("a-teach").checked}}}));
$("route").onchange = e => act({action: "save", config: {audio: {
  route_streams: e.target.value.split(",").map(x => x.trim()).filter(Boolean)}}});
$("out-dev").onchange = e => act({action: "set_default", kind: "sink", name: e.target.value});
$("in-dev").onchange = e => act({action: "set_default", kind: "source", name: e.target.value});
$("phone-sel").onchange = e => act({action: "select_phone", path: e.target.value});
$("spk-sel").onchange = e => act({action: "phone_audio", kind: "sink", name: e.target.value});
$("mic-sel").onchange = e => act({action: "phone_audio", kind: "source", name: e.target.value});
$("reload-audio").onclick = () => act({action: "reload_audio"}).then(r => { if (r.ok) feed(`<time>${now()}</time><span>Phone audio reconnected</span>`); });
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
    if (t.id === "t-log") { const l = $("log"); l.scrollTop = l.scrollHeight; }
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
