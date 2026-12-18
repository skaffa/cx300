"""Find and mute the CX300 in PulseAudio / PipeWire (pactl works on both)."""
from __future__ import annotations

import os
import subprocess
import time

_ENV = {**os.environ, "LC_ALL": "C"}     # pactl output in English, whatever the locale


def _out(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5, env=_ENV).stdout
    except Exception:  # noqa: BLE001
        return ""


def _is_cx300(name: str) -> bool:
    return any(k in name.lower() for k in ("cx300", "polycom"))


def _names(kind: str) -> list[str]:
    """kind = 'sources' or 'sinks': pactl names, without monitor sources."""
    out = []
    for line in _out(["pactl", "list", "short", kind]).splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and not parts[1].endswith(".monitor"):
            out.append(parts[1])
    return out


def devices(kind: str) -> list[dict]:
    """kind = 'sinks' or 'sources': [{name, description, phone}], without monitors."""
    out, cur = [], None
    for line in _out(["pactl", "list", kind]).splitlines():
        t = line.strip()
        if t.startswith(("Sink #", "Source #")):
            cur = {"name": "", "description": ""}
            out.append(cur)
        elif cur is not None and t.startswith("Name:"):
            cur["name"] = t[5:].strip()
        elif cur is not None and t.startswith("Description:"):
            cur["description"] = t[12:].strip()
    devs = [d for d in out if d["name"] and not d["name"].endswith(".monitor")]
    for d in devs:
        d["phone"] = _is_cx300(d["name"])
    return devs


def set_default(kind: str, name: str) -> None:
    """kind = 'sink' or 'source'."""
    _out(["pactl", f"set-default-{kind}", name])


def default(kind: str) -> str:
    """kind = 'sink' or 'source': the system default, as pactl names it."""
    return _out(["pactl", f"get-default-{kind}"]).strip()


def keep_off_default() -> list[str]:
    """Make sure the CX300 is not the system's default speaker or microphone, so the
    daemon muting the phone never silences the rest of the system. If it is the default,
    switch the default to the first other device. Returns what was changed."""
    changed = []
    for kind in ("sink", "source"):
        cur = default(kind)
        if cur and _is_cx300(cur):
            alt = next((n for n in _names(kind + "s") if not _is_cx300(n)), None)
            if alt:
                _out(["pactl", f"set-default-{kind}", alt])
                changed.append(f"default {kind}: {cur} -> {alt}")
    return changed


def find(kind: str) -> str | None:
    """kind = 'sources' or 'sinks'. Returns the pactl name of the CX300, or None."""
    return next((n for n in _names(kind) if _is_cx300(n)), None)


def ensure(auto_load: bool = True) -> tuple[str | None, str | None]:
    """Return (source, sink). If missing and auto_load, add them via module-alsa-*
    (needed on PulseAudio setups that don't hot-plug USB audio). They then show up as
    "Polycom CX300" in the sound settings; the phone's own card entry there stays "Off",
    because these modules use the device instead (both can't have it at once)."""
    src, sink = find("sources"), find("sinks")
    if auto_load and not sink:
        before = default("sink")
        _out(["pactl", "load-module", "module-alsa-sink", "device=plughw:CARD=CX300",
              "sink_name=cx300_uit", "sink_properties=device.description='Polycom CX300'"])
        sink = find("sinks")
        if not sink:                                     # older servers: without the name
            _out(["pactl", "load-module", "module-alsa-sink",
                  "device=plughw:CARD=CX300", "sink_name=cx300_uit"])
            sink = find("sinks")
        if before and default("sink") != before:       # don't take over the system default
            _out(["pactl", "set-default-sink", before])
    if auto_load and not src:
        before = default("source")
        _out(["pactl", "load-module", "module-alsa-source", "device=plughw:CARD=CX300",
              "source_name=cx300_in", "source_properties=device.description='Polycom CX300'"])
        src = find("sources")
        if not src:
            _out(["pactl", "load-module", "module-alsa-source",
                  "device=plughw:CARD=CX300", "source_name=cx300_in"])
            src = find("sources")
        if before and default("source") != before:
            _out(["pactl", "set-default-source", before])
    return src, sink


def streams() -> list[dict]:
    """Programs that are playing sound now: [{index, sink, app, name}]. sink is the
    pactl name of the device it plays on; name is the stream's title (Firefox uses the
    tab title, e.g. "(3) Discord | #general")."""
    sinks = {}
    for line in _out(["pactl", "list", "short", "sinks"]).splitlines():
        p = line.split("\t")
        if len(p) >= 2:
            sinks[p[0]] = p[1]
    out, cur = [], None
    for line in _out(["pactl", "list", "sink-inputs"]).splitlines():
        t = line.strip()
        if t.startswith("Sink Input #"):
            cur = {"index": t.split("#", 1)[1], "sink": None, "app": "", "name": ""}
            out.append(cur)
        elif cur is None:
            continue
        elif t.startswith("Sink:"):
            cur["sink"] = sinks.get(t.split(":", 1)[1].strip())
        elif t.startswith("application.name = "):
            cur["app"] = t.split("=", 1)[1].strip().strip('"')
        elif t.startswith("media.name = "):
            cur["name"] = t.split("=", 1)[1].strip().strip('"')
    return out


def move_stream(index: str, sink: str) -> str | None:
    """Move a program's sound to another sink. Returns None when it moved, else pactl's
    error: a stream its program pinned to a device (PA_STREAM_DONT_MOVE, as Firefox does
    for some of its streams) can't be moved and gives "Invalid argument"."""
    try:
        r = subprocess.run(["pactl", "move-sink-input", str(index), sink],
                           capture_output=True, text=True, timeout=5, env=_ENV)
    except Exception as e:  # noqa: BLE001
        return str(e)
    if r.returncode == 0:
        return None
    return (r.stderr or r.stdout).strip().removeprefix("Failure: ") or f"exit code {r.returncode}"


REFRESH_SINK = "devlist_refresh"   # no "cx300" in it: find() must never take it for the phone


def teach_browsers(sink: str, hold: float = 1.0) -> bool:
    """Make Firefox send a web page's sound to the phone (Discord in Firefox).

    With privacy.resistFingerprinting (on by default in Parrot OS) a page sees one fake
    "Internal Speaker". Firefox plays it on the device that was the system default when it
    last read its device list, pinned there (DONT_MOVE), and it re-reads that list only when
    a device is added or removed. So: make the phone the default, add and remove a dummy
    sink so Firefox reads the list again, and put the old default back. Other sound that
    follows the default is on the phone for about 2 * hold seconds. Returns True if done."""
    before = default("sink")
    if not before or before == sink:
        return False
    set_default("sink", sink)
    try:
        mod = _out(["pactl", "load-module", "module-null-sink", f"sink_name={REFRESH_SINK}",
                    "sink_properties=device.description=devlist-refresh"]).strip()
        time.sleep(hold)
        if mod.isdigit():
            _out(["pactl", "unload-module", mod])
        time.sleep(hold)
    finally:
        set_default("sink", before)
    return True


def card_profile_off() -> str | None:
    """When the daemon plays through its own module-alsa sink, PulseAudio's card for the phone
    must stay "off" (both can't use the device). After a replug PulseAudio switches that card
    on again; switch it off. Only when our module sink exists (with PipeWire, or without
    auto_load, the card IS the phone's sound device and stays on). Returns what it did."""
    mods = _out(["pactl", "list", "short", "modules"])
    if not any("module-alsa-sink" in l and "CARD=CX300" in l for l in mods.splitlines()):
        return None
    card, active = None, None
    for line in _out(["pactl", "list", "cards"]).splitlines():
        t = line.strip()
        if t.startswith("Name:"):
            card = t[5:].strip() if _is_cx300(t) else None
        elif card and t.startswith("Active Profile:"):
            active = t.split(":", 1)[1].strip()
            break
    if card and active and active != "off":
        _out(["pactl", "set-card-profile", card, "off"])
        return f"{card}: {active} -> off"
    return None


def card_present() -> bool:
    """Does ALSA see the phone's sound card?"""
    try:
        return "CX300" in open("/proc/asound/cards").read()
    except OSError:
        return False


def reload() -> tuple[str | None, str | None]:
    """Remove the phone's module-alsa-sink/source and add them again (fixes a stuck or
    missing phone in the sound server). Returns (source, sink)."""
    for line in _out(["pactl", "list", "short", "modules"]).splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and "CARD=CX300" in parts[2] and parts[1].startswith("module-alsa-"):
            _out(["pactl", "unload-module", parts[0]])
    return ensure(True)


def set_mute(source: str | None, sink: str | None, mic_off: bool, speaker_off: bool | None) -> None:
    if source:
        _out(["pactl", "set-source-mute", source, "1" if mic_off else "0"])
    if sink and speaker_off is not None:
        _out(["pactl", "set-sink-mute", sink, "1" if speaker_off else "0"])
