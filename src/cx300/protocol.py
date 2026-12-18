"""Low-level protocol constants and report parsing for the Polycom CX300 (R2).

Input report (ID 0x01, 8 bytes), measured on a real CX300 R2 (USB 095d:9201, bcdDevice 0120).
Field layout follows the device's HID report descriptor:

    [0] 0x01            report id
    [1] bits            0x01 = active (Telephony "Hook Switch": an audio device is in use)
                        0x02 = Hold/Flash key   (also pulses briefly when the hook moves)
                        0x04 = Redial key
                        0x10 = Mute key (toggle)
                        0x20 = Delete key
    [2] keypad          0x01 = '0', 0x02..0x0A = '1'..'9', 0x0B = '*', 0x0C = '#'
    [3] bits            0x02 = host present (set while the heartbeat is acknowledged)
    [4] active device   0x40 = handset, 0x50 = speakerphone, 0x60 = headset, 0x00 = none,
                        0x01 = audio playing while idle (it comes out of the speaker, like a ringer)
    [5:7] volume        volume of the current/last device (FF FF = ringer). Each device keeps its
                        own volume, so these bytes also hint at the device (see legacy mode).
    [7] mute state      0x01 = muted
    [1] bit 0x08        long press: set once a keypad key is held 1.5 s (HID "Speed Dial")
    [3] bit 0x01        microphone stream open: an app is recording from the phone

Two modes:
  * Host mode (byte 3 has 0x02, i.e. the heartbeat is running): the phone keeps call state
    itself. Bit 0x01 of byte 1 says whether any device is active and byte 4 says which one.
  * Without heartbeat the phone forgets state right after each event. The only hint left is
    bytes 5-6, so "handset active" == D5 5A. That is the handset's volume at the default
    level: it breaks if the handset volume is changed. Use the heartbeat (the default).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

VENDOR_ID = 0x095D

# Heartbeat feature report: 0x17, language (LCID, little endian), 2 status bytes.
# Status 01 02 = "host present". Some other values (00 00, 01 00, 01 01, 02 00, 00 02) make
# the phone show its built-in "Please upgrade Office Communicator" screen.
HEARTBEAT = bytes([0x17, 0x09, 0x04, 0x01, 0x02])

# Feature reports and their sizes (without the report id), from the report descriptor.
# 0x0A, 0x11 and 0x12 are read-only; 0x03, 0x04 and 0x18 are writable but unknown:
# don't write them (possibly configuration or firmware update).
FEATURE_SIZES = {0x03: 63, 0x04: 7, 0x0A: 46, 0x11: 4, 0x12: 4, 0x17: 4, 0x18: 33}

# Report 0x0A (read-only, 46 bytes) is a list of blocks [length, type, data...]; on a CX300 R2:
#   08 01 | 00 01 2e 00 00 00                      type 1: header, total length 0x2e = 46
#   04 02 | 00 f0                                  type 2: 0x00f0 = 240 (likely the display width in px)
#   17 03 | 04 00 00 00 ec 00 14 | 05 00 0b 00 ec 00 14 | 06 00 0a 00 ec 00 14
#                                                  type 3: three 7-byte records (id, then values;
#                                                  0x00ec = 236 and 0x14 = 20 repeat: a 236 x 20 area?
#                                                  236 px matches a text line: what the phone fits at
#                                                  its normal font size measures 225-236 px in DejaVu Sans 13px)
#   0b 04 | 04 00 20 | 05 00 08 | 06 00 29         type 4: three (id, value) pairs: 4 -> 32, 5 -> 8, 6 -> 41
# The block structure is certain (the lengths add up to 46); what the values mean is a guess.
# Report 0x12 = 02 30 ff 07: 2 text rows, 0x30 = 48, ?, and 7 = the number of layouts (1-7).
#
# Output report bit maps from the descriptor (all bits accounted for):
#   0x13 byte 1: bits 0-2 three flags (usages FF99:0026/0025/FF10), bits 3-6 layout, bit 7 unused.
#        Bit 0 must be set for text to show; bit 2 changes nothing seen, also not for long text.
#   0x14 byte 1: field 1-10.  byte 2: bits 0-1 attribute (FF23), bit 7 field flag (FF22, needed).
#        Attributes 0-3 look the same, short or long text: the field alone decides how a too
#        long text is cut (10: shows the end; 5 and 7: the start, ending in "…").
#        0x05 | layout << 3 selects a layout (and redraws), bit 1 clears the text.
#   0x16 byte 1: bits 0-3 presence pattern.  byte 2: bit 1 message LED, bits 0, 2, 3 show a
#        speaker icon for a moment (usages FF1A/FF1F/FF20), bits 4-5 microphone (01 = muted,
#        11 = unmuted, 10 = not tried).


def settings_menu(start_report: bytes | None) -> bool:
    """True when the phone connected with key 5 already down (keypad code 0x06)."""
    r = start_report or b""
    return len(r) >= 3 and r[0] == 0x01 and r[2] == 0x06


class SettingsMenu:
    """Notices the phone's own settings menu, as measured on a CX300 R2:

    - key 5 pressed in the first seconds after power-on opens it. Pressed very early, the
      phone starts straight into the menu; a bit later (when the computer already sees it,
      maybe with key 5 down in the start report) it restarts into the menu ~5 s later;
    - in the menu it reports volume 0 (bytes 4-6 zero) and sends no keys (the menu uses
      them). After a normal start the real volume follows within ~2 s of power-on, so
      volume still 0 CHECK seconds after power-on means: the menu. This sign held every time;
    - leaving it with * sends a normal report again (volume back), without a restart.
    The values chosen in the menu are not readable over USB.
    """
    WINDOW = 5.0        # key 5 this soon after power-on opens the menu
    RESTART = 30.0      # the restart into the menu reconnects within this
    CHECK = 4.0         # volume still 0 this long after power-on: in the menu

    def __init__(self) -> None:
        self.opening_at: float | None = None
        self.inside = False
        self.zero_start = False         # connected with volume 0 (a start, or the menu)

    def connected(self, start_report: bytes | None, now: float) -> str | None:
        """On every connect. Returns "opening", "inside" or None."""
        opening, self.opening_at, self.inside = self.opening_at, None, False
        r = start_report or b""
        self.zero_start = len(r) >= 7 and r[0] == 0x01 and not any(r[4:7])
        if settings_menu(start_report):
            self.opening_at = now
            return "opening"
        if opening is not None and now - opening < self.RESTART:
            self.inside = True
            return "inside"
        return None

    def event(self, ev: "Event", uptime: float | None, now: float) -> str | None:
        """For every event. Returns "opening", "ignore" (key 5 of the menu), "left" or None."""
        if ev.key == "5":
            if self.opening_at is not None:
                return "ignore"
            if not ev.released and uptime is not None and uptime < self.WINDOW:
                self.opening_at = now
                return "opening"
        if ev.name == "volume" and ev.volume > 0:
            was_menu = self.inside or (self.zero_start and uptime is not None and uptime > self.CHECK)
            self.inside = self.zero_start = False
            if was_menu:                 # also a short visit that ended before check() ran
                return "left"
        return None

    def check(self, volume: float) -> str | None:
        """CHECK seconds after power-on, with the volume at that moment. "inside" or None."""
        if not self.inside and self.zero_start and volume == 0:
            self.inside = True
            return "inside"
        return None


def uptime_ms(report_03: bytes) -> int:
    """Milliseconds since the phone powered on, from feature report 0x03 (bytes 3-6).
    Both page types of report 0x03 have it there."""
    return int.from_bytes(report_03[3:7], "little")


# Feature report 0x03 serves two kinds of page (byte 0):
#   0x06  event log page: the next 6 log entries, going back in time. Served when the
#         report was not read for about a second; a new log entry restarts at the newest.
#   0x07  status page (served for quick repeated reads): uptime, counters and clocks, mostly
#         not decoded.
# Both: [1:3] 01 04, [3:7] uptime in ms, [7:11] index of the newest log entry.
LOG_PAGE, STATUS_PAGE = 0x06, 0x07

# Log entry codes, measured. The phone logs every change of its two USB audio streams:
# opening logs "stopped" then "started" in the same millisecond (reset, then streaming),
# closing logs "stopped". Plugging in logs a burst of these while the computer sets up the
# audio interfaces. Codes marked (?) were only seen a few times; their meaning is a guess.
LOG_CODES = {
    0x32: "microphone stream started",
    0x33: "microphone stream stopped",
    0x34: "playback stream started",
    0x35: "playback stream stopped",
    0x38: "(?) follows the last playback stop by 0.06-0.16 s",
    0x2B: "(?) start-up, 0.3 s",
    0x46: "(?) start-up, 0.3 s",
    0x3D: "(?) start-up, 0.3 s and 6.8 s",
    0x48: "(?) start-up, on a 0.5 s tick, first ~18 s",
    0x36: "(?) start-up, ends the 0x48 series (18-21 s)",
}


@dataclass
class LogEntry:
    index: int       # running number since power-on, newest is highest
    code: int        # see LOG_CODES
    time_ms: int     # milliseconds since the phone powered on

    @property
    def text(self) -> str:
        return LOG_CODES.get(self.code, "unknown")


def parse_log_page(r: bytes) -> "tuple[int, int, list[LogEntry]] | None":
    """An event log page of report 0x03 -> (uptime_ms, newest_index, entries), newest first.
    None for a status page."""
    if not r or r[0] != LOG_PAGE:
        return None
    entries = []
    for i in range(6):
        e = r[11 + 8 * i: 19 + 8 * i]
        if len(e) < 8:
            break
        idx, code, t = (int.from_bytes(e[0:2], "little"), int.from_bytes(e[2:4], "little"),
                        int.from_bytes(e[4:8], "little"))
        if code == 0 and t == 0:
            break
        entries.append(LogEntry(idx, code, t))
    return uptime_ms(r), int.from_bytes(r[7:11], "little"), entries


def heartbeat(language: "str | int" = "en") -> bytes:
    """Heartbeat report with a language code ('nl') or LCID, see languages.py."""
    from .languages import lcid as _lcid
    lcid = _lcid(language)
    return bytes([0x17, lcid & 0xFF, lcid >> 8, 0x01, 0x02])


HEARTBEAT_INTERVAL = 15.0

# What fits on one line of display() (proportional font, measured; the phone adds "…"):
# font size "normal": ~30 lowercase, ~26 capitals/digits; "large" (the phone's own
# settings menu): ~25 lowercase, ~23 capitals/digits. The host can't read which is set.
DISPLAY_CHARS = 30

KEYPAD = {0x01: "0", 0x02: "1", 0x03: "2", 0x04: "3", 0x05: "4", 0x06: "5",
          0x07: "6", 0x08: "7", 0x09: "8", 0x0A: "9", 0x0B: "star", 0x0C: "hash"}
BIT_ACTIVE, BIT_HOLD, BIT_REDIAL, BIT_MUTE, BIT_DELETE = 0x01, 0x02, 0x04, 0x10, 0x20
BIT_LONG = 0x08        # byte 1: keypad key held down (HID "Speed Dial"), set 1.5 s after the press
BIT_FF1E = 0x40        # byte 1: vendor usage FF1E. Lync tracks it as an input, its meaning is
                       # unknown and it was never seen set: reported as ff1e_on / ff1e_off
BIT_MIC_OPEN = 0x01    # byte 3: the computer has the phone's microphone open (recording)
DEVICES = {0x40: "handset", 0x50: "speaker", 0x60: "headset"}
ROUTE_IDS = {bytes([0xD5, 0x5A]): "handset", bytes([0x3C, 0xB5]): "speaker",
             bytes([0x4E, 0x40]): "headset"}

# Hold/Flash also pulses when the hook moves (a "hook flash"). A Hold press is only reported
# if no hook/device change happens within this window.
HOLD_DEBOUNCE = 0.4

# Round LED codes (only the low 4 bits matter; 0x10-0x1F repeat 0x00-0x0F).
# Two-colour names are left/right. The firmware picks the pattern, not the host.
# How Lync maps its availability to these values (read from Lync 2013): available 1 (green),
# busy 3 (red), do not disturb 6 (red too on this phone), away / inactive / be right back 5
# (orange), offline 7 (off).
LYNC_PRESENCE = {"available": 0x01, "busy": 0x03, "do_not_disturb": 0x06, "away": 0x05, "offline": 0x07}

PRESENCE = {
    "off": 0x00, "green": 0x01, "red": 0x03, "orange": 0x05,
    "orange_red": 0x04, "green_orange": 0x08, "red_green": 0x0C,
    # top-to-bottom fades (both halves the same)
    "fade_red_orange": 0x0A,       # top red, bottom orange
    "fade_lime_yellow": 0x0B,      # top green/lime, bottom lemon yellow
    "fade_green_yellow": 0x0D,     # top green, bottom yellow
    "fade_orange_yellow": 0x0E,    # top orange, bottom yellow
    "fade_warm": 0x0F,             # top warm orange, bottom warm yellow (brighter)
}

ALL_EVENTS = (["hook_up", "hook_down", "active_on", "active_off", "mute_on", "mute_off",
               "hold", "redial", "delete", "speaker", "headset", "volume",
               "mic_open", "mic_closed"]
              + [f"key_{k}" for k in KEYPAD.values()]
              + [f"key_{k}_long" for k in KEYPAD.values()]
              + [f"key_{k}_up" for k in KEYPAD.values()])


@dataclass
class Event:
    """One thing that happened on the phone."""
    name: str                       # e.g. "hook_up", "key_5", "mute_on", "redial"
    offhook: bool                   # handset is the active audio device
    active: bool                    # any audio device (handset/speaker/headset) is active
    muted: bool                     # phone mute LED on
    route: str | None               # active device: "handset" / "speaker" / "headset" / None
    raw: bytes = field(repr=False, default=b"")
    volume: float = 0.0             # volume of the current device, 0.0-1.0
    mic_open: bool = False          # an app on the computer is recording from the phone

    @property
    def key(self) -> str | None:
        """For keypad events ('key_5', 'key_5_long', 'key_5_up'): '0'..'9', 'star' or 'hash'."""
        if not self.name.startswith("key_"):
            return None
        return self.name[4:].removesuffix("_long").removesuffix("_up")

    @property
    def long(self) -> bool:
        """True for a long press (key held ~1 s or more)."""
        return self.name.endswith("_long")

    @property
    def released(self) -> bool:
        """True when a keypad key is let go ('key_5_up')."""
        return self.name.startswith("key_") and self.name.endswith("_up")


# The phone's 10 volume steps as bytes 5-6 (little endian). Known from OE4AMW/cx300-control and
# probonopd's captures, and matching every value measured here (steps 4, 6, 7 and 9 seen).
VOLUME_STEPS = (0x0B70, 0x1027, 0x16D1, 0x203B, 0x2D86, 0x404E, 0x5AD5, 0x804E, 0xB53C, 0xFFFF)


def volume_step(volume: float, route: str | None = None, boost: int = 0) -> int:
    """Volume 0.0-1.0 (bytes 5-6) -> the phone's step 1-10, the nearest known value.
    The speakerphone has its own scale (measured): it starts at D1 16, reaches FF FF at step 8,
    and goes two steps louder with byte 4 = 0x51 / 0x52 (boost 1 / 2) while bytes 5-6 stay FF FF."""
    raw = round(volume * 0xFFFF)
    table = VOLUME_STEPS[2:] if route == "speaker" else VOLUME_STEPS
    step = 1 + min(range(len(table)), key=lambda i: abs(table[i] - raw))
    return min(10, step + boost) if route == "speaker" else step


def _volume(r: bytes) -> float:
    """Bytes 5-6: volume of the current device, little endian 0-65535 (FF FF = ringer/max)."""
    return int.from_bytes(r[5:7], "little") / 0xFFFF


class ReportParser:
    """Turns raw input reports into Events, keeping track of state."""

    def __init__(self, host_expected: bool = False) -> None:
        # True when we send the heartbeat: then a report without the host bit (the phone
        # hasn't switched yet) is never decoded with the legacy volume-byte guess.
        self.host_expected = host_expected
        self.active = False
        self.route: str | None = None
        self.muted = False
        self.host_mode = False
        self.volume = 0.0
        self.boost = 0                     # speakerphone above FF FF: byte 4 = 0x51 / 0x52
        self.mic_open = False
        self._prev: bytes | None = None
        self._hold_at: float | None = None
        self._hold_raw = b""

    def reset(self) -> None:
        self.__init__(self.host_expected)

    @property
    def offhook(self) -> bool:
        return self.route == "handset"

    @property
    def pending(self) -> float | None:
        """Seconds until a delayed event (Hold) is due, or None."""
        if self._hold_at is None:
            return None
        return max(0.0, self._hold_at + HOLD_DEBOUNCE - time.monotonic())

    def _decode(self, r: bytes) -> tuple[bool, str | None, bool]:
        self.host_mode = bool(r[3] & 0x02)
        if self.host_mode or self.host_expected:
            active = bool(r[1] & BIT_ACTIVE)
            route = DEVICES.get(r[4]) if active else None
            if active and route is None:          # active but device byte empty: keep last
                route = self.route
        else:
            route = "handset" if bytes(r[5:7]) == bytes([0xD5, 0x5A]) else None
            active = route is not None
        return active, route, r[7] == 0x01

    def prime(self, r: bytes) -> None:
        """Set the current state from a report without emitting events (e.g. at startup)."""
        if len(r) >= 8 and r[0] == 0x01:
            self.active, self.route, self.muted = self._decode(r)
            self.volume, self.mic_open = _volume(r), bool(r[3] & BIT_MIC_OPEN)
            self._prev = bytes(r)

    def _ev(self, name: str, raw: bytes) -> Event:
        return Event(name, self.offhook, self.active, self.muted, self.route, raw,
                     self.volume, self.mic_open)

    def feed(self, r: bytes, now: float | None = None) -> list[Event]:
        if len(r) < 8 or r[0] != 0x01:
            return []
        now = time.monotonic() if now is None else now
        r = bytes(r)
        prev, self._prev = self._prev, r
        active, route, muted = self._decode(r)
        out: list[Event] = []

        if prev is not None and (r[1] ^ prev[1]) & BIT_FF1E:
            out.append(self._ev("ff1e_on" if r[1] & BIT_FF1E else "ff1e_off", r))

        hook_moved = (route != self.route) or (active != self.active)
        if hook_moved:
            self._hold_at = None            # a hook/device change cancels a pending Hold
        was_off, was_active, old_route = self.offhook, self.active, self.route
        self.active, self.route = active, route

        if not was_active and active:
            out.append(self._ev("active_on", r))
        if not was_off and self.offhook:
            out.append(self._ev("hook_up", r))
        if was_off and not self.offhook:
            out.append(self._ev("hook_down", r))
        if route != old_route and route in ("speaker", "headset"):
            out.append(self._ev(route, r))
        if was_active and not active:
            out.append(self._ev("active_off", r))

        if muted != self.muted:
            self.muted = muted
            out.append(self._ev("mute_on" if muted else "mute_off", r))

        volume = _volume(r)
        boost = r[4] & 0x03 if active and r[4] & 0xF0 == 0x50 else 0
        if volume != self.volume or boost != self.boost:
            self.volume, self.boost = volume, boost
            if not hook_moved:              # a device switch also swaps in its own volume
                out.append(self._ev("volume", r))

        mic_open = bool(r[3] & BIT_MIC_OPEN)
        if mic_open != self.mic_open:
            self.mic_open = mic_open
            out.append(self._ev("mic_open" if mic_open else "mic_closed", r))

        if prev is not None:
            if prev[2] in KEYPAD and r[2] != prev[2]:          # byte 2 back to 0: let go
                out.append(self._ev("key_" + KEYPAD[prev[2]] + "_up", r))
            if r[2] and r[2] != prev[2] and r[2] in KEYPAD:
                out.append(self._ev("key_" + KEYPAD[r[2]], r))
            if r[1] & BIT_LONG and not prev[1] & BIT_LONG and r[2] in KEYPAD:
                out.append(self._ev("key_" + KEYPAD[r[2]] + "_long", r))
            for bit, name in ((BIT_REDIAL, "redial"), (BIT_DELETE, "delete")):
                if r[1] & bit and not prev[1] & bit:
                    out.append(self._ev(name, r))
            if r[1] & BIT_HOLD and not prev[1] & BIT_HOLD and not hook_moved:
                self._hold_at, self._hold_raw = now, r
        return out

    def poll(self, now: float | None = None) -> list[Event]:
        """Emit delayed events that are due (call regularly, e.g. after each read)."""
        now = time.monotonic() if now is None else now
        if self._hold_at is not None and now - self._hold_at >= HOLD_DEBOUNCE:
            self._hold_at = None
            return [self._ev("hold", self._hold_raw)]
        return []


# The screens the panel offers: name -> (layout, the fields its texts go to, in order).
# "lines" is display(): two lines, each cut at the end with "…".
# "corners": four real text fields, one per corner (layout 1; seen on the phone). A left text
#   that is too long takes the room first; the right one on that row gets what's left.
# "lines_right": a top line with a short text at the top right, and a bottom line (layout 7;
#   its bottom field is 10, which shows the END of a text that is too long).
SCREENS = {
    "lines": (4, (5, 7)),
    "corners": (1, (1, 3, 2, 4)),               # top left, top right, bottom left, bottom right
    "lines_right": (7, (5, 9, 10)),             # top line, top right, bottom line
}


# Display layouts (report 0x13 bits 3-6) and where each text field (report 0x14) shows.
# Measured on a CX300 R2; fields not listed for a layout are not shown. Field 8 never shows.
LAYOUTS = {
    1: {1: "top left", 2: "bottom left", 3: "top right", 4: "bottom right"},
    2: {5: "top", 10: "bottom"},                              # 10 shows the END of long text
    # 4 is what display() uses: both lines show the start of a long text, cut with "…"
    3: {5: "top, first", 6: "top, after 5", 10: "bottom"},
    4: {5: "top, first", 6: "top, after 5", 7: "bottom"},
    5: {6: "top left", 9: "top right", 10: "bottom"},
    6: {5: "top"},
    7: {5: "top left", 9: "top right", 10: "bottom"},
}


def field_packets(field: int, text: str) -> list[bytes]:
    """Output reports that write `text` to one text field (1-10)."""
    packets = text_packets(0, text)
    packets[0] = bytes([0x14, field & 0x0F, 0x80])
    return packets


def text_packets(row: int, text: str) -> list[bytes]:
    """Output reports that write `text` to row 0 (top) or 1 (bottom) in two-line mode.

    Characters outside the BMP become '?': the phone can't draw them (tested with UTF-16
    surrogates). See the README for which Unicode blocks the font covers.
    """
    packets = [bytes([0x14, 0x05 if row == 0 else 0x0A, 0x80])]
    chars = text or " "
    chunks = [chars[i:i + 8] for i in range(0, len(chars), 8)]
    for n, chunk in enumerate(chunks):
        payload = bytearray()
        for c in chunk:
            code = ord(c) if ord(c) < 0x10000 else ord("?")
            payload += bytes([code & 0xFF, code >> 8])
        payload += bytes(16 - len(payload))
        packets.append(bytes([0x15, 0x80 if n == len(chunks) - 1 else 0x00]) + payload)
    return packets
