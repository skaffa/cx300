"""Fourth exploration: redo the parts of explore3 that were not reliable.

  0. Unmute the CX300 in the sound server first (the old daemon left it muted on stop).
  A. Four-corner layout (1) with only fields 1-4, then a repeat of layouts 3-7.
  B. Heartbeat status bytes, now with a reset between values: the "Please upgrade
     Office Communicator" screen stays until something redraws the display.
  C. Language of that upgrade screen.
  D. Report 0x02 with a test tone played to the CX300.
  E. The unknown bits of report 0x16 with the round LED OFF (explore3 had it green).

Run with the daemon stopped:  uv run --with . python tools/display_explore4.py
Prompts are in Dutch. Results go to notes/display_explore4.txt.
"""
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import threading
import time
import wave

from cx300 import CX300, audio
from cx300 import protocol as P

LOG: list[str] = []
DEVICES = {0x40: "hoorn", 0x50: "luidspreker", 0x60: "headset", 0x00: "geen"}


def log(s: str) -> None:
    print(s)
    LOG.append(s)


def ask(q: str) -> str:
    a = input(f"    {q} ").strip()
    if a == "q":
        raise KeyboardInterrupt
    LOG.append(f"    {q} -> {a or '-'}")
    return a


def wait(q: str) -> None:
    input(f"    {q} Druk daarna op Enter.")


class Keepalive:
    def __init__(self, phone: CX300):
        self.phone, self.report = phone, P.HEARTBEAT
        self._stop = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def set(self, report: bytes) -> None:
        self.report = report
        self.phone.set_feature(report)

    def _loop(self) -> None:
        while not self._stop.wait(5):
            try:
                self.phone.set_feature(self.report)
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()


def write_field(phone: CX300, field: int, text: str) -> None:
    packets = P.text_packets(0, text)
    packets[0] = bytes([0x14, field, 0x80])
    for p in packets:
        phone.write(p)


def layout(phone: CX300, n: int) -> None:
    phone.write(bytes([0x13, 0x00]))
    time.sleep(0.3)
    phone.write(bytes([0x13, 0x05 | (n << 3)]))


def raw_state(phone: CX300) -> str:
    r = phone.get_input_report()
    if not r:
        return "onbekend"
    return f"{DEVICES.get(r[4], hex(r[4]))}, byte3=0x{r[3]:02X} (raw {r.hex(' ')})"


def make_tone() -> str:
    path = tempfile.mktemp(suffix=".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 660 * i / 48000)))
                               for i in range(48000 * 3)))
    return path


def sh(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"error: {e}"


def system_audio() -> str:
    return (f"standaarduitgang={sh('pactl', 'get-default-sink') or '?'}, "
            f"{sh('pactl', 'get-sink-mute', '@DEFAULT_SINK@') or 'Mute: ?'}")


def reset_screen(phone: CX300, hb: Keepalive) -> None:
    hb.set(P.HEARTBEAT)
    time.sleep(1)
    phone.display("RESET", "")
    time.sleep(1)
    a = ask("Staat er 'RESET' op het scherm? (j/n)")
    if a.lower().startswith("n"):
        wait("Druk 1x op volume omlaag en 1x omhoog en wacht tot het volumescherm weg is.")
        phone.display("RESET", "")


def main() -> None:
    print("Typ kort wat je ziet, of Enter als er niets is/verandert. q = stoppen.\n")
    src, sink = audio.ensure(True)
    audio.set_mute(src, sink, False, False)
    log(f"## 0. Geluid: CX300-uitgang {sink or 'NIET GEVONDEN'} en -ingang {src or 'NIET GEVONDEN'} unmuted")
    tone = make_tone()

    log(f"\n## 0b. Systeemgeluid: {system_audio()}")
    if "yes" in sh("pactl", "get-sink-mute", "@DEFAULT_SINK@"):
        sh("pactl", "set-sink-mute", "@DEFAULT_SINK@", "0")
        log(f"  stond op mute, nu: {system_audio()}")
    subprocess.run(["paplay", tone], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if ask("Hoorde je net een piep van 3 seconden uit je NORMALE speakers/koptelefoon? (j/n)").lower().startswith("n"):
        log("  Geen geluid op de standaarduitgang: test D is dan niet betrouwbaar.")

    with CX300(heartbeat=False) as phone:
        hb = Keepalive(phone)
        hb.set(P.HEARTBEAT)
        time.sleep(1)
        try:
            # ---------- A ----------
            log("\n## A1. Vier hoeken: alleen velden 1-4")
            wait("Leg de hoorn erop, luidspreker en headset uit.")
            layout(phone, 1)
            for f in range(1, 5):
                write_field(phone, f, f"F{f}")
            time.sleep(3)
            ask("Na 3 seconden: welke labels zie je, en in welke hoek?")
            for f in range(5, 11):
                write_field(phone, f, f"F{f}")
            time.sleep(2)
            ask("Nu zijn ook velden 5-10 beschreven. Staan de hoeken er nog?")

            log("\n## A2. Herhaling layouts 3-7 (alle velden, labels [1]..[10])")
            for n in range(3, 8):
                layout(phone, n)
                for f in range(1, 11):
                    write_field(phone, f, f"[{f}]")
                time.sleep(1.5)
                log(f"  layout {n}")
                ask("Welke labels zie je, en waar?")

            # ---------- B ----------
            log("\n## B. Heartbeat-status, met reset tussen elke waarde")
            for b3, b4 in [(0x00, 0x00), (0x01, 0x00), (0x01, 0x01), (0x01, 0x03),
                           (0x02, 0x00), (0x02, 0x02), (0x00, 0x02), (0xFF, 0xFF)]:
                reset_screen(phone, hb)
                hb.set(bytes([0x17, 0x09, 0x04, b3, b4]))
                time.sleep(3)
                log(f"  status {b3:02X} {b4:02X}")
                ask("Wat staat er nu? (RESET, upgrade-bericht, iets anders: letterlijk overtypen)")

            # ---------- C ----------
            log("\n## C. Taal van het upgrade-bericht (status 00 00)")
            for lcid, name in [(0x0413, "Nederlands"), (0x0407, "Duits"),
                               (0x040C, "Frans"), (0x0C0A, "Spaans")]:
                reset_screen(phone, hb)
                hb.set(bytes([0x17, lcid & 0xFF, lcid >> 8, 0x00, 0x00]))
                time.sleep(3)
                log(f"  taal 0x{lcid:04X} ({name})")
                ask(f"Wat staat er? Is het {name}?")
            reset_screen(phone, hb)

            # ---------- D ----------
            log("\n## D. Report 0x02 + testtoon naar de CX300")
            log(f"  {system_audio()}; CX300-uitgang: {sh('pactl', 'get-sink-mute', sink) if sink else '-'}")
            if not sink:
                log("  overgeslagen: CX300-uitgang niet gevonden")
            else:
                wait("Hoorn erop, luidspreker en headset uit.")
                for label, setup in [("niets actief", None), ("na 02 01", 0x01), ("na 02 00", 0x00)]:
                    if setup is not None:
                        phone.write(bytes([0x02, setup]))
                        time.sleep(1)
                    player = subprocess.Popen(["paplay", f"--device={sink}", tone],
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    time.sleep(1)
                    log(f"  {label}: {raw_state(phone)}")
                    player.wait()
                    ask("Hoorde je een piep van 3 seconden? Waaruit? (luidspreker / niets)")
                phone.write(bytes([0x02, 0x01]))
                time.sleep(1)
                wait("De luidspreker staat nu aan via de computer. Pak de hoorn op.")
                player = subprocess.Popen(["paplay", f"--device={sink}", tone],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(1)
                log(f"  02 01 + hoorn eraf: {raw_state(phone)}")
                player.wait()
                ask("Hoorde je de piep? Uit de hoorn of de luidspreker?")
                phone.write(bytes([0x02, 0x00]))
                wait("Leg de hoorn neer.")

            # ---------- E ----------
            log("\n## E. Onbekende bits van report 0x16, ronde LED UIT")
            for state in ("hoorn erop", "hoorn eraf"):
                wait(f"Zorg voor: {state}.")
                for name, bit in [("bit 0", 0x01), ("bit 2", 0x04), ("bit 3", 0x08)]:
                    phone.write(bytes([0x16, 0x00, 0x00]))
                    time.sleep(0.4)
                    phone.write(bytes([0x16, 0x00, bit]))
                    time.sleep(1.5)
                    log(f"  {name} (0x{bit:02X}), {state}")
                    ask("Verandert er iets? (icoon, tekst, lampje, geluid)")
                phone.write(bytes([0x16, 0x00, 0x00]))
            wait("Leg de hoorn neer.")
        except KeyboardInterrupt:
            log("\n(gestopt)")
        finally:
            try:
                hb.set(P.HEARTBEAT)
                phone.write(bytes([0x02, 0x00]))
                phone.write(bytes([0x16, 0x00, 0x00]))
                phone.write(bytes([0x13, 0x00]))
            except Exception:
                pass
            hb.stop()
    Path("notes").mkdir(exist_ok=True)
    open("notes/display_explore4.txt", "w").write("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/display_explore4.txt")


if __name__ == "__main__":
    main()
