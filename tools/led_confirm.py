"""Walk through every presence LED code (0x00-0x0F) once more to confirm the colours.

Run with the daemon stopped:  uv run --with . python tools/led_confirm.py
Prompts are in Dutch. Results go to notes/led_confirm.txt.
"""
from cx300 import CX300
from cx300 import protocol as P

GUESS = {
    0x00: "uit", 0x01: "groen / groen", 0x02: "groen / groen", 0x03: "rood / rood",
    0x04: "oranje / rood", 0x05: "oranje / oranje", 0x06: "rood / rood", 0x07: "uit",
    0x08: "groen / oranje", 0x09: "uit", 0x0A: "gradient rood -> oranje",
    0x0B: "gradient groen / geel", 0x0C: "rood / groen", 0x0D: "gradient met groen",
    0x0E: "gradient geel / oranje", 0x0F: "fellere gradient geel / oranje",
}
FLAT = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0C}


def ask(q: str) -> str:
    return input(q).strip()


def main() -> None:
    print("Kijk bij elke code naar de ronde LED. 'q' = stoppen.\n")
    out = []
    with CX300() as phone:
        for v in range(0x10):
            phone.write(bytes([0x16, 0x00, 0x00]))
            phone.write(bytes([0x16, v, 0x00]))
            names = [n for n, c in P.PRESENCE.items() if c == v]
            print(f"--- 0x{v:02X}  {', '.join(names) or '(geen naam)'}")
            print(f"    Verwacht: {GUESS[v]}")
            if v in FLAT:
                a = ask("    Klopt dit? Enter = ja, anders typ wat je ziet: ")
                if a == "q":
                    break
                out.append(f"0x{v:02X}: {a or 'OK: ' + GUESS[v]}")
                continue
            top = ask("    Kleur BOVEN: ")
            if top == "q":
                break
            bottom = ask("    Kleur ONDER: ")
            left = ask("    Is links anders dan rechts? (Enter = nee, anders beschrijf): ")
            blink = ask("    Knippert of pulseert het? (Enter = nee, anders beschrijf): ")
            out.append(f"0x{v:02X}: boven={top or '-'} onder={bottom or '-'} "
                       f"links/rechts={left or 'gelijk'} knipper={blink or 'nee'}")
        phone.write(bytes([0x16, 0x00, 0x00]))
    Path("notes").mkdir(exist_ok=True)
    open("notes/led_confirm.txt", "w").write("\n".join(out) + "\n")
    print("\nOpgeslagen in notes/led_confirm.txt")


if __name__ == "__main__":
    main()
