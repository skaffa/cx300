"""Second round of tools/leftovers.py, with clearer steps. Also checks the new events
(key_X_long, volume, mic_open/mic_closed) through the library itself.

Run with the daemon stopped:  uv run --with . python tools/leftovers2.py
Prompts are in Dutch. Results go to notes/leftovers2.txt.
"""
import subprocess
import time
from pathlib import Path

from cx300 import CX300, audio

LOG: list[str] = []


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    >> {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def countdown(seconds: int, text: str = "Kijk nu") -> None:
    for n in range(seconds, 0, -1):
        print(f"\r    {text}... {n} ", end="", flush=True)
        time.sleep(1)
    print("\r" + " " * 40 + "\r", end="")


def events_for(phone: CX300, seconds: float) -> list[tuple[float, str, str]]:
    """[(time since start, event name, extra info)]"""
    start = time.monotonic()
    out = []
    while (left := start + seconds - time.monotonic()) > 0:
        for e in phone.read_events(timeout=left):
            extra = f"volume={e.volume:.2f}" if e.name == "volume" else (
                f"route={e.route}" if e.name in ("active_on", "speaker", "headset") else "")
            out.append((time.monotonic() - start, e.name, extra))
    return out


def show(events: list[tuple[float, str, str]]) -> None:
    if not events:
        log("      (geen events)")
    for t, name, extra in events:
        log(f"      {t:5.2f} s  {name} {extra}")


def main() -> None:
    print("Lees elke stap rustig. Typ je antwoord en druk op Enter. q = stoppen.\n")
    src, sink = audio.ensure(True)
    with CX300() as phone:
        time.sleep(1)
        try:
            # ---------- 1 ----------
            log("## 1. Luidspreker en headset tegelijk")
            print("    Leg de hoorn erop. Zet één vinger op de LUIDSPREKER-knop en één op de")
            print("    HEADSET-knop. Druk na Enter allebei op precies hetzelfde moment in.")
            input("    Klaar? Enter, en dan meteen drukken.")
            show(events_for(phone, 5))
            ask("Lukte het om ze echt tegelijk in te drukken? (j/n)")
            ask("Welk lampje brandt nu? (luidspreker / headset / beide / geen)")
            input("    Zet het weer uit (druk op het knopje dat brandt). Enter.")

            # ---------- 2 ----------
            log("\n## 2. Hoe lang moet je een toets vasthouden voor 'lang indrukken'?")
            input("    Druk na Enter op de 5 en HOUD HEM VAST tot je 'LOS' ziet. Enter.")
            evs = events_for(phone, 4)
            print("    LOS!")
            show(evs)
            t_short = next((t for t, n, _ in evs if n == "key_5"), None)
            t_long = next((t for t, n, _ in evs if n == "key_5_long"), None)
            if t_short is not None and t_long is not None:
                log(f"      -> lang indrukken na {t_long - t_short:.2f} s")

            # ---------- 3 ----------
            log("\n## 3. Volume-events")
            input("    Druk na Enter 1x op volume OMHOOG en daarna 1x OMLAAG. Enter.")
            show(events_for(phone, 5))

            # ---------- 4 ----------
            log("\n## 4. Meldt de telefoon zelf wanneer een app de microfoon opent?")
            if not src:
                log("      overgeslagen: CX300-microfoon niet gevonden")
            else:
                print("    Niets doen, dit gaat vanzelf (ongeveer 10 seconden).")
                time.sleep(1)
                rec = subprocess.Popen(["parec", f"--device={src}"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                log("    opname gestart:")
                show(events_for(phone, 3))
                rec.terminate()
                log("    opname gestopt:")
                show(events_for(phone, 6))

            # ---------- 5 ----------
            log("\n## 5. De drie onbekende LED-bits (report 0x16), één voor één")
            print("    Bij elke bit zet ik iets AAN, jij kijkt naar het SCHERM en ALLE LAMPJES,")
            print("    en vertelt of er iets anders is dan bij 'NORMAAL'.")
            phone.set_presence("off")
            phone.display("NORMAAL", "")
            time.sleep(1)
            ask("Staat er nu alleen 'NORMAAL' op het scherm, en zijn alle lampjes uit? (j/n)")
            for name, bit in [("bit 0", 0x01), ("bit 2", 0x04), ("bit 3", 0x08)]:
                log(f"  {name}")
                print(f"    Ik zet {name} AAN.")
                phone.write(bytes([0x16, 0x00, bit]))
                countdown(8)
                ask("Veranderde er iets aan het scherm of de lampjes? Wat precies? (Enter = niets)")
                print(f"    Ik zet {name} weer UIT.")
                phone.write(bytes([0x16, 0x00, 0x00]))
                phone.display("NORMAAL", "")
                countdown(5)
                ask("Is alles weer zoals bij 'NORMAAL'? (j/n)")

            # ---------- 6 ----------
            log("\n## 6. Scherm wissen: blijft het leeg?")
            for label, cmd in [("bit 1 (0x13 17)", bytes([0x13, 0x17])),
                               ("alles uit (0x13 00)", bytes([0x13, 0x00]))]:
                log(f"  {label}")
                phone.display("WIS-TEST", "regel twee")
                time.sleep(2)
                phone.write(cmd)
                countdown(3)
                ask("Is het scherm leeg? (j/n)")
                countdown(20, "Blijf kijken")
                ask("Nog steeds leeg, 20 seconden later? (j/n)")
                input("    Druk 1x volume omhoog en 1x omlaag, wacht tot het volumescherm weg is. Enter.")
                ask("Staat 'WIS-TEST' er nu weer? (j/n)")
                phone._layout = None            # force the layout to be sent again
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                phone.write(bytes([0x16, 0x00, 0x00]))
                phone.clear()
            except Exception:
                pass
    Path("notes").mkdir(exist_ok=True)
    Path("notes/leftovers2.txt").write_text("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/leftovers2.txt")


if __name__ == "__main__":
    main()
