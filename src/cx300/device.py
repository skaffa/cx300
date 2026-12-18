"""High-level access to a Polycom CX300 (R2) over Linux hidraw."""
from __future__ import annotations

import fcntl
import glob
import os
import select
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterator

from . import protocol as P
from . import languages as L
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


def describe_devices() -> list[dict]:
    """Connected CX300 phones with their USB details: [{path, product, serial}]."""
    out = []
    for path in find_devices():
        d = (Path("/sys/class/hidraw") / os.path.basename(path) / "device").resolve()
        while d != d.parent and not (d / "idVendor").exists():
            d = d.parent
        def attr(n: str) -> str:
            try:
                return (d / n).read_text().strip()
            except OSError:
                return ""
        out.append({"path": path, "product": attr("product"), "serial": attr("serial")})
    return out


def _ioc_set_feature(length: int) -> int:
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06   # HIDIOCSFEATURE


class CX300:
    """A connected CX300.

    Example::

        from cx300 import CX300

        with CX300() as phone:
            phone.display("Hello", "world")

            @phone.on("hook_up")
            def picked_up(ev):
                print("handset lifted!")

            phone.run()          # blocks; or: for ev in phone.events(): ...
    """

    def __init__(self, path: str | None = None, heartbeat: bool = True,
                 heartbeat_interval: float = P.HEARTBEAT_INTERVAL, write_pause: float = 0.0,
                 language: "str | int" = "en"):
        self.path = path                 # the device in use (set by open)
        self.requested_path = path       # None = pick the first CX300 found, at every open
        self.language = language       # language of the phone's own screens, see languages.py
        self.heartbeat_enabled = heartbeat
        self.heartbeat_interval = heartbeat_interval
        self.write_pause = write_pause
        self.parser = P.ReportParser(host_expected=heartbeat)
        self._fd: int | None = None
        self._lock = threading.Lock()
        self._hb_lock = threading.Lock()    # held while the heartbeat must not interfere
        self._stop = threading.Event()
        self._hb_thread: threading.Thread | None = None
        self._handlers: dict[str, list[Callable[[Event], None]]] = defaultdict(list)
        self._layout: int | None = None
        self._fields: dict[int, str] = {}   # text currently on the display, per field
        self._led_code = 0x00      # report 0x16 byte 1: presence colour
        self._led_extra = 0x00     # report 0x16 byte 2: message LED bit (mute is sent once, see set_mute)

    # ---------------- connection ----------------
    def open(self) -> "CX300":
        if self._fd is not None:
            return self
        path = self.requested_path or next(iter(find_devices()), None)
        if not path:
            raise DeviceNotFound("No Polycom CX300 found (is it plugged in?)")
        try:
            self._fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        except FileNotFoundError as e:
            raise DeviceNotFound(f"{path} doesn't exist (unplugged?)") from e
        except PermissionError as e:
            raise CX300Error(f"No read/write permission on {path}. Install the udev rule: "
                             "run `cx300 install-udev` (or `bash install.sh`). Quick fix until "
                             f"the next replug: sudo chmod a+rw {path}") from e
        self.path = path
        self.parser.reset()
        self._layout = None
        self._stop.clear()
        if self.heartbeat_enabled:
            self.send_heartbeat()
            self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self._hb_thread.start()
        state = self.get_input_report()
        if self.heartbeat_enabled:
            # Give the phone up to a second to switch to host mode, so the starting state
            # comes from the real device byte (see protocol.ReportParser.host_expected).
            deadline = time.monotonic() + 1.0
            while state and not state[3] & 0x02 and time.monotonic() < deadline:
                time.sleep(0.05)
                state = self.get_input_report()
        self.startup_report = state
        if state:
            self.parser.prime(state)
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
            raise CX300Error("Device is not open (use open() or a 'with' block).")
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

    def get_input_report(self) -> bytes | None:
        """Ask the phone for its current input report (HIDIOCGINPUT, Linux >= 5.11)."""
        fd = self._require()
        buf = bytearray(8)
        buf[0] = 0x01
        req = (3 << 30) | (len(buf) << 16) | (ord("H") << 8) | 0x0A
        try:
            with self._lock:
                fcntl.ioctl(fd, req, buf, True)
            return bytes(buf)
        except OSError:
            return None

    def get_feature(self, report_id: int, size: int | None = None) -> bytes:
        """Read a feature report (read-only, safe). Returns the bytes after the report id."""
        fd = self._require()
        size = size or P.FEATURE_SIZES.get(report_id, 63)
        buf = bytearray([report_id]) + bytearray(size)
        req = (3 << 30) | (len(buf) << 16) | (ord("H") << 8) | 0x07   # HIDIOCGFEATURE
        with self._lock:
            try:
                fcntl.ioctl(fd, req, buf, True)
            except BrokenPipeError as e:     # EPIPE: the phone refused this request (USB stall)
                raise CX300Error(f"Phone refused feature report 0x{report_id:02X}: {e}") from e
            except OSError as e:
                raise DeviceDisconnected(str(e)) from e
        return bytes(buf[1:])

    def set_language(self, language: "str | int") -> "str | int":
        """Language of the phone's own screens: a code ('nl', 'de-CH', ...) or an LCID.

        Sent right away and with every heartbeat from now on. Returns the language the
        phone really uses (unsupported -> 'en', variants -> main language, see
        languages.get_languages('mappings')). The text on the display is written again,
        because a new script direction or font only shows after a redraw.
        """
        P.heartbeat(language)                      # validates
        with self._hb_lock:
            self.language = language
            self.send_heartbeat()
            time.sleep(0.3)
            self._redraw()
            return self.get_language()

    def get_language(self) -> "str | int":
        """The language the phone really uses (read from feature report 0x17)."""
        r = self.get_feature(0x17)
        return L.code(r[0] | r[1] << 8)

    def scan_languages(self, codes: "list[str] | None" = None) -> dict[str, "str | int"]:
        """Try languages on the phone and return {code: what the phone uses}.
        Default: every code in languages.LCIDS (~190 heartbeats, takes about a minute)."""
        result = {}
        for c in codes or list(L.LCIDS):
            with self._hb_lock:                    # keep the heartbeat thread out of the way
                self.set_feature(P.heartbeat(c))
                time.sleep(0.3)
                r = self.get_feature(0x17)
            result[c] = L.code(r[0] | r[1] << 8)
        self.send_heartbeat()                      # back to self.language
        return result

    def info(self) -> dict:
        """Everything the phone tells about itself (all read-only)."""
        from pathlib import Path
        d = (Path("/sys/class/hidraw") / Path(self.path).name / "device").resolve()
        while d != d.parent and not (d / "idVendor").exists():
            d = d.parent

        def attr(name: str) -> str | None:
            f = d / name
            return f.read_text().strip() if f.exists() else None

        bcd = attr("bcdDevice") or "0000"
        spec = self.get_feature(0x11)       # 5e 04 00 02
        disp = self.get_feature(0x12)       # 02 30 ff 07
        bits = disp[2] | (disp[3] & 0x03) << 8
        return {
            "path": self.path,
            "product": attr("product"),
            "serial": attr("serial"),
            "firmware": f"{int(bcd[:2])}.{bcd[2:]}",
            "spec_vendor": spec[0] | spec[1] << 8,      # 0x045E = Microsoft
            "spec_version": f"{spec[3]}.{spec[2]:02d}",
            "display_rows": disp[0],
            "display_columns": disp[1],
            "display_fields": [i + 1 for i in range(10) if bits >> i & 1],
            "id": self.get_feature(0x04).hex(),          # report 0x04: meaning unknown, changes now and then
            "uptime": self.uptime(),
            "language": self.get_language(),
        }

    def read_log(self, max_pages: int = 20) -> list[P.LogEntry]:
        """The phone's internal event log, newest first (see protocol.LOG_CODES).

        Slow: the phone serves one log page of 6 entries per second. Every new entry makes
        the next page start at the newest again, so during the first ~25 s after plugging
        in (when start-up entries keep coming) older pages may not be reachable yet.
        """
        entries: dict[int, P.LogEntry] = {}
        stale = pages = 0
        while pages < max_pages and stale < 3:
            page = P.parse_log_page(self.get_feature(0x03))
            if page is None:                    # status page: wait for the next log page
                time.sleep(0.5)
                continue
            pages += 1
            got = page[2]
            new = [e for e in got if e.index not in entries]
            entries.update((e.index, e) for e in got)
            stale = 0 if new else stale + 1     # no new entries: wrapped or restarted
            if not got or min(entries) == 0:
                break
            time.sleep(1.1)
        return sorted(entries.values(), key=lambda e: -e.index)

    def uptime(self) -> float:
        """Seconds since the phone powered on (from feature report 0x03)."""
        return P.uptime_ms(self.get_feature(0x03)) / 1000

    def send_heartbeat(self) -> None:
        """Tell the phone software is present (keeps LEDs/display/speaker working)."""
        self.set_feature(P.heartbeat(self.language))

    def _heartbeat_loop(self) -> None:
        while not self._stop.wait(self.heartbeat_interval):
            try:
                with self._hb_lock:
                    self.send_heartbeat()
            except CX300Error:
                return

    # ---------------- display & LEDs ----------------
    def display(self, top: str = "", bottom: str = "") -> None:
        """Show two lines of text. Too long a line is cut at the end with "…" by the phone.

        Layout 4 (fields 5 and 7), not layout 2: layout 2's bottom field shows the *end* of a
        long text (it is the dialled-number field), so a long title would lose its start.
        Field 6 shares the top row with field 5 and is cleared."""
        self.show({5: top, 6: "", 7: bottom}, layout=4)

    def show_screen(self, name: str, texts) -> None:
        """Show texts in one of the panel's screens (protocol.SCREENS): "lines" (top, bottom),
        "corners" (top left, top right, bottom left, bottom right) or "lines_right" (top line,
        top right, bottom line)."""
        texts = [str(x) for x in texts]
        if name not in P.SCREENS:
            raise ValueError(f"Unknown screen {name!r}; choose from {sorted(P.SCREENS)}")
        if name == "lines":
            self.display(*(texts + ["", ""])[:2])
            return
        layout, fields = P.SCREENS[name]
        texts = (texts + [""] * len(fields))[:len(fields)]
        self.show(dict(zip(fields, texts)), layout=layout)

    def set_line(self, row: int, text: str) -> None:
        """Change one line (0 = top, 1 = bottom) without touching the other."""
        if self._layout != 4:
            self.display(*(("", text) if row else (text, "")))
            return
        field = 5 if row == 0 else 7
        self._fields[field] = text
        for packet in P.field_packets(field, text or " "):
            self.write(packet)

    def show(self, fields: dict[int, str], layout: int = 2) -> None:
        """Fill text fields in a layout, e.g. top-left text plus a clock on the right:

            phone.show({5: "Discord", 9: "12:34", 10: "In call"}, layout=7)

        See protocol.LAYOUTS for which fields each layout shows. Only write the fields of
        the chosen layout: writing others can make the phone redraw its own screen.
        """
        if layout not in P.LAYOUTS:
            raise ValueError(f"Unknown layout {layout}; choose from {sorted(P.LAYOUTS)}")
        if self._layout != layout:
            self.write(bytes([0x13, 0x05 | (layout << 3)]))
            self._layout, self._fields = layout, {}
        for field, text in fields.items():
            self._fields[field] = text
            for packet in P.field_packets(field, text or " "):
                self.write(packet)

    def _redraw(self) -> None:
        """Write the current text again (makes the phone apply a new language's layout)."""
        if self._layout is None or not self._fields:
            return
        self.write(bytes([0x13, 0x05 | (self._layout << 3)]))
        for field, text in self._fields.items():
            for packet in P.field_packets(field, text or " "):
                self.write(packet)

    def clear(self) -> None:
        """Wipe the display. Uses the "clear" bit of report 0x13: the text stays gone, also
        after the phone shows its own screens (0x13 00 only hides it until the next redraw)."""
        layout = self._layout or 4
        self.write(bytes([0x13, 0x07 | (layout << 3)]))
        self._layout, self._fields = None, {}      # next show()/display() sets the layout again

    def _write_led(self, once: int = 0) -> None:
        self.write(bytes([0x16, self._led_code, self._led_extra | once]))

    def set_presence(self, color: "str | int") -> None:
        """Round presence LED: a name from protocol.PRESENCE, or a raw code 0x00-0x0F."""
        try:
            code = color if isinstance(color, int) else P.PRESENCE[color]
        except KeyError:
            raise ValueError(f"Unknown color {color!r}; choose from {sorted(P.PRESENCE)}") from None
        self._led_code = code & 0x0F
        self._write_led()

    def set_message_led(self, on: bool) -> None:
        """Red handset light on the '1' key (message waiting / voicemail)."""
        self._led_extra = (self._led_extra & ~0x02) | (0x02 if on else 0)
        self._write_led()

    def set_mute(self, on: bool) -> None:
        """Mute or unmute the phone itself, as if the mute key was pressed.

        Tested: this mutes the microphone inside the phone (no audio reaches the
        computer) and lights the mute key. The mute key still toggles it afterwards.
        Sent once and not remembered, so later LED changes don't undo a key press.
        """
        self._write_led(once=0x10 if on else 0x30)

    def set_call(self, on: bool) -> None:
        """Tell the phone a call is active (HID "Off-Hook" LED, report 0x02).

        Tested: with no device in use this switches the phone to the speakerphone, like
        answering a call; lifting the handset then moves the audio to the handset.
        Off ends it. While idle, audio played to the phone comes out of the speaker anyway
        (at ringer volume), so this is how to answer on the speaker, not how to ring.
        """
        self.write(bytes([0x02, 0x01 if on else 0x00]))

    # ---------------- events ----------------
    @property
    def offhook(self) -> bool:
        return self.parser.offhook

    @property
    def muted(self) -> bool:
        return self.parser.muted

    @property
    def active(self) -> bool:
        """Any audio device (handset, speakerphone or headset) is in use."""
        return self.parser.active

    @property
    def route(self) -> str | None:
        return self.parser.route

    @property
    def volume(self) -> float:
        """Volume of the current device, 0.0-1.0 (the phone sets it with its own keys)."""
        return self.parser.volume

    @property
    def volume_step(self) -> int:
        """The volume as the phone's own step, 1-10."""
        return P.volume_step(self.parser.volume, self.parser.route, self.parser.boost)

    @property
    def mic_open(self) -> bool:
        """An app on the computer is recording from the phone's microphone."""
        return self.parser.mic_open

    def read_events(self, timeout: float | None = None) -> list[Event]:
        """Wait up to `timeout` seconds (None = forever) and return new events."""
        fd = self._require()
        pending = self.parser.pending
        wait = timeout if pending is None else (pending if timeout is None else min(timeout, pending))
        ready, _, _ = select.select([fd], [], [], wait)
        events: list[Event] = []
        if ready:
            try:
                data = os.read(fd, 64)
            except BlockingIOError:
                data = None
            except OSError as e:
                raise DeviceDisconnected(str(e)) from e
            if data == b"":
                raise DeviceDisconnected("Device disconnected")
            if data:
                events += self.parser.feed(data)
        return events + self.parser.poll()

    def events(self, timeout: float | None = None) -> Iterator[Event]:
        """Yield events forever (or until timeout passes without any)."""
        last = time.monotonic()
        while not self._stop.is_set():
            evs = self.read_events(timeout)
            if evs:
                last = time.monotonic()
            elif timeout is not None and time.monotonic() - last >= timeout:
                return
            yield from evs

    def on(self, name: str) -> Callable:
        """Decorator: register a handler for an event name ("*" = every event)."""
        if name != "*" and name not in P.ALL_EVENTS:
            raise ValueError(f"Unknown event {name!r}; choose from {P.ALL_EVENTS} or '*'")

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
