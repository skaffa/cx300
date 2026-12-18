"""Tiny X11 helpers (ctypes, no extra packages): find a window by title, focus it, press keys.

Used to answer a call in a browser tab when the handset is lifted (Discord: Ctrl+Enter).
Works on X11 sessions only; on Wayland every function returns False.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import os
import re
import subprocess
import time

_x = _xt = None


def _libs() -> bool:
    global _x, _xt
    if _x is None:
        try:
            _x = ctypes.cdll.LoadLibrary(ctypes.util.find_library("X11") or "libX11.so.6")
            _xt = ctypes.cdll.LoadLibrary(ctypes.util.find_library("Xtst") or "libXtst.so.6")
        except OSError:
            _x = _xt = False
            return False
        _x.XOpenDisplay.restype = ctypes.c_void_p
        _x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        _x.XDefaultRootWindow.restype = ctypes.c_ulong
        _x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        _x.XInternAtom.restype = ctypes.c_ulong
        _x.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        _x.XKeysymToKeycode.restype = ctypes.c_ubyte
        _x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        _x.XStringToKeysym.restype = ctypes.c_ulong
        _x.XStringToKeysym.argtypes = [ctypes.c_char_p]
        _x.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]
        _x.XFlush.argtypes = [ctypes.c_void_p]
        _x.XCloseDisplay.argtypes = [ctypes.c_void_p]
        _xt.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    return bool(_x)


def available() -> bool:
    return os.environ.get("XDG_SESSION_TYPE", "x11") != "wayland" and bool(os.environ.get("DISPLAY")) and _libs()


def _xprop(*args: str) -> str:
    try:
        return subprocess.run(["xprop", *args], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def windows() -> list[tuple[int, str]]:
    """[(window id, title)] of the normal windows on screen."""
    ids = re.findall(r"0x[0-9a-f]+", _xprop("-root", "_NET_CLIENT_LIST").split("#", 1)[-1])
    out = []
    for w in ids:
        m = re.search(r'= "(.*)"', _xprop("-id", w, "_NET_WM_NAME"))
        out.append((int(w, 16), m.group(1) if m else ""))
    return out


def active() -> int | None:
    m = re.search(r"0x[0-9a-f]+", _xprop("-root", "_NET_ACTIVE_WINDOW").split("#", 1)[-1])
    return int(m.group(0), 16) if m else None


class _ClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class _XEvent(ctypes.Union):
    _fields_ = [("xclient", _ClientMessage), ("pad", ctypes.c_long * 24)]


def activate(win: int) -> bool:
    """Ask the window manager to raise and focus a window (EWMH _NET_ACTIVE_WINDOW)."""
    if not available():
        return False
    d = _x.XOpenDisplay(None)
    if not d:
        return False
    try:
        ev = _XEvent()
        ev.xclient.type = 33                           # ClientMessage
        ev.xclient.send_event = 1
        ev.xclient.window = win
        ev.xclient.message_type = _x.XInternAtom(d, b"_NET_ACTIVE_WINDOW", 0)
        ev.xclient.format = 32
        ev.xclient.data[0] = 2                         # source: a pager/tool, so it's honoured
        mask = (1 << 20) | (1 << 19)                   # SubstructureRedirect | SubstructureNotify
        _x.XSendEvent(d, _x.XDefaultRootWindow(d), 0, mask, ctypes.byref(ev))
        _x.XFlush(d)
        return True
    finally:
        _x.XCloseDisplay(d)


def press(*keys: str) -> bool:
    """Press a key combination on the focused window, e.g. press("Control_L", "Return")."""
    if not available():
        return False
    d = _x.XOpenDisplay(None)
    if not d:
        return False
    try:
        codes = [_x.XKeysymToKeycode(d, _x.XStringToKeysym(k.encode())) for k in keys]
        if not all(codes):
            return False
        for c in codes:
            _xt.XTestFakeKeyEvent(d, c, 1, 0)
        for c in reversed(codes):
            _xt.XTestFakeKeyEvent(d, c, 0, 0)
        _x.XFlush(d)
        return True
    finally:
        _x.XCloseDisplay(d)


def press_in(title_part: str, *keys: str) -> bool:
    """Focus the window whose title contains title_part, press keys, then give focus back.
    Does nothing (returns False) if no window shows that title right now."""
    for _ in range(12):                                # the title blinks: look for ~1.2 s
        win = next((w for w, t in windows() if title_part.lower() in t.lower()), None)
        if win:
            break
        time.sleep(0.1)
    else:
        return False
    before = active()
    activate(win)
    for _ in range(20):                                # wait until it really has focus
        if active() == win:
            break
        time.sleep(0.05)
    else:
        return False
    time.sleep(0.1)
    ok = press(*keys)
    time.sleep(0.15)
    if before and before != win:
        activate(before)
    return ok
