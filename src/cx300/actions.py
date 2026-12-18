"""Actions: named lists of steps that a key can run (instead of a shell command).

A key runs an action when its command is "@<id>", e.g. key_1 = "@busy". Actions live in the
config as tables:

    [actions.busy]
    name = "Busy"
    steps = [{ do = "presence", color = "red" },
             { do = "display", top = "In a call", bottom = "", seconds = 0 },
             { do = "toggle", var = "busy" }]

    [variables]
    busy = false          # initial value; the current value is kept in the state file
    calls = 0

STEPS below describes every step type (the control panel builds its editor from it).
Texts may contain {name} for a variable's value and {device} for the active device.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from . import protocol as P
from .sounds import TONES

if TYPE_CHECKING:
    from .daemon import Daemon

STATE_FILE = (Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
              / "cx300" / "variables.json")

MAX_DEPTH = 8              # actions calling actions / nested ifs
MAX_WAIT_MS = 60_000

_ONOFF = ["on", "off", "toggle"]
STEPS: list[dict] = [
    # ---- phone ----
    {"do": "presence", "group": "Phone", "label": "Presence light",
     "fields": [{"name": "color", "type": "select", "options": list(P.PRESENCE), "default": "green"}]},
    {"do": "message_led", "group": "Phone", "label": "Red light on key 1",
     "fields": [{"name": "state", "type": "select", "options": _ONOFF, "default": "toggle"}]},
    {"do": "display", "group": "Phone", "label": "Show text on the display",
     "fields": [{"name": "top", "type": "text", "default": "", "label": "Top line"},
                {"name": "bottom", "type": "text", "default": "", "label": "Bottom line"},
                {"name": "seconds", "type": "number", "default": 0, "min": 0, "max": 3600,
                 "label": "Seconds (0 = until the phone changes state)"}]},
    {"do": "restore_display", "group": "Phone", "label": "Display back to normal", "fields": []},
    {"do": "mute", "group": "Phone", "label": "Mute",
     "fields": [{"name": "state", "type": "select", "options": _ONOFF, "default": "toggle"}]},
    {"do": "speaker_call", "group": "Phone", "label": "Call on the speaker",
     "fields": [{"name": "state", "type": "select", "options": _ONOFF, "default": "toggle"}]},
    {"do": "blink", "group": "Phone", "label": "Blink the presence light",
     "fields": [{"name": "color", "type": "select", "options": [c for c in P.PRESENCE if c != "off"], "default": "red"},
                {"name": "until", "type": "select", "default": "picked up",
                 "options": ["picked up", "5 seconds", "10 seconds", "30 seconds", "stopped"]}]},
    # ---- sound ----
    {"do": "play_sound", "group": "Sound", "label": "Play a sound on the phone",
     "fields": [{"name": "sound", "type": "select", "options": [*TONES, "file"], "default": "beep",
                 "labels": {**{k: v[0] for k, v in TONES.items()}, "file": "A sound file…"}},
                {"name": "file", "type": "text", "default": "", "label": "Sound file",
                 "placeholder": "~/Music/ring.wav"},
                {"name": "repeat", "type": "select", "default": "once",
                 "options": ["once", "3 times", "until stopped", "until picked up"]},
                {"name": "force", "type": "bool", "default": False, "label": "always audible"},
                {"name": "wait", "type": "bool", "default": False, "label": "wait until done"}]},
    {"do": "stop_sound", "group": "Sound", "label": "Stop sounds and blinking", "fields": []},
    # ---- computer ----
    {"do": "volume", "group": "Computer", "label": "System volume",
     "fields": [{"name": "change", "type": "select", "options": ["up", "down", "mute toggle"], "default": "up"},
                {"name": "percent", "type": "number", "default": 5, "min": 1, "max": 50, "label": "Step (%)"}]},
    {"do": "media", "group": "Computer", "label": "Music and video",
     "fields": [{"name": "command", "type": "select", "options": ["play/pause", "next", "previous", "stop"],
                 "default": "play/pause"}]},
    {"do": "open", "group": "Computer", "label": "Open a website, file or program",
     "fields": [{"name": "target", "type": "text", "default": "", "label": "Address, file or program",
                 "placeholder": "https://… or firefox"}]},
    {"do": "notify", "group": "Computer", "label": "Desktop notification",
     "fields": [{"name": "title", "type": "text", "default": "CX300", "label": "Title"},
                {"name": "text", "type": "text", "default": "", "label": "Text"}]},
    {"do": "command", "group": "Computer", "label": "Run a command",
     "fields": [{"name": "command", "type": "text", "default": "", "label": "Command", "mono": True}]},
    # ---- flow ----
    {"do": "wait", "group": "Flow", "label": "Wait",
     "fields": [{"name": "ms", "type": "number", "default": 500, "min": 0, "max": MAX_WAIT_MS,
                 "label": "Milliseconds"}]},
    {"do": "run_action", "group": "Flow", "label": "Run another action",
     "fields": [{"name": "action", "type": "action", "default": ""}]},
    {"do": "if", "group": "Flow", "label": "If a variable…",
     "fields": [{"name": "var", "type": "var", "default": ""},
                {"name": "op", "type": "select", "options": ["is", "is not", "is more than", "is less than"],
                 "default": "is"},
                {"name": "value", "type": "value", "default": True},
                {"name": "then", "type": "steps", "default": [], "label": "Then"},
                {"name": "else", "type": "steps", "default": [], "label": "Otherwise"}]},
    # ---- variables ----
    {"do": "set", "group": "Variables", "label": "Set a variable",
     "fields": [{"name": "var", "type": "var", "default": ""},
                {"name": "value", "type": "value", "default": True}]},
    {"do": "toggle", "group": "Variables", "label": "Switch an on/off variable",
     "fields": [{"name": "var", "type": "var", "default": ""}]},
    {"do": "add", "group": "Variables", "label": "Add to a number variable",
     "fields": [{"name": "var", "type": "var", "default": ""},
                {"name": "amount", "type": "number", "default": 1, "min": -1000000, "max": 1000000}]},
]
STEP_BY_DO = {s["do"]: s for s in STEPS}
ID_RE = re.compile(r"^[a-z0-9_]{1,40}$")


def slug(name: str) -> str:
    """'Busy light!' -> 'busy_light' (action and variable ids)."""
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return (s or "action")[:40]


def clean_steps(steps, depth: int = 0) -> list[dict]:
    """Validate steps from the panel or the config: known types only, fields of the right
    type, unknown fields dropped. Raises ValueError with a readable message."""
    if depth > MAX_DEPTH:
        raise ValueError("steps are nested too deeply")
    if not isinstance(steps, list):
        raise ValueError("steps must be a list")
    out = []
    for i, st in enumerate(steps, 1):
        if not isinstance(st, dict) or st.get("do") not in STEP_BY_DO:
            raise ValueError(f"step {i}: unknown step {st.get('do') if isinstance(st, dict) else st!r}")
        spec = STEP_BY_DO[st["do"]]
        c = {"do": st["do"]}
        for f in spec["fields"]:
            v = st.get(f["name"], f["default"])
            t = f["type"]
            if t == "select":
                if v not in f["options"]:
                    raise ValueError(f"step {i} ({spec['label']}): {f['name']} must be one of {f['options']}")
            elif t == "number":
                try:
                    v = float(v)
                except (TypeError, ValueError):
                    raise ValueError(f"step {i} ({spec['label']}): {f['name']} must be a number") from None
                v = int(v) if v == int(v) else v
                v = max(f.get("min", v), min(f.get("max", v), v))
            elif t == "steps":
                v = clean_steps(v, depth + 1)
            elif t == "bool":
                v = v.strip().lower() in ("1", "true", "on", "yes") if isinstance(v, str) else bool(v)
            elif t == "value":
                if not isinstance(v, (bool, int, float, str)):
                    v = str(v)
            else:                                   # text, var, action
                v = str(v)
            c[f["name"]] = v
        out.append(c)
    return out


def clean_actions(actions) -> dict:
    if not isinstance(actions, dict):
        raise ValueError("actions must be a table")
    out = {}
    for aid, a in actions.items():
        if not ID_RE.match(str(aid)):
            raise ValueError(f"action id {aid!r}: use a-z, 0-9 and _")
        if not isinstance(a, dict):
            raise ValueError(f"action {aid}: must be a table")
        out[aid] = {"name": str(a.get("name") or aid)[:60], "steps": clean_steps(a.get("steps", []))}
    return out


def _check_name(name) -> None:
    from .variables import BUILTIN
    if not ID_RE.match(str(name)):
        raise ValueError(f"variable {name!r}: use a-z, 0-9 and _")
    if name in BUILTIN:
        raise ValueError(f"{name} is a built-in value already; pick another name")


def clean_variables(variables) -> dict:
    if not isinstance(variables, dict):
        raise ValueError("variables must be a table")
    out = {}
    for name, v in variables.items():
        _check_name(name)
        if not isinstance(v, (bool, int, float, str)):
            raise ValueError(f"variable {name}: on/off, a number or text")
        out[name] = v
    return out


def clean_command_variables(cv, taken=()) -> dict:
    """[command_variables] name = { command = "...", every = 60 }"""
    if not isinstance(cv, dict):
        raise ValueError("command_variables must be a table")
    out = {}
    for name, spec in cv.items():
        _check_name(name)
        if name in taken:
            raise ValueError(f"there already is a variable called {name}")
        if not isinstance(spec, dict):
            raise ValueError(f"{name}: needs a command")
        try:
            every = int(float(spec.get("every", 60)))
        except (TypeError, ValueError):
            raise ValueError(f"{name}: every must be a number of seconds") from None
        out[name] = {"command": str(spec.get("command", "")), "every": max(1, min(86400, every))}
    return out


def coerce(value, like):
    """Turn a value from the panel into the variable's own type (bool, number or text)."""
    if isinstance(like, bool):
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "on", "yes", "aan", "ja")
        return bool(value)
    if isinstance(like, (int, float)) and not isinstance(like, bool):
        try:
            f = float(value)
        except (TypeError, ValueError):
            return like
        return int(f) if f == int(f) else f
    return str(value)


def show_value(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    return str(v)


class Actions:
    """Runs actions for the daemon. Steps run in a background thread, one after another."""

    def __init__(self, daemon: "Daemon", log: Callable[[str], None]):
        self.d = daemon
        self.log = log
        self.lock = threading.RLock()
        self.values: dict = {}
        self._display_token = 0
        self.custom_display = False      # a display step's text is showing
        self.load_values()

    # ---- config ----
    @property
    def actions(self) -> dict:
        return self.d.cfg.setdefault("actions", {})

    @property
    def defaults(self) -> dict:
        return self.d.cfg.setdefault("variables", {})

    # ---- variables ----
    def load_values(self) -> None:
        try:
            saved = json.loads(STATE_FILE.read_text())
        except (OSError, ValueError):
            saved = {}
        with self.lock:
            self.values = {k: coerce(saved[k], v) if k in saved else v for k, v in self.defaults.items()}

    def save_values(self) -> None:
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(self.values))
        except OSError as e:
            self.log(f"  could not save variables: {e}")

    def get(self, name: str):
        with self.lock:
            if name not in self.values and name in self.defaults:
                self.values[name] = self.defaults[name]
            return self.values.get(name)

    def set(self, name: str, value) -> None:
        if name not in self.defaults:
            raise ValueError(f"no variable called {name!r}")
        with self.lock:
            self.values[name] = coerce(value, self.defaults[name])
            self.save_values()
        self.log(f"  variable {name} = {show_value(self.values[name])}")
        self.d.on_variables_changed()

    def sync_defaults(self) -> None:
        """After the variable list changed: drop removed ones, add new ones, fix types."""
        with self.lock:
            self.values = {k: coerce(self.values[k], v) if k in self.values else v
                           for k, v in self.defaults.items()}
            self.save_values()

    def value(self, name: str):
        """A variable's text: your own variables, then built-in values, then command variables.
        None if there's no such name."""
        from .variables import BUILTIN
        if name in self.defaults:
            return show_value(self.get(name))
        values = getattr(self.d, "values", None)
        if values is not None:
            if name in BUILTIN:
                return values.builtin(name)
            if name in values.commands:
                return values.command(name)
        if name == "device":
            return (self.d.phone.route or "").capitalize()
        return None

    def fill(self, text: str) -> str:
        """Replace {name} with its value; unknown names stay as they are."""
        def rep(m):
            v = self.value(m.group(1))
            return m.group(0) if v is None else v
        return re.sub(r"\{([a-z0-9_]+)\}", rep, str(text))

    # ---- running ----
    def run(self, action_id: str, source: str = "") -> bool:
        """Start an action in the background. Returns False if it doesn't exist."""
        a = self.actions.get(action_id)
        if not a:
            self.log(f"  no action called {action_id!r}" + (f" ({source})" if source else ""))
            return False
        self.log(f"  action {a.get('name', action_id)!r}" + (f" ({source})" if source else ""))
        self.run_steps(a.get("steps", []), action_id)
        return True

    def run_steps(self, steps: list, label: str = "test") -> None:
        threading.Thread(target=self._run_safe, args=(steps, label), daemon=True).start()

    def _run_safe(self, steps, label) -> None:
        try:
            self._steps(steps, 0, [label])
        except Exception as e:  # noqa: BLE001
            self.log(f"  action {label!r} stopped: {e}")

    def _steps(self, steps, depth: int, stack: list) -> None:
        if depth > MAX_DEPTH:
            raise RuntimeError("too many nested actions")
        for st in steps:
            self._step(st, depth, stack)

    def _step(self, st: dict, depth: int, stack: list) -> None:
        do, d, ph = st.get("do"), self.d, self.d.phone
        if do == "presence":
            d.lights["presence"] = st["color"]
            d.save_config()
            if ph.is_open:
                ph.set_presence(st["color"])
        elif do == "message_led":
            on = _onoff(st["state"], bool(d.lights.get("message", False)))
            d.lights["message"] = on
            d.save_config()
            if ph.is_open:
                ph.set_message_led(on)
        elif do == "display":
            if ph.is_open:
                ph.display(self.fill(st.get("top", "")), self.fill(st.get("bottom", "")))
            self.custom_display = True
            secs = float(st.get("seconds") or 0)
            self._display_token += 1
            if secs > 0:
                tok = self._display_token
                threading.Timer(secs, lambda: tok == self._display_token and d.show_state()).start()
        elif do == "restore_display":
            self._display_token += 1
            d.show_state()
        elif do == "mute":
            if ph.is_open:
                ph.set_mute(_onoff(st["state"], ph.muted))
        elif do == "speaker_call":
            if ph.is_open:
                in_call = ph.active and ph.route == "speaker"
                ph.set_call(_onoff(st["state"], in_call))
        elif do == "play_sound":
            sounds = d.sounds
            rep = st.get("repeat", "once")
            sounds.play(sounds.resolve(st.get("sound", "beep"), self.fill(st.get("file", ""))),
                        times={"once": 1, "3 times": 3}.get(rep), until_answer=rep == "until picked up",
                        force=bool(st.get("force")), wait=bool(st.get("wait")))
        elif do == "stop_sound":
            d.sounds.stop_all()
        elif do == "blink":
            until = st.get("until", "picked up")
            secs = {"5 seconds": 5, "10 seconds": 10, "30 seconds": 30}.get(until)
            d.sounds.blink(st.get("color", "red"), secs, until_answer=until == "picked up")
        elif do == "volume":
            pct = int(st.get("percent", 5))
            arg = {"up": ["set-sink-volume", "@DEFAULT_SINK@", f"+{pct}%"],
                   "down": ["set-sink-volume", "@DEFAULT_SINK@", f"-{pct}%"],
                   "mute toggle": ["set-sink-mute", "@DEFAULT_SINK@", "toggle"]}[st["change"]]
            _run(["pactl", *arg])
        elif do == "media":
            media(st["command"], self.log)
        elif do == "open":
            target = self.fill(st.get("target", "")).strip()
            if target:
                if re.match(r"^[a-z][a-z0-9+.-]*:", target) or os.path.exists(os.path.expanduser(target)):
                    _spawn(["xdg-open", os.path.expanduser(target)])
                else:
                    from .daemon import run_cmd
                    run_cmd(target)
        elif do == "notify":
            _spawn(["notify-send", "--app-name=CX300", self.fill(st.get("title") or "CX300"),
                    self.fill(st.get("text", ""))])
        elif do == "command":
            from .daemon import run_cmd
            run_cmd(self.fill(st.get("command", "")))
        elif do == "wait":
            time.sleep(min(float(st.get("ms", 0)), MAX_WAIT_MS) / 1000)
        elif do == "run_action":
            aid = st.get("action", "")
            if aid in stack:
                raise RuntimeError(f"action {aid!r} runs itself")
            a = self.actions.get(aid)
            if not a:
                raise RuntimeError(f"no action called {aid!r}")
            self._steps(a.get("steps", []), depth + 1, stack + [aid])
        elif do == "if":
            branch = "then" if self.test(st) else "else"
            self._steps(st.get(branch, []), depth + 1, stack)
        elif do == "set":
            self.set(st["var"], st.get("value"))
        elif do == "toggle":
            self.set(st["var"], not bool(self.get(st["var"])))
        elif do == "add":
            cur = self.get(st["var"])
            if isinstance(cur, bool) or not isinstance(cur, (int, float)):
                raise RuntimeError(f"{st['var']} is not a number variable")
            self.set(st["var"], cur + float(st.get("amount", 1)))
        else:
            raise RuntimeError(f"unknown step {do!r}")

    def test(self, st: dict) -> bool:
        name, op = st.get("var", ""), st.get("op", "is")
        if name in self.defaults:                    # your variable: compare in its own type
            cur, want = self.get(name), coerce(st.get("value"), self.defaults[name])
        else:                                        # built-in or command value: compare as text
            cur = self.value(name)
            if cur is None:
                raise RuntimeError(f"no variable called {name!r}")
            want = show_value(st.get("value"))
            if op in ("is", "is not"):
                same = cur.strip().lower() == want.strip().lower()
                return same if op == "is" else not same
        if op == "is":
            return cur == want
        if op == "is not":
            return cur != want
        a, b = _number(cur), _number(want)
        if a is None or b is None:
            return False
        return a > b if op == "is more than" else a < b


def _number(v):
    """3, "80%", "2.5 GB" -> a number; None if there is none."""
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(v))
    return float(m.group(0).replace(",", ".")) if m else None


def _onoff(state: str, current: bool) -> bool:
    return (not current) if state == "toggle" else state == "on"


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5,
                              env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _spawn(cmd: list[str]) -> None:
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


_MPRIS = {"play/pause": "PlayPause", "next": "Next", "previous": "Previous", "stop": "Stop"}


def media(command: str, log: Callable[[str], None] = lambda m: None) -> None:
    """Play/pause/next/previous/stop through MPRIS (the standard every Linux player speaks).
    Uses playerctl when installed, otherwise talks to the players over D-Bus directly."""
    if shutil.which("playerctl"):
        _spawn(["playerctl", {"play/pause": "play-pause"}.get(command, command)])
        return
    names = re.findall(r'string "(org\.mpris\.MediaPlayer2\.[^"]+)"',
                       _run(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.DBus",
                             "/org/freedesktop/DBus", "org.freedesktop.DBus.ListNames"]))
    if not names:
        log("  no music or video player found")
        return

    def status(n: str) -> str:
        out = _run(["dbus-send", "--session", "--print-reply", f"--dest={n}", "/org/mpris/MediaPlayer2",
                    "org.freedesktop.DBus.Properties.Get", "string:org.mpris.MediaPlayer2.Player",
                    "string:PlaybackStatus"])
        m = re.search(r'string "(\w+)"', out)
        return m.group(1) if m else ""
    # the player that is playing, else one that is paused, else the first
    by = {n: status(n) for n in names}
    target = (next((n for n, s in by.items() if s == "Playing"), None)
              or next((n for n, s in by.items() if s == "Paused"), None) or names[0])
    _run(["dbus-send", "--session", "--type=method_call", f"--dest={target}", "/org/mpris/MediaPlayer2",
          f"org.mpris.MediaPlayer2.Player.{_MPRIS[command]}"])
