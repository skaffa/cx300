"""Find out which languages the phone's own screens support.

The manuals say the CX300 supports the 38 languages of the Office Communicator 2007 R2 /
Lync 2010 language packs. This tries the Windows language id (LCID) of each candidate:
press volume and say whether the volume screen is still English.

Run with the daemon stopped:  uv run --with . python tools/lang_scan.py
Prompts are in Dutch. Results go to notes/lang_scan.txt.
"""
import threading
from pathlib import Path
import time

from cx300 import CX300
from cx300 import protocol as P

CANDIDATES = [
    ("ar", 0x0401, "Arabisch"), ("bg", 0x0402, "Bulgaars"), ("ca", 0x0403, "Catalaans"),
    ("zh-TW", 0x0404, "Chinees (Taiwan)"), ("cs", 0x0405, "Tsjechisch"), ("da", 0x0406, "Deens"),
    ("el", 0x0408, "Grieks"), ("es-trad", 0x040A, "Spaans (traditioneel)"),
    ("fi", 0x040B, "Fins"), ("he", 0x040D, "Hebreeuws"), ("hu", 0x040E, "Hongaars"),
    ("it", 0x0410, "Italiaans"), ("ja", 0x0411, "Japans"), ("ko", 0x0412, "Koreaans"),
    ("nb", 0x0414, "Noors"), ("pl", 0x0415, "Pools"), ("pt-BR", 0x0416, "Portugees (Brazilië)"),
    ("ro", 0x0418, "Roemeens"), ("ru", 0x0419, "Russisch"), ("hr", 0x041A, "Kroatisch"),
    ("sk", 0x041B, "Slowaaks"), ("sv", 0x041D, "Zweeds"), ("th", 0x041E, "Thais"),
    ("tr", 0x041F, "Turks"), ("id", 0x0421, "Indonesisch"), ("uk", 0x0422, "Oekraïens"),
    ("sl", 0x0424, "Sloveens"), ("et", 0x0425, "Estisch"), ("lv", 0x0426, "Lets"),
    ("lt", 0x0427, "Litouws"), ("vi", 0x042A, "Vietnamees"), ("hi", 0x0439, "Hindi"),
    ("ms", 0x043E, "Maleis"), ("kk", 0x043F, "Kazachs"), ("zh-CN", 0x0804, "Chinees (vereenvoudigd)"),
    ("en-GB", 0x0809, "Engels (VK)"), ("pt-PT", 0x0816, "Portugees (Portugal)"),
    ("sr-Latn", 0x081A, "Servisch (Latijns)"), ("zh-HK", 0x0C04, "Chinees (Hongkong)"),
    ("fr-CA", 0x0C0C, "Frans (Canada)"),
]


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


def main() -> None:
    print("Per taal: druk 1x op volume OMHOOG en 1x OMLAAG (dan blijft je volume gelijk)")
    print("en kijk naar de tekst op het volumescherm. Antwoord dan met:")
    print("   Enter = nog Engels    a = andere taal (typ gerust het woord erbij)")
    print("   v = vakjes/rare tekens    l = leeg scherm    q = stoppen\n")
    out = []
    with CX300(heartbeat=False) as phone:
        hb = Keepalive(phone)
        try:
            for i, (code, lcid, name) in enumerate(CANDIDATES, 1):
                hb.set(P.heartbeat(lcid))
                time.sleep(0.5)
                a = input(f"[{i}/{len(CANDIDATES)}] {name} (0x{lcid:04X}): ").strip()
                if a == "q":
                    break
                out.append(f"{code}\t0x{lcid:04X}\t{name}\t{a or 'Engels'}")
        except KeyboardInterrupt:
            pass
        finally:
            hb.set(P.HEARTBEAT)
            hb.stop()
    Path("notes").mkdir(exist_ok=True)
    open("notes/lang_scan.txt", "w").write("\n".join(out) + "\n")
    print("\nOpgeslagen in notes/lang_scan.txt")


if __name__ == "__main__":
    main()
