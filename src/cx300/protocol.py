"""Low-level protocol constants and report parsing for the Polycom CX300 (R2).

Input report (ID 0x01, 8 bytes), measured on a real device:
    [0] 0x01            report id
    [1] button bits     0x01 = mode event (see [4]), 0x02 = hold, 0x04 = redial,
                        0x10 = mute pressed, 0x20 = delete
    [2] keypad          0x01 = '0', 0x02..0x0A = '1'..'9', 0x0B = '*', 0x0C = '#'
    [4] mode event      0x40 = handset, 0x50 = speaker, 0x60 = headset (with bit 0x01 in [1])
    [5:7] audio route   D5 5A = handset (off-hook), 3C B5 = speaker, 4E 40 = headset
    [7] mute state      0x01 = muted
"""
from __future__ import annotations

from dataclasses import dataclass, field

VENDOR_ID = 0x095D

HEARTBEAT = bytes([0x17, 0x09, 0x04, 0x01, 0x02])   # feature report: "host present", LCID English
HEARTBEAT_INTERVAL = 15.0

KEYPAD = {0x01: "0", 0x02: "1", 0x03: "2", 0x04: "3", 0x05: "4", 0x06: "5",
          0x07: "6", 0x08: "7", 0x09: "8", 0x0A: "9", 0x0B: "star", 0x0C: "hash"}
BUTTON_BITS = {0x02: "hold", 0x04: "redial", 0x20: "delete"}
MODE_EVENTS = {0x50: "speaker", 0x60: "headset"}
ROUTES = {bytes([0xD5, 0x5A]): "handset", bytes([0x3C, 0xB5]): "speaker",
          bytes([0x4E, 0x40]): "headset"}

PRESENCE = {"green": 0x01, "red": 0x03, "red_yellow": 0x04, "yellow": 0x05, "off": 0x07}
# Dutch aliases (kept for backwards compatibility)
PRESENCE.update({"groen": 0x01, "rood": 0x03, "roodgeel": 0x04, "geel": 0x05, "uit": 0x07})

ALL_EVENTS = (["hook_up", "hook_down", "mute_on", "mute_off", "hold", "redial",
               "delete", "speaker", "headset"] + [f"key_{k}" for k in KEYPAD.values()])


@dataclass
class Event:
    """One thing that happened on the phone."""
    name: str                       # e.g. "hook_up", "key_5", "mute_on", "redial"
    offhook: bool                   # handset lifted at this moment
    muted: bool                     # phone mute LED on at this moment
    route: str | None               # "handset" / "speaker" / "headset" / None
    raw: bytes = field(repr=False, default=b"")

    @property
    def key(self) -> str | None:
        """For keypad events: '0'..'9', 'star' or 'hash'."""
        return self.name[4:] if self.name.startswith("key_") else None


class ReportParser:
    """Turns raw input reports into Events, keeping track of state."""

    def __init__(self) -> None:
        self.offhook = False
        self.muted = False
        self.route: str | None = None
        self._prev: bytes | None = None

    def reset(self) -> None:
        self.__init__()

    def feed(self, r: bytes) -> list[Event]:
        if len(r) < 8 or r[0] != 0x01:
            return []
        prev, self._prev = self._prev, r
        names: list[str] = []
        self.route = ROUTES.get(bytes(r[5:7]), self.route)

        now_off = bytes(r[5:7]) == bytes([0xD5, 0x5A])
        if now_off != self.offhook:
            self.offhook = now_off
            names.append("hook_up" if now_off else "hook_down")

        now_muted = r[7] == 0x01
        if now_muted != self.muted:
            self.muted = now_muted
            names.append("mute_on" if now_muted else "mute_off")

        if prev is not None:
            if r[2] and r[2] != prev[2] and r[2] in KEYPAD:
                names.append("key_" + KEYPAD[r[2]])
            for bit, name in BUTTON_BITS.items():
                if r[1] & bit and not prev[1] & bit:
                    names.append(name)
            if r[1] & 0x01 and r[4] in MODE_EVENTS and r[4] != prev[4]:
                names.append(MODE_EVENTS[r[4]])

        return [Event(n, self.offhook, self.muted, self.route, bytes(r)) for n in names]


def text_packets(row: int, text: str) -> list[bytes]:
    """Output reports that write `text` to row 0 (top) or 1 (bottom) in two-line mode."""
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
