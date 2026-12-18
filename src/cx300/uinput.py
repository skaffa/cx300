"""A virtual keyboard through the kernel (/dev/uinput): key presses that reach the focused
window on X11 and on Wayland alike. No extra packages.

Keys are given by their X keysym names (as in the config: "Control_L+Return") and sent as
key codes, so the keyboard layout doesn't matter for keys like Ctrl, Enter or Escape.
Needs write access to /dev/uinput (install.sh adds a udev rule that gives it to the
logged-in user).
"""
from __future__ import annotations

import fcntl
import os
import struct
import threading
import time

# linux/input-event-codes.h
EV_SYN, EV_KEY, SYN_REPORT = 0x00, 0x01, 0
KEYS = {
    "Escape": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11,
    "minus": 12, "equal": 13, "BackSpace": 14, "Tab": 15,
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22, "i": 23, "o": 24, "p": 25,
    "Return": 28, "KP_Enter": 96, "Control_L": 29, "Control_R": 97,
    "a": 30, "s": 31, "d": 32, "f": 33, "g": 34, "h": 35, "j": 36, "k": 37, "l": 38,
    "Shift_L": 42, "Shift_R": 54, "z": 44, "x": 45, "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    "space": 57, "Alt_L": 56, "Alt_R": 100, "Super_L": 125, "Super_R": 126,
    "F1": 59, "F2": 60, "F3": 61, "F4": 62, "F5": 63, "F6": 64, "F7": 65, "F8": 66, "F9": 67, "F10": 68,
    "F11": 87, "F12": 88, "Home": 102, "Up": 103, "Page_Up": 104, "Left": 105, "Right": 106,
    "End": 107, "Down": 108, "Page_Down": 109, "Insert": 110, "Delete": 111,
}
ALIASES = {"ctrl": "Control_L", "control": "Control_L", "enter": "Return", "esc": "Escape",
           "shift": "Shift_L", "alt": "Alt_L", "super": "Super_L", "meta": "Super_L"}

# linux/uinput.h ioctls (x86_64 and arm64 share these numbers)
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_SETUP = 0x405c5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
DEVICE = "/dev/uinput"

_lock = threading.Lock()
_fd: int | None = None


def code(name: str) -> int | None:
    n = ALIASES.get(name.strip().lower(), name.strip())
    return KEYS.get(n) or KEYS.get(n.lower())


def available() -> bool:
    return os.access(DEVICE, os.W_OK)


def _open() -> int:
    """Create the virtual keyboard once; it stays for the daemon's lifetime (a new device
    needs a moment before the desktop listens to it)."""
    global _fd
    if _fd is not None:
        return _fd
    fd = os.open(DEVICE, os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    for c in sorted(set(KEYS.values())):
        fcntl.ioctl(fd, UI_SET_KEYBIT, c)
    # struct uinput_setup { struct input_id {u16 bustype, vendor, product, version}; char name[80]; u32 ff_effects_max; }
    setup = struct.pack("HHHH80sI", 0x06, 0x095D, 0x9201, 1, b"cx300 virtual keyboard", 0)
    fcntl.ioctl(fd, UI_DEV_SETUP, setup)
    fcntl.ioctl(fd, UI_DEV_CREATE)
    time.sleep(0.4)
    _fd = fd
    return fd


def _emit(fd: int, etype: int, ecode: int, value: int) -> None:
    now = time.time()
    os.write(fd, struct.pack("llHHi", int(now), int((now % 1) * 1e6), etype, ecode, value))


def press(*keys: str) -> bool:
    """Press a combination (all down, then all up), e.g. press("Control_L", "Return")."""
    codes = [code(k) for k in keys]
    if not codes or None in codes or not available():
        return False
    with _lock:
        try:
            fd = _open()
            for c in codes:
                _emit(fd, EV_KEY, c, 1)
                _emit(fd, EV_SYN, SYN_REPORT, 0)
            time.sleep(0.02)
            for c in reversed(codes):
                _emit(fd, EV_KEY, c, 0)
                _emit(fd, EV_SYN, SYN_REPORT, 0)
            return True
        except OSError:
            return False


def close() -> None:
    global _fd
    with _lock:
        if _fd is not None:
            try:
                fcntl.ioctl(_fd, UI_DEV_DESTROY)
                os.close(_fd)
            except OSError:
                pass
            _fd = None
