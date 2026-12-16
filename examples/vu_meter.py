"""Live microphone level bar on the CX300 display (PipeWire or PulseAudio, via parec).

    uv run --with ./ python examples/vu_meter.py
"""
import array
import math
import subprocess

from cx300 import CX300, audio

WIDTH, FPS, RATE = 16, 15, 16000

src, _ = audio.ensure()
cmd = ["parec", "--format=s16le", f"--rate={RATE}", "--channels=1"] + ([f"--device={src}"] if src else [])
rec = subprocess.Popen(cmd, stdout=subprocess.PIPE)

with CX300() as phone:
    phone.display("", "microphone")
    last = None
    try:
        while True:
            a = array.array("h", rec.stdout.read(RATE // FPS * 2))
            rms = math.sqrt(sum(x * x for x in a) / max(1, len(a))) or 1
            level = min(1, max(0, (20 * math.log10(rms / 32768) + 60) / 60))
            bar = "#" * round(level * WIDTH)
            if bar != last:
                phone.set_line(0, bar.ljust(WIDTH))
                last = bar
    except KeyboardInterrupt:
        pass
    finally:
        rec.terminate()
        phone.clear()
