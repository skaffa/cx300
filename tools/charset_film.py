"""Show every character of the interesting Unicode blocks on the display, page by page,
for filming. The video is then checked frame by frame for boxes (missing characters).

Timing: "KLAAR?" while you start filming, then 2 s blank (sync), then one page every
PAGE_SECONDS, then "EINDE". Each page: top line = page number + 10 characters,
bottom line = 12 characters, all separated by spaces. The page list is saved to
notes/charset_film.json, so a frame can be matched to its characters.

Run with the daemon stopped:  uv run --with . python tools/charset_film.py
Only part of it (e.g. when the recording app stops after 2 minutes):  ... charset_film.py --from 76
"""
import sys
import json
import time
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P

PAGE_SECONDS = 1.5
BLOCKS = [
    ("Latin Extended-A/B", 0x0100, 0x024F),
    ("IPA, modifier letters", 0x0250, 0x02FF),
    ("Greek", 0x0370, 0x03FF),
    ("Cyrillic + supplement", 0x0400, 0x052F),
    ("Latin Extended Additional (Vietnamese)", 0x1E00, 0x1EFF),
    ("General punctuation", 0x2010, 0x205E),
    ("Superscripts/subscripts", 0x2070, 0x209C),
    ("Currency", 0x20A0, 0x20C0),
    ("Letterlike, number forms", 0x2100, 0x218B),
    ("Arrows", 0x2190, 0x21FF),
    ("Math operators", 0x2200, 0x22FF),
    ("Enclosed alphanumerics", 0x2460, 0x24FF),
    ("Box drawing, blocks, shapes", 0x2500, 0x25FF),
    ("Misc symbols", 0x2600, 0x26FF),
    ("CJK symbols", 0x3000, 0x303F),
    ("Private Use (Devanagari glyphs?)", 0xE000, 0xE07F),
]
TOP, BOTTOM = 10, 12


def pages() -> list[list[int]]:
    cps = [cp for _, a, b in BLOCKS for cp in range(a, b + 1)]
    per = TOP + BOTTOM
    return [cps[i:i + per] for i in range(0, len(cps), per)]


def write(phone: CX300, top: str, bottom: str) -> None:
    for p in P.text_packets(0, top) + P.text_packets(1, bottom):
        phone.write(p)


def main() -> None:
    first = int(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 1
    pg = pages()
    Path("notes").mkdir(exist_ok=True)
    Path("notes/charset_film.json").write_text(json.dumps(
        {"page_seconds": PAGE_SECONDS, "top": TOP, "bottom": BOTTOM,
         "pages": [[f"U+{cp:04X}" for cp in p] for p in pg]}, indent=0))
    todo = list(enumerate(pg, 1))[first - 1:]
    total = 5 + len(todo) * PAGE_SECONDS
    print(f"Pagina {first} t/m {len(pg)}: de film duurt ongeveer {total / 60:.1f} minuten.")
    print("Zet je telefoon stil (tegen iets aan), liggend, met het scherm van de CX300 zo groot")
    print("mogelijk in beeld en scherpgesteld. Start het filmen.")
    with CX300() as phone:
        phone.display("KLAAR?", "start met filmen")
        input("Aan het filmen? Druk op Enter.")
        phone.display("3", "")
        time.sleep(1)
        phone.display("2", "")
        time.sleep(1)
        phone.display("1", "")
        time.sleep(1)
        phone.clear()
        time.sleep(2)                       # blank: sync point for the video
        start = time.monotonic()
        for k, (n, p) in enumerate(todo, 1):
            chars = [chr(cp) for cp in p]
            write(phone, f"{n:03d} " + " ".join(chars[:TOP]), " ".join(chars[TOP:]))
            print(f"\r  pagina {n}/{len(pg)}", end="", flush=True)
            time.sleep(max(0.0, start + k * PAGE_SECONDS - time.monotonic()))
        phone.display("EINDE", "")
        time.sleep(2)
    print("\nKlaar. Stop het filmen en stuur de video (en notes/charset_film.json).")


if __name__ == "__main__":
    main()
