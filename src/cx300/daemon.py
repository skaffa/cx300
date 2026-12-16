"""cx300d: handset mutes/unmutes audio, buttons run commands from a TOML config.

Config location (first that exists):
    --config PATH, $CX300_CONFIG, ~/.config/cx300/config.toml
Run:  cx300d [--config PATH] [--debug]
"""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from . import audio
from .device import CX300, CX300Error, DeviceNotFound

DEFAULT_CONFIG = """\
# cx300d instellingen. Commando's worden uitgevoerd alsof je ze in de terminal typt.

[device]
heartbeat = true          # houdt Speaker/Headset/scherm/lampjes actief
heartbeat_interval = 15

[audio]
control = true            # hoorn erop = gedempt, hoorn eraf = aan
source = "auto"           # "auto" = zoek CX300 zelf, of vaste pactl-naam
sink = "auto"
auto_load = true          # voeg CX300 zelf toe als PulseAudio hem niet oppikt
mute_sink_on_hook = true

[display]
idle = ["Klaar", ""]      # tekst als de hoorn erop ligt (leeg laten = niets)
active = ["Hoorn op", ""] # tekst als de hoorn eraf is

[keys]
# Mogelijke namen: hook_up hook_down mute_on mute_off hold redial delete
#                  speaker headset key_0..key_9 key_star key_hash
hold    = "playerctl play-pause"
redial  = "playerctl previous"
delete  = "playerctl next"
speaker = "pactl set-sink-volume @DEFAULT_SINK@ +5%"
headset = "pactl set-sink-volume @DEFAULT_SINK@ -5%"
# key_1 = "xdg-open https://claude.ai"
"""

DEBUG = "--debug" in sys.argv


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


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
        log(f"Standaardconfig aangemaakt: {path}")
    with open(path, "rb") as f:
        return tomllib.load(f)


def run_cmd(cmd) -> None:
    if not cmd:
        return
    try:
        subprocess.Popen(cmd if isinstance(cmd, list) else shlex.split(cmd),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except Exception as e:  # noqa: BLE001
        log(f"  commando mislukt: {cmd!r}: {e}")


class Daemon:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.audio = cfg.get("audio", {})
        self.keys = cfg.get("keys", {})
        self.disp = cfg.get("display", {})
        d = cfg.get("device", {})
        self.phone = CX300(heartbeat=d.get("heartbeat", True),
                           heartbeat_interval=float(d.get("heartbeat_interval", 15)))

    def apply_audio(self) -> None:
        if not self.audio.get("control", True):
            return
        src, sink = self.audio.get("source", "auto"), self.audio.get("sink", "auto")
        if src == "auto" or sink == "auto":
            fs, fk = audio.ensure(self.audio.get("auto_load", True))
            src = fs if src == "auto" else src
            sink = fk if sink == "auto" else sink
        if not src and not sink:
            log("  CX300 niet gevonden in het geluidssysteem")
            return
        off = not self.phone.offhook
        mic_off = off or self.phone.muted
        audio.set_mute(src, sink, mic_off, off if self.audio.get("mute_sink_on_hook", True) else None)
        log(f"  audio: microfoon {'UIT' if mic_off else 'AAN'}, luidspreker {'UIT' if off else 'AAN'}")

    def show_state(self) -> None:
        lines = self.disp.get("active" if self.phone.offhook else "idle")
        if lines and any(lines) and self.phone.is_open:
            try:
                self.phone.display(*(list(lines) + ["", ""])[:2])
            except CX300Error:
                pass

    def handle(self, ev) -> None:
        log(f"[{ev.name}]" + (f"  raw={ev.raw.hex(' ')}" if DEBUG else ""))
        if ev.name in ("hook_up", "hook_down", "mute_on", "mute_off"):
            self.apply_audio()
        if ev.name in ("hook_up", "hook_down"):
            self.show_state()
        run_cmd(self.keys.get(ev.name))

    def run(self) -> None:
        log("cx300d gestart")
        self.apply_audio()
        while True:
            try:
                self.phone.open()
                log(f"Verbonden met {self.phone.path}")
                self.show_state()
                for ev in self.phone.events():
                    self.handle(ev)
            except DeviceNotFound:
                time.sleep(3)
                continue
            except CX300Error as e:
                log(f"Verbinding weg: {e}")
            finally:
                self.phone.close()
            self.phone.parser.reset()
            self.apply_audio()
            time.sleep(1)


def main() -> None:
    try:
        Daemon(load_config()).run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
