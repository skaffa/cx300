"""cx300d: the handset mutes/unmutes audio, buttons run commands from a TOML config.

Config location (first one that applies):
    --config PATH, $CX300_CONFIG, ~/.config/cx300/config.toml
Run:  cx300d [--config PATH] [--debug]
"""
from __future__ import annotations

import json
import os
import re
import shutil
import shlex
import signal
import subprocess
import sys
import time
import threading
import tomllib
from pathlib import Path

from . import audio
from . import protocol as P
from . import storage
from . import actions as A
from . import variables as V
from .sounds import Sounds
from . import triggers as T
from .device import CX300, CX300Error, DeviceNotFound

DEFAULT_CONFIG = """\
# cx300d settings. Commands run as if you typed them in a terminal.

[device]
path = "auto"             # "auto" = first CX300 found, or e.g. "/dev/hidraw6"
heartbeat = true          # keeps Speaker/Headset, display and LEDs working
heartbeat_interval = 15
language = "en"           # phone's own screens: en, de, fr, es, nl, it, pl, ja, ... (see README)

[audio]
control = true            # live while handset/speaker/headset is active, muted when idle
source = "auto"           # "auto" = find the CX300 yourself, or a fixed pactl name
sink = "auto"
auto_load = true          # add the CX300 to PulseAudio if it wasn't picked up
mute_sink_on_hook = true
keep_system_default = true  # never let the CX300 be the system's default speaker/mic
route_streams = ["Discord"]  # sound of programs/tabs with these names plays on the phone while
                             # it's in use (for apps that ignore the device you pick, like
                             # Discord in Firefox); [] = off
teach_browsers = true    # make Firefox play a page's "Internal Speaker" (Discord) on the phone:
                         # briefly makes the phone the default when the daemon starts or a
                         # sound device comes or goes (see README)

[display]
idle = ["Ready", ""]      # text while no audio device is active (empty = leave as is)
active = ["{device}", ""] # text while handset/speaker/headset is active; {device} = which one
# idle_layout / active_layout: "lines" (top, bottom), "corners" (top left, top right, bottom
# left, bottom right) or "lines_right" (top line, top right, bottom line)

[lights]
presence = "off"          # round LED, set again on every connect (see README for colours)
message = false           # red light on the '1' key

[panel]
enabled = true            # control panel: `cx300 panel` (127.0.0.1 only)
port = 8300

[keys]
# Event names: hook_up hook_down active_on active_off mute_on mute_off hold redial
#              delete speaker headset volume mic_open mic_closed
#              key_0..key_9 key_star key_hash, key_1_long etc. (held 1.5 s) and key_1_up
#              etc. (let go). A key with a _long command runs its normal command when you
#              let go instead of on press, so holding it runs only the _long command.
# Shell syntax (|, &&, ;, >, $VAR) is allowed; such commands run via `sh -c`.
hold    = "playerctl play-pause"
redial  = "playerctl previous"
delete  = "playerctl next"
speaker = "pactl set-sink-volume @DEFAULT_SINK@ +5%"
headset = "pactl set-sink-volume @DEFAULT_SINK@ -5%"
# key_1 = "xdg-open https://claude.ai"
# key_2 = "@busy"         # "@" + an action id runs that action (make them in the panel)

# [variables]             # values that actions can switch, count and show on the display
# busy = false

# Triggers: when words show up in a sound's title (browser tabs), a window title or a
# desktop notification, run an action (easiest to make in the control panel: Triggers tab).
[triggers.discord_call]
name = "Discord call"
source = "sound"          # sound | window | notification
match = ["Incoming Call"] # Discord titles its tab like this while a call comes in
start = "ring"            # action to run when it starts ("" = none; a call then rings anyway)
stop = ""                 # action to run when it stops
call = true               # rings until picked up; picking up stops it
answer_keys = "Control_L+Return"  # pressed in the window showing the words when picked up (X11)

# [actions.busy]          # easiest to make in the control panel: Actions tab
# name = "Busy"
# steps = [
#   { do = "toggle", var = "busy" },
#   { do = "if", var = "busy", op = "is", value = true, then = [{ do = "presence", color = "red" }], else = [{ do = "presence", color = "green" }] },
# ]
"""

DEBUG = "--debug" in sys.argv


# Also log to a file: on some systems (e.g. Debian/Parrot without persistent journal)
# a normal user can't read `journalctl --user`.
LOG_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "cx300" / "cx300d.log"


LOG_HOOK = None          # set by the control panel to stream the log live


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    if LOG_HOOK:
        try:
            LOG_HOOK(line)
        except Exception:  # noqa: BLE001
            pass
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
            LOG_FILE.replace(LOG_FILE.with_suffix(".log.1"))
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def config_path() -> Path:
    if "--config" in sys.argv:
        return Path(sys.argv[sys.argv.index("--config") + 1]).expanduser()
    if os.environ.get("CX300_CONFIG"):
        return Path(os.environ["CX300_CONFIG"]).expanduser()
    return Path("~/.config/cx300/config.toml").expanduser()


def load_config() -> dict:
    path = config_path()
    bak = path.with_name(path.name + ".bak")
    if not path.exists() and bak.exists():           # a save was cut off between the two renames
        os.replace(bak, path)
        log(f"Config restored from {bak}")
    if not path.exists():
        storage.atomic_write(path, DEFAULT_CONFIG)
        log(f"Created default config: {path}")
    try:
        with open(path, "rb") as f:
            text = f.read()
        if not text.strip() and bak.exists():        # empty (written by an old version on a full disk)
            log(f"Config {path} is empty; using the backup {bak}")
            text = bak.read_bytes()
        return tomllib.loads(text.decode())
    except tomllib.TOMLDecodeError as e:
        log(f"Config error in {path}: {e}")
        if bak.exists():
            try:
                cfg = tomllib.loads(bak.read_text())
                log(f"Using the previous version ({bak}) until you fix it.")
                return cfg
            except tomllib.TOMLDecodeError:
                pass
        log("Fix the file (or delete it to get the default back) and restart cx300d.")
        sys.exit(1)


def _toml_key(k) -> str:
    return k if str(k).replace("_", "").replace("-", "").isalnum() else json.dumps(str(k))


def _toml_value(v, top: bool = False) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_toml_key(k)} = {_toml_value(x)}" for k, x in v.items()) + " }"
    if isinstance(v, (list, tuple)):
        if top and v and all(isinstance(x, dict) for x in v):  # steps: one per line
            return "[\n" + "".join(f"  {_toml_value(x)},\n" for x in v) + "]"
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v))            # a JSON string is a valid TOML basic string


def dump_config(cfg: dict) -> str:
    """Write the config back as TOML (used by the control panel)."""
    out = ["# cx300d settings, last saved by the control panel.",
           "# Commands run as if you typed them in a terminal; shell syntax runs via `sh -c`.", ""]
    order = ["device", "audio", "display", "lights", "panel", "keys", "variables", "command_variables",
             "actions", "triggers"]
    for section in order + [k for k in cfg if k not in order]:
        values = cfg.get(section)
        if not isinstance(values, dict):
            continue
        if section in ("actions", "triggers"):       # a table each: [actions.busy]
            for aid, a in values.items():
                if isinstance(a, dict):
                    out.append(f"[{section}.{_toml_key(aid)}]")
                    out += [f"{_toml_key(k)} = {_toml_value(v, top=True)}" for k, v in a.items()]
                    out.append("")
            continue
        out.append(f"[{section}]")
        for k, v in values.items():
            if v is None or v == "":
                continue
            out.append(f"{_toml_key(k)} = {_toml_value(v)}")
        out.append("")
    return "\n".join(out)


def run_cmd(cmd) -> None:
    if not cmd:
        return
    # Strings with shell syntax (pipes, &&, ;, redirects, $VARS) run through `sh -c`.
    use_shell = isinstance(cmd, str) and any(c in cmd for c in "|&;<>$`")
    try:
        subprocess.Popen(cmd if use_shell or isinstance(cmd, list) else shlex.split(cmd),
                         shell=use_shell, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception as e:  # noqa: BLE001
        log(f"  command failed: {cmd!r}: {e}")


class Daemon:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.audio = cfg.setdefault("audio", {})
        self.keys = cfg.setdefault("keys", {})
        self.disp = cfg.setdefault("display", {})
        self.lights = cfg.setdefault("lights", {})
        self.device = d = cfg.setdefault("device", {})
        self.info: dict = {}
        self.menu = P.SettingsMenu()
        try:
            cfg["actions"] = A.clean_actions(cfg.get("actions", {}))
            cfg["variables"] = A.clean_variables(cfg.get("variables", {}))
            cfg["command_variables"] = A.clean_command_variables(cfg.get("command_variables", {}),
                                                                 cfg["variables"])
        except ValueError as e:
            log(f"Config: actions/variables ignored: {e}")
            cfg["actions"], cfg["variables"], cfg["command_variables"] = {}, {}, {}
        if "triggers" not in cfg:                    # first run: the measured Discord example
            cfg["triggers"] = {k: dict(v) for k, v in T.PRESETS.items()}
        try:
            cfg["triggers"] = T.clean_triggers(cfg["triggers"])
        except ValueError as e:
            log(f"Config: triggers ignored: {e}")
            cfg["triggers"] = {}
        cfg.pop("calls", None)                       # replaced by triggers
        self.calls = {"start": None, "last": "", "today": 0, "day": time.strftime("%Y-%m-%d")}
        self.save_error: str | None = None
        self.save_failures = 0
        self.disk_low, self.disk_free_mb = False, None
        self._warned: set[str] = set()
        self._shown: tuple | None = None
        self.values = V.Values(self, log)
        self.sounds = Sounds(self, log)
        self.triggers = T.Triggers(self, log)
        self.actions = A.Actions(self, log)
        threading.Thread(target=self._display_ticker, daemon=True).start()
        threading.Thread(target=self._watch_disk, daemon=True).start()
        path = d.get("path", "auto")
        self.phone = CX300(path=None if path in ("", "auto") else path,
                           heartbeat=d.get("heartbeat", True),
                           heartbeat_interval=float(d.get("heartbeat_interval", 15)),
                           language=d.get("language", "en"))
        self._route_apps: set[str] = set()
        self._route_evt = threading.Event()
        threading.Thread(target=self._route_worker, daemon=True).start()
        self._teach_evt = threading.Event()
        self._teach_quiet_until = 0.0        # ignore the sink events our own refresh causes
        threading.Thread(target=self._teach_worker, daemon=True).start()
        threading.Thread(target=self._watch_streams, daemon=True).start()
        self.panel = None
        pc = cfg.get("panel", {})
        if pc.get("enabled", True):
            from .panel import Panel
            try:
                self.panel = Panel(self, int(pc.get("port", 8300)))
                self.panel.start()
                global LOG_HOOK
                LOG_HOOK = lambda line: self.panel.broadcast("log", line=line)  # noqa: E731
                log(f"Control panel on http://127.0.0.1:{self.panel.port} (open with: cx300 panel)")
            except OSError as e:
                log(f"Control panel not started: {e}")
                self.panel = None

    # ---- used by the control panel ----
    def save_config(self) -> bool:
        """Save safely (temporary file + backup). On failure the old file stays and the user
        is told (log, panel, desktop notification)."""
        try:
            storage.atomic_write(config_path(), dump_config(self.cfg), backup=True)
        except OSError as e:
            self.save_failures += 1
            self.save_error = f"Settings weren't saved: {storage.explain(e)}."
            log(f"Could not save the config: {e}")
            self.warn_user("save", self.save_error + " Your earlier settings are still there.")
            return False
        self.save_error = None
        return True

    def warn_user(self, kind: str, text: str) -> None:
        """A desktop notification, at most once per kind until it is cleared."""
        if kind in self._warned:
            return
        self._warned.add(kind)
        if self.panel:
            self.panel.broadcast("warning", text=text)
        try:
            subprocess.Popen(["notify-send", "--app-name=CX300", "--urgency=critical", "CX300", text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def _watch_disk(self) -> None:
        """Warn when the disk that holds the settings is nearly full."""
        while True:
            free = storage.free_mb(config_path().parent)
            if free is not None:
                low = self.disk_low
                if free < storage.LOW_MB and not low:
                    self.disk_low = True
                    log(f"Disk nearly full: {free:.0f} MB free")
                    self.warn_user("disk", f"Your disk is nearly full ({free:.0f} MB left). Settings may not "
                                           f"be saved. Free some space.")
                elif free > storage.OK_MB and low:
                    self.disk_low = False
                    self._warned.discard("disk")
                    log(f"Disk space is fine again ({free:.0f} MB free)")
                self.disk_free_mb = free
            if not self.save_error:
                self._warned.discard("save")
            time.sleep(60)

    def update_config(self, new: dict) -> None:
        """Apply settings from the panel right away and save them."""
        if "keys" in new:
            self.keys.clear()
            self.keys.update({k: v for k, v in new["keys"].items() if v})
        if "display" in new:
            for k in ("idle", "active"):
                if k in new["display"]:
                    self.disp[k] = [str(x) for x in new["display"][k]][:4]
                screen = new["display"].get(f"{k}_layout")
                if k == "active" and screen == "corners":
                    screen = "lines_right"          # see show_state: not during a call
                if screen in P.SCREENS:
                    self.disp[f"{k}_layout"] = screen
        if "audio" in new:
            for k in ("control", "mute_sink_on_hook", "keep_system_default", "teach_browsers"):
                if k in new["audio"]:
                    self.audio[k] = bool(new["audio"][k])
            if "route_streams" in new["audio"]:
                self.audio["route_streams"] = [str(x).strip() for x in new["audio"]["route_streams"]
                                               if str(x).strip()]
            self._applied = None
            self.apply_audio()
            self._route_evt.set()
        if "variables" in new:
            self.cfg["variables"] = A.clean_variables(new["variables"])
            self.actions.sync_defaults()
        if "triggers" in new:
            self.cfg["triggers"] = T.clean_triggers(new["triggers"])
        if "command_variables" in new:
            self.cfg["command_variables"] = A.clean_command_variables(new["command_variables"],
                                                                      self.cfg.get("variables", {}))
            self.values.forget()
        if "actions" in new:
            self.cfg["actions"] = A.clean_actions(new["actions"])
        if not self.save_config():
            raise ValueError(self.save_error)
        self.show_state()
        log("  settings saved from the control panel")

    def audio_state(self) -> dict:
        src, sink = getattr(self, "_names", (None, None))
        def muted(kind: str, name: str | None):
            if not name:
                return None
            return "yes" in audio._out(["pactl", f"get-{kind}-mute", name])
        return {"source": src, "sink": sink,
                "mic_muted": muted("source", src), "speaker_muted": muted("sink", sink),
                "default_sink": audio.default("sink"), "default_source": audio.default("source"),
                "sinks": audio.devices("sinks"), "sources": audio.devices("sources"),
                "card": audio.card_present(),
                "phone_sink": self.audio.get("sink", "auto"),
                "phone_source": self.audio.get("source", "auto"),
                "route_streams": self.audio.get("route_streams", ["Discord"]),
                "streams": [{"app": s["app"], "name": s["name"], "phone": bool(sink) and s["sink"] == sink}
                            for s in audio.streams()]}

    # ---- moving program sound to the phone ----
    def route_streams(self, idle: bool | None = None) -> None:
        """Play matching programs (audio.route_streams) on the phone while it's in use and
        on the system default while it's idle. Other sound of the same program (another
        tab) is kept off the phone, also when PulseAudio remembers the move for it."""
        pats = [str(p).lower() for p in self.audio.get("route_streams", ["Discord"]) if str(p).strip()]
        sink = getattr(self, "_names", (None, None))[1]
        if not pats or not sink:
            return
        if idle is None:
            idle = not (self.phone.is_open and self.phone.active)
        home = audio.default("sink")
        home = home if home and home != sink else None
        for s in audio.streams():
            if any(p in s["name"].lower() or p in s["app"].lower() for p in pats):
                self._route_apps.add(s["app"])
                want = home if idle else sink
            elif s["app"] in self._route_apps and s["sink"] == sink:
                want = home
            else:
                continue
            if not want or s["sink"] == want:
                continue
            stuck = getattr(self, "_unmovable", None)
            if stuck is None:
                stuck = self._unmovable = set()
            if s["index"] in stuck:           # pinned: it will never move, don't retry
                continue
            where = "the phone" if want == sink else want
            err = audio.move_stream(s["index"], want)
            if err is None:
                log(f"  sound of {s['app']} \"{s['name'][:40]}\" -> {where}")
            else:
                stuck.add(s["index"])
                log(f"  sound of {s['app']} \"{s['name'][:40]}\" (stream #{s['index']}) can't be "
                    f"moved to {where}: {err}. The program pinned it to {s['sink']}; "
                    f"it chose that device itself")

    def _route_worker(self) -> None:
        while True:
            self._route_evt.wait()
            time.sleep(0.3)                  # let a burst of sound-server events settle
            self._route_evt.clear()
            try:
                self.route_streams()
            except Exception as e:  # noqa: BLE001
                log(f"  moving sound failed: {e}")

    def _teach_worker(self) -> None:
        while True:
            self._teach_evt.wait()
            time.sleep(2)                    # let a new or removed device settle first
            self._teach_evt.clear()
            if not self.audio.get("teach_browsers", True):
                continue
            sink = getattr(self, "_names", (None, None))[1]
            if not sink:
                continue
            try:
                self._teach_quiet_until = time.time() + 30
                self._teaching = True
                if audio.teach_browsers(sink):
                    log("  Firefox now plays web pages' sound (Discord) on the phone "
                        "(the phone was the default for 2 s)")
            except Exception as e:  # noqa: BLE001
                log(f"  refreshing Firefox's device list failed: {e}")
            finally:
                self._teaching = False
                self._teach_quiet_until = time.time() + 1.5

    def _watch_streams(self) -> None:
        """Re-check routing whenever a program starts playing or its stream changes."""
        while True:
            try:
                p = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, env=audio._ENV)
            except OSError:
                return
            for line in p.stdout:
                if "sink-input" in line and "'remove'" not in line:
                    self._route_evt.set()
                    self.triggers.poke()             # react to new titles at once
                elif (" on sink #" in line and ("'new'" in line or "'remove'" in line)
                      and time.time() > self._teach_quiet_until):
                    self._teach_evt.set()     # a sound device came or went: Firefox re-reads
            p.wait()
            time.sleep(3)

    def apply_lights(self) -> None:
        try:
            self.phone.set_presence(self.lights.get("presence", "off"))
            self.phone.set_message_led(bool(self.lights.get("message", False)))
        except (CX300Error, ValueError) as e:
            log(f"  lights: {e}")

    def apply_audio(self) -> None:
        """Mic is live only when off hook and not muted; speaker only when off hook."""
        if not self.audio.get("control", True):
            return
        src, sink = self.audio.get("source", "auto"), self.audio.get("sink", "auto")
        if src == "auto" or sink == "auto":
            found_src, found_sink = audio.ensure(self.audio.get("auto_load", True))
            src = found_src if src == "auto" else src
            sink = found_sink if sink == "auto" else sink
        if not src and not sink:
            log("  CX300 not found in the sound server")
            return
        if self.audio.get("auto_load", True):
            changed = audio.card_profile_off()
            if changed:
                log(f"  phone's sound card was switched on (a replug?): {changed}; the daemon uses its own sink")
        if self.audio.get("keep_system_default", True) and not getattr(self, "_teaching", False):
            # (not during the 2 s that teach_browsers makes the phone the default on purpose)
            for msg in audio.keep_off_default():
                log(f"  {msg}  (the phone is muted when idle; system audio stays elsewhere)")
        # Live while any device is active: handset, speakerphone or headset.
        idle = not self.phone.active
        mic_off = idle or self.phone.muted
        # "Always audible" sounds of the daemon itself keep the speaker open while idle.
        forced = idle and self.sounds.forcing
        speaker_off = (idle and not forced) if self.audio.get("mute_sink_on_hook", True) else None
        self._names = (src, sink)
        # Only touch what changed: a mute press while idle must not re-mute the speaker
        # (and undo a change you made yourself in the meantime).
        last = getattr(self, "_applied", None)
        mic_changed = last is None or last[0] != mic_off
        spk_changed = speaker_off is not None and (last is None or last[1] != speaker_off)
        self._applied = (mic_off, speaker_off)
        if not (mic_changed or spk_changed):
            return
        audio.set_mute(src if mic_changed else None, sink if spk_changed else None,
                       mic_off, speaker_off)
        log(f"  audio: mic {'OFF' if mic_off else 'ON'}, speaker {'OFF' if speaker_off else 'ON'}"
            + ("  (for a sound of the daemon)" if forced else f"  (device: {self.phone.route or 'none'})"))

    def restore_audio(self) -> None:
        """On exit: unmute the CX300 again, so stopping the daemon never leaves it silent."""
        try:
            self.sounds.stop_all()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.route_streams(idle=True)        # moved sound goes back to the computer
        except Exception:  # noqa: BLE001
            pass
        src, sink = getattr(self, "_names", (None, None))
        if self.audio.get("control", True) and (src or sink):
            audio.set_mute(src, sink, False, False)
            log("  audio restored: mic and speaker unmuted")

    def show_state(self, only_if_changed: bool = False) -> None:
        if not only_if_changed:
            self.actions.custom_display = False
        state = "active" if self.phone.active else "idle"
        lines = self.disp.get(state)
        screen = self.disp.get(f"{state}_layout", "lines")
        if screen not in P.SCREENS:
            screen = "lines"
        if state == "active" and screen == "corners":
            # Lync uses the corners only while idle and its call layout during a call; over the
            # corners the phone's own handset icon stays (seen). Top left, top right, bottom left
            # become the top line, the top right and the bottom line.
            screen, lines = "lines_right", (lines or [])[:3]
        if lines and any(lines) and self.phone.is_open:
            try:
                n = len(P.SCREENS[screen][1])
                lines = tuple((list(self.actions.fill(l) for l in lines) + [""] * n)[:n])
                if only_if_changed and (screen, lines) == self._shown:
                    return
                self.phone.show_screen(screen, lines)
                self._shown = (screen, lines)
            except CX300Error:
                pass

    def _display_ticker(self) -> None:
        """Keep texts with live values ({time}, {call_time}, {song}, …) up to date."""
        while True:
            time.sleep(1)
            try:
                lines = self.disp.get("active" if self.phone.active else "idle") or []
                if (self.phone.is_open and not self.actions.custom_display
                        and any("{" in str(l) for l in lines)):
                    self.show_state(only_if_changed=True)
            except Exception as e:  # noqa: BLE001
                log(f"  display refresh failed: {e}")
                time.sleep(10)

    def calls_today(self) -> int:
        today = time.strftime("%Y-%m-%d")
        if self.calls["day"] != today:
            self.calls.update(day=today, today=0)
        return self.calls["today"]

    def _count_call(self, name: str) -> None:
        if name == "active_on" and not self.calls["start"]:
            self.calls_today()
            self.calls["start"] = time.time()
            self.calls["today"] += 1
        elif name == "active_off" and self.calls["start"]:
            self.calls["last"] = V.mmss(time.time() - self.calls["start"])
            self.calls["start"] = None

    def on_variables_changed(self) -> None:
        """A variable changed: tell the panel, and redraw texts that show variables."""
        if self.panel:
            self.panel.broadcast("variables")
        texts = " ".join(str(x) for k in ("idle", "active") for x in self.disp.get(k, []))
        if "{" in texts.replace("{device}", "") and not self.actions.custom_display:
            self.show_state()

    def run_binding(self, cmd, source: str = "") -> None:
        """What a key does: "@id" runs an action, anything else is a shell command."""
        if isinstance(cmd, str) and cmd.startswith("@"):
            self.actions.run(cmd[1:].strip(), source)
            return
        m = re.fullmatch(r"\s*playerctl\s+(play-pause|next|previous|stop)\s*", cmd or "") if isinstance(cmd, str) else None
        if m and not shutil.which("playerctl"):        # not installed: talk to the players ourselves
            A.media({"play-pause": "play/pause"}.get(m.group(1), m.group(1)), log)
            return
        run_cmd(cmd)

    def handle(self, ev) -> None:
        key = ev.key
        if ev.name in ("ff1e_on", "ff1e_off"):          # unknown input bit: log it to learn what it is
            log(f"[{ev.name}]  unknown input bit FF1E (byte 1, 0x40) changed; raw={ev.raw.hex(' ')}")
            if self.panel:
                self.panel.broadcast("event", name=ev.name, command="")
            return
        boot = getattr(self, "_boot_at", None)
        menu = self.menu.event(ev, time.time() - boot if boot else None, time.monotonic())
        if menu == "opening":
            self._menu_note("Settings menu opening", f"[{ev.name}]  The phone is opening its settings menu "
                            "(key 5 right after power-on); it restarts into it in a few seconds")
            return
        if menu == "ignore":
            log(f"[{ev.name}]  (ignored: the phone's settings menu)")
            return
        if menu == "left":
            self._menu_note("Settings menu closed", "The phone left its settings menu")
            self.show_state()
            return
        if key and ev.released:
            # A key that also has a "held" command runs its normal command on release,
            # so holding it runs only the held command.
            if getattr(self, "_held", None) == key:
                self._held = None
                cmd = self.keys.get(f"key_{key}")
                log(f"  key_{key} let go before 1.5 s: running its command")
                if self.panel and cmd:
                    self.panel.broadcast("event", name=f"key_{key}", command=str(cmd))
                self.run_binding(cmd, f"key_{key}")
            self.run_binding(self.keys.get(ev.name), ev.name)
            return
        wait = bool(key and not ev.long and self.keys.get(f"key_{key}_long"))
        if key:
            self._held = key if wait else None
        log(f"[{ev.name}]" + ("  (waits: runs on release, or key_" + key + "_long when held)" if wait else "")
            + (f"  raw={ev.raw.hex(' ')}" if DEBUG else ""))
        if self.panel:
            self.panel.broadcast("event", name=ev.name,
                                 command="" if wait else str(self.keys.get(ev.name) or ""))
        if ev.name in ("active_on", "active_off"):
            self._count_call(ev.name)
        if ev.name == "active_on":
            self.triggers.answered()
            self.sounds.answered()
        if ev.name in ("active_on", "active_off", "mute_on", "mute_off"):
            self.apply_audio()
        if ev.name in ("active_on", "active_off"):
            self.show_state()
            self._route_evt.set()
        if not wait:
            self.run_binding(self.keys.get(ev.name), ev.name)

    def _menu_check(self, conn: int) -> None:
        """A few seconds after connecting: volume still 0 means the phone is in its own menu."""
        if conn == getattr(self, "_conn", 0) and self.phone.is_open:
            if self.menu.check(self.phone.parser.volume) == "inside":
                self._menu_note("Settings menu open", "The phone is in its settings menu "
                                "(keys go to the menu until you leave it with *)")

    def _menu_note(self, short: str, line: str) -> None:
        """Log a settings-menu change and show it in the panel's event list."""
        log(line)
        if self.panel:
            self.panel.broadcast("menu", text=short)

    def run(self) -> None:
        log("cx300d started")
        self.apply_audio()
        self._teach_evt.set()
        while True:
            try:
                self.phone.open()
                raw = getattr(self.phone, "startup_report", None)
                log(f"Connected to {self.phone.path}  (device: {self.phone.route or 'none'}, "
                    f"start report: {raw.hex(' ') if raw else 'none'})")
                self._boot_at = time.time()               # until info() gives the real uptime
                menu = self.menu.connected(raw, time.monotonic())
                if menu == "opening":
                    self._menu_note("Settings menu opening", "The phone is opening its settings menu "
                                    "(key 5 held while plugging in); it restarts into it in a few seconds")
                elif menu == "inside":
                    self._menu_note("Settings menu open", "The phone is in its settings menu "
                                    "(keys go to the menu until you leave it with *)")
                self._applied = None                      # set everything once on connect
                self.apply_audio()
                self._route_evt.set()
                self.apply_lights()
                self.show_state()
                try:
                    i = self.phone.info()
                    self.info = {k: i[k] for k in ("product", "serial", "firmware")}
                    self.info["powered_on_at"] = self._boot_at = time.time() - i["uptime"]
                except Exception:  # noqa: BLE001
                    pass
                self._conn = getattr(self, "_conn", 0) + 1     # look for the menu CHECK s after power-on
                wait = max(0.2, P.SettingsMenu.CHECK - (time.time() - self._boot_at))
                threading.Timer(wait, self._menu_check, args=(self._conn,)).start()
                if self.panel:
                    self.panel.broadcast("connected")
                for ev in self.phone.events():
                    self.handle(ev)
            except DeviceNotFound:
                time.sleep(3)
                continue
            except CX300Error as e:
                log(f"Connection lost: {e}")
                if self.panel:
                    self.panel.broadcast("disconnected")
            finally:
                self.phone.close()
            # Phone gone: treat as on hook so nothing stays live.
            self.phone.parser.reset()
            self._applied = None
            self.apply_audio()
            self._route_evt.set()
            time.sleep(1)


def main() -> None:
    # systemctl stop sends SIGTERM: turn it into a normal exit so cleanup runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    d = Daemon(load_config())
    try:
        d.run()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        d.restore_audio()


if __name__ == "__main__":
    main()
