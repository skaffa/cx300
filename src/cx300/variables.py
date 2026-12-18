"""Built-in values for {name} in display texts, notifications and commands.

Every value is read when it's needed (and cached for a moment), so a text only pays for the
values it uses. Users add their own variables in the panel; "command variables" take their
value from a command's output, refreshed every N seconds.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from .daemon import Daemon

DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "nl": ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"],
    "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"],
}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
    "nl": ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september",
           "oktober", "november", "december"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
           "Oktober", "November", "Dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
           "octobre", "novembre", "décembre"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
           "octubre", "noviembre", "diciembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"],
}


def _run(cmd: list[str], timeout: float = 2) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, "LC_ALL": "C"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _read(path: str) -> str:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def mmss(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _uptime() -> str:
    try:
        s = int(float(_read("/proc/uptime").split()[0]))
    except (ValueError, IndexError):
        return ""
    d, h, m = s // 86400, s // 3600 % 24, s // 60 % 60
    return f"{d}d {h}h" if d else f"{h}h {m}m"


_cpu_prev: list[int] = []


def _cpu() -> str:
    """CPU use since the previous call, in %."""
    global _cpu_prev
    try:
        nums = [int(x) for x in _read("/proc/stat").splitlines()[0].split()[1:]]
    except (ValueError, IndexError):
        return ""
    prev, _cpu_prev = _cpu_prev, nums
    if not prev:
        time.sleep(0.2)
        return _cpu()
    idle = (nums[3] + nums[4]) - (prev[3] + prev[4])
    total = sum(nums) - sum(prev)
    return f"{round(100 * (1 - idle / total)) if total else 0}%"


def _mem() -> dict:
    info = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        info[k] = int(v.split()[0]) if v.split() else 0
    total, avail = info.get("MemTotal", 0), info.get("MemAvailable", 0)
    return {"memory": f"{round(100 * (1 - avail / total))}%" if total else "",
            "memory_free": f"{avail / 1048576:.1f} GB" if total else ""}


def _disk() -> str:
    try:
        st = os.statvfs(os.path.expanduser("~"))
        return f"{round(100 * (1 - st.f_bavail / st.f_blocks))}%"
    except OSError:
        return ""


def _battery() -> dict:
    for b in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        cap, status = _read(str(b / "capacity")), _read(str(b / "status"))
        if cap:
            return {"battery": f"{cap}%", "charging": "on" if status in ("Charging", "Full") else "off"}
    return {"battery": "", "charging": ""}


def _ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))           # no packet is sent; picks the outgoing address
            return s.getsockname()[0]
    except OSError:
        return ""


def _sound() -> dict:
    vol = re.search(r"(\d+)%", _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"]))
    mute = "yes" in _run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])
    name = _run(["pactl", "get-default-sink"]).strip()
    desc = ""
    if name:
        block = _run(["pactl", "list", "sinks"]).split(f"Name: {name}\n", 1)
        if len(block) == 2:
            m = re.search(r"Description: (.*)", block[1])
            desc = m.group(1).strip() if m else ""
    return {"volume": f"{vol.group(1)}%" if vol else "", "sound_muted": "on" if mute else "off",
            "output": desc or name}


def _media() -> dict:
    """Title, artist and player of what plays now (MPRIS over D-Bus)."""
    out = {"song": "", "artist": "", "player": "", "playing": "off"}
    names = re.findall(r'string "(org\.mpris\.MediaPlayer2\.[^"]+)"',
                       _run(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.DBus",
                             "/org/freedesktop/DBus", "org.freedesktop.DBus.ListNames"]))
    best = None
    for n in names:
        props = _run(["dbus-send", "--session", "--print-reply", f"--dest={n}", "/org/mpris/MediaPlayer2",
                      "org.freedesktop.DBus.Properties.GetAll", "string:org.mpris.MediaPlayer2.Player"])
        status = re.search(r'"PlaybackStatus"\s+variant\s+string "(\w+)"', props)
        status = status.group(1) if status else ""
        if best is None or (status == "Playing" and best[1] != "Playing"):
            best = (n, status, props)
    if best:
        n, status, props = best
        title = re.search(r'"xesam:title"\s+variant\s+string "((?:[^"\\]|\\.)*)"', props)
        artist = re.search(r'"xesam:artist"\s+variant\s+array \[\s+string "((?:[^"\\]|\\.)*)"', props)
        out.update(song=title.group(1) if title else "", artist=artist.group(1) if artist else "",
                   player=n.split(".")[3].capitalize() if n.count(".") >= 3 else n,
                   playing="on" if status == "Playing" else "off")
    return out


def _onoff(v) -> str:
    return "on" if v else "off"


# name, group, description, getter(daemon) -> str. Getters that read several values at once
# share a "bundle" so one pactl/dbus call fills all of them.
BUILTINS: list[dict] = []
_BUNDLES: dict[str, Callable[[], dict]] = {"mem": _mem, "battery": _battery, "sound": _sound, "media": _media}


def _b(name, group, desc, fn=None, bundle=None, ttl=1.0):
    BUILTINS.append({"name": name, "group": group, "desc": desc, "fn": fn, "bundle": bundle, "ttl": ttl})


def _now() -> dt.datetime:
    return dt.datetime.now()


def _lang(d) -> str:
    code = str(getattr(d.phone, "language", "") or d.device.get("language", "en"))[:2]
    return code if code in DAYS else "en"


_b("time", "Time and date", "Time, 14:05", lambda d: _now().strftime("%H:%M"))
_b("time_s", "Time and date", "Time with seconds, 14:05:09", lambda d: _now().strftime("%H:%M:%S"))
_b("date", "Time and date", "Date, 17-12", lambda d: _now().strftime("%d-%m"))
_b("date_long", "Time and date", "Date, 17-12-2026", lambda d: _now().strftime("%d-%m-%Y"))
_b("weekday", "Time and date", "Day of the week, short", lambda d: DAYS[_lang(d)][_now().weekday()][:3])
_b("weekday_long", "Time and date", "Day of the week", lambda d: DAYS[_lang(d)][_now().weekday()])
_b("day", "Time and date", "Day of the month", lambda d: str(_now().day))
_b("month", "Time and date", "Month name", lambda d: MONTHS[_lang(d)][_now().month - 1])
_b("month_num", "Time and date", "Month number", lambda d: f"{_now().month:02d}")
_b("year", "Time and date", "Year", lambda d: str(_now().year))
_b("week", "Time and date", "Week number", lambda d: str(_now().isocalendar()[1]))

_b("device", "Phone", "Handset, Speaker or Headset (empty when idle)", lambda d: (d.phone.route or "").capitalize())
_b("state", "Phone", "Idle or In use", lambda d: "In use" if d.phone.active else "Idle")
_b("muted", "Phone", "Phone mute on/off", lambda d: _onoff(d.phone.muted))
_b("mic", "Phone", "A program uses the phone's microphone: on/off", lambda d: _onoff(d.phone.mic_open))
_b("phone_volume", "Phone", "Volume step of the handset/speaker, 7/10", lambda d: f"{d.phone.volume_step}/10")
_b("presence", "Phone", "Colour of the presence light", lambda d: str(d.lights.get("presence", "off")).replace("_", " "))
_b("message", "Phone", "Red light on key 1: on/off", lambda d: _onoff(d.lights.get("message", False)))

_b("incoming_call", "Calls", "A trigger marked as a call is ringing: on/off",
   lambda d: _onoff(getattr(d, "triggers", None) and d.triggers.incoming_call), ttl=0)
_b("call_app", "Calls", "Which program rings (Firefox for Discord in a tab)",
   lambda d: getattr(d, "triggers", None) and d.triggers.call_app or "", ttl=0)
_b("active_triggers", "Calls", "Names of the triggers that are on now",
   lambda d: getattr(d, "triggers", None) and d.triggers.names or "", ttl=0)
_b("ringing", "Calls", "Something rings until the phone is picked up: on/off",
   lambda d: _onoff(getattr(d, "sounds", None) and d.sounds.ringing), ttl=0)
_b("sound_playing", "Calls", "A sound from the daemon is playing: on/off",
   lambda d: _onoff(getattr(d, "sounds", None) and d.sounds.any), ttl=0)
_b("call_time", "Calls", "How long the current call lasts, 3:07 (empty when idle)",
   lambda d: mmss(time.time() - d.calls["start"]) if d.calls.get("start") else "")
_b("call_start", "Calls", "When the current call began, 14:02",
   lambda d: time.strftime("%H:%M", time.localtime(d.calls["start"])) if d.calls.get("start") else "")
_b("last_call", "Calls", "How long the previous call lasted", lambda d: d.calls.get("last", ""))
_b("calls_today", "Calls", "Calls today (handset, speaker or headset used)", lambda d: str(d.calls_today()))

_b("hostname", "Computer", "The computer's name", lambda d: socket.gethostname(), ttl=60)
_b("user", "Computer", "Your user name", lambda d: os.environ.get("USER", ""), ttl=600)
_b("uptime", "Computer", "How long the computer is on, 3h 12m", lambda d: _uptime(), ttl=30)
_b("cpu", "Computer", "Processor use", lambda d: _cpu(), ttl=2)
_b("load", "Computer", "Load average (1 minute)", lambda d: _read("/proc/loadavg").split(" ")[0], ttl=2)
_b("memory", "Computer", "Memory in use", bundle="mem", ttl=3)
_b("memory_free", "Computer", "Memory free", bundle="mem", ttl=3)
_b("disk", "Computer", "Home disk in use", lambda d: _disk(), ttl=30)
_b("battery", "Computer", "Battery charge (empty without a battery)", bundle="battery", ttl=20)
_b("charging", "Computer", "Battery charging: on/off", bundle="battery", ttl=20)
_b("ip", "Computer", "The computer's network address", lambda d: _ip(), ttl=30)

_b("volume", "Sound", "System volume", bundle="sound", ttl=1.5)
_b("sound_muted", "Sound", "System sound muted: on/off", bundle="sound", ttl=1.5)
_b("output", "Sound", "Where the computer plays sound", bundle="sound", ttl=5)

_b("song", "Now playing", "Title of what plays now", bundle="media", ttl=2)
_b("artist", "Now playing", "Artist", bundle="media", ttl=2)
_b("player", "Now playing", "Which player (Firefox, Spotify, …)", bundle="media", ttl=2)
_b("playing", "Now playing", "Something is playing: on/off", bundle="media", ttl=2)

BUILTIN = {b["name"]: b for b in BUILTINS}


class Values:
    """Built-in values (cached briefly) and command variables (refreshed in the background)."""

    def __init__(self, daemon: "Daemon", log: Callable[[str], None]):
        self.d = daemon
        self.log = log
        self._cache: dict[str, tuple[float, str]] = {}
        self._bundles: dict[str, tuple[float, dict]] = {}
        self._cmd: dict[str, tuple[float, str]] = {}     # name -> (time, output)
        self._busy: set[str] = set()
        self.lock = threading.Lock()

    @property
    def commands(self) -> dict:
        return self.d.cfg.setdefault("command_variables", {})

    def builtin(self, name: str) -> str:
        b = BUILTIN[name]
        now = time.monotonic()
        with self.lock:
            hit = self._cache.get(name)
            if hit and now - hit[0] < b["ttl"]:
                return hit[1]
        try:
            if b["bundle"]:
                with self.lock:
                    bh = self._bundles.get(b["bundle"])
                if not bh or now - bh[0] >= b["ttl"]:
                    bh = (now, _BUNDLES[b["bundle"]]())
                    with self.lock:
                        self._bundles[b["bundle"]] = bh
                v = str(bh[1].get(name, ""))
            else:
                v = str(b["fn"](self.d))
        except Exception:  # noqa: BLE001
            v = ""
        with self.lock:
            self._cache[name] = (now, v)
        return v

    def command(self, name: str) -> str:
        """Last output of a command variable; refreshes in the background when it's due."""
        spec = self.commands.get(name) or {}
        every = max(1, float(spec.get("every", 60)))
        now = time.monotonic()
        with self.lock:
            hit = self._cmd.get(name)
            due = (not hit or now - hit[0] >= every) and name not in self._busy
            if due:
                self._busy.add(name)
        if due:
            threading.Thread(target=self._refresh, args=(name, str(spec.get("command", ""))), daemon=True).start()
            if not hit:                              # first time: wait briefly for a value
                for _ in range(20):
                    time.sleep(0.1)
                    with self.lock:
                        if name in self._cmd:
                            break
        with self.lock:
            return self._cmd.get(name, (0, ""))[1]

    def _refresh(self, name: str, cmd: str) -> None:
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
            out = " ".join(r.stdout.split())[:200]
        except subprocess.TimeoutExpired:
            out = ""
            self.log(f"  variable {name}: the command took longer than 15 s")
        except OSError as e:
            out = ""
            self.log(f"  variable {name}: {e}")
        with self.lock:
            self._cmd[name] = (time.monotonic(), out)
            self._busy.discard(name)

    def forget(self, name: str | None = None) -> None:
        """Drop cached command output (after its command changed)."""
        with self.lock:
            if name:
                self._cmd.pop(name, None)
            else:
                self._cmd.clear()

    def listing(self) -> list[dict]:
        """For the panel: every built-in value with its description and current value."""
        return [{"name": b["name"], "group": b["group"], "desc": b["desc"], "value": self.builtin(b["name"])}
                for b in BUILTINS]
