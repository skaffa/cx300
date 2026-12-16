"""Try every value of the presence LED report (0x16 <value> 0x00) and record what you see.

Run with the daemon stopped:  uv run --with . python tools/led_scan.py
Results go to led_scan.txt.
"""
import sys
from cx300 import CX300

def main() -> None:
    start = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x1F
    print("Look at the round LED (and the speaker LED). Type what you see, Enter = same as off.")
    print("Type q to stop.\n")
    out = []
    with CX300() as phone:
        for v in range(start, end + 1):
            phone.write(bytes([0x16, 0x00, 0x00]))
            phone.write(bytes([0x16, v, 0x00]))
            seen = input(f"0x{v:02X}: ").strip()
            if seen == "q":
                break
            out.append(f"0x{v:02X}: {seen or '-'}")
        phone.write(bytes([0x16, 0x00, 0x00]))
    open("led_scan.txt", "w").write("\n".join(out) + "\n")
    print("\nSaved to led_scan.txt")

if __name__ == "__main__":
    main()
