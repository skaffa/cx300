"""Answer in an app: bring the window whose title shows some words to the front, press keys
in it, and (where possible) give focus back.

X11: the window manager is asked directly and keys go in through XTest (x11.py).
Wayland doesn't let programs focus other windows or type into them, so:
- keys go through a virtual keyboard in the kernel (uinput.py), which reaches the focused
  window on any desktop;
- the window comes to the front through the desktop's own way, if it has one:
  KDE Plasma (a KWin script over D-Bus), Hyprland (hyprctl), Sway (swaymsg), or GNOME with
  the "Activate Window By Title" extension.
Keys are only pressed after the desktop confirmed that the right window is in front, so they
never land in another window (Ctrl+Enter in a chat box would send a message).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time

from . import uinput, x11

BUS_NAME = "nl.skaffa.cx300.Focus"


def session() -> str:
    t = os.environ.get("XDG_SESSION_TYPE", "")
    if t == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    return "x11" if os.environ.get("DISPLAY") else t or "unknown"


def desktop() -> str:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if os.environ.get("SWAYSOCK"):
        return "sway"
    d = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if "kde" in d:
        return "kde"
    if "gnome" in d or "ubuntu" in d:
        return "gnome"
    return d or "unknown"


def _run(cmd: list[str], timeout: float = 2) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


# ---- KDE Plasma: a one-off KWin script reports back over D-Bus ----
KWIN_FIND = """(function () {
  var want = %s, prev = workspace.activeWindow || workspace.activeClient || null;
  var list = workspace.windowList ? workspace.windowList() : workspace.clientList();
  var hit = null;
  for (var i = 0; i < list.length; i++) {
    var c = String(list[i].caption || "");
    if (want && c.toLowerCase().indexOf(want) >= 0) { hit = list[i]; break; }
  }
  if (hit) { if ("activeWindow" in workspace) workspace.activeWindow = hit; else workspace.activeClient = hit; }
  callDBus("%s", "/", "%s", "Result", hit ? String(hit.caption) : "", prev ? String(prev.internalId) : "");
})();"""
KWIN_RESTORE = """(function () {
  var list = workspace.windowList ? workspace.windowList() : workspace.clientList();
  for (var i = 0; i < list.length; i++) {
    if (String(list[i].internalId) === %s) {
      if ("activeWindow" in workspace) workspace.activeWindow = list[i]; else workspace.activeClient = list[i];
    }
  }
  callDBus("%s", "/", "%s", "Result", "", "");
})();"""


def _kwin(script: str, timeout: float = 1.5) -> tuple[str, str] | None:
    """Run a KWin script and wait for its Result(caption, previous id) call. None: no KWin."""
    try:
        from jeepney import DBusAddress, MessageType, new_method_call, new_method_return
        from jeepney.bus_messages import message_bus
        from jeepney.io.blocking import open_dbus_connection
    except ImportError:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".js", prefix="cx300-", delete=False) as f:
        f.write(script)
        path = f.name
    name = f"cx300_{os.getpid()}_{int(time.time() * 1000)}"
    try:
        conn = open_dbus_connection(bus="SESSION")
    except Exception:  # noqa: BLE001
        os.unlink(path)
        return None
    try:
        conn.send_and_get_reply(message_bus.RequestName(BUS_NAME, 4), timeout=2)  # 4: do not queue
        scripting = DBusAddress("/Scripting", bus_name="org.kde.KWin", interface="org.kde.kwin.Scripting")
        reply = conn.send_and_get_reply(new_method_call(scripting, "loadScript", "ss", (path, name)), timeout=2)
        if reply.header.message_type == MessageType.error:
            return None
        sid = reply.body[0]
        started = False
        for obj in (f"/Scripting/Script{sid}", f"/{sid}"):        # Plasma 6, Plasma 5
            r = conn.send_and_get_reply(new_method_call(
                DBusAddress(obj, bus_name="org.kde.KWin", interface="org.kde.kwin.Script"), "run"), timeout=2)
            if r.header.message_type != MessageType.error:
                started = True
                break
        result = None
        end = time.monotonic() + timeout
        while started and result is None and time.monotonic() < end:
            try:
                msg = conn.receive(timeout=max(0.05, end - time.monotonic()))
            except TimeoutError:
                break
            h = msg.header
            if h.message_type == MessageType.method_call and h.fields.get(3) == "Result":   # 3: member
                result = tuple(str(x) for x in (list(msg.body) + ["", ""])[:2])
                conn.send(new_method_return(msg))
        conn.send_and_get_reply(new_method_call(scripting, "unloadScript", "s", (name,)), timeout=2)
        return result if started else None
    except Exception:  # noqa: BLE001
        return None
    finally:
        conn.close()
        os.unlink(path)


def _kde(text: str) -> tuple[bool, str, object]:
    r = _kwin(KWIN_FIND % (json.dumps(text.lower()), BUS_NAME, BUS_NAME))
    if r is None:
        return False, "KWin didn't run the focus script", None
    caption, prev = r
    return bool(caption), (f"KWin focused \"{caption}\"" if caption else "no window shows it"), prev


def _kde_restore(prev) -> None:
    if prev:
        _kwin(KWIN_RESTORE % (json.dumps(str(prev)), BUS_NAME, BUS_NAME), timeout=1)


# ---- Hyprland / Sway / GNOME ----
def _hyprland(text: str) -> tuple[bool, str, object]:
    if not shutil.which("hyprctl"):
        return False, "hyprctl not found", None
    try:
        prev = json.loads(_run(["hyprctl", "activewindow", "-j"]) or "{}").get("address")
    except ValueError:
        prev = None
    _run(["hyprctl", "dispatch", "focuswindow", f"title:(?i).*{text}.*"])
    try:
        now = json.loads(_run(["hyprctl", "activewindow", "-j"]) or "{}")
    except ValueError:
        now = {}
    ok = text.lower() in str(now.get("title", "")).lower()
    return ok, ("Hyprland focused it" if ok else "no window shows it"), prev


def _sway(text: str) -> tuple[bool, str, object]:
    if not shutil.which("swaymsg"):
        return False, "swaymsg not found", None
    out = _run(["swaymsg", "-r", f'[title="(?i){text}"] focus'])
    try:
        ok = all(r.get("success") for r in json.loads(out or "[]")) and bool(out.strip())
    except ValueError:
        ok = False
    return ok, ("Sway focused it" if ok else "no window shows it"), None


def _gnome(text: str) -> tuple[bool, str, object]:
    out = _run(["gdbus", "call", "--session", "--dest", "org.gnome.Shell",
                "--object-path", "/de/lucaswerkmeister/ActivateWindowByTitle",
                "--method", "de.lucaswerkmeister.ActivateWindowByTitle.activateBySubstring", text])
    if not out:
        return False, "GNOME needs the extension \"Activate Window By Title\" for this", None
    ok = "true" in out
    return ok, ("GNOME focused it" if ok else "no window shows it"), None


BACKENDS = {"kde": _kde, "hyprland": _hyprland, "sway": _sway, "gnome": _gnome}

KWIN_LIST = """(function () {
  var list = workspace.windowList ? workspace.windowList() : workspace.clientList(), out = [];
  for (var i = 0; i < list.length; i++) out.push(String(list[i].caption || ""));
  callDBus("%s", "/", "%s", "Result", out.join("\\n"), "");
})();"""


def window_titles() -> list[str] | None:
    """Titles of the windows on screen, or None where they can't be read (GNOME on Wayland)."""
    if session() == "x11":
        return [t for _, t in x11.windows()] if x11.available() else None
    d = desktop()
    if d == "kde":
        r = _kwin(KWIN_LIST % (BUS_NAME, BUS_NAME), timeout=1)
        return r[0].split("\n") if r else None
    if d == "hyprland" and shutil.which("hyprctl"):
        try:
            return [c.get("title", "") for c in json.loads(_run(["hyprctl", "clients", "-j"]) or "[]")]
        except ValueError:
            return None
    if d == "sway" and shutil.which("swaymsg"):
        out, titles = _run(["swaymsg", "-r", "-t", "get_tree"]), []
        try:
            stack = [json.loads(out)]
        except ValueError:
            return None
        while stack:
            n = stack.pop()
            if n.get("name") and n.get("pid"):
                titles.append(n["name"])
            stack += n.get("nodes", []) + n.get("floating_nodes", [])
        return titles
    return None


def press_in(text: str, keys: list[str]) -> tuple[bool, str]:
    """Bring the window showing `text` to the front and press `keys` in it.
    Returns (pressed?, what happened). Retries for ~1.5 s because such titles blink."""
    if session() == "x11":
        if not x11.available():
            return False, "X11 tools are missing"
        ok = x11.press_in(text, *keys)
        return ok, "pressed through X11" if ok else f"no window shows \"{text}\""
    if session() != "wayland":
        return False, "no desktop session"
    backend = BACKENDS.get(desktop())
    if not backend:
        return False, f"don't know how to focus windows on {desktop()} (Wayland)"
    if not uinput.available():
        return False, "no access to /dev/uinput (run install.sh for its udev rule)"
    why = ""
    for _ in range(6):
        ok, why, prev = backend(text)
        if ok:
            time.sleep(0.15)                             # let the focus settle
            pressed = uinput.press(*keys)
            time.sleep(0.1)
            if desktop() == "kde":
                _kde_restore(prev)
            elif desktop() == "hyprland" and prev:
                _run(["hyprctl", "dispatch", "focuswindow", f"address:{prev}"])
            return pressed, f"{why}, pressed {'+'.join(keys)}" if pressed else "the virtual keyboard failed"
        if "no window" not in why:
            break                                        # the backend itself is missing
        time.sleep(0.25)
    return False, why
