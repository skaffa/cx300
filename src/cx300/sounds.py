"""Sounds on the phone: built-in tones (made here, no files needed) or your own files.

The CX300 has no ringer of its own: a phone app rings by playing a ring tone to the phone.
Played while the handset is down, sound comes out of the phone's speaker; with the handset
lifted it plays in the handset.

"Always audible" (force) opens the phone's speaker for that sound even while idle, and
mutes every other program's sound on the phone meanwhile, so only the daemon's own sound
breaks the "nothing passes while the handset is down" rule.
"""
from __future__ import annotations

import math
import os
import struct
import subprocess
import threading
import time
import wave
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from . import audio

if TYPE_CHECKING:
    from .daemon import Daemon

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "cx300" / "tones"
RATE = 16000                       # the phone's own rate: no resampling
APP = "cx300d-sound"               # application.name of our streams

# name: (label, [(seconds, [frequencies]) ...]); an empty frequency list is silence.
# Dutch/European tones use 425 Hz.
TONES: dict[str, tuple[str, list]] = {
    "ring": ("Ring", [(0.025 * 1, [1100]), (0.025, [1300])] * 20 + [(0.2, [])]
             + [(0.025, [1100]), (0.025, [1300])] * 20 + [(2.0, [])]),
    "ring_soft": ("Ring, soft", [(0.6, [660, 880]), (0.15, []), (0.6, [660, 880]), (2.0, [])]),
    "ringback": ("Ringback (waiting for an answer)", [(1.0, [425]), (4.0, [])]),
    "busy": ("Busy", [(0.5, [425]), (0.5, [])] * 3),
    "dial": ("Dial tone", [(3.0, [425])]),
    "beep": ("Beep", [(0.15, [1000])]),
    "double_beep": ("Double beep", [(0.1, [880]), (0.08, []), (0.1, [880])]),
    "chime": ("Chime", [(0.25, [784]), (0.35, [523])]),
}


def tone_file(name: str) -> Path:
    """Make (once) and return the WAV file for a built-in tone."""
    path = CACHE / f"{name}.wav"
    if path.exists():
        return path
    CACHE.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for secs, freqs in TONES[name][1]:
        n = int(secs * RATE)
        fade = min(n // 2, int(0.004 * RATE))           # 4 ms fades: no clicks
        for i in range(n):
            if not freqs:
                frames += b"\0\0"
                continue
            v = sum(math.sin(2 * math.pi * f * i / RATE) for f in freqs) / len(freqs)
            g = min(1.0, i / fade, (n - 1 - i) / fade) if fade else 1.0
            frames += struct.pack("<h", int(v * g * 0.6 * 32767))
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))
    tmp.replace(path)
    return path


class Sound:
    def __init__(self, file: Path, times: int | None, until_answer: bool, force: bool):
        self.file, self.times, self.until_answer, self.force = file, times, until_answer, force
        self.stop = threading.Event()
        self.proc: subprocess.Popen | None = None
        self.done = threading.Event()


class Sounds:
    """Plays sounds on the phone's sink, one thread per sound."""

    def __init__(self, daemon: "Daemon", log: Callable[[str], None]):
        self.d = daemon
        self.log = log
        self.lock = threading.Lock()
        self.playing: list[Sound] = []
        self._muted_by_us: set[str] = set()
        self._blink: threading.Event | None = None
        self.blinking = False

    @property
    def forcing(self) -> bool:
        with self.lock:
            return any(s.force for s in self.playing)

    @property
    def ringing(self) -> bool:
        with self.lock:
            return any(s.until_answer for s in self.playing) or (self.blinking and self._blink_answer)

    @property
    def any(self) -> bool:
        with self.lock:
            return bool(self.playing)

    def resolve(self, sound: str, file: str = "") -> Path:
        if sound == "file":
            p = Path(os.path.expanduser(file.strip()))
            if not p.is_file():
                raise RuntimeError(f"sound file not found: {file!r}")
            return p
        if sound not in TONES:
            raise RuntimeError(f"unknown sound {sound!r}")
        return tone_file(sound)

    def play(self, file: Path, times: int | None = 1, until_answer: bool = False,
             force: bool = False, wait: bool = False) -> None:
        """times=None: until stopped (or picked up, with until_answer)."""
        s = Sound(file, times, until_answer, force)
        if until_answer and self.d.phone.active:
            return                                   # already picked up: nothing to ring for
        with self.lock:
            self.playing.append(s)
        self.d.on_variables_changed()
        if force:
            self._open_speaker()
        t = threading.Thread(target=self._run, args=(s,), daemon=True)
        t.start()
        if wait:
            s.done.wait()

    def _run(self, s: Sound) -> None:
        sink = getattr(self.d, "_names", (None, None))[1] or "@DEFAULT_SINK@"
        n = 0
        try:
            while not s.stop.is_set() and (s.times is None or n < s.times):
                n += 1
                try:
                    s.proc = subprocess.Popen(
                        ["paplay", "-d", sink, "--volume=65536", f"--property=application.name={APP}",
                         str(s.file)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                except OSError as e:
                    self.log(f"  could not play a sound: {e}")
                    break
                while s.proc.poll() is None:
                    if s.stop.wait(0.05):
                        s.proc.terminate()
                        break
                if s.proc.returncode not in (0, None, -15):
                    err = (s.proc.stderr.read() or b"").decode(errors="replace").strip()
                    self.log(f"  sound failed: {err or s.proc.returncode}")
                    break
        finally:
            with self.lock:
                if s in self.playing:
                    self.playing.remove(s)
                still_forcing = any(x.force for x in self.playing)
            if s.force and not still_forcing:
                self._close_speaker()
            s.done.set()
            self.d.on_variables_changed()

    def stop_all(self, only_ringing: bool = False) -> None:
        with self.lock:
            for s in self.playing:
                if not only_ringing or s.until_answer:
                    s.stop.set()
        if self._blink and (not only_ringing or self._blink_answer):
            self._blink.set()

    def answered(self) -> None:
        """The phone was picked up: stop everything that rings until then."""
        if self.ringing:
            self.log("  picked up: ringing stops")
        self.stop_all(only_ringing=True)

    # ---- forcing: the phone's speaker opens for our sound only ----
    def _open_speaker(self) -> None:
        d = self.d
        sink = getattr(d, "_names", (None, None))[1]
        if not sink:
            return
        others = []
        for st in audio.streams():
            if st["sink"] == sink and st["app"] != APP:
                others.append(st["index"])
        for idx in others:
            if idx not in self._muted_by_us:
                audio._out(["pactl", "set-sink-input-mute", idx, "1"])
                self._muted_by_us.add(idx)
        d._applied = None
        d.apply_audio()                              # sees forcing: speaker stays open

    def _close_speaker(self) -> None:
        for idx in list(self._muted_by_us):
            audio._out(["pactl", "set-sink-input-mute", idx, "0"])
        self._muted_by_us.clear()
        self.d._applied = None
        self.d.apply_audio()

    # ---- blinking the presence light (the phone has no blink of its own) ----
    _blink_answer = False

    def blink(self, color: str, seconds: float | None, until_answer: bool) -> None:
        if self._blink:
            self._blink.set()
        if until_answer and self.d.phone.active:
            return
        stop = self._blink = threading.Event()
        self._blink_answer, self.blinking = until_answer, True
        before = self.d.lights.get("presence", "off")

        def run():
            end = time.monotonic() + seconds if seconds else None
            on = True
            try:
                while not stop.is_set() and (end is None or time.monotonic() < end):
                    if self.d.phone.is_open:
                        self.d.phone.set_presence(color if on else "off")
                    on = not on
                    stop.wait(0.5)
            finally:
                if self._blink is stop:
                    self.blinking = False
                if self.d.phone.is_open:
                    self.d.phone.set_presence(self.d.lights.get("presence", before))
                self.d.on_variables_changed()
        threading.Thread(target=run, daemon=True).start()
