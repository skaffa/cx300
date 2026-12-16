"""Confirm the findings from display_explore.py, using the library's own methods.

Run with the daemon stopped:  uv run --with . python tools/confirm_findings.py
Prompts are in Dutch. Results go to confirm_findings.txt.
"""
import time

from cx300 import CX300

LOG: list[str] = []


def log(s: str) -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def step(title: str) -> None:
    log(f"\n## {title}")


def main() -> None:
    print("Typ bij elke vraag wat je ziet (j/n of een korte beschrijving). q = stoppen.\n")
    with CX300() as phone:
        time.sleep(1)
        phone.display("Bevestigingstest", "")
        try:
            step("1. Rood hoorntje op de 1-toets")
            phone.set_message_led(True)
            time.sleep(0.5)
            ask("Brandt het rode hoorntje op de 1? (j/n)")
            phone.set_message_led(False)
            time.sleep(0.5)
            ask("En nu, is het uit? (j/n)")

            step("2. Mute-lampje aan/uit/auto")
            phone.set_mute_led(True)
            time.sleep(0.5)
            ask("Brandt het mute-lampje? (j/n)")
            phone.set_mute_led(False)
            time.sleep(0.5)
            ask("En nu, is het uit? (j/n)")
            phone.set_mute_led(None)
            time.sleep(0.5)
            ask("Auto: is het lampje nu uit? (j/n)")

            step("3. Mute-lampje geforceerd AAN + mute-knop")
            phone.set_mute_led(True)
            input("    Druk nu 1x op de MUTE-knop, en daarna op Enter.")
            ask("Brandt het mute-lampje nog? (j/n)")
            input("    Druk nog 1x op MUTE, en daarna op Enter.")
            ask("En nu? (aan/uit)")

            step("4. Mute-lampje geforceerd UIT + mute-knop")
            phone.set_mute_led(False)
            input("    Druk 1x op MUTE, en daarna op Enter.")
            ask("Brandt het mute-lampje? (j/n)")
            input("    Druk nog 1x op MUTE, en daarna op Enter.")
            ask("En nu? (aan/uit)")

            step("5. Mute-lampje op AUTO + mute-knop")
            phone.set_mute_led(None)
            input("    Druk 1x op MUTE, en daarna op Enter.")
            ask("Brandt het mute-lampje? (j/n)")
            input("    Druk nog 1x op MUTE, en daarna op Enter.")
            ask("En nu? (aan/uit)")
            phone.set_mute_led(None)

            step("6. Lampjes blijven aan als je een ander verandert")
            phone.set_presence("green")
            phone.set_message_led(True)
            phone.set_mute_led(True)
            time.sleep(0.5)
            ask("Brandt alles: ronde LED groen, rood hoorntje, mute? (j/n)")
            phone.set_presence("red")
            time.sleep(0.5)
            ask("Ronde LED nu rood. Branden hoorntje en mute nog? (j/n)")
            phone.set_message_led(False)
            time.sleep(0.5)
            ask("Hoorntje uit. Zijn ronde LED (rood) en mute nog aan? (j/n)")
            phone.set_mute_led(None)
            phone.set_presence("off")

            step("7. Schermmodus 0 tegenover 2")
            phone.write(bytes([0x13, 0x05]))   # mode 0
            for p in _lines(phone, "BOVEN modus 0", "ONDER modus 0"):
                phone.write(p)
            time.sleep(0.8)
            ask("Modus 0: zie je BOVEN en ONDER, of alleen BOVEN?")
            phone.display("BOVEN modus 2", "ONDER modus 2")
            time.sleep(0.8)
            ask("Modus 2 (normaal): zie je allebei? Ziet het er anders uit dan modus 0?")

            step("8. Scherm herstelt na een lege modus")
            phone.write(bytes([0x13, 0x45]))   # mode 8: blanks the screen
            time.sleep(1)
            ask("Is het scherm leeg? (j/n)")
            phone.write(bytes([0x13, 0x00]))
            phone.display("Terug?", "")
            time.sleep(1)
            ask("Staat er nu 'Terug?' op het scherm? (j/n)")
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                phone.set_message_led(False)
                phone.set_mute_led(None)
                phone.set_presence("off")
                phone.clear()
            except Exception:
                pass
    open("confirm_findings.txt", "w").write("\n".join(LOG) + "\n")
    print("\nOpgeslagen in confirm_findings.txt")


def _lines(phone: CX300, top: str, bottom: str) -> list[bytes]:
    from cx300.protocol import text_packets
    return text_packets(0, top) + text_packets(1, bottom)


if __name__ == "__main__":
    main()
