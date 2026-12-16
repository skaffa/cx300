"""Find and mute the CX300 in PulseAudio / PipeWire (pactl works on both)."""
from __future__ import annotations

import subprocess


def _out(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except Exception:  # noqa: BLE001
        return ""


def find(kind: str) -> str | None:
    """kind = 'sources' or 'sinks'. Returns the pactl name of the CX300, or None."""
    for line in _out(["pactl", "list", "short", kind]).splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or parts[1].endswith(".monitor"):
            continue
        if any(k in parts[1].lower() for k in ("cx300", "polycom")):
            return parts[1]
    return None


def ensure(auto_load: bool = True) -> tuple[str | None, str | None]:
    """Return (source, sink). If missing and auto_load, add them via module-alsa-*
    (needed on PulseAudio setups that don't hot-plug USB audio)."""
    src, sink = find("sources"), find("sinks")
    if auto_load and not sink:
        _out(["pactl", "load-module", "module-alsa-sink",
              "device=plughw:CARD=CX300", "sink_name=cx300_uit"])
        sink = find("sinks")
    if auto_load and not src:
        _out(["pactl", "load-module", "module-alsa-source",
              "device=plughw:CARD=CX300", "source_name=cx300_in"])
        src = find("sources")
    return src, sink


def set_mute(source: str | None, sink: str | None, mic_off: bool, speaker_off: bool | None) -> None:
    if source:
        _out(["pactl", "set-source-mute", source, "1" if mic_off else "0"])
    if sink and speaker_off is not None:
        _out(["pactl", "set-sink-mute", sink, "1" if speaker_off else "0"])
