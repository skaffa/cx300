"""Triggers: when a text shows up somewhere on the computer, run an action.

A trigger watches one source for its words:
- "sound": the title of a program's sound. Firefox names each sound after its tab, so this
  sees browser tabs that make sound (Discord titles its tab "Incoming Call" while a call comes
  in, blinking about once a second; measured).
- "window": the title of a window (also programs without sound). X11 only.
- "notification": the summary or body of a desktop notification.
It starts when the words appear and stops when they have been gone for a few seconds (a
notification: after `seconds`). Each start and stop can run an action.

A trigger marked as a call rings "until picked up": lifting the handset stops it and can press
answer keys in the window that shows the words (Discord: Ctrl+Enter).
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

SOURCES = ("sound", "window", "notification")
GONE = 3.0                    # titles blink: gone this long = stopped
FIELDS = {"name": "", "enabled": True, "source": "sound", "match": [], "start": "", "stop": "",
          "call": False, "answer_keys": "", "silence": False, "seconds": 30}
PRESETS = {
    "discord_call": {"name": "Discord call", "enabled": True, "source": "sound", "match": ["Incoming Call"],
                     "start": "ring", "stop": "", "call": True, "answer_keys": "Control_L+Return",
                     "silence": False, "seconds": 30},
}
ID_RE = re.compile(r"^[a-z0-9_]{1,40}$")


def clean_triggers(triggers) -> dict:
    if not isinstance(triggers, dict):
        raise ValueError("triggers must be a table")
    out = {}
    for tid, t in triggers.items():
        if not ID_RE.match(str(tid)):
            raise ValueError(f"trigger id {tid!r}: use a-z, 0-9 and _")
        if not isinstance(t, dict):
            raise ValueError(f"trigger {tid}: must be a table")
        c = {}
        for k, default in FIELDS.items():
            v = t.get(k, default)
            if isinstance(default, bool):
                v = v.strip().lower() in ("1", "true", "on", "yes") if isinstance(v, str) else bool(v)
            elif isinstance(default, list):
                v = [str(x).strip() for x in (v if isinstance(v, list) else str(v).split(",")) if str(x).strip()]
            elif isinstance(default, int):
                try:
                    v = max(1, min(3600, int(float(v))))
                except (TypeError, ValueError):
                    v = default
            else:
                v = str(v).strip()
            c[k] = v
        if c["source"] not in SOURCES:
            raise ValueError(f"trigger {tid}: source must be one of {SOURCES}")
        c["name"] = (c["name"] or tid)[:60]
        out[tid] = c
    return out


class Triggers:
    def __init__(self, daemon: "Daemon", log: Callable[[str], None]):
        self.d, self.log = daemon, log
        self.lock = threading.Lock()
        self.active: dict[str, dict] = {}       # id -> {"app", "text", "since", "seen"}
        self._silenced: dict[str, set[str]] = {}
        self._wake = threading.Event()
        threading.Thread(target=self._poll, daemon=True).start()
        threading.Thread(target=self._watch_notifications, daemon=True).start()

    @property
    def rules(self) -> dict:
        return self.d.cfg.setdefault("triggers", {})

    def _enabled(self, source: str) -> list[tuple[str, dict]]:
        return [(tid, t) for tid, t in self.rules.items()
                if t.get("enabled", True) and t.get("source") == source and t.get("match")]

    @staticmethod
    def find(words: list[str], text: str) -> str | None:
        low = text.lower()
        return next((w for w in words if w.strip() and w.strip().lower() in low), None)

    # ---- values ----
    @property
    def incoming_call(self) -> bool:
        with self.lock:
            return any(self.rules.get(t, {}).get("call") for t in self.active)

    @property
    def call_app(self) -> str:
        with self.lock:
            return next((a["app"] for t, a in self.active.items() if self.rules.get(t, {}).get("call")), "")

    @property
    def names(self) -> str:
        with self.lock:
            return ", ".join(self.rules.get(t, {}).get("name", t) for t in self.active)

    # ---- watching ----
    def poke(self) -> None:
        """A sound appeared or changed (PulseAudio event): look at the titles right away."""
        self._wake.set()

    def _poll(self) -> None:
        """Sound titles are checked as soon as PulseAudio reports a change (poke), and once a
        second anyway (to notice the end, and as a fallback); window titles every 0.8 s."""
        last_windows = 0.0
        while True:
            self._wake.wait(1.0)
            self._wake.clear()
            try:
                sound = self._enabled("sound")
                if sound:
                    for st in audio.streams():
                        for tid, t in sound:
                            w = self.find(t["match"], st["name"])
                            if w:
                                self.seen(tid, st["app"] or "an app", w)
                                if t.get("silence") and st["index"] not in self._silenced.setdefault(tid, set()):
                                    audio._out(["pactl", "set-sink-input-mute", st["index"], "1"])
                                    self._silenced[tid].add(st["index"])
                window = self._enabled("window")
                if window and time.monotonic() - last_windows > 0.8 and x11.available():
                    last_windows = time.monotonic()
                    for _, title in x11.windows():
                        for tid, t in window:
                            w = self.find(t["match"], title)
                            if w:
                                self.seen(tid, title.rsplit(" — ", 1)[-1] or "a window", w)
                now = time.monotonic()
                with self.lock:
                    items = list(self.active.items())
                for tid, a in items:
                    t = self.rules.get(tid)
                    if not t or not t.get("enabled", True):
                        self.end(tid, "switched off")
                    elif t["source"] == "notification":
                        if now - a["since"] > t.get("seconds", 30):
                            self.end(tid, "time is up")
                    elif now - a["seen"] > GONE:
                        self.end(tid, "the words are gone")
            except Exception as e:  # noqa: BLE001
                self.log(f"  triggers: {e}")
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
                    v = line.strip()[7:].strip()
                    fields.append(v[1:-1] if v.startswith('"') and v.endswith('"') else v.strip('"'))
                    if len(fields) == 4:                 # app, icon, summary, body
                        self.notification(fields[0], fields[2], fields[3])
                        fields = None
            p.wait()
            time.sleep(3)

    def notification(self, app: str, summary: str, body: str) -> None:
        if app == "CX300":                               # our own notifications
            return
        for tid, t in self._enabled("notification"):
            w = self.find(t["match"], f"{summary} {body}")
            if w:
                self.seen(tid, app or "an app", w)

    # ---- start / stop ----
    def seen(self, tid: str, app: str, text: str) -> None:
        now = time.monotonic()
        t = self.rules.get(tid, {})
        with self.lock:
            if tid in self.active:
                self.active[tid]["seen"] = now
                return
            if t.get("call") and self.d.phone.active:   # already on the phone: no ringing
                return
            self.active[tid] = {"app": app, "text": text, "since": now, "seen": now}
        self.log(f"  trigger {t.get('name', tid)!r} starts ({app}: \"{text}\")")
        self.d.on_variables_changed()
        start = t.get("start", "")
        if start and start in self.d.cfg.get("actions", {}):
            self.d.actions.run(start, f"trigger {t.get('name', tid)}")
        elif t.get("call"):                             # a call without an action: ring anyway
            s = self.d.sounds
            s.play(s.resolve("ring"), times=None, until_answer=True, force=True)
            s.blink("red", None, until_answer=True)

    def end(self, tid: str, why: str) -> None:
        with self.lock:
            a = self.active.pop(tid, None)
        for idx in self._silenced.pop(tid, set()):
            audio._out(["pactl", "set-sink-input-mute", idx, "0"])
        if not a:
            return
        t = self.rules.get(tid, {})
        self.log(f"  trigger {t.get('name', tid)!r} stops: {why}")
        if t.get("call"):
            self.d.sounds.stop_all(only_ringing=True)
            if self.d.actions.custom_display:
                self.d.show_state()
        stop = t.get("stop", "")
        if stop and stop in self.d.cfg.get("actions", {}):
            self.d.actions.run(stop, f"trigger {t.get('name', tid)} stopped")
        self.d.on_variables_changed()

    def fire(self, tid: str) -> None:
        """Start a trigger by hand (the panel's Test button); it stops after a few seconds."""
        t = self.rules.get(tid)
        if not t:
            raise ValueError(f"no trigger called {tid!r}")
        self.seen(tid, "a test", (t.get("match") or ["test"])[0])

    def answered(self) -> None:
        """The phone was picked up: stop every call trigger, answering in its window."""
        with self.lock:
            calls = [(tid, dict(a)) for tid, a in self.active.items() if self.rules.get(tid, {}).get("call")]
        for tid, a in calls:
            t = self.rules.get(tid, {})
            keys = [k.strip() for k in t.get("answer_keys", "").split("+") if k.strip()]
            if keys and t.get("source") in ("sound", "window") and a["app"] != "a test":
                threading.Thread(target=self._answer, args=(a["text"], keys), daemon=True).start()
            self.end(tid, "picked up")

    def _answer(self, text: str, keys: list[str]) -> None:
        if not x11.available():
            self.log("  can't answer in the app: no X11 session (answer it there yourself)")
        elif x11.press_in(text, *keys):
            self.log(f"  answered in the app ({'+'.join(keys)} in the window showing \"{text}\")")
        else:
            self.log(f"  couldn't answer in the app: no window shows \"{text}\" (is its tab in front?)")
