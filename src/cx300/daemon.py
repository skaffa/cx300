"""cx300d: the handset mutes/unmutes audio, buttons run commands from a TOML config.

Config location (first one that applies):
    --config PATH, $CX300_CONFIG, ~/.config/cx300/config.toml
Run:  cx300d [--config PATH] [--debug]
"""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from . import audio
from .device import CX300, CX300Error, DeviceNotFound

DEFAULT_CONFIG = """\
# cx300d settings. Commands run as if you typed them in a terminal.

[device]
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

[display]
idle = ["Ready", ""]      # text while no audio device is active (empty = leave as is)
active = ["{device}", ""] # text while handset/speaker/headset is active; {device} = which one

[keys]
# Event names: hook_up hook_down active_on active_off mute_on mute_off hold redial
#              delete speaker headset key_0..key_9 key_star key_hash
# Shell syntax (|, &&, ;, >, $VAR) is allowed; such commands run via `sh -c`.
hold    = "playerctl play-pause"
redial  = "playerctl previous"
delete  = "playerctl next"
speaker = "pactl set-sink-volume @DEFAULT_SINK@ +5%"
headset = "pactl set-sink-volume @DEFAULT_SINK@ -5%"
# key_1 = "xdg-open https://claude.ai"
"""

DEBUG = "--debug" in sys.argv


# Also log to a file: on some systems (e.g. Debian/Parrot without persistent journal)
# a normal user can't read `journalctl --user`.
LOG_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "cx300" / "cx300d.log"


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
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
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_CONFIG)
        log(f"Created default config: {path}")
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        log(f"Config error in {path}: {e}")
        log("Fix the file (or delete it to get the default back) and restart cx300d.")
        sys.exit(1)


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
        self.audio = cfg.get("audio", {})
        self.keys = cfg.get("keys", {})
        self.disp = cfg.get("display", {})
        d = cfg.get("device", {})
        self.phone = CX300(heartbeat=d.get("heartbeat", True),
                           heartbeat_interval=float(d.get("heartbeat_interval", 15)),
                           language=d.get("language", "en"))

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
        if self.audio.get("keep_system_default", True):
            for msg in audio.keep_off_default():
                log(f"  {msg}  (the phone is muted when idle; system audio stays elsewhere)")
        # Live while any device is active: handset, speakerphone or headset.
        idle = not self.phone.active
        mic_off = idle or self.phone.muted
        speaker_off = idle if self.audio.get("mute_sink_on_hook", True) else None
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
        log(f"  audio: mic {'OFF' if mic_off else 'ON'}, speaker {'OFF' if idle else 'ON'}"
            f"  (device: {self.phone.route or 'none'})")

    def restore_audio(self) -> None:
        """On exit: unmute the CX300 again, so stopping the daemon never leaves it silent."""
        src, sink = getattr(self, "_names", (None, None))
        if self.audio.get("control", True) and (src or sink):
            audio.set_mute(src, sink, False, False)
            log("  audio restored: mic and speaker unmuted")

    def show_state(self) -> None:
        lines = self.disp.get("active" if self.phone.active else "idle")
        if lines and any(lines) and self.phone.is_open:
            try:
                dev = (self.phone.route or "").capitalize()
                lines = [str(l).replace("{device}", dev) for l in lines]
                self.phone.display(*(lines + ["", ""])[:2])
            except CX300Error:
                pass

    def handle(self, ev) -> None:
        log(f"[{ev.name}]" + (f"  raw={ev.raw.hex(' ')}" if DEBUG else ""))
        if ev.name in ("active_on", "active_off", "mute_on", "mute_off"):
            self.apply_audio()
        if ev.name in ("active_on", "active_off"):
            self.show_state()
        run_cmd(self.keys.get(ev.name))

    def run(self) -> None:
        log("cx300d started")
        self.apply_audio()
        while True:
            try:
                self.phone.open()
                raw = getattr(self.phone, "startup_report", None)
                log(f"Connected to {self.phone.path}  (device: {self.phone.route or 'none'}, "
                    f"start report: {raw.hex(' ') if raw else 'none'})")
                self._applied = None                      # set everything once on connect
                self.apply_audio()
                self.show_state()
                for ev in self.phone.events():
                    self.handle(ev)
            except DeviceNotFound:
                time.sleep(3)
                continue
            except CX300Error as e:
                log(f"Connection lost: {e}")
            finally:
                self.phone.close()
            # Phone gone: treat as on hook so nothing stays live.
            self.phone.parser.reset()
            self._applied = None
            self.apply_audio()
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
