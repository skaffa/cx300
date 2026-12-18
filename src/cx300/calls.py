"""Incoming calls from apps and websites: ring the phone while they ring.

Two ways to notice a call, both set in [calls]:
- titles: the title of a program's sound. Firefox names each sound after its tab, and Discord
  sets its tab title to "Incoming Call" (blinking, about once a second) while a call comes in,
  for voice and video calls, never for calls you make or for messages (measured).
- notifications: words in a desktop notification (summary or body), for apps that announce
  calls that way.
A call ends when the title has not been seen for 3 s (picked up in the app, or the caller hung
up), when the phone is picked up, or 45 s after a matching notification.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time
from typing import TYPE_CHECKING, Callable

from . import audio, x11

if TYPE_CHECKING:
    from .daemon import Daemon

DEFAULTS = {"enabled": True, "titles": ["Incoming Call"], "notifications": [], "action": "ring",
            "answer_with_handset": True, "answer_keys": "Control_L+Return", "silence_app_ring": False}
TITLE_GONE = 3.0             # the title blinks: gone this long = the call is over
NOTIFY_RING = 45.0


class Calls:
    def __init__(self, daemon: "Daemon", log: Callable[[str], None]):
        self.d, self.log = daemon, log
        self.lock = threading.Lock()
        self.call: dict | None = None        # {"app", "match", "via", "since", "seen"}
        self._silenced: set[str] = set()
        threading.Thread(target=self._poll_titles, daemon=True).start()
        threading.Thread(target=self._watch_notifications, daemon=True).start()

    @property
    def cfg(self) -> dict:
        c = self.d.cfg.setdefault("calls", {})
        return {k: c.get(k, v) for k, v in DEFAULTS.items()}

    @property
    def incoming(self) -> bool:
        return self.call is not None

    @property
    def app(self) -> str:
        return (self.call or {}).get("app", "")

    # ---- noticing ----
    def match_title(self, name: str) -> str | None:
        n = name.lower()
        return next((p for p in self.cfg["titles"] if p.strip() and p.strip().lower() in n), None)

    def _poll_titles(self) -> None:
        while True:
            time.sleep(0.4)
            try:
                c = self.cfg
                if not c["enabled"] or not any(p.strip() for p in c["titles"]):
                    if self.call and self.call["via"] == "title":
                        self.end("call detection switched off")
                    continue
                for st in audio.streams():
                    m = self.match_title(st["name"])
                    if m:
                        self.seen(st["app"] or "an app", m, "title")
                        if c["silence_app_ring"] and st["index"] not in self._silenced:
                            audio._out(["pactl", "set-sink-input-mute", st["index"], "1"])
                            self._silenced.add(st["index"])
                with self.lock:
                    call = self.call
                if call and call["via"] == "title" and time.monotonic() - call["seen"] > TITLE_GONE:
                    self.end("the app stopped ringing")
                elif call and call["via"] == "notification" and time.monotonic() - call["since"] > NOTIFY_RING:
                    self.end("no answer")
            except Exception as e:  # noqa: BLE001
                self.log(f"  call detection: {e}")
                time.sleep(5)

    def _watch_notifications(self) -> None:
        while True:
            try:
                p = subprocess.Popen(["dbus-monitor", "--session",
                                      "interface='org.freedesktop.Notifications',member='Notify'"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            except OSError:
                return
            fields: list[str] | None = None
            for line in p.stdout:
                if "member=Notify" in line:
                    fields = []
                elif fields is not None and line.strip().startswith("string "):
                    fields.append(line.strip()[8:-1] if line.strip().endswith('"') else line.strip()[8:])
                    if len(fields) == 4:                 # app, icon, summary, body
                        self._notification(fields[0], fields[2], fields[3])
                        fields = None
            p.wait()
            time.sleep(3)

    def _notification(self, app: str, summary: str, body: str) -> None:
        c = self.cfg
        if not c["enabled"] or app == "CX300":
            return
        text = f"{summary} {body}".lower()
        m = next((p for p in c["notifications"] if p.strip() and p.strip().lower() in text), None)
        if m:
            self.seen(app or "an app", m, "notification")

    # ---- ringing ----
    def seen(self, app: str, match: str, via: str) -> None:
        now = time.monotonic()
        with self.lock:
            if self.call:
                self.call["seen"] = now
                return
            if self.d.phone.active:                      # already on the phone: don't ring
                return
            self.call = {"app": app, "match": match, "via": via, "since": now, "seen": now}
        self.log(f"  incoming call ({app}: \"{match}\")")
        self.d.on_variables_changed()
        action = self.cfg["action"]
        if action and action in self.d.cfg.get("actions", {}):
            self.d.actions.run(action, "incoming call")
        else:                                            # no action set: ring anyway
            s = self.d.sounds
            s.play(s.resolve("ring"), times=None, until_answer=True, force=True)
            s.blink("red", None, until_answer=True)

    def end(self, why: str) -> None:
        with self.lock:
            call, self.call = self.call, None
        for idx in list(self._silenced):
            audio._out(["pactl", "set-sink-input-mute", idx, "0"])
        self._silenced.clear()
        if not call:
            return
        self.log(f"  call ringing stopped: {why}")
        self.d.sounds.stop_all(only_ringing=True)
        if self.d.actions.custom_display:
            self.d.show_state()
        self.d.on_variables_changed()

    def answered(self) -> None:
        """The handset was lifted (or speaker/headset pressed) while an app rings."""
        call = self.call
        if not call:
            return
        if call["via"] == "title" and self.cfg["answer_with_handset"]:
            keys = [k.strip() for k in self.cfg["answer_keys"].split("+") if k.strip()]
            threading.Thread(target=self._answer, args=(call["match"], keys), daemon=True).start()
        self.end("picked up")

    def _answer(self, title: str, keys: list[str]) -> None:
        if not x11.available():
            self.log("  can't answer in the app: no X11 session (answer it there yourself)")
            return
        if x11.press_in(title, *keys):
            self.log(f"  answered in the app ({'+'.join(keys)} in the window showing \"{title}\")")
        else:
            self.log(f"  couldn't answer in the app: no window shows \"{title}\" (is the tab in front?)")
