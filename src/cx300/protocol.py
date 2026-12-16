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

# Language of the phone's own screens (e.g. the volume screen). All tested on a CX300 R2
# by checking the volume screen; close pairs (ca/es, zh-HK/zh-TW, pt-PT/pt-BR, fr-CA/fr)
# were not compared side by side.
LANGUAGES = {
    "en": 0x0409, "de": 0x0407, "fr": 0x040C, "es": 0x0C0A, "nl": 0x0413,
    "ar": 0x0401, "bg": 0x0402, "ca": 0x0403, "cs": 0x0405, "da": 0x0406, "el": 0x0408,
    "fi": 0x040B, "he": 0x040D, "hu": 0x040E, "it": 0x0410, "ja": 0x0411, "ko": 0x0412,
    "nb": 0x0414, "pl": 0x0415, "pt-BR": 0x0416, "ro": 0x0418, "ru": 0x0419, "hr": 0x041A,
    "sk": 0x041B, "sv": 0x041D, "th": 0x041E, "tr": 0x041F, "uk": 0x0422, "sl": 0x0424,
    "et": 0x0425, "lv": 0x0426, "lt": 0x0427, "hi": 0x0439, "kk": 0x043F,
    "zh-CN": 0x0804, "zh-TW": 0x0404, "zh-HK": 0x0C04, "pt-PT": 0x0816,
    "sr-Latn": 0x081A, "fr-CA": 0x0C0C,
}
# Not supported (screen stays English): Indonesian 0x0421, Vietnamese 0x042A, Malay 0x043E.
# The phone reports the language it really uses in feature report 0x17: unsupported ones
# read back as English, close relatives as their main language (de-CH -> de, nn -> nb).

# Extra Windows LCIDs, only used by `cx300 language --scan`.
SCAN_LCIDS = {
    "id": 0x0421, "vi": 0x042A, "ms": 0x043E, "es-trad": 0x040A, "en-GB": 0x0809,
    "af": 0x0436, "sq": 0x041C, "am": 0x045E, "hy": 0x042B, "az": 0x042C, "eu": 0x042D,
    "be": 0x0423, "bn": 0x0445, "bs": 0x141A, "sr-Cyrl": 0x0C1A, "nn": 0x0814, "is": 0x040F,
    "ga": 0x083C, "cy": 0x0452, "mk": 0x042F, "ka": 0x0437, "sw": 0x0441, "uz": 0x0443,
    "mn": 0x0450, "km": 0x0453, "lo": 0x0454, "ne": 0x0461, "si": 0x045B, "fa": 0x0429,
    "ur": 0x0420, "ta": 0x0449, "te": 0x044A, "mr": 0x044E, "gu": 0x0447, "kn": 0x044B,
    "ml": 0x044C, "pa": 0x0446, "fil": 0x0464, "zu": 0x0435, "xh": 0x0434, "lb": 0x046E,
    "mt": 0x043A, "fy": 0x0462, "gl": 0x0456, "nl-BE": 0x0813, "de-CH": 0x0807,
    "de-AT": 0x0C07, "fr-BE": 0x080C, "fr-CH": 0x100C, "es-MX": 0x080A, "en-AU": 0x0C09,
    "it-CH": 0x0810, "zh-SG": 0x1004, "zh-MO": 0x1404, "ky": 0x0440, "tt": 0x0444,
}


def language_code(lcid: int) -> "str | int":
    """'nl' for 0x0413; the number itself if it is not in LANGUAGES."""
    return next((k for k, v in LANGUAGES.items() if v == lcid), lcid)


# Feature reports and their sizes (without the report id), from the report descriptor.
# 0x0A, 0x11 and 0x12 are read-only; 0x03, 0x04 and 0x18 are writable but unknown:
# don't write them (possibly configuration or firmware update).
FEATURE_SIZES = {0x03: 63, 0x04: 7, 0x0A: 46, 0x11: 4, 0x12: 4, 0x17: 4, 0x18: 33}


@dataclass
class LogEntry:
    index: int       # running number, newest is highest
    code: int        # event type (meaning unknown)
    time_ms: int     # milliseconds since the phone powered on


def parse_log_page(r: bytes) -> tuple[int, int, list[LogEntry]]:
    """Feature report 0x03 (without report id): the phone's internal event log.

    Layout (measured): [0] entries per page (6), [1:3] 01 04, [3:7] uptime in ms,
    [7:11] newest index, then 6 entries of (index u16, code u16, time_ms u32).
    Every read returns the next 6 older entries.
    Returns (uptime_ms, newest_index, entries).
    """
    uptime = int.from_bytes(r[3:7], "little")
    newest = int.from_bytes(r[7:11], "little")
    entries = []
    for i in range(r[0]):
        e = r[11 + 8 * i: 19 + 8 * i]
        if len(e) < 8:
            break
        idx, code, t = (int.from_bytes(e[0:2], "little"), int.from_bytes(e[2:4], "little"),
                        int.from_bytes(e[4:8], "little"))
        if code == 0 and t == 0:
            break
        entries.append(LogEntry(idx, code, t))
    return uptime, newest, entries


def heartbeat(language: "str | int" = "en") -> bytes:
    try:
        lcid = language if isinstance(language, int) else LANGUAGES[language]
    except KeyError:
        raise ValueError(f"Unknown language {language!r}; use a code from LANGUAGES "
                         f"({', '.join(LANGUAGES)}) or an LCID number") from None
    return bytes([0x17, lcid & 0xFF, lcid >> 8, 0x01, 0x02])

HEARTBEAT_INTERVAL = 15.0

DISPLAY_CHARS = 34   # roughly what fits on one line (proportional font: digits ~34, lowercase ~36)

KEYPAD = {0x01: "0", 0x02: "1", 0x03: "2", 0x04: "3", 0x05: "4", 0x06: "5",
          0x07: "6", 0x08: "7", 0x09: "8", 0x0A: "9", 0x0B: "star", 0x0C: "hash"}
BIT_ACTIVE, BIT_HOLD, BIT_REDIAL, BIT_MUTE, BIT_DELETE = 0x01, 0x02, 0x04, 0x10, 0x20
DEVICES = {0x40: "handset", 0x50: "speaker", 0x60: "headset"}
ROUTE_IDS = {bytes([0xD5, 0x5A]): "handset", bytes([0x3C, 0xB5]): "speaker",
             bytes([0x4E, 0x40]): "headset"}

# Hold/Flash also pulses when the hook moves (a "hook flash"). A Hold press is only reported
# if no hook/device change happens within this window.
HOLD_DEBOUNCE = 0.4

# Round LED codes (only the low 4 bits matter; 0x10-0x1F repeat 0x00-0x0F).
# Two-colour names are left/right. The firmware picks the pattern, not the host.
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
               "hold", "redial", "delete", "speaker", "headset"]
              + [f"key_{k}" for k in KEYPAD.values()])


@dataclass
class Event:
    """One thing that happened on the phone."""
    name: str                       # e.g. "hook_up", "key_5", "mute_on", "redial"
    offhook: bool                   # handset is the active audio device
    active: bool                    # any audio device (handset/speaker/headset) is active
    muted: bool                     # phone mute LED on
    route: str | None               # active device: "handset" / "speaker" / "headset" / None
    raw: bytes = field(repr=False, default=b"")

    @property
    def key(self) -> str | None:
        """For keypad events: '0'..'9', 'star' or 'hash'."""
        return self.name[4:] if self.name.startswith("key_") else None


class ReportParser:
    """Turns raw input reports into Events, keeping track of state."""

    def __init__(self) -> None:
        self.active = False
        self.route: str | None = None
        self.muted = False
        self.host_mode = False
        self._prev: bytes | None = None
        self._hold_at: float | None = None
        self._hold_raw = b""

    def reset(self) -> None:
        self.__init__()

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
        if self.host_mode:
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
            self._prev = bytes(r)

    def _ev(self, name: str, raw: bytes) -> Event:
        return Event(name, self.offhook, self.active, self.muted, self.route, raw)

    def feed(self, r: bytes, now: float | None = None) -> list[Event]:
        if len(r) < 8 or r[0] != 0x01:
            return []
        now = time.monotonic() if now is None else now
        r = bytes(r)
        prev, self._prev = self._prev, r
        active, route, muted = self._decode(r)
        out: list[Event] = []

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

        if prev is not None:
            if r[2] and r[2] != prev[2] and r[2] in KEYPAD:
                out.append(self._ev("key_" + KEYPAD[r[2]], r))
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


# Display layouts (report 0x13 bits 3-6) and where each text field (report 0x14) shows.
# Measured on a CX300 R2; fields not listed for a layout are not shown. Field 8 never shows.
LAYOUTS = {
    1: {1: "top left", 2: "bottom left", 3: "top right", 4: "bottom right"},
    2: {5: "top", 10: "bottom"},                              # the normal two lines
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

    Font notes (measured): Latin-1 accents and € render; of the block characters only
    ▁▂▃▅▆▇ and ● render, others (█ ▄ ▓ ░ arrows) show as a box.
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
