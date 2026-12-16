"""High-level access to a Polycom CX300 (R2) over Linux hidraw."""
from __future__ import annotations

import fcntl
import glob
import os
import select
import threading
import time
from collections import defaultdict
from typing import Callable, Iterator

from . import protocol as P
from .protocol import Event


class CX300Error(Exception):
    pass


class DeviceNotFound(CX300Error):
    pass


class DeviceDisconnected(CX300Error):
    pass


def find_devices() -> list[str]:
    """Return /dev/hidrawN paths of connected CX300 phones."""
    found = []
    for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            uevent = open(os.path.join(path, "device", "uevent")).read().upper()
        except OSError:
            continue
        if f"{P.VENDOR_ID:08X}" in uevent:
            found.append("/dev/" + os.path.basename(path))
    return found


def _ioc_set_feature(length: int) -> int:
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06   # HIDIOCSFEATURE


class CX300:
    """A connected CX300.

    Example::

        from cx300 import CX300

        with CX300() as phone:
            phone.display("Hallo", "wereld")

            @phone.on("hook_up")
            def picked_up(ev):
                print("hoorn op!")

            phone.run()          # blocks; or: for ev in phone.events(): ...
    """

    def __init__(self, path: str | None = None, heartbeat: bool = True,
                 heartbeat_interval: float = P.HEARTBEAT_INTERVAL, write_pause: float = 0.0):
        self.path = path
        self.heartbeat_enabled = heartbeat
        self.heartbeat_interval = heartbeat_interval
        self.write_pause = write_pause
        self.parser = P.ReportParser()
        self._fd: int | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._hb_thread: threading.Thread | None = None
        self._handlers: dict[str, list[Callable[[Event], None]]] = defaultdict(list)
        self._display_mode_set = False

    # ---------------- connection ----------------
    def open(self) -> "CX300":
        if self._fd is not None:
            return self
        path = self.path or next(iter(find_devices()), None)
        if not path:
            raise DeviceNotFound("Geen Polycom CX300 gevonden (USB aangesloten?)")
        try:
            self._fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        except PermissionError as e:
            raise CX300Error(f"Geen lees/schrijfrechten op {path}. "
                             "Installeer de udev-regel (zie README).") from e
        self.path = path
        self.parser.reset()
        self._display_mode_set = False
        self._stop.clear()
        if self.heartbeat_enabled:
            self.send_heartbeat()
            self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self._hb_thread.start()
        return self

    def close(self) -> None:
        self._stop.set()
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
        self._fd = None

    def __enter__(self) -> "CX300":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    @property
    def is_open(self) -> bool:
        return self._fd is not None

    # ---------------- low level ----------------
    def _require(self) -> int:
        if self._fd is None:
            raise CX300Error("Apparaat is niet geopend (gebruik open() of 'with').")
        return self._fd

    def write(self, data: bytes) -> None:
        """Send a raw output report (first byte = report id)."""
        fd = self._require()
        with self._lock:
            try:
                os.write(fd, bytes(data))
            except OSError as e:
                raise DeviceDisconnected(str(e)) from e
        if self.write_pause:
            time.sleep(self.write_pause)

    def set_feature(self, data: bytes) -> None:
        fd = self._require()
        with self._lock:
            try:
                fcntl.ioctl(fd, _ioc_set_feature(len(data)), bytes(data))
            except OSError as e:
                raise DeviceDisconnected(str(e)) from e

    def send_heartbeat(self) -> None:
        """Tell the phone software is present (keeps LEDs/display/speaker working)."""
        self.set_feature(P.HEARTBEAT)

    def _heartbeat_loop(self) -> None:
        while not self._stop.wait(self.heartbeat_interval):
            try:
                self.send_heartbeat()
            except CX300Error:
                return

    # ---------------- display & LEDs ----------------
    def display(self, top: str = "", bottom: str = "") -> None:
        """Show two lines of text."""
        self.write(bytes([0x13, 0x15]))
        self._display_mode_set = True
        self.set_line(0, top)
        self.set_line(1, bottom)

    def set_line(self, row: int, text: str) -> None:
        """Change one line (0 = top, 1 = bottom) without touching the other."""
        if not self._display_mode_set:
            self.write(bytes([0x13, 0x15]))
            self._display_mode_set = True
        for packet in P.text_packets(row, text):
            self.write(packet)

    def clear(self) -> None:
        self.display(" ", " ")

    def set_presence(self, color: str) -> None:
        """Round LED: green, red, red_yellow, yellow, off (or Dutch: groen, rood, ...)."""
        try:
            self.write(bytes([0x16, P.PRESENCE[color]]))
        except KeyError:
            raise ValueError(f"Onbekende kleur {color!r}; kies uit {sorted(P.PRESENCE)}") from None

    def set_offhook_led(self, on: bool) -> None:
        """The standard 'off-hook / call active' indicator (also the speaker LED on some units)."""
        self.write(bytes([0x02, 0x01 if on else 0x00]))

    # ---------------- events ----------------
    @property
    def offhook(self) -> bool:
        return self.parser.offhook

    @property
    def muted(self) -> bool:
        return self.parser.muted

    def read_events(self, timeout: float | None = None) -> list[Event]:
        """Wait up to `timeout` seconds (None = forever) and return new events."""
        fd = self._require()
        ready, _, _ = select.select([fd], [], [], timeout)
        if not ready:
            return []
        try:
            data = os.read(fd, 64)
        except BlockingIOError:
            return []
        except OSError as e:
            raise DeviceDisconnected(str(e)) from e
        if not data:
            raise DeviceDisconnected("Apparaat losgekoppeld")
        return self.parser.feed(data)

    def events(self, timeout: float | None = None) -> Iterator[Event]:
        """Yield events forever (or until timeout passes without any)."""
        while not self._stop.is_set():
            evs = self.read_events(timeout)
            if not evs and timeout is not None:
                return
            yield from evs

    def on(self, name: str) -> Callable:
        """Decorator: register a handler for an event name ("*" = every event)."""
        if name != "*" and name not in P.ALL_EVENTS:
            raise ValueError(f"Onbekend event {name!r}; kies uit {P.ALL_EVENTS} of '*'")

        def deco(fn: Callable[[Event], None]) -> Callable[[Event], None]:
            self._handlers[name].append(fn)
            return fn
        return deco

    def dispatch(self, ev: Event) -> None:
        for fn in self._handlers.get(ev.name, []) + self._handlers.get("*", []):
            fn(ev)

    def run(self) -> None:
        """Read events and call registered handlers until stop() or Ctrl+C."""
        try:
            for ev in self._run_iter():
                self.dispatch(ev)
        except KeyboardInterrupt:
            pass

    def _run_iter(self) -> Iterator[Event]:
        while not self._stop.is_set():
            yield from self.read_events(timeout=0.5)

    def stop(self) -> None:
        self._stop.set()
