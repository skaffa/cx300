"""Walk through the presence LED codes 0x00-0x0F and write down what you see.

Run with the daemon stopped:  uv run --with . python tools/led_scan.py
Optional range:               ... led_scan.py 0x08 0x0F
Results go to notes/led_scan.txt.
"""
import sys
from pathlib import Path
from cx300 import CX300
from cx300.protocol import PRESENCE

NAMES = {}
for name, code in PRESENCE.items():
    NAMES.setdefault(code, name)


def main() -> None:
    start = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x00
    end = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x0F
    print("Kijk naar de ronde LED. Per code: typ wat je ziet en druk op Enter.")
    print("Bijvoorbeeld: 'links groen, rechts oranje' of 'verloop boven rood -> onder oranje'.")
    print("  Enter = uit      r = opnieuw tonen      b = vorige      q = stoppen\n")
    results = {}
    v = start
    with CX300() as phone:
        while start <= v <= end:
            phone.write(bytes([0x16, 0x00, 0x00]))
            phone.write(bytes([0x16, v, 0x00]))
            label = f"0x{v:02X} ({NAMES.get(v, '?')})"
            seen = input(f"{label}: ").strip()
            if seen == "q":
                break
            if seen == "r":
                continue
            if seen == "b":
                v = max(start, v - 1)
                continue
            results[v] = seen or "uit"
            v += 1
        phone.write(bytes([0x16, 0x00, 0x00]))
    lines = [f"0x{k:02X} ({NAMES.get(k, '?')}): {results[k]}" for k in sorted(results)]
    Path("notes").mkdir(exist_ok=True)
    open("notes/led_scan.txt", "w").write("\n".join(lines) + "\n")
    print("\nOpgeslagen in notes/led_scan.txt")


if __name__ == "__main__":
    main()
