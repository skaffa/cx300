"""Look for anything on the display beyond plain text, for filming.

Text fields are the only display command the phone has (there is no bitmap report), so
anything extra has to come through the text itself:

  1. Control characters U+0001-U+001F and U+007F-U+009F, one per page, between "A" and "B".
     Embedded fonts often keep icons there, and some controls may act as commands
     (new line, clear, blink, inverse...).
  2. Invisible/format characters (zero width, bidi marks, word joiner, BOM) and the
     Specials block (U+FFF9-U+FFFD), also between "A" and "B".
  3. Control Pictures U+2400-U+2426.
  4. The rest of the Private Use Area, sampled: 16 characters every 0x100 from U+E080 to
     U+F8FF (U+E000-E05E are Devanagari ligatures). The phone's own icons (handset,
     speaker, headset) must be stored somewhere.

Page timing like charset_film.py: "KLAAR?", countdown, 2 s blank, then a page every
PAGE_SECONDS, then "EINDE". The page list is saved to notes/display_extras.json.

  uv run --with . python tools/display_extras.py            pages 1 to the end
  uv run --with . python tools/display_extras.py --from 60  continue (2-minute recordings)
Run with the daemon stopped.
"""
import json
import sys
import time
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P

PAGE_SECONDS = 1.5


def build() -> list[tuple[str, str, str]]:
    """[(top, bottom, description)]"""
    pages = []
    controls = list(range(0x01, 0x20)) + list(range(0x7F, 0xA0))
    for cp in controls:
        pages.append((f"A{chr(cp)}B", f"U+{cp:04X}", f"control U+{cp:04X}"))
    fmt = [0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064,
           0x206A, 0x206B, 0x206C, 0x206D, 0x206E, 0x206F, 0xFEFF, 0xFFF9, 0xFFFA, 0xFFFB,
           0xFFFC, 0xFFFD]
    for cp in fmt:
        pages.append((f"A{chr(cp)}B", f"U+{cp:04X}", f"format U+{cp:04X}"))
    pics = [chr(cp) for cp in range(0x2400, 0x2427)]
    for i in range(0, len(pics), 20):
        chunk = pics[i:i + 20]
        pages.append((" ".join(chunk[:10]), " ".join(chunk[10:]),
                      f"control pictures U+{0x2400 + i:04X}-U+{0x2400 + i + len(chunk) - 1:04X}"))
    for start in range(0xE080, 0xF900, 0x100):
        chars = [chr(start + k) for k in range(16)]
        pages.append((" ".join(chars[:8]), " ".join(chars[8:]),
                      f"private use U+{start:04X}-U+{start + 15:04X}"))
    return pages


def write(phone: CX300, top: str, bottom: str) -> None:
    for p in P.text_packets(0, top) + P.text_packets(1, bottom):
        phone.write(p)


def main() -> None:
    first = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 1
    pages = build()
    Path("notes").mkdir(exist_ok=True)
    Path("notes/display_extras.json").write_text(json.dumps(
        [{"page": n, "top": [f"U+{ord(c):04X}" for c in t], "description": d}
         for n, (t, b, d) in enumerate(pages, 1)], indent=0))
    todo = list(enumerate(pages, 1))[first - 1:]
    print(f"Pagina {first} t/m {len(pages)}: ongeveer {(5 + len(todo) * PAGE_SECONDS) / 60:.1f} min.")
    if 5 + len(todo) * PAGE_SECONDS > 115:
        last_fit = first + int((115 - 5) / PAGE_SECONDS) - 1
        print(f"Te lang voor 2 minuten: stop na pagina {last_fit}, en draai daarna --from {last_fit}.")
    print("Telefoon stil en liggend, scherm groot in beeld. Start het filmen.")
    with CX300() as phone:
        phone.display("KLAAR?", "start met filmen")
        input("Aan het filmen? Druk op Enter.")
        for n in ("3", "2", "1"):
            phone.display(n, "")
            time.sleep(1)
        phone.clear()
        time.sleep(2)
        start = time.monotonic()
        try:
            for k, (n, (top, bottom, desc)) in enumerate(todo, 1):
                write(phone, f"{n:03d} {top}", bottom)
                print(f"\r  pagina {n}/{len(pages)}  {desc:40}", end="", flush=True)
                time.sleep(max(0.0, start + k * PAGE_SECONDS - time.monotonic()))
        except KeyboardInterrupt:
            pass
        phone.display("EINDE", "")
        time.sleep(2)
        phone.clear()
    print("\nKlaar. Stop het filmen en stuur de video.")


if __name__ == "__main__":
    main()
