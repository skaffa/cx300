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
  /* Neutral greys, almost no colour: colour only where it means something (the phone's
     lights, live / error). Filled cards without outlines on a slightly darker page. */
  --side: #171717;                  /* the navigation */
  --bg: #1f1f1f;                    /* the page */
  --card: #2a2a2a;                  /* filled cards */
  --panel: #2a2a2a;
  --raised: #343434;
  --hover: #3b3b3b;
  --field: #242424;
  --line: #363636;
  --line-2: #454545;
  --stripe: rgba(255,255,255,.035);  /* every other row of a list */
  --text: #ececec;
  --muted: #a3a3a3;
  --faint: #757575;
  --white: #f4f4f4;                 /* the one primary button per page, an active switch */
  --accent: #f2a83c;                /* the amber of the phone's lit keys */
  --accent-dim: rgba(242,168,60,.2);
  --focus: rgba(255,255,255,.4);
  --off: #3d3d3d;                   /* an unlit lamp, an off switch */
  --ok-dim: rgba(61,220,151,.1); --ok-line: rgba(61,220,151,.35);
  --danger-dim: rgba(255,93,82,.1); --danger-line: rgba(255,93,82,.3); --danger-text: #ffb3ad;
  --r-s: 4px;                       /* code, screen previews */
  --r-m: 8px;                       /* fields, list items, chips */
  --r-l: 12px;                      /* cards */
  --pill: 999px;                    /* buttons, tags, filters */
  --shadow-pop: 0 12px 32px -8px rgba(0,0,0,.6);
  --ease: cubic-bezier(.2, 0, 0, 1);
  --t-fast: .12s; --t: .2s;
  --green: #3ddc97; --red: #ff5d52; --orange: #ff9a3c; --yellow: #f4d03f; --lime: #b5e35a;
  --mono: "JetBrains Mono", "DejaVu Sans Mono", "Noto Sans Mono", ui-monospace, monospace;
  --col: 190px;                     /* one label column for every form */
  font: 14px/1.5 system-ui, Cantarell, "Noto Sans", "Segoe UI", sans-serif;
  color: var(--text);
  -webkit-font-smoothing: antialiased;
}
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); }
[hidden] { display: none !important; }
h1, h2, h3 { margin: 0; font-weight: 600; }
p { margin: 0; }
a { color: #7db4ff; }
button, input, select { font: inherit; color: inherit; }
:focus-visible { outline: none; box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--focus); }

button {
  height: 34px; padding: 0 16px; border-radius: var(--pill); border: 1px solid var(--line-2);
  background: transparent; cursor: pointer; white-space: nowrap; font-weight: 500;
  transition: background var(--t-fast) var(--ease), border-color var(--t-fast) var(--ease);
}
button:hover { background: var(--raised); }
button:disabled { opacity: .4; cursor: default; }
button.primary { background: var(--white); border-color: transparent; color: #141414; }
button.primary:hover { background: #fff; }
button.quiet { background: transparent; border-color: transparent; color: var(--muted); height: 30px; padding: 0 12px; }
button.quiet:hover { color: var(--text); background: var(--raised); }
input[type=text], input[type=number], select {
  height: 36px; padding: 0 12px; border-radius: var(--r-m); border: 1px solid var(--line-2);
  background: var(--field); width: 100%; min-width: 0; transition: border-color var(--t-fast) var(--ease);
}
input[type=text]:hover, input[type=number]:hover, select:hover { border-color: #5a5a5a; }
input[type=text]:focus-visible, input[type=number]:focus-visible, select:focus-visible { border-color: #8a8a8a; box-shadow: none; }
input[type=text]::placeholder { color: var(--faint); }
select { appearance: none; -webkit-appearance: none; padding-right: 32px; cursor: pointer;
  background: var(--field) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23a3a3a3' stroke-width='1.5'/%3E%3C/svg%3E") no-repeat right 12px center; }
option { background: var(--card); }
input.cmd { font-family: var(--mono); font-size: 12.5px; }
.hint { color: var(--muted); font-size: 13px; }
.hint:empty { display: none; }
.saved { color: var(--faint); font-size: 13px; }
.saved:empty { display: none; }
code { font: 12.5px var(--mono); padding: 1px 6px; border-radius: var(--r-s); background: var(--raised); color: var(--text); }

/* ---- shell: navigation on the left, one centred column of pages ---- */
.app { height: 100vh; }
.layout { display: grid; grid-template-columns: 236px minmax(0, 1fr); height: 100%; min-height: 0; }
.side { display: flex; flex-direction: column; min-height: 0; background: var(--side); padding: 22px 12px 16px; }
.brand { display: flex; align-items: center; gap: 10px; padding: 0 10px 24px; }
.brand h1 { font-size: 18px; font-weight: 700; letter-spacing: -.01em; }
.mark { width: 24px; height: 24px; border-radius: 6px; border: 1px solid var(--line-2); position: relative; flex: none;
  background: linear-gradient(180deg, #2c2c2c, #1c1c1c); }
.mark::before { content: ""; position: absolute; left: 4px; right: 4px; top: 5px; height: 6px; border-radius: 1.5px; background: #dfe6f3; }
.mark::after { content: ""; position: absolute; left: 6px; top: 14px; width: 10px; height: 3px;
  background: radial-gradient(circle, var(--muted) 1px, transparent 1.4px) 0 0 / 3.4px 3px; }
.nav { display: flex; flex-direction: column; gap: 2px; flex: 1; min-height: 0; overflow: auto; scrollbar-width: none; }
.nav button { display: flex; align-items: center; justify-content: flex-start; gap: 12px; height: 42px; padding: 0 12px;
  border: 0; border-radius: 10px; background: none; color: var(--text); font-weight: 400; text-align: left; flex: none; }
.nav button svg { width: 19px; height: 19px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.6;
  stroke-linecap: round; stroke-linejoin: round; color: var(--muted); }
.nav button:hover { background: #222; }
.nav button[aria-selected=true] { background: var(--raised); }
.nav button[aria-selected=true] svg { color: var(--text); }
.nav .low { margin-top: auto; }
.side-foot { margin-top: 10px; padding: 14px 12px 2px; border-top: 1px solid var(--line); }
.conn { display: flex; align-items: center; gap: 10px; color: var(--muted); font-size: 13px; }
.conn i { width: 8px; height: 8px; border-radius: 50%; background: var(--faint); flex: none; }
.conn.on i { background: var(--green); }
.conn.on { color: var(--text); }
.main { min-width: 0; min-height: 0; overflow: auto; }

.banner, .warnbar { max-width: 1060px; margin: 20px auto 0; padding: 12px 16px; border-radius: var(--r-l); font-size: 13.5px; line-height: 1.45; }
.banner { background: var(--danger-dim); color: var(--danger-text); display: none; }
.banner.show { display: block; }
.warnbar { background: rgba(242,168,60,.1); color: #ffd08a; }
.warnbar.bad { background: var(--danger-dim); color: var(--danger-text); }
.warnbar b { color: var(--text); }

.pane { padding: 40px 40px 64px; }
.pane > .wrap { max-width: 940px; margin: 0 auto; }
.page-h { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; margin-bottom: 28px; }
.page-h h2 { font-size: 26px; font-weight: 500; letter-spacing: -.01em; }
.page-h p { color: var(--muted); margin-top: 8px; max-width: 72ch; }
.page-h .toolbar { margin: 0; flex: none; min-height: 0; }

/* ---- cards ---- */
.card, .group { background: var(--card); border-radius: var(--r-l); padding: 20px 24px; }
.group { margin-bottom: 16px; }
.cards { display: grid; gap: 14px; margin-bottom: 14px; }
.cards.home { grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) minmax(0, 1fr); }
.card-h { display: flex; align-items: center; justify-content: space-between; min-height: 24px; margin-bottom: 16px; font-size: 14px; }
.big { font-size: 32px; font-weight: 500; letter-spacing: -.01em; line-height: 1.15; margin-bottom: 18px; }
.big small { margin-left: 6px; font-size: 15px; font-weight: 400; color: var(--muted); letter-spacing: 0; }
.home-actions { margin-bottom: 14px; }

/* ---- the phone's state ---- */
.bezel { padding: 6px; border-radius: 10px; background: #1a1a1a; border: 1px solid #333;
  box-shadow: inset 0 2px 5px rgba(0,0,0,.6); }
.lcd { padding: 8px 12px; border-radius: 3px; background: linear-gradient(180deg, #f7f9fd, #e6ebf3);
  color: #3b4a7a; font: 400 17px/1.45 "DejaVu Sans", "Noto Sans", "Verdana", sans-serif; letter-spacing: .01em;
  box-shadow: inset 0 0 0 1px rgba(0,0,0,.18), inset 0 2px 5px rgba(0,0,0,.15), 0 0 22px -6px rgba(220,230,255,.45); }
.lcd div { white-space: pre; min-height: 1.45em; overflow: hidden; text-overflow: ellipsis; }
.lcd.off { background: #252525; color: transparent; box-shadow: inset 0 2px 6px rgba(0,0,0,.6); }
.status { display: flex; align-items: center; gap: 12px; }
.dome { width: 16px; height: 16px; flex: none; border-radius: 50%; background: var(--off);
  box-shadow: inset 0 1px 1px rgba(255,255,255,.08); }
.dome.lit { box-shadow: 0 0 0 4px rgba(255,255,255,.04), 0 0 14px var(--glow, transparent); }
.state { font-size: 22px; font-weight: 500; line-height: 1.2; }
.sub { color: var(--muted); font-size: 13px; }
.lamps { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 18px; }
.lamp { display: flex; align-items: center; gap: 7px; color: var(--faint); font-size: 13px;
  transition: color var(--t-fast) var(--ease); }
.lamp i { width: 7px; height: 7px; border-radius: 50%; background: var(--off); flex: none; }
.lamp.on { color: var(--text); }
.lamp.on i { background: var(--c); box-shadow: 0 0 8px var(--c); }
.meter { height: 6px; background: var(--raised); border-radius: 3px; overflow: hidden; }
.meter b { display: block; height: 100%; background: var(--text); border-radius: 3px;
  transform: scaleX(0); transform-origin: left; transition: transform var(--t) var(--ease); }

/* ---- live feed ---- */
.card.live { padding-bottom: 8px; }
.card.live .card-h { margin-bottom: 4px; }
.feedwrap { position: relative; height: 320px; }
.feed { position: absolute; inset: 0; overflow: auto; list-style: none; margin: 0; padding: 0; }
.feed li { display: grid; grid-template-columns: 86px 1fr; gap: 0 8px; padding: 9px 12px; margin: 0 -12px; border-radius: 6px; }
/* zebra stripes instead of rules between rows */
.feed li:nth-child(even), .vrow:nth-child(odd of .vrow), .log div:nth-child(even) { background: var(--stripe); }
.feed li:first-child { animation: in .4s var(--ease); }
@keyframes in { from { background: rgba(255,255,255,.05); } }
.feed li#feed-empty { display: block; color: var(--faint); border: 0; animation: none; padding-top: 10px; }
.feed time { color: var(--faint); font: 12px/1.6 var(--mono); }
.feed small { grid-column: 2; color: var(--muted); font: 12px/1.5 var(--mono); overflow-wrap: anywhere; }

/* ---- forms ---- */
.group > h3, .list-h h3 { font-size: 15px; font-weight: 500; color: var(--text); margin-bottom: 14px; }
.group > .hint { margin: -8px 0 14px; max-width: 64ch; }
.toolbar { display: flex; justify-content: flex-end; align-items: center; gap: 10px; min-height: 34px; margin: -8px 0 8px; }
.field { display: grid; grid-template-columns: var(--col) minmax(0, 1fr); gap: 16px; align-items: center; padding: 6px 0; }
.field > label, .field > .lbl { color: var(--muted); }
.field:has(.prev) { align-items: start; }
.field:has(.prev) > .lbl { padding-top: 8px; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
label.tog { display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 9px 0; cursor: pointer; }
label.tog small { display: block; color: var(--muted); font-size: 13px; margin-top: 2px; }
input.sw { appearance: none; -webkit-appearance: none; margin: 0; flex: none; cursor: pointer;
  width: 36px; height: 20px; border-radius: 10px; background: var(--off); position: relative; transition: background var(--t-fast) var(--ease); }
input.sw::after { content: ""; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px;
  border-radius: 50%; background: #9a9a9a; transition: transform var(--t-fast) var(--ease), background var(--t-fast) var(--ease); }
input.sw:checked { background: var(--white); }
input.sw:checked::after { transform: translateX(16px); background: #1f1f1f; }
dl { display: grid; grid-template-columns: var(--col) minmax(0, 1fr); column-gap: 16px; margin: 0; }
dt, dd { padding: 6px 0; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tag { display: inline-flex; align-items: center; gap: 6px; padding: 1px 9px; border-radius: var(--pill); font-size: 12px;
  background: var(--raised); color: var(--muted); white-space: nowrap; }
.tag.on { color: var(--text); }
.tag.on::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--green); }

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
  transition: transform var(--t) var(--ease), box-shadow var(--t) var(--ease); }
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
  display: grid; place-items: center; transition: transform .06s var(--ease), box-shadow .06s var(--ease), color var(--t) var(--ease); }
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
/* selection is panel chrome (white), so it never looks like one of the phone's amber lights */
.key[aria-pressed=true] { border-color: rgba(255,255,255,.9); box-shadow: 0 0 0 3px rgba(255,255,255,.16), 0 2px 0 #25282c; }
.handset[aria-pressed=true] { border-color: rgba(255,255,255,.9); box-shadow: 0 0 0 3px rgba(255,255,255,.16); }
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
  background: var(--text) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M9 2.5L4.5 9h3l-.8 4.5L11.5 7h-3z' fill='%230b0c0e'/%3E%3C/svg%3E") center / 12px no-repeat;
  box-shadow: 0 0 0 2px var(--bg), 0 2px 6px rgba(0,0,0,.5); display: none; pointer-events: none; }
.mapped > .badge { display: block; }
/* keypad keys: morse, a dot for a tap command and a dash for a held command */
.badge.morse { width: auto; min-width: 16px; padding: 0 4px; border-radius: var(--pill); background-image: none;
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
.key.flash, .handset.flash { animation: flash .6s var(--ease); }
@keyframes flash { from { background: #5b6068; } }
.mapper .editor { background: var(--card); border-radius: var(--r-l); padding: 20px 24px 14px; }
.editor h3 { font-size: 20px; font-weight: 500; margin-bottom: 4px; }
.erow { display: grid; grid-template-columns: 1fr auto; gap: 6px 8px; padding: 10px 0; }
.erow:first-of-type { margin-top: 10px; }
.erow label { grid-column: 1 / -1; font-weight: 500; }
.erow label small { margin-left: 8px; color: var(--faint); font-size: 12px; font-weight: 400; }
.editor + .hint { margin-top: 14px; max-width: 60ch; }

/* ---- actions ---- */
.pane > .wrap.wide { max-width: 1060px; }
.act-layout { display: grid; grid-template-columns: 230px minmax(0, 1fr); gap: 36px; align-items: start; }
.list-h { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.list-h h3 { margin-bottom: 0; }
.act-list ul { list-style: none; margin: 0 0 26px; padding: 0; display: grid; gap: 2px; }
.act-list li.empty { color: var(--faint); font-size: 12px; padding: 6px 0; }
.item { width: 100%; height: auto; min-height: 38px; padding: 8px 12px; border-radius: var(--r-m); display: flex; align-items: center; justify-content: space-between;
  gap: 8px; text-align: left; background: transparent; border-color: transparent; color: var(--muted); }
.item:hover { color: var(--text); }
.item[aria-current=true] { background: var(--raised); color: var(--text); }
.item small { color: var(--faint); font-size: 11px; white-space: nowrap; }
.var { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 8px; align-items: center; padding: 6px 0 6px 2px; border-top: 1px solid var(--line); }
.var code { background: none; padding: 0; color: var(--text); overflow: hidden; text-overflow: ellipsis; }
.var input[type=number], .var input[type=text] { width: 84px; height: 28px; }
.var .x { width: 26px; padding: 0; }
.var-add { display: grid; grid-template-columns: minmax(0, 1fr) 92px; gap: 6px; margin-top: 8px; }
.var-add button { grid-column: 1 / -1; }
.act-top { display: flex; gap: 10px; align-items: center; margin-bottom: 6px; }
.act-top input { font-size: 17px; font-weight: 500; height: 40px; }
.act-top .row { flex: none; }
#act-used { margin-bottom: 18px; }
.empty-state { padding: 32px; border-radius: var(--r-l); background: var(--card); color: var(--muted); }
.empty-state h3 { color: var(--text); margin-bottom: 6px; font-size: 16px; font-weight: 500; }
.bind { display: grid; grid-template-columns: minmax(150px, 210px) minmax(0, 1fr); gap: 8px; }
.bind.solo { grid-template-columns: minmax(150px, 1fr); }

/* ---- blocks ---- */
.pane > .wrap.full { max-width: none; }
.act-layout.blocks { grid-template-columns: 200px 250px minmax(0, 1fr); gap: 28px; }
.palette { position: sticky; top: 0; align-self: start; max-height: calc(100vh - 140px); overflow: auto; display: grid; gap: 12px;
  align-content: start; padding: 2px 6px 12px 2px; border-radius: var(--r-l); transition: background var(--t-fast) var(--ease), box-shadow var(--t-fast) var(--ease); --ws: var(--bg); }
.palette.trash { background: var(--danger-dim); box-shadow: inset 0 0 0 1px var(--danger-line); }
.palette.trash::before { content: "Drop to remove"; position: sticky; top: 0; z-index: 5; padding: 6px 10px; border-radius: var(--r-m);
  background: #3a1d1b; color: var(--danger-text); font-size: 12px; text-align: center; }
.pal-g { display: flex; align-items: center; gap: 7px; margin: 10px 0 1px; font-size: 11px; font-weight: 600; color: var(--muted); }
.pal-g:first-child { margin-top: 0; }
.pal-g i { width: 8px; height: 8px; border-radius: 2px; background: var(--c); }
/* Blocks are solid shapes without outlines. The tab under a block and the notch in the top of
   the next one are the same trapezoid, so they fit exactly. */
.blk { --c: var(--accent); --fill: color-mix(in srgb, var(--c) 34%, #14171b); position: relative; border-radius: 7px;
  color: #f3f4f6; background: var(--fill); box-shadow: inset 0 -2px 0 rgba(0,0,0,.22), inset 0 1px 0 rgba(255,255,255,.06); }
.blk::before, .blk::after { content: ""; position: absolute; left: 14px; width: 26px; height: 6px; pointer-events: none;
  clip-path: polygon(0 0, 100% 0, calc(100% - 6px) 100%, 6px 100%); }
.blk::before { top: 0; background: var(--ws, var(--bg)); z-index: 1; }
.blk::after { top: 100%; background: var(--fill); z-index: 3; }
.blk.hat { border-radius: 18px 18px 8px 8px; }
.blk.hat::before { display: none; }
.blk-h { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 7px; min-height: 40px; padding: 7px 34px 7px 12px;
  font-size: 12px; cursor: grab; touch-action: none; user-select: none; -webkit-user-select: none; position: relative; z-index: 2; }
.blk.hat .blk-h { cursor: default; padding-top: 10px; }
.blk.hat b { font-weight: 600; }
.blk-h:focus-visible { outline: 2px solid var(--c); outline-offset: 2px; box-shadow: none; }
.blk-h select, .blk-h input { height: 26px; padding: 0 8px; border-radius: var(--r-m); font-size: 12px; width: auto; max-width: 100%;
  background-color: rgba(0,0,0,.3); border-color: transparent; color: #fff; }
.blk-h select:hover, .blk-h input:hover { border-color: rgba(255,255,255,.18); }
.blk-h select { padding-right: 24px; background-position: right 8px center; }
.blk-h .ins { display: inline-block; }
.blk-h .ins > input { padding-right: 32px; }
.blk-h .vbtn { height: 20px; top: 3px; width: 26px; font-size: 11px; }
.blk-x { position: absolute; right: 6px; top: 8px; width: 24px; height: 24px; padding: 0; border: 0; background: transparent;
  color: rgba(255,255,255,.45); opacity: 0; transition: opacity var(--t-fast) var(--ease); }
.blk-h:hover .blk-x, .blk-h:focus-within .blk-x { opacity: 1; }
.blk-x:hover { color: #fff; background: rgba(0,0,0,.25); }
.blk-x svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }
.bsw { display: inline-flex; align-items: center; gap: 6px; padding: 2px 8px 2px 4px; border-radius: var(--r-m);
  background: rgba(0,0,0,.3); font-size: 12px; cursor: pointer; }
.bsw input.sw { width: 26px; height: 15px; } .bsw input.sw::after { width: 11px; height: 11px; }
.bsw input.sw:checked::after { transform: translateX(11px); }
.chip { padding: 2px 8px; border-radius: var(--r-m); background: rgba(0,0,0,.28); font-size: 11px; color: rgba(255,255,255,.85);
  max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.blk.pal { cursor: grab; }
.blk.pal .blk-h { min-height: 34px; padding: 5px 10px; font-size: 12px; }
.blk.pal:hover { --fill: color-mix(in srgb, var(--c) 44%, #14171b); }
.blk.pal:focus-visible { outline: 2px solid var(--c); outline-offset: 2px; box-shadow: none; }
.script { --ws: var(--card); padding: 22px 24px 40px; border-radius: var(--r-l); min-height: 320px;
  background: var(--card) radial-gradient(circle, rgba(255,255,255,.06) 1px, transparent 1.3px) 0 0 / 18px 18px; }
.script .blk { max-width: 640px; }
.slot { display: grid; gap: 0; min-height: 10px; }
.slot.main { padding-bottom: 14px; }
.slot-empty { margin: 10px 0 0; padding: 12px; border: 1px dashed var(--line-2); border-radius: var(--r-m); color: var(--faint); font-size: 12px; max-width: 320px; }
/* If blocks: a mouth for blocks of their own. Inside it the first block has no notch and the
   last no tab, so nothing pokes into the "otherwise" bar or the bottom of the If. */
.blk.c { padding-bottom: 0; }
.c-body { margin-left: 16px; min-height: 30px; position: relative; z-index: 2; background: var(--ws); }
.c-body + .c-mid, .c-body + .c-foot { border-top-left-radius: 6px; }
.c-body .slot > .blk:first-child::before, .c-body .slot > .blk:last-child::after { display: none; }
.c-body .slot > .blk:first-child { border-top-left-radius: 0; }
.c-body .slot > .blk:last-child { border-bottom-left-radius: 0; }
.c-body .slot-empty { margin: 0; padding: 8px 12px; border: 0; color: rgba(255,255,255,.35); }
.c-mid { padding: 7px 12px; font-size: 12px; color: rgba(255,255,255,.7); position: relative; z-index: 2; }
.c-foot { height: 16px; }
.blk.dragging { opacity: .3; }
.blk.ghost { position: fixed; z-index: 100; pointer-events: none; opacity: .95; transform: rotate(1.2deg);
  box-shadow: var(--shadow-pop); --ws: var(--panel); }
body.dragging-blk, body.dragging-blk * { cursor: grabbing !important; }
#drop-ind { position: fixed; z-index: 90; height: 4px; border-radius: 2px; background: var(--accent);
  pointer-events: none; }
@media (max-width: 1280px) {
  .act-layout.blocks { grid-template-columns: 220px minmax(0, 1fr); }
  .act-layout.blocks .act-list { grid-column: 1; grid-row: 1; }
  .act-layout.blocks .palette { grid-column: 1; grid-row: 2; position: static; max-height: 420px; }
  .act-layout.blocks #action-editor { grid-column: 2; grid-row: 1 / span 2; }
}

/* ---- variables ---- */
.vrow { display: grid; grid-template-columns: var(--col) minmax(0, 1fr) auto; gap: 16px; align-items: center; padding: 9px 12px; margin: 0 -12px; border-radius: 6px; }
.vname { height: auto; padding: 2px 0; border: 0; background: none; font: 12px var(--mono); color: var(--text); text-align: left; justify-self: start; }
.vname:hover { background: none; color: var(--accent); }
.vdesc { color: var(--muted); min-width: 0; }
.vval { font: 12px var(--mono); color: var(--text); text-align: right; max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.vval:empty::before { content: "–"; color: var(--faint); }
.vgroup { margin-top: 22px; padding-bottom: 6px; font-size: 13px; color: var(--muted); }
.vctl { display: flex; align-items: center; gap: 8px; min-width: 0; }
.vctl input[type=number] { width: 110px; } .vctl input[type=text] { max-width: 280px; }
.cmdvar { display: grid; grid-template-columns: minmax(0, 1fr) 96px auto; gap: 8px; align-items: center; min-width: 0; }
.cmdvar .out { grid-column: 1 / -1; font: 12px var(--mono); color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cmdvar .out b { color: var(--text); font-weight: 400; }
.var-add { display: grid; grid-template-columns: minmax(0, 200px) 160px minmax(0, 1fr) auto; gap: 8px; margin: 8px 0 4px; align-items: center; }
.var-add #var-cmd-wrap { display: grid; grid-template-columns: minmax(0, 1fr) 90px; gap: 8px; }
.ins { position: relative; display: block; min-width: 0; }
.ins > input { padding-right: 36px; }
.vbtn { position: absolute; right: 3px; top: 3px; height: 26px; width: 30px; padding: 0; font: 12px var(--mono); color: var(--muted);
  background: transparent; border-color: transparent; }
.vbtn:hover { color: var(--accent); background: var(--raised); }
#var-pop { position: fixed; z-index: 50; width: 320px; max-height: 360px; overflow: auto; padding: 6px; border-radius: var(--r-l);
  background: var(--panel); border: 1px solid var(--line-2); box-shadow: var(--shadow-pop); }
#var-pop input { margin-bottom: 6px; }
#var-pop .g { padding: 8px 8px 4px; font-size: 11px; font-weight: 600; color: var(--faint); }
#var-pop button { width: 100%; height: auto; padding: 7px 10px; border-radius: var(--r-m); display: flex; justify-content: space-between; gap: 10px;
  background: transparent; border-color: transparent; text-align: left; }
#var-pop button:hover, #var-pop button.on { background: var(--raised); }
#var-pop button code { background: none; padding: 0; }
#var-pop button span { color: var(--faint); font: 11px var(--mono); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
/* as wide as a line on the phone: 236 px (report 0x0A), which in this font holds what the phone
   holds at its normal font size, ~30 lowercase letters; longer text ends in "…" like there */
.prev { margin-top: 8px; display: grid; padding: 5px 10px; border-radius: var(--r-s); width: 256px; box-sizing: border-box;
  background: linear-gradient(180deg, #f2f5fb, #e2e7f0); color: #3b4a7a; font: 13px/1.4 "DejaVu Sans", "Noto Sans", sans-serif; }
.prev div { white-space: pre; min-height: 1.4em; overflow: hidden; text-overflow: ellipsis; }
.prev .r { display: flex; gap: 10px; white-space: normal; }
/* like the phone: the left text takes the room it needs, the right one gets what's left */
.prev .r span { flex: none; max-width: 100%; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: pre; }
.prev .r span + span { flex: 1 1 0; text-align: right; }
/* a screen: which layout (segmented, like a currency switch), its texts, a preview */
.scr-field { align-items: start; padding: 10px 0; }
.scr-field > .lbl { padding-top: 6px; }
.seg { display: inline-flex; gap: 2px; padding: 3px; border-radius: var(--pill); background: var(--field); margin-bottom: 10px; }
.seg button { height: 28px; padding: 0 12px; border: 0; color: var(--muted); font-weight: 400; }
.seg button[aria-pressed=true] { background: var(--raised); color: var(--text); }
.slots { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 8px; }
.slots .t, .slots .b { grid-column: 1 / -1; }
.slots .t, .slots .tl, .slots .tr { grid-row: 1; }
.slots .b, .slots .bl, .slots .br { grid-row: 2; }
.slots .tl, .slots .bl { grid-column: 1; }
.slots .tr, .slots .br { grid-column: 2; }

/* ---- triggers ---- */
.trig { border-radius: var(--r-l); background: var(--card); margin-bottom: 14px; }
.trig.off { opacity: .55; }
.trig-h { display: flex; align-items: center; gap: 8px; padding: 14px 16px 12px 20px; border-bottom: 1px solid var(--line); }
button.x svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; }
.trig-h .trig-name { flex: 1; min-width: 0; height: 32px; font-size: 15px; font-weight: 500; background: transparent; border-color: transparent; padding: 0 6px; }
.trig-h .trig-name:hover, .trig-h .trig-name:focus { border-color: var(--line-2); }
.trig-b { display: grid; grid-template-columns: var(--col) minmax(0, 1fr); gap: 10px 16px; align-items: center; padding: 16px 24px 20px; }
.trig-b > label:not(.bsw) { color: var(--muted); }
.trig-b .bsw { background: none; padding-left: 0; justify-self: start; }
.trig-state.on { border-color: var(--ok-line); color: var(--green); background: var(--ok-dim); }

/* ---- lights ---- */
.swatches { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 8px; }
.swatch { height: auto; min-height: 52px; display: flex; align-items: center; gap: 10px; padding: 10px 14px; text-align: left;
  font-size: 13px; line-height: 1.25; color: var(--muted); background: var(--raised); border: 1px solid transparent;
  border-radius: var(--r-m); white-space: normal; }
.swatch:hover { color: var(--text); }
.swatch span.d { width: 16px; height: 16px; border-radius: 50%; background: var(--off); flex: none; }
.swatch[aria-pressed=true] { border-color: var(--white); color: var(--text); background: var(--hover); }

/* ---- log ---- */
.logcard { position: relative; height: calc(100vh - 210px); min-height: 360px; padding: 0; }
.log { position: absolute; inset: 0; overflow: auto; padding: 16px 20px; font: 12px/1.7 var(--mono); color: var(--muted); }
.log div { white-space: pre-wrap; overflow-wrap: anywhere; padding: 0 8px 0 82px; text-indent: -74px; margin: 0 -8px; border-radius: 4px; }
.log .ts { color: var(--faint); display: inline-block; width: 74px; text-indent: 0; }
.log .ev { color: var(--text); }

@media (max-width: 1000px) {
  .app { height: auto; min-height: 100vh; }
  .layout { grid-template-columns: minmax(0, 1fr); height: auto; }
  .side { flex-direction: row; align-items: center; gap: 6px; padding: 10px 12px; position: sticky; top: 0; z-index: 20; min-width: 0; }
  .brand { padding: 0 8px 0 4px; }
  .brand h1 { display: none; }
  .nav { flex-direction: row; overflow-x: auto; min-width: 0; }
  .nav button { height: 36px; padding: 0 12px; }
  .nav .low { margin-top: 0; }
  .side-foot { margin: 0 0 0 6px; padding: 0 6px; border: 0; }
  .conn span { display: none; }
  .main { overflow: visible; }
  .pane { padding: 28px 24px 48px; }
  .cards.home { grid-template-columns: 1fr 1fr; }
  .cards.home .screen { grid-column: 1 / -1; }
  .logcard { height: 70vh; }
}
@media (max-width: 680px) {
  .nav button svg { display: none; }
  .pane { padding: 22px 16px 40px; }
  .page-h { flex-direction: column; align-items: stretch; }
  .page-h h2 { font-size: 22px; }
  .card, .group { padding: 16px; }
  .cards.home { grid-template-columns: 1fr; }
  .feedwrap { height: 240px; }
  .banner, .warnbar { margin: 12px 16px 0; }
  .mapper { grid-template-columns: 1fr; gap: 22px; }
  .pad { max-width: 300px; }
  .field, dl { grid-template-columns: 1fr; gap: 6px; }
  .act-layout, .act-layout.blocks { grid-template-columns: 1fr; gap: 8px; }
  .trig-b { grid-template-columns: 1fr; gap: 6px; padding: 14px 16px; } .trig-b > span:empty { display: none; }
  .act-layout.blocks > * { grid-column: 1 !important; grid-row: auto !important; }
  .act-layout.blocks .palette { max-height: 260px; }
  .script { padding: 14px 12px 30px; }
  .bind { grid-template-columns: 1fr; }
  .vrow { grid-template-columns: 1fr auto; gap: 6px 10px; } .vrow .vdesc { grid-column: 1 / -1; order: 3; }
  .var-add, .cmdvar { grid-template-columns: 1fr 1fr; } .var-add #var-cmd-wrap { grid-column: 1 / -1; }
  .field { padding: 10px 0; }
  dd { padding-top: 0; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
</head>
<body>
<div class="app">
  <div class="layout">
    <aside class="side">
      <div class="brand"><div class="mark" aria-hidden="true"></div><h1>CX300</h1></div>
      <nav class="nav" role="tablist" id="main-tabs" aria-label="Sections" aria-orientation="vertical">
        <button role="tab" id="t-home" aria-controls="p-home"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/></svg><span>Overview</span></button>
        <button role="tab" id="t-keys" aria-controls="p-keys"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="6" cy="6" r="1.6"/><circle cx="12" cy="6" r="1.6"/><circle cx="18" cy="6" r="1.6"/><circle cx="6" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="18" cy="12" r="1.6"/><circle cx="6" cy="18" r="1.6"/><circle cx="12" cy="18" r="1.6"/><circle cx="18" cy="18" r="1.6"/></svg><span>Keys</span></button>
        <button role="tab" id="t-actions" aria-controls="p-actions"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13 3L5 14h6l-1 7 8-11h-6z"/></svg><span>Actions</span></button>
        <button role="tab" id="t-trig" aria-controls="p-trig"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16v-5a6 6 0 0112 0v5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 004 0"/></svg><span>Triggers</span></button>
        <button role="tab" id="t-vars" aria-controls="p-vars"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4C7 4 6.5 5 6.5 7v2.2c0 1.2-.8 2-2 2.3 1.2.3 2 1.1 2 2.3V16c0 2 .5 3 2.5 3M15 4c2 0 2.5 1 2.5 3v2.2c0 1.2.8 2 2 2.3-1.2.3-2 1.1-2 2.3V16c0 2-.5 3-2.5 3"/></svg><span>Variables</span></button>
        <button role="tab" id="t-display" aria-controls="p-display"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5.5" width="18" height="12" rx="2"/><path d="M7 10h8M7 13.5h5"/></svg><span>Display</span></button>
        <button role="tab" id="t-lights" aria-controls="p-lights"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/></svg><span>Lights</span></button>
        <button role="tab" id="t-audio" aria-controls="p-audio"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4 4 0 010 6M18 6.5a7.5 7.5 0 010 11"/></svg><span>Audio</span></button>
        <button role="tab" id="t-phone" aria-controls="p-phone"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 3.5h3l1.8 4.5-2.3 1.5a10.5 10.5 0 005.5 5.5l1.5-2.3 4.5 1.8v3a2 2 0 01-2 2A15.5 15.5 0 014.5 5.5a2 2 0 012-2z"/></svg><span>Phone</span></button>
        <button role="tab" id="t-log" aria-controls="p-log" class="low"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6.5h11M9 12h11M9 17.5h11M4.5 6.5h.01M4.5 12h.01M4.5 17.5h.01"/></svg><span>Log</span></button>
      </nav>
      <div class="side-foot"><div class="conn" id="conn"><i></i><span id="conn-text">Connecting</span></div></div>
    </aside>

    <main class="main">
      <div class="warnbar" id="warnbar" role="alert" hidden></div>
      <div class="banner" id="banner" role="alert"></div>

      <section class="pane" role="tabpanel" id="p-home" aria-labelledby="t-home">
        <div class="wrap wide">
          <header class="page-h"><div><h2>Overview</h2><p>What the phone shows and does right now.</p></div></header>
          <div class="cards home">
            <div class="card screen"><div class="card-h">Screen</div>
              <div class="bezel"><div class="lcd off" id="lcd" aria-label="Display"><div id="l1"></div><div id="l2"></div></div></div></div>
            <div class="card"><div class="card-h">Status</div>
              <div class="status">
                <div class="dome" id="dome" title="Presence light"></div>
                <div><div class="state" id="state">Connecting…</div><div class="sub" id="presence-name"></div></div>
              </div>
              <div class="lamps">
                <span class="lamp" id="lamp-mute" style="--c: var(--orange)"><i></i>Mute</span>
                <span class="lamp" id="lamp-mic" style="--c: var(--green)"><i></i>Mic</span>
                <span class="lamp" id="lamp-msg" style="--c: var(--red)"><i></i>Message</span>
              </div>
            </div>
            <div class="card"><div class="card-h">Handset volume</div>
              <div class="big" id="vol-n">–</div>
              <div class="meter"><b id="vol"></b></div>
            </div>
          </div>
          <div class="row home-actions">
            <button class="primary" id="call-btn">Start call on speaker</button>
            <button id="mute-btn">Mute</button>
          </div>
          <div class="card live" aria-labelledby="live-h">
            <div class="card-h"><span id="live-h">Live</span><button class="quiet" id="feed-clear">Clear</button></div>
            <div class="feedwrap"><ul class="feed" id="feed"><li id="feed-empty">Press a key or lift the handset.</li></ul></div>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-keys" aria-labelledby="t-keys">
        <div class="wrap">
          <header class="page-h"><div><h2>Keys</h2><p>Pick a key on the phone, then choose what it does when you press it or hold it.</p></div><div class="toolbar"><span class="saved" id="keys-saved"></span><button class="primary" id="save-keys">Save</button></div></header>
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

      <section class="pane" role="tabpanel" id="p-actions" aria-labelledby="t-actions">
        <div class="wrap full">
          <header class="page-h"><div><h2>Actions</h2><p>Lists of steps that a key, a trigger or another action runs. Drag blocks from the middle into the script.</p></div><div class="toolbar"><span class="saved" id="actions-saved"></span>
            <button class="quiet" id="undo" title="Undo (Ctrl+Z)" disabled>Undo</button>
            <button class="quiet" id="redo" title="Redo (Ctrl+Shift+Z)" disabled>Redo</button></div></header>
          <div class="act-layout blocks">
            <div class="act-list">
              <div class="list-h"><h3>Actions</h3><button class="quiet" id="new-action">+ New</button></div>
              <ul id="action-list"></ul>
              <p class="hint">Values to switch, count or show (<code>{name}</code>) live under <a href="#" id="to-vars">Variables</a>.</p>
            </div>
            <div class="palette" id="palette" aria-label="Blocks"></div>
            <div id="action-editor"></div>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-trig" aria-labelledby="t-trig">
        <div class="wrap">
<header class="page-h"><div><h2>Triggers</h2><p>When words show up in a browser tab's sound, a window title or a desktop notification, run an action. A trigger marked as a call rings until you pick up.</p></div><div class="toolbar"><span class="saved" id="trig-saved"></span><button class="primary" id="new-trig">New trigger</button></div></header>
          <div id="trig-list"></div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-vars" aria-labelledby="t-vars">
        <div class="wrap wide">
<header class="page-h"><div><h2>Variables</h2><p>Values you switch, count and test in actions, and show anywhere as <code>{name}</code>.</p></div><div class="toolbar"><span class="saved" id="vars-saved"></span></div></header>
          <div class="group">
            <div class="list-h"><h3>Your variables</h3><button class="quiet" id="new-var">+ New</button></div>
            <p class="hint">A command variable shows a command's output.</p>
            <div class="var-add" id="var-add" hidden>
              <input type="text" id="var-name" placeholder="Name, e.g. busy" aria-label="Variable name">
              <select id="var-type" aria-label="Kind"><option value="bool">On/off</option><option value="number">Number</option><option value="text">Text</option><option value="command">From a command</option></select>
              <div id="var-cmd-wrap" hidden><input type="text" class="cmd" id="var-cmd" placeholder="curl -s 'wttr.in/?format=%t'" aria-label="Command" spellcheck="false">
                <input type="number" id="var-every" value="60" min="1" aria-label="Every … seconds" title="Run again every … seconds"></div>
              <button id="var-ok">Add</button>
            </div>
            <div id="var-list"></div>
          </div>
          <div class="group">
            <h3>Built in</h3>
            <div id="builtin-list"></div>
          </div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-display" aria-labelledby="t-display">
        <div class="wrap">
          <header class="page-h"><div><h2>Display</h2><p>What the phone's screen shows while it's idle and while it's in use.</p></div></header>
          <div class="group">
            <h3>Screen text</h3>
            <p class="hint">Click <code>{ }</code> to put in a live value, like <code>{time}</code>, <code>{device}</code> or <code>{call_time}</code>.</p>
            <div class="field scr-field"><span class="lbl">Idle</span><div class="scr" id="scr-idle" data-state="idle"></div></div>
            <div class="field scr-field"><span class="lbl">In use</span><div class="scr" id="scr-active" data-state="active"></div></div>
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
          <header class="page-h"><div><h2>Lights</h2><p>The ring light around the arrows, and the red light on key 1.</p></div></header>
          <div class="group"><h3>Presence light</h3><div class="swatches" id="swatches"></div></div>
          <div class="group"><label class="tog"><span>Red light on key 1</span><input type="checkbox" class="sw" id="msg-led"></label></div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-audio" aria-labelledby="t-audio">
        <div class="wrap">
          <header class="page-h"><div><h2>Audio</h2><p>Where sound goes between the phone and the computer.</p></div></header>
          <div class="group">
            <h3>While the phone is idle</h3>
            <label class="tog"><span>Mute the phone while it's idle<small>Its microphone is off unless the handset, speaker or headset is in use</small></span><input type="checkbox" class="sw" id="a-control"></label>
            <label class="tog"><span>Also mute its speaker while idle</span><input type="checkbox" class="sw" id="a-hook"></label>
            <label class="tog"><span>Keep the phone off the system defaults<small>So muting the idle phone never silences other programs</small></span><input type="checkbox" class="sw" id="a-default"></label>
            <label class="tog"><span>Send browser sound to the phone<small>Makes Discord in Firefox play on the phone; the computer's sound pauses for 2 s when a sound device comes or goes</small></span><input type="checkbox" class="sw" id="a-teach"></label>
          </div>
          <div class="group">
            <h3>The rest of the computer</h3>
            <div class="field"><label for="out-dev">Plays on</label><select id="out-dev"></select></div>
            <div class="field"><label for="in-dev">Records from</label><select id="in-dev"></select></div>
          </div>
          <div class="group">
            <h3>Play on the phone</h3>
            <p class="hint">Programs or tab titles, separated by commas, whose sound moves to the phone while it's in use.</p>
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
          <header class="page-h"><div><h2>Phone</h2><p>Which phone to use, its sound devices and the language of its own screens.</p></div></header>
          <div class="group">
            <h3>Connection</h3>
            <div class="field"><label for="phone-sel">Phone</label><select id="phone-sel"></select></div>
            <div class="field"><label for="spk-sel">Phone speaker</label><select id="spk-sel"></select></div>
            <div class="field"><label for="mic-sel">Phone mic</label><select id="mic-sel"></select></div>
            <div class="field"><span></span><div class="row"><button id="reload-audio">Reconnect phone audio</button><p class="hint" id="card-hint"></p></div></div>
            <div class="field"><label for="lang">Language</label><select id="lang"></select></div>
          </div>
          <div class="group"><h3>Device</h3><dl id="info"></dl></div>
        </div>
      </section>

      <section class="pane" role="tabpanel" id="p-log" aria-labelledby="t-log">
        <div class="wrap wide">
          <header class="page-h"><div><h2>Log</h2><p>Everything the background service did, newest at the bottom.</p></div></header>
          <div class="card logcard"><div class="log" id="log"></div></div>
        </div>
      </section>
    </main>
  </div>
</div>
<div id="var-pop" hidden></div>
<div id="drop-ind" hidden></div>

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
  ed.innerHTML = `<h3>${esc(current.startsWith("k") ? "Key " + name : name)}</h3><p class="hint" id="key-sum"></p>`;
  const sum = () => { const n = evs.filter(e => MAP[e]).length;
    $("key-sum").textContent = n ? `${n} of ${evs.length} set` : "Does nothing yet"; };
  sum();
  evs.forEach(ev => {
    let [lbl, note] = label(ev);
    if (/^key_.+_long$/.test(ev)) [lbl, note] = ["Held for 1.5 s", "with this set, a short press runs when you let go, so holding runs only this"];
    else if (/^key_/.test(ev)) [lbl, note] = ["Pressed", ""];
    const row = document.createElement("div"); row.className = "erow";
    row.innerHTML = `<label for="bind-${ev}">${esc(lbl)}${note ? `<small>${esc(note)}</small>` : ""}</label>
      <div class="bind"><select id="bind-${ev}"></select>
        <input type="text" class="cmd" id="cmd-${ev}" placeholder="Command to run, e.g. firefox" spellcheck="false" aria-label="Command"></div>
      <button data-test="${ev}">Test</button>`;
    const sel = row.querySelector("select"), inp = row.querySelector("input"), wrap = row.querySelector(".bind");
    const cur = MAP[ev] || "";
    const opts = [["", "Does nothing"], ["cmd", "Runs a command…"]];
    sel.innerHTML = opts.map(([v, t]) => `<option value="${v}">${t}</option>`).join("");
    const ids = Object.keys(ACTIONS);
    if (ids.length || cur.startsWith("@")) {
      const g = document.createElement("optgroup"); g.label = "Actions";
      ids.forEach(id => g.insertAdjacentHTML("beforeend", `<option value="@${id}">${esc(ACTIONS[id].name || id)}</option>`));
      if (cur.startsWith("@") && !ACTIONS[cur.slice(1)])
        g.insertAdjacentHTML("beforeend", `<option value="${esc(cur)}">Missing action: ${esc(cur.slice(1))}</option>`);
      sel.appendChild(g);
    }
    sel.insertAdjacentHTML("beforeend", `<option value="new">+ New action…</option>`);
    sel.value = !cur ? "" : cur.startsWith("@") ? cur : "cmd";
    inp.value = cur.startsWith("@") ? "" : cur;
    const show = () => { const c = sel.value === "cmd"; inp.hidden = !c; wrap.classList.toggle("solo", !c); };
    show();
    const changed = () => { markKeys(); sum(); $("keys-saved").textContent = "Not saved yet"; };
    sel.onchange = () => {
      if (sel.value === "new") { const id = newAction(TARGETS[current][0] + (/_long$/.test(ev) ? " (held)" : "")); MAP[ev] = "@" + id;
        drawEditor(); changed(); pickTab("t-actions"); return; }
      MAP[ev] = sel.value === "cmd" ? inp.value : sel.value; show(); changed();
      if (sel.value === "cmd") inp.focus();
    };
    inp.oninput = () => { MAP[ev] = inp.value; changed(); };
    ed.appendChild(row);
  });
}

// ---------------- actions ----------------
let ACTIONS = {}, VARDEF = {}, VARVAL = {}, STEP = {}, STEPLIST = [], curAction = null, saveTimer = null;
let CMDVARS = {}, CMDVAL = {}, BUILTINS = [];
const OPT = {on: "On", off: "Off", toggle: "Switch (on ↔ off)", up: "Louder", down: "Quieter", "mute toggle": "Mute on/off",
  "play/pause": "Play / pause", next: "Next", previous: "Previous", stop: "Stop"};
const FLABEL = {color: "Colour", state: "Set to", change: "Change", command: "Command", var: "Variable", op: "Condition",
  value: "Value", action: "Action", amount: "Amount", ms: "Milliseconds", target: "Address, file or program"};
const ICONS = {up: '<path d="M4 10l4-4 4 4"/>', down: '<path d="M4 6l4 4 4-4"/>', del: '<path d="M4 4l8 8M12 4l-8 8"/>'};
const svg16 = k => `<svg viewBox="0 0 16 16">${ICONS[k]}</svg>`;
const slug = n => (n.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40) || "action");
const varKind = v => typeof v === "boolean" ? "bool" : typeof v === "number" ? "number" : "text";
const clone = o => JSON.parse(JSON.stringify(o));
const vk = n => n in VARDEF ? varKind(VARDEF[n]) : n ? "text" : "bool";   // built-in values compare as text

function initActions(s) {
  ACTIONS = clone(s.actions || {}); VARDEF = {...(s.variables || {}).defaults}; VARVAL = {...(s.variables || {}).values};
  STEPLIST = s.steps || []; STEPLIST.forEach(x => STEP[x.do] = x);
  CMDVARS = {}; CMDVAL = {};
  Object.entries(s.command_variables || {}).forEach(([n, v]) => { CMDVARS[n] = {command: v.command, every: v.every}; CMDVAL[n] = v.value; });
  BUILTINS = s.builtins || [];
  curAction = Object.keys(ACTIONS)[0] || null;
  lastSnap = snapshot();
  drawActionList(); drawVarList(); drawBuiltins(); drawAction();
}
// ---- undo / redo for actions and variables ----
let UNDO = [], REDO = [], lastSnap = null, lastChange = 0;
const snapshot = () => JSON.stringify({a: ACTIONS, v: VARDEF, c: CMDVARS});
function remember() {                       // after every change; quick typing counts as one step
  const now = snapshot();
  if (lastSnap !== null && now !== lastSnap) {
    const t = Date.now();
    if (t - lastChange > 800 || !UNDO.length) UNDO.push(lastSnap);
    lastChange = t; REDO = [];
    if (UNDO.length > 100) UNDO.shift();
  }
  lastSnap = now; undoButtons();
}
function undoButtons() { $("undo").disabled = !UNDO.length; $("redo").disabled = !REDO.length; }
function restoreSnap(j) {
  const o = JSON.parse(j);
  ACTIONS = o.a; VARDEF = o.v; CMDVARS = o.c; lastSnap = j; lastChange = 0;
  if (!ACTIONS[curAction]) curAction = Object.keys(ACTIONS)[0] || null;
  drawActionList(); drawVarList(); drawAction(); saveActions(true); undoButtons();
}
function undo() { if (UNDO.length) { REDO.push(snapshot()); restoreSnap(UNDO.pop()); } }
function redo() { if (REDO.length) { UNDO.push(snapshot()); restoreSnap(REDO.pop()); } }
$("undo").onclick = undo; $("redo").onclick = redo;
document.addEventListener("keydown", e => {
  if (!(e.ctrlKey || e.metaKey) || $("p-actions").hidden && $("p-vars").hidden) return;
  if (e.target.closest("input[type=text], input[type=number], textarea")) return;   // their own undo
  const k = e.key.toLowerCase();
  if (k === "z" && !e.shiftKey) { e.preventDefault(); undo(); }
  else if ((k === "z" && e.shiftKey) || k === "y") { e.preventDefault(); redo(); }
});

function saveActions(fromHistory) {
  if (fromHistory !== true) remember();
  clearTimeout(saveTimer); $("actions-saved").textContent = $("vars-saved").textContent = "Saving…";
  saveTimer = setTimeout(() => act({action: "save", config: {actions: ACTIONS, variables: VARDEF, command_variables: CMDVARS}})
    .then(r => { $("actions-saved").textContent = $("vars-saved").textContent = r.ok ? "Saved " + now() : "Not saved"; }), 450);
}
function newAction(name) {
  let id = slug(name), n = 2;
  while (ACTIONS[id]) id = slug(name).slice(0, 36) + "_" + n++;
  ACTIONS[id] = {name, steps: []}; curAction = id;
  drawActionList(); drawAction(); saveActions();
  return id;
}
function usedBy(id) {
  const out = [];
  Object.entries(MAP).forEach(([ev, v]) => { if (v === "@" + id) {
    const t = TARGETS[TARGET_OF[ev]]; if (!t) return;
    const nm = TARGET_OF[ev].startsWith("k") ? "Key " + t[0] : t[0];
    out.push(nm + (/_long$/.test(ev) ? " (held)" : /^key_/.test(ev) ? " (tap)" : ""));
  }});
  return out;
}
function drawActionList() {
  const ul = $("action-list"); ul.innerHTML = "";
  const ids = Object.keys(ACTIONS);
  if (!ids.length) ul.innerHTML = '<li class="empty">No actions yet.</li>';
  ids.forEach(id => {
    const li = document.createElement("li"), b = document.createElement("button");
    const n = countSteps(ACTIONS[id].steps);
    b.className = "item"; b.setAttribute("aria-current", id === curAction);
    b.innerHTML = `<span>${esc(ACTIONS[id].name || id)}</span><small>${n} step${n === 1 ? "" : "s"}</small>`;
    b.onclick = () => { curAction = id; drawActionList(); drawAction(); };
    li.appendChild(b); ul.appendChild(li);
  });
  if (loaded) drawEditor();                 // the key editor lists the actions
  if (TRIG) drawTriggers();
}
const referenced = id => JSON.stringify(Object.values(ACTIONS).map(a => a.steps)).includes(`"action":"${id}"`);
const countSteps = list => (list || []).reduce((n, st) => n + 1 + countSteps(st.then) + countSteps(st.else), 0);

function drawVarList() {
  const box = $("var-list"); box.innerHTML = "";
  const names = [...Object.keys(VARDEF), ...Object.keys(CMDVARS)];
  if (!names.length) box.innerHTML = '<p class="hint" style="padding:10px 0;border-top:1px solid var(--line)">None yet. Click “+ New”.</p>';
  Object.entries(VARDEF).forEach(([name, def]) => {
    const kind = varKind(def), row = document.createElement("div");
    row.className = "vrow"; row.dataset.var = name;
    const ctl = kind === "bool" ? `<input type="checkbox" class="sw" aria-label="${name}">`
      : `<input type="${kind === "number" ? "number" : "text"}" aria-label="${name}">`;
    row.innerHTML = `<button class="vname" title="Copy {${name}}">{${esc(name)}}</button>
      <div class="vctl"><span class="tag">${{bool: "on/off", number: "number", text: "text"}[kind]}</span>${ctl}</div>
      <button class="quiet x" title="Delete variable">${svg16("del")}</button>`;
    const c = row.querySelector("input");
    c.onchange = () => act({action: "set_variable", name, value: kind === "bool" ? c.checked : c.value});
    row.querySelector(".x").onclick = () => {
      if (!confirm(`Delete the variable ${name}? Steps that use it stop working.`)) return;
      delete VARDEF[name]; drawVarList(); drawAction(); saveActions();
    };
    box.appendChild(row);
  });
  Object.entries(CMDVARS).forEach(([name, spec]) => {
    const row = document.createElement("div"); row.className = "vrow"; row.dataset.cmd = name;
    row.innerHTML = `<button class="vname" title="Copy {${name}}">{${esc(name)}}</button>
      <div class="cmdvar"><input type="text" class="cmd" aria-label="Command" spellcheck="false">
        <input type="number" min="1" aria-label="Every … seconds" title="Run again every … seconds">
        <button class="quiet" data-r title="Run the command now">Run</button>
        <div class="out">Every <span class="ev"></span> s · now: <b></b></div></div>
      <button class="quiet x" title="Delete variable">${svg16("del")}</button>`;
    const [cmd, every] = row.querySelectorAll("input");
    cmd.value = spec.command; every.value = spec.every; row.querySelector(".ev").textContent = spec.every;
    const save = () => { spec.command = cmd.value; spec.every = Math.max(1, +every.value || 60);
      row.querySelector(".ev").textContent = spec.every; saveActions(); };
    cmd.onchange = save; every.onchange = save;
    row.querySelector("[data-r]").onclick = () => api("/api/action", {action: "refresh_variable", name})
      .then(r => { CMDVAL[name] = r.value; updateVarValues(); }).catch(err);
    row.querySelector(".x").onclick = () => {
      if (!confirm(`Delete the variable ${name}?`)) return;
      delete CMDVARS[name]; drawVarList(); saveActions();
    };
    box.appendChild(row);
  });
  box.querySelectorAll(".vname").forEach(copyOnClick);
  updateVarValues();
}
function copyOnClick(b) {
  b.onclick = () => {
    const t = b.textContent.trim();
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(
      () => { const o = b.textContent; b.textContent = "Copied"; setTimeout(() => b.textContent = o, 900); }, () => {});
  };
}
function updateVarValues() {
  document.querySelectorAll("#var-list .vrow[data-var]").forEach(row => {
    const c = row.querySelector("input"), v = VARVAL[row.dataset.var];
    if (document.activeElement === c || v === undefined) return;
    if (c.type === "checkbox") c.checked = !!v; else c.value = v;
  });
  document.querySelectorAll("#var-list .vrow[data-cmd]").forEach(row => {
    row.querySelector(".out b").textContent = CMDVAL[row.dataset.cmd] ?? "";
  });
}
function drawBuiltins() {
  const box = $("builtin-list"); box.innerHTML = ""; let group = "";
  BUILTINS.forEach(b => {
    if (b.group !== group) { group = b.group; box.insertAdjacentHTML("beforeend", `<div class="vgroup">${esc(group)}</div>`); }
    const row = document.createElement("div"); row.className = "vrow"; row.dataset.b = b.name;
    row.innerHTML = `<button class="vname" title="Copy {${b.name}}">{${esc(b.name)}}</button><span class="vdesc">${esc(b.desc)}</span><span class="vval"></span>`;
    row.querySelector(".vval").textContent = b.value;
    box.appendChild(row);
  });
  box.querySelectorAll(".vname").forEach(copyOnClick);
}
function updateBuiltins() {
  BUILTINS.forEach(b => { const el = document.querySelector(`#builtin-list [data-b="${b.name}"] .vval`); if (el) el.textContent = b.value; });
}
$("new-var").onclick = () => { $("var-add").hidden = !$("var-add").hidden; if (!$("var-add").hidden) $("var-name").focus(); };
$("var-type").onchange = () => { $("var-cmd-wrap").hidden = $("var-type").value !== "command"; };
$("var-name").onkeydown = e => { if (e.key === "Enter") $("var-ok").click(); };
$("var-ok").onclick = () => {
  const id = slug($("var-name").value || "");
  if (!$("var-name").value.trim()) return $("var-name").focus();
  if (VARDEF[id] !== undefined || CMDVARS[id] || BUILTINS.some(b => b.name === id))
    return banner(`There already is a value called {${id}}. Pick another name.`);
  const kind = $("var-type").value;
  if (kind === "command") {
    if (!$("var-cmd").value.trim()) return $("var-cmd").focus();
    CMDVARS[id] = {command: $("var-cmd").value, every: Math.max(1, +$("var-every").value || 60)};
  } else VARDEF[id] = {bool: false, number: 0, text: ""}[kind];
  $("var-name").value = $("var-cmd").value = ""; $("var-add").hidden = true; banner("");
  drawVarList(); drawAction(); saveActions();
};
$("to-vars").onclick = e => { e.preventDefault(); pickTab("t-vars"); };

// ---- triggers ----
let TRIG = null, trigTimer = null, X11 = true;
const SRC = {sound: "a tab's or program's sound title", window: "a window title", notification: "a desktop notification"};
function saveTriggers() {
  clearTimeout(trigTimer); $("trig-saved").textContent = "Saving…";
  trigTimer = setTimeout(() => act({action: "save", config: {triggers: TRIG}})
    .then(r => { $("trig-saved").textContent = r.ok ? "Saved " + now() : "Not saved"; }), 450);
}
function drawTriggersStatus(s) {
  X11 = s.x11 !== false;
  if (TRIG === null) { TRIG = {}; Object.entries(s.triggers || {}).forEach(([id, t]) => {
    const {active, app, ...cfg} = t; TRIG[id] = cfg; }); drawTriggers(); }
  Object.entries(s.triggers || {}).forEach(([id, t]) => {
    const tag = document.querySelector(`.trig[data-id="${id}"] .trig-state`);
    if (tag) { tag.textContent = t.active ? `On now · ${t.app}` : "Waiting"; tag.classList.toggle("on", !!t.active); }
  });
}
function actionOptions(cur) {
  const ids = Object.keys(ACTIONS);
  return `<option value="">Nothing</option>` + ids.map(id => `<option value="${esc(id)}"${id === cur ? " selected" : ""}>${esc(ACTIONS[id].name || id)}</option>`).join("");
}
function drawTriggers() {
  const box = $("trig-list"); box.innerHTML = "";
  const ids = Object.keys(TRIG || {});
  if (!ids.length) box.innerHTML = '<div class="empty-state"><h3>No triggers</h3><p>Click “+ New trigger”. Example: when a tab\'s sound title contains “Incoming Call”, run the action Ring.</p></div>';
  ids.forEach(id => {
    const t = TRIG[id], card = document.createElement("div");
    card.className = "trig" + (t.enabled ? "" : " off"); card.dataset.id = id;
    card.innerHTML = `<div class="trig-h">
        <input type="text" class="trig-name" aria-label="Trigger name">
        <span class="tag trig-state">Waiting</span>
        <button class="quiet" data-a="test" title="Start it now, as if the words showed up">Test</button>
        <button class="quiet x" data-a="del" title="Delete trigger">${svg16("del")}</button>
        <input type="checkbox" class="sw" data-k="enabled" aria-label="On" title="On or off"></div>
      <div class="trig-b">
        <label>When the words show up in</label><select data-k="source">${Object.entries(SRC).map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select>
        <label>Words</label><input type="text" data-k="match" placeholder="Incoming Call" title="Separate several with commas">
        <label>Then run</label><select data-k="start">${actionOptions(t.start)}</select>
        <label>When they're gone, run</label><select data-k="stop">${actionOptions(t.stop)}</select>
        <span></span><label class="bsw"><input type="checkbox" class="sw" data-k="call"><span>It's a call: ring until the phone is picked up</span></label>
        <label class="if-call if-title">Answer keys</label><input type="text" class="cmd if-call if-title" data-k="answer_keys" placeholder="Control_L+Return" spellcheck="false"
          title="Pressed in the window that shows the words when you pick up (X11)">
        <span class="if-sound"></span><label class="bsw if-sound"><input type="checkbox" class="sw" data-k="silence"><span>Mute that sound on the computer meanwhile</span></label>
        <label class="if-note">Stays on for</label><span class="if-note row"><input type="number" min="1" max="3600" data-k="seconds" style="width:90px"> seconds</span>
      </div>`;
    const name = card.querySelector(".trig-name"); name.value = t.name || id;
    name.oninput = () => { t.name = name.value; saveTriggers(); };
    card.querySelectorAll("[data-k]").forEach(el => {
      const k = el.dataset.k, v = t[k];
      if (el.type === "checkbox") el.checked = !!v;
      else el.value = Array.isArray(v) ? v.join(", ") : (v ?? "");
      el.addEventListener(el.tagName === "SELECT" || el.type === "checkbox" ? "change" : "input", () => {
        t[k] = el.type === "checkbox" ? el.checked : el.type === "number" ? (+el.value || 30)
          : k === "match" ? el.value.split(",").map(x => x.trim()).filter(Boolean) : el.value;
        shape(); saveTriggers();
      });
    });
    const shape = () => {
      card.classList.toggle("off", !t.enabled);
      card.querySelectorAll(".if-call").forEach(e => e.hidden = !t.call);
      card.querySelectorAll(".if-title").forEach(e => e.hidden = !t.call || t.source === "notification");
      card.querySelectorAll(".if-sound").forEach(e => e.hidden = t.source !== "sound");
      card.querySelectorAll(".if-note").forEach(e => e.hidden = t.source !== "notification");
    };
    shape();
    card.querySelector('[data-a="test"]').onclick = () => act({action: "test_trigger", id});
    card.querySelector('[data-a="del"]').onclick = () => {
      if (!confirm(`Delete the trigger “${t.name || id}”?`)) return;
      delete TRIG[id]; drawTriggers(); saveTriggers();
    };
    box.appendChild(card);
  });
}
$("new-trig").onclick = () => {
  let id = "trigger", n = 2; while (TRIG[id]) id = "trigger_" + n++;
  TRIG[id] = {name: "New trigger", enabled: true, source: "sound", match: [], start: "", stop: "", call: false,
              answer_keys: "", silence: false, seconds: 30};
  drawTriggers(); saveTriggers();
  setTimeout(() => document.querySelector(`.trig[data-id="${id}"] .trig-name`)?.select(), 0);
};

// ---- {name} picker for text fields ----
let popTarget = null;
function allValues() {
  const out = [];
  Object.keys(VARDEF).forEach(n => out.push({name: n, group: "Your variables",
    value: VARVAL[n] === true ? "on" : VARVAL[n] === false ? "off" : String(VARVAL[n] ?? "")}));
  Object.keys(CMDVARS).forEach(n => out.push({name: n, group: "Your variables", value: String(CMDVAL[n] ?? "")}));
  return out.concat(BUILTINS);
}
function withInsert(input) {
  const w = document.createElement("span"); w.className = "ins";
  input.replaceWith(w); w.appendChild(input);
  const b = document.createElement("button"); b.type = "button"; b.className = "vbtn"; b.textContent = "{ }";
  b.title = "Insert a variable"; b.setAttribute("aria-label", "Insert a variable");
  b.onmousedown = e => e.preventDefault();          // keep the cursor where it is
  b.onclick = e => { e.preventDefault(); openPop(input, b); };
  w.appendChild(b);
  return w;
}
function openPop(input, anchor) {
  const pop = $("var-pop"); popTarget = input;
  pop.innerHTML = '<input type="text" placeholder="Search…" aria-label="Search variables"><div class="items"></div>';
  const q = pop.querySelector("input"), items = pop.querySelector(".items");
  const draw = () => {
    const f = q.value.toLowerCase(); let g = "", html = "";
    allValues().filter(v => !f || v.name.includes(f) || (v.desc || "").toLowerCase().includes(f) || v.group.toLowerCase().includes(f))
      .forEach(v => { if (v.group !== g) { g = v.group; html += `<div class="g">${esc(g)}</div>`; }
        html += `<button data-n="${v.name}" title="${esc(v.desc || "")}"><code>{${esc(v.name)}}</code><span>${esc(v.value || "")}</span></button>`; });
    items.innerHTML = html || '<div class="g">Nothing found</div>';
    items.querySelectorAll("button").forEach(b => { b.onmousedown = e => e.preventDefault(); b.onclick = () => insertVar(b.dataset.n); });
  };
  q.oninput = draw;
  q.onkeydown = e => { if (e.key === "Escape") closePop();
    if (e.key === "Enter") { const b = items.querySelector("button"); if (b) insertVar(b.dataset.n); } };
  draw();
  pop.hidden = false;
  const r = anchor.getBoundingClientRect(), w = 320;
  pop.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.right - w)) + "px";
  const below = innerHeight - r.bottom > 300;
  pop.style.top = below ? r.bottom + 6 + "px" : "";
  pop.style.bottom = below ? "" : innerHeight - r.top + 6 + "px";
  q.focus();
}
function insertVar(name) {
  const i = popTarget; if (!i) return;
  const start = i.selectionStart ?? i.value.length, end = i.selectionEnd ?? i.value.length;
  i.setRangeText(`{${name}}`, start, end, "end");
  i.dispatchEvent(new Event("input", {bubbles: true})); i.dispatchEvent(new Event("change", {bubbles: true}));
  closePop(); i.focus();
}
function closePop() { $("var-pop").hidden = true; popTarget = null; }
document.addEventListener("mousedown", e => { if (!$("var-pop").hidden && !e.target.closest("#var-pop")) closePop(); });

// ---- the screen texts: a layout per state, its fields and a preview ----
// Slots in the order the config stores them; t/b = a whole line, tl/tr/bl/br = a corner.
const SCREENS = {
  lines: {label: "Two lines", slots: [["Top line", "t"], ["Bottom line", "b"]]},
  lines_right: {label: "Lines + top right", slots: [["Top line", "tl"], ["Top right", "tr"], ["Bottom line", "b"]]},
  corners: {label: "Four corners", slots: [["Top left", "tl"], ["Top right", "tr"], ["Bottom left", "bl"], ["Bottom right", "br"]]},
};
const SCR = {idle: {layout: "lines", texts: ["", "", "", ""]}, active: {layout: "lines", texts: ["", "", "", ""]}};
function drawScreen(state) {
  const box = $(state === "idle" ? "scr-idle" : "scr-active"), s = SCR[state], spec = SCREENS[s.layout];
  box.innerHTML = "";
  const seg = document.createElement("div"); seg.className = "seg"; seg.setAttribute("role", "group");
  seg.setAttribute("aria-label", (state === "idle" ? "Idle" : "In use") + " screen layout");
  Object.entries(SCREENS).forEach(([name, sp]) => {
    if (state === "active" && name === "corners") return;    // the phone's call screen doesn't allow them
    const b = document.createElement("button"); b.type = "button"; b.textContent = sp.label;
    b.setAttribute("aria-pressed", name === s.layout);
    b.onclick = () => { s.layout = name; drawScreen(state); previews(); };
    seg.appendChild(b);
  });
  const slots = document.createElement("div"); slots.className = "slots";
  box.append(seg, slots);
  spec.slots.forEach(([ph, area], i) => {
    const inp = document.createElement("input"); inp.type = "text"; inp.placeholder = ph; inp.value = s.texts[i] || "";
    inp.setAttribute("aria-label", `${state === "idle" ? "Idle" : "In use"}, ${ph.toLowerCase()}`);
    inp.oninput = () => { s.texts[i] = inp.value; previews(); };
    const cell = document.createElement("div"); cell.className = area; slots.appendChild(cell); cell.appendChild(inp);
    withInsert(inp);
  });
  const prev = document.createElement("div"); prev.className = "prev"; prev.title = "Preview"; prev.id = "prev-" + state;
  prev.innerHTML = '<div class="r"><span></span><span></span></div><div class="r"><span></span><span></span></div>';
  box.appendChild(prev);
}
let prevTimer = null;
function previews() {
  clearTimeout(prevTimer);
  prevTimer = setTimeout(() => {
    // while idle, show the in-use texts as they'd look with the handset lifted
    const t = [...SCR.idle.texts.slice(0, 4), ...SCR.active.texts.slice(0, 4).map(x => S && S.active ? x : x.replace(/\{device\}/g, "Handset"))];
    api("/api/action", {action: "preview", texts: t}).then(r => {
      if (!r.ok) return;
      ["idle", "active"].forEach((state, k) => {
        const filled = r.texts.slice(k * 4, k * 4 + 4), rows = $("prev-" + state).children, cell = {};
        SCREENS[SCR[state].layout].slots.forEach(([, area], i) => { cell[area] = filled[i] || ""; });
        rows[0].children[0].textContent = cell.t ?? cell.tl ?? ""; rows[0].children[1].textContent = cell.tr ?? "";
        rows[1].children[0].textContent = cell.b ?? cell.bl ?? ""; rows[1].children[1].textContent = cell.br ?? "";
      });
    }).catch(() => {});
  }, 250);
}
["now1", "now2"].forEach(id => withInsert($(id)));
setInterval(() => { if (!$("p-display").hidden) previews(); }, 5000);

$("new-action").onclick = () => { newAction("New action"); setTimeout(() => $("act-name")?.select(), 0); };

function drawAction() {
  drawPalette();
  const ed = $("action-editor");
  const a = curAction && ACTIONS[curAction];
  if (!a) {
    ed.innerHTML = `<div class="empty-state"><h3>Make your first action</h3><p>An action is a list of steps, for example:
      presence light red, show "In a call" on the display, switch the variable <code>busy</code>. Click “+ New”, add steps,
      then pick the action for a key under Keys.</p></div>`;
    return;
  }
  ed.innerHTML = `<div class="act-top"><input type="text" id="act-name" aria-label="Action name">
      <div class="row"><button id="act-test">Run now</button><button class="quiet" id="act-del">Delete</button></div></div>
    <p class="hint" id="act-used"></p><div id="act-steps"></div>`;
  $("act-name").value = a.name || "";
  $("act-name").oninput = e => { a.name = e.target.value; drawActionList(); saveActions();
    const hb = document.querySelector("#act-steps .hat b"); if (hb) hb.textContent = a.name; };
  $("act-name").onchange = () => {
    const want = slug(a.name || "action");
    if (want === curAction || ACTIONS[want] || usedBy(curAction).length || referenced(curAction)) return;
    const next = {}; Object.keys(ACTIONS).forEach(k => next[k === curAction ? want : k] = ACTIONS[k]);
    ACTIONS = next; curAction = want; drawActionList(); saveActions();
  };
  const u = usedBy(curAction);
  $("act-used").textContent = u.length ? "On: " + u.join(", ") : "Not on a key yet: pick it for a key under Keys.";
  $("act-steps").appendChild(scriptEl(a));
  $("act-test").onclick = () => act({action: "run_steps", steps: a.steps, name: a.name});
  $("act-del").onclick = () => {
    const u = usedBy(curAction);
    if (!confirm(`Delete “${a.name}”?` + (u.length ? `\nIt is on: ${u.join(", ")}. Those keys will do nothing.` : ""))) return;
    Object.keys(MAP).forEach(ev => { if (MAP[ev] === "@" + curAction) MAP[ev] = ""; });
    delete ACTIONS[curAction]; curAction = Object.keys(ACTIONS)[0] || null;
    if (u.length) { saveKeys(); }
    markKeys(); drawActionList(); drawAction(); saveActions();
  };
}
// ---- block editor: steps are blocks that snap under each other ----
const SENT = {
  presence: "Presence light {color}", message_led: "Red light on key 1 {state}",
  display: "Show {top} {bottom} for {seconds} s", restore_display: "Display back to normal",
  mute: "Mute {state}", speaker_call: "Speaker call {state}",
  volume: "Volume {change} by {percent} %", media: "Media {command}", open: "Open {target}",
  notify: "Notify {title} {text}", command: "Run command {command}",
  wait: "Wait {ms} ms", run_action: "Run action {action}", if: "If {var} {op} {value}",
  play_sound: "Play {sound} {file} {repeat} {force} {wait}", stop_sound: "Stop sounds and blinking",
  blink: "Blink presence light {color} until {until}",
  set: "Set {var} to {value}", toggle: "Switch {var}", add: "Add {amount} to {var}",
};
const GCOL = {Phone: "#3ddc97", Sound: "#ef6fa4", Computer: "#6f9bff", Flow: "#c08cf0", Variables: "#f2ad3d", "My actions": "#ff8a65"};
const BLK = new WeakMap(), SLOT = new WeakMap();

function scriptEl(a) {
  const ws = document.createElement("div"); ws.className = "script";
  const hat = document.createElement("div"); hat.className = "blk hat"; hat.style.setProperty("--c", "#e8e8ec");
  hat.innerHTML = `<div class="blk-h"><span>When <b>${esc(a.name || curAction)}</b> runs</span></div>`;
  ws.append(hat, slotEl(a.steps, true));
  return ws;
}
function slotEl(list, main) {
  const sl = document.createElement("div"); sl.className = "slot" + (main ? " main" : "");
  SLOT.set(sl, list);
  list.forEach((st, i) => sl.appendChild(blockEl(list, i)));
  if (!list.length) sl.insertAdjacentHTML("beforeend", `<div class="slot-empty">${main ? "Drag blocks here, or click one on the left" : "Drop blocks here"}</div>`);
  return sl;
}
function sentence(st, spec, live) {
  const h = document.createElement("div"); h.className = "blk-h";
  const parts = (SENT[st.do] || spec.label).split(/(\{\w+\})/);
  parts.forEach(p => {
    const m = p.match(/^\{(\w+)\}$/);
    if (!m) { if (p.trim()) { const t = document.createElement("span"); t.textContent = p.trim(); h.appendChild(t); } return; }
    const f = spec.fields.find(x => x.name === m[1]); if (!f) return;
    if (f.name === "file" && st.do === "play_sound" && st.sound !== "file") return;
    if (!live && f.type === "bool" && !st[f.name]) return;      // palette: only switches that are on
    if (live) h.appendChild(control(st, f));
    else { const c = document.createElement("span"); c.className = "chip"; c.textContent = chipText(st, f); h.appendChild(c); }
  });
  return h;
}
function chipText(st, f) {
  const v = st[f.name];
  if (f.type === "select") return f.name === "color" ? (v === "off" ? "Off" : pretty(v)) : ((f.labels || {})[v] || OPT[v] || v);
  if (f.type === "bool") return v ? f.label : f.label + ": off";
  if (f.type === "action") return (ACTIONS[v] || {}).name || "…";
  if (f.type === "var") return v || "variable";
  if (f.type === "value") return v === true ? "On" : v === false ? "Off" : String(v);
  if (f.type === "text") return v || f.label || f.name;
  return String(v);
}
function blockEl(list, i) {
  const st = list[i], spec = STEP[st.do];
  const b = document.createElement("div"); b.className = "blk" + (st.do === "if" ? " c" : "");
  b.style.setProperty("--c", GCOL[spec.group]); BLK.set(b, {list, i});
  const h = sentence(st, spec, true);
  h.tabIndex = 0; h.setAttribute("role", "group");
  h.setAttribute("aria-label", `${spec.label}. Drag to move. Alt+arrow keys move it, Delete removes it.`);
  const x = document.createElement("button"); x.className = "blk-x"; x.title = "Remove"; x.innerHTML = svg16("del");
  x.onclick = () => { list.splice(i, 1); changed(); };
  h.appendChild(x);
  h.onkeydown = e => {
    if (e.target !== h) return;
    if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); list.splice(i, 1); changed(); }
    const d = e.altKey && {ArrowUp: -1, ArrowDown: 1}[e.key];
    if (d) { e.preventDefault(); const j = i + d; if (j < 0 || j >= list.length) return;
      [list[i], list[j]] = [list[j], list[i]]; changed(); focusBlock(list, j); }
  };
  h.addEventListener("pointerdown", e => dragStart(e, {move: {list, i, el: b}}));
  b.appendChild(h);
  if (st.do === "if") {
    st.then = st.then || []; st.else = st.else || [];
    const arm = (lst) => { const c = document.createElement("div"); c.className = "c-body"; c.appendChild(slotEl(lst)); return c; };
    const mid = document.createElement("div"); mid.className = "c-mid"; mid.textContent = "otherwise";
    const foot = document.createElement("div"); foot.className = "c-foot";
    b.append(arm(st.then), mid, arm(st.else), foot);
  }
  return b;
}
function focusBlock(list, j) {
  requestAnimationFrame(() => document.querySelectorAll("#act-steps .blk:not(.hat)").forEach(b => {
    const r = BLK.get(b); if (r && r.list === list && r.i === j) b.querySelector(".blk-h").focus(); }));
}
function changed() { drawAction(); drawActionList(); saveActions(); }

function control(st, f) {
  let el;
  const select = (pairs, val) => { el = document.createElement("select");
    el.innerHTML = pairs.map(([v, t]) => `<option value="${esc(String(v))}">${esc(t)}</option>`).join(""); el.value = String(val); };
  if (f.type === "bool") {                             // a small switch with its label
    const lab = document.createElement("label"); lab.className = "bsw";
    lab.innerHTML = `<input type="checkbox" class="sw"><span>${esc(f.label || f.name)}</span>`;
    const cb = lab.querySelector("input"); cb.checked = !!st[f.name];
    cb.onchange = () => { st[f.name] = cb.checked; saveActions(); };
    return lab;
  }
  if (f.type === "select") select(f.options.map(o => [o, f.name === "color" ? (o === "off" ? "Off" : pretty(o)) : ((f.labels || {})[o] || OPT[o] || o[0].toUpperCase() + o.slice(1))]), st[f.name]);
  else if (f.type === "var") {
    const names = Object.keys(VARDEF);
    if (st.do === "if") {                                // an if can test any value, also built-in ones
      el = document.createElement("select");
      const og = (label, list) => list.length ? `<optgroup label="${label}">` + list.map(n => `<option value="${n}">${n}</option>`).join("") + "</optgroup>" : "";
      el.innerHTML = og("Your variables", [...names, ...Object.keys(CMDVARS)]) +
        [...new Set(BUILTINS.map(b => b.group))].map(g => og(g, BUILTINS.filter(b => b.group === g).map(b => b.name))).join("");
      el.value = st[f.name];
    } else select(names.length ? names.map(n => [n, n]) : [["", "add a variable first"]], st[f.name]);
  } else if (f.type === "action") {
    const ids = Object.keys(ACTIONS).filter(id => id !== curAction);
    select(ids.length ? ids.map(id => [id, ACTIONS[id].name || id]) : [["", "no other actions"]], st[f.name]);
  } else if (f.type === "value") {
    const kind = vk(st.var);
    if (kind === "bool") select([["true", "On"], ["false", "Off"]], String(st.value === true || st.value === "true"));
    else { el = document.createElement("input"); el.type = kind === "number" ? "number" : "text"; el.value = st.value ?? ""; }
  } else {
    el = document.createElement("input");
    el.type = f.type === "number" ? "number" : "text";
    if (f.min !== undefined) { el.min = f.min; el.max = f.max; }
    if (f.mono) { el.className = "cmd"; el.spellcheck = false; }
    el.placeholder = f.placeholder || (f.label || f.name).toLowerCase();
    el.value = st[f.name] ?? "";
  }
  el.title = f.label || FLABEL[f.name] || f.name;
  el.setAttribute("aria-label", el.title);
  const fit = () => { if (el.tagName === "INPUT") el.style.width = `calc(${Math.max(el.type === "number" ? 4 : 8, Math.min(40, (el.value || el.placeholder).length + 1))}ch + ${el.type === "text" ? 46 : 26}px)`; };
  fit();
  const read = () => {
    if (f.type === "number") return el.value === "" ? 0 : +el.value;
    if (f.type === "value") { const k = vk(st.var); return k === "bool" ? el.value === "true" : k === "number" ? +el.value : el.value; }
    return el.value;
  };
  el.addEventListener(el.tagName === "SELECT" ? "change" : "input", () => {
    st[f.name] = read(); fit();
    if (f.type === "var") { st.value = coerceTo(st.value, st.var); drawAction(); }
    if (f.name === "sound") drawAction();               // show or hide the file field
    saveActions();
  });
  if (el.tagName === "INPUT" && el.type === "text" && f.type !== "value") { const w = document.createElement("span"); w.appendChild(el); withInsert(el); return w.firstChild; }
  return el;
}

function drawPalette() {
  const pal = $("palette"); if (!pal) return;
  pal.innerHTML = "";
  const groups = [...new Set(STEPLIST.map(x => x.group))];
  const add = (group, st) => {
    const spec = STEP[st.do], b = document.createElement("div");
    b.className = "blk pal"; b.style.setProperty("--c", GCOL[group]); b.tabIndex = 0;
    b.setAttribute("role", "button"); b.setAttribute("aria-label", "Add: " + spec.label);
    b.title = spec.label + " · drag into the script, or click to add at the end";
    b.appendChild(sentence(st, spec, false));
    b.addEventListener("pointerdown", e => dragStart(e, {add: st}));
    b.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); appendStep(st); } };
    pal.appendChild(b);
  };
  groups.forEach(g => {
    pal.insertAdjacentHTML("beforeend", `<div class="pal-g" style="--c:${GCOL[g]}"><i></i>${g}</div>`);
    STEPLIST.filter(x => x.group === g).forEach(x => add(g, newStep(x.do)));
  });
  const others = Object.keys(ACTIONS).filter(id => id !== curAction);
  if (others.length) {
    pal.insertAdjacentHTML("beforeend", `<div class="pal-g" style="--c:${GCOL["My actions"]}"><i></i>My actions</div>`);
    others.forEach(id => add("My actions", {do: "run_action", action: id}));
  }
}
function appendStep(st) {
  const a = curAction && ACTIONS[curAction]; if (!a) return;
  a.steps.push(clone(st)); changed();
}

// pointer dragging (mouse, pen and touch)
let drag = null;
function dragStart(e, what) {
  if (e.button > 0 || e.target.closest("input, select, button, label, .ins")) return;
  if (!curAction) return;
  drag = {what, x0: e.clientX, y0: e.clientY, on: false, src: e.currentTarget};
  e.currentTarget.setPointerCapture?.(e.pointerId);
  document.addEventListener("pointermove", dragMove);
  document.addEventListener("pointerup", dragEnd, {once: true});
  document.addEventListener("pointercancel", dragEnd, {once: true});
}
function dragMove(e) {
  if (!drag) return;
  if (!drag.on) {
    if (Math.hypot(e.clientX - drag.x0, e.clientY - drag.y0) < 5) return;
    drag.on = true;
    const srcBlk = drag.what.move ? drag.what.move.el : drag.src;
    const r = srcBlk.getBoundingClientRect();
    drag.ghost = srcBlk.cloneNode(true); drag.ghost.classList.add("ghost");
    drag.ghost.style.width = Math.min(r.width, 520) + "px";
    drag.dx = e.clientX - r.left; drag.dy = e.clientY - r.top;
    document.body.appendChild(drag.ghost);
    if (drag.what.move) drag.what.move.el.classList.add("dragging");
    document.body.classList.add("dragging-blk");
  }
  e.preventDefault();
  drag.ghost.style.left = e.clientX - drag.dx + "px"; drag.ghost.style.top = e.clientY - drag.dy + "px";
  drag.target = dropTarget(e.clientX, e.clientY);
  const ind = $("drop-ind");
  $("palette").classList.toggle("trash", !!drag.what.move && !drag.target && !!document.elementFromPoint(e.clientX, e.clientY)?.closest("#palette, .act-list"));
  if (!drag.target) { ind.hidden = true; return; }
  const {slot, index} = drag.target, kids = [...slot.children].filter(c => c.classList.contains("blk"));
  const sr = slot.getBoundingClientRect();
  let y = sr.top + 2;
  if (kids.length) y = index < kids.length ? kids[index].getBoundingClientRect().top - 1 : kids[kids.length - 1].getBoundingClientRect().bottom + 1;
  ind.hidden = false; ind.style.left = sr.left + "px"; ind.style.width = Math.min(sr.width, 420) + "px"; ind.style.top = y - 2 + "px";
}
function dropTarget(x, y) {
  const el = document.elementFromPoint(x, y), ws = $("act-steps");
  if (!el || !ws || !(el.closest("#act-steps") || inRect(ws.getBoundingClientRect(), x, y, 30))) return null;
  // the smallest slot near the pointer wins, so the gaps inside an If block count as inside it
  let best = null, bestArea = Infinity;
  ws.querySelectorAll(".slot").forEach(sl => {
    if (drag.what.move && drag.what.move.el.contains(sl)) return;       // not into itself
    const r = sl.getBoundingClientRect();
    if (!inRect(r, x, y, 10)) return;
    const area = r.width * r.height;
    if (area < bestArea) { best = sl; bestArea = area; }
  });
  const slot = best || ws.querySelector(".slot.main");
  const kids = [...slot.children].filter(c => c.classList.contains("blk"));
  let index = kids.length;
  for (let k = 0; k < kids.length; k++) { const r = kids[k].getBoundingClientRect(); if (y < r.top + Math.min(r.height / 2, 22)) { index = k; break; } }
  return {slot, index};
}
const inRect = (r, x, y, pad) => x >= r.left - pad && x <= r.right + pad && y >= r.top - pad && y <= r.bottom + pad;
function dragEnd(e) {
  document.removeEventListener("pointermove", dragMove);
  const d = drag; drag = null;
  $("drop-ind").hidden = true; $("palette").classList.remove("trash");
  document.body.classList.remove("dragging-blk");
  if (!d) return;
  d.ghost?.remove();
  if (d.what.move) d.what.move.el.classList.remove("dragging");
  if (!d.on) { if (d.what.add && e.type === "pointerup") appendStep(d.what.add); return; }
  if (e.type === "pointercancel") return;
  if (!d.target) {                                 // a block dropped outside the script is removed
    if (d.what.move) { d.what.move.list.splice(d.what.move.i, 1); changed(); }
    return;
  }
  const to = SLOT.get(d.target.slot); let idx = d.target.index;
  if (d.what.add) { to.splice(idx, 0, clone(d.what.add)); changed(); return; }
  const {list, i} = d.what.move;
  if (list === to && (idx === i || idx === i + 1)) return;      // same place
  const [st] = list.splice(i, 1);
  if (list === to && idx > i) idx--;
  to.splice(idx, 0, st); changed();
}

function newStep(kind) {
  const st = {do: kind}, firstVar = Object.keys(VARDEF)[0] || "";
  STEP[kind].fields.forEach(f => { st[f.name] = clone(f.default); });
  if ("var" in st) st.var = firstVar;
  if ("value" in st) st.value = defaultValue(st.var);
  if ("action" in st) st.action = Object.keys(ACTIONS).find(id => id !== curAction) || "";
  return st;
}
const defaultValue = v => ({bool: true, number: 0, text: ""})[vk(v)];
function coerceTo(v, name) {
  const k = vk(name);
  return k === "bool" ? (v === true || v === "true") : k === "number" ? (+v || 0) : String(v ?? "");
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
  const step = s.volume_step || 0;                  // the phone's own steps, 1-10
  $("vol").style.transform = `scaleX(${step / 10})`; $("vol-n").innerHTML = connected ? `${step}<small>/ 10</small>` : "–";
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
  fillDevices($("in-dev"), a.sources || [], a.default_source, s.config.audio.keep_system_default, a.sinks);
  fillSelect($("phone-sel"), [["auto", "Automatic (first phone found)"],
    ...s.phones.map(p => [p.path, `${p.product || "CX300"} ${p.serial ? "#" + p.serial : ""} (${p.path})`])], s.phone_choice);
  fillSelect($("spk-sel"), [["auto", "Automatic"], ...(a.sinks || []).map(d => [d.name, d.description || d.name])], a.phone_sink);
  fillSelect($("mic-sel"), [["auto", "Automatic"], ...(a.sources || []).map(d => [d.name, d.description || d.name])], a.phone_source);
  $("card-hint").textContent = a.card ? (a.sink && a.source ? "" : "The sound card is there, but not in the sound server yet: press Reconnect phone audio.")
    : "The computer doesn't see the phone's sound card. Check the USB cable.";
  const i = s.info || {};
  const two = n => String(n).padStart(2, "0"), on = new Date((i.powered_on_at || 0) * 1000);
  const since = i.powered_on_at ? `${two(on.getDate())}-${two(on.getMonth() + 1)}-${on.getFullYear()} ${two(on.getHours())}:${two(on.getMinutes())}` : "?";
  $("info").innerHTML = `<dt>Model</dt><dd>${esc(i.product || "?")}</dd><dt>Serial</dt><dd>${esc(i.serial || "?")}</dd>
    <dt>Firmware</dt><dd>${esc(i.firmware || "?")}</dd><dt>On since</dt><dd>${since}</dd>`;
  drawTriggersStatus(s);
  const sto = s.storage || {}, wb = $("warnbar");
  if (sto.save_error) {
    wb.className = "warnbar bad";
    wb.innerHTML = `<b>${esc(sto.save_error)}</b> Your earlier settings are still there. Free some disk space, then change a setting again.`;
  } else if (sto.low) {
    wb.className = "warnbar";
    wb.innerHTML = `<b>Your disk is nearly full</b> (${Math.round(sto.free_mb || 0)} MB left). Settings may not be saved until you free some space.`;
  }
  wb.hidden = !(sto.save_error || sto.low);
  if (loaded) {
    VARVAL = {...(s.variables || {}).values};
    Object.entries(s.command_variables || {}).forEach(([n, v]) => CMDVAL[n] = v.value);
    BUILTINS = s.builtins || BUILTINS; updateVarValues(); updateBuiltins();
  }
  if (!loaded) {
    Object.assign(MAP, s.config.keys);       // before the actions, so "On: Key 1" is right
    initActions(s);
    loaded = true;
    buildKeys(s.events, s.config.keys);
    const d = s.config.display;
    ["idle", "active"].forEach(state => {
      SCR[state].layout = SCREENS[d[state + "_layout"]] ? d[state + "_layout"] : "lines";
      if (state === "active" && SCR[state].layout === "corners") SCR[state].layout = "lines_right";
      SCR[state].texts = [...(d[state] || []), "", "", "", ""].slice(0, 4);
      drawScreen(state);
    });
    previews();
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

function fillDevices(sel, devs, current, keepOff, sinks) {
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
    const mon = (current || "").endsWith(".monitor") && (sinks || []).find(d => d.name + ".monitor" === current);
    const o = document.createElement("option"); o.value = current;
    o.textContent = mon ? `What ${mon.description || mon.name} plays (no microphone)` : current || "?";
    sel.prepend(o);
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
const niceCmd = c => c.startsWith("@") ? "action: " + ((ACTIONS[c.slice(1)] || {}).name || c.slice(1)) : c;
function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function addLog(line) {
  const box = $("log"), atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  const m = line.match(/^(?:\d{4}-\d\d-\d\d )?(\d\d:\d\d:\d\d) ?(.*)$/);
  const div = document.createElement("div");
  const ts = document.createElement("span"); ts.className = "ts"; ts.textContent = m ? m[1] : "";
  const body = document.createElement("span"); body.textContent = m ? m[2] : line;
  if (/^(\[|cx300d|Connected|Connection|Control panel|The phone (is|left))/.test(body.textContent)) body.className = "ev";
  div.append(ts, body); box.appendChild(div);
  while (box.children.length > 2000) box.firstChild.remove();
  if (atEnd) box.scrollTop = box.scrollHeight;
}

function listen() {
  const es = new EventSource("/api/events?token=" + encodeURIComponent(TOKEN));
  es.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.type === "event") {
      feed(`<time>${d.time}</time><span>${esc(label(d.name)[0])}</span>${d.command ? `<small>${esc(niceCmd(d.command))}</small>` : ""}`);
      const key = document.querySelector(`[data-target="${TARGET_OF[d.name]}"]`);
      if (key) { key.classList.remove("flash"); void key.offsetWidth; key.classList.add("flash"); }
      refresh();
    } else if (d.type === "log") { addLog(d.line); }
    else if (d.type === "menu") { feed(`<time>${d.time}</time><span>${esc(d.text)}</span>`); }
    else if (d.type === "variables" || d.type === "warning") { refresh(); }
    else { feed(`<time>${d.time}</time><span>${d.type === "connected" ? "Phone connected" : "Phone disconnected"}</span>`); refresh(); }
  };
}

const now = () => new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false});
function saveKeys() {
  const keys = {};
  Object.entries(MAP).forEach(([e, v]) => { if (v && v.trim()) keys[e] = v.trim(); });
  return act({action: "save", config: {keys}}).then(r => { if (r.ok) { $("keys-saved").textContent = "Saved " + now(); drawEditor(); } });
}
$("save-keys").onclick = saveKeys;
document.addEventListener("click", e => {
  const ev = e.target.dataset?.test; if (!ev) return;
  const v = (MAP[ev] || "").trim();
  if (v) act({action: "test_command", command: v}).then(() => feed(`<time>${now()}</time><span>Test</span><small>${esc(niceCmd(v))}</small>`));
});
$("save-display").onclick = () => act({action: "save", config: {display: Object.fromEntries(["idle", "active"].flatMap(state => [
  [state, SCR[state].texts.slice(0, SCREENS[SCR[state].layout].slots.length)], [state + "_layout", SCR[state].layout]]))}})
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
  if (list.id === "main-tabs") window.pickTab = id => pick($(id));
  tabs.forEach((b, i) => {
    b.onclick = () => pick(b);
    b.onkeydown = e => { const d = {ArrowRight: 1, ArrowLeft: -1, ArrowDown: 1, ArrowUp: -1}[e.key]; if (d) { e.preventDefault(); pick(tabs[(i + d + tabs.length) % tabs.length], true); } };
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
