"""Read-only look at the phone's feature reports, plus a language read-back check.

Nothing here writes to the unknown reports 0x03, 0x04 or 0x18. The only writes are the
normal heartbeat (report 0x17) with different languages, like lang_scan.py did.

  1. USB info from sysfs (firmware version, serial, ...)
  2. Every feature report read 3 times while idle: which values change by themselves?
  3. The same with the handset lifted: which values follow the phone's state?
  4. Language read-back: does the phone report the language it actually uses
     (e.g. English for Indonesian, which it doesn't support)? If so, a longer list of
     languages is checked automatically, without you having to look.

Run with the daemon stopped:  uv run --with . python tools/feature_read.py
Results go to notes/feature_read.txt.
"""
import time
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P
from cx300 import languages as L

LOG: list[str] = []

EXTRA = {  # languages not tried yet (Windows LCIDs)
    "af": 0x0436, "sq": 0x041C, "am": 0x045E, "hy": 0x042B, "az": 0x042C, "eu": 0x042D,
    "be": 0x0423, "bn": 0x0445, "bs": 0x141A, "sr-Cyrl": 0x0C1A, "nn": 0x0814, "is": 0x040F,
    "ga": 0x083C, "cy": 0x0452, "mk": 0x042F, "ka": 0x0437, "sw": 0x0441, "uz": 0x0443,
    "mn": 0x0450, "km": 0x0453, "lo": 0x0454, "ne": 0x0461, "si": 0x045B, "fa": 0x0429,
    "ur": 0x0420, "ta": 0x0449, "te": 0x044A, "mr": 0x044E, "gu": 0x0447, "kn": 0x044B,
    "ml": 0x044C, "pa": 0x0446, "fil": 0x0464, "zu": 0x0435, "xh": 0x0434, "lb": 0x046E,
    "mt": 0x043A, "fy": 0x0462, "gl": 0x0456, "nl-BE": 0x0813, "de-CH": 0x0807,
    "de-AT": 0x0C07, "fr-BE": 0x080C, "fr-CH": 0x100C, "es-MX": 0x080A, "en-AU": 0x0C09,
    "it-CH": 0x0810, "zh-SG": 0x1004, "zh-MO": 0x1404, "ky": 0x0440, "tt": 0x0444,
}
KNOWN_BAD = {"id": 0x0421, "vi": 0x042A, "ms": 0x043E}


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


def usb_info(phone: CX300) -> None:
    node = Path("/sys/class/hidraw") / Path(phone.path).name / "device"
    d = node.resolve()
    while d != d.parent and not (d / "idVendor").exists():
        d = d.parent
    for name in ("manufacturer", "product", "serial", "idVendor", "idProduct", "bcdDevice",
                 "version", "speed", "bMaxPower"):
        f = d / name
        if f.exists():
            log(f"  {name:12} {f.read_text().strip()}")


def read_all(phone: CX300) -> dict[int, bytes]:
    out = {}
    for rid in P.FEATURE_SIZES:
        try:
            out[rid] = phone.get_feature(rid)
        except Exception as e:  # noqa: BLE001
            out[rid] = f"error: {e}".encode()
    return out


def dump(rounds: list[dict[int, bytes]]) -> None:
    for rid in P.FEATURE_SIZES:
        values = [r[rid] for r in rounds]
        changed = len(set(values)) > 1
        log(f"  0x{rid:02X}{'  (VERANDERT)' if changed else ''}")
        for v in (values if changed else values[:1]):
            log(f"      {v.hex(' ')}")


def readback(phone: CX300, lcid: int) -> int:
    phone.set_feature(P.heartbeat(lcid))
    time.sleep(0.3)
    r = phone.get_feature(0x17)
    return r[0] | r[1] << 8


def main() -> None:
    with CX300() as phone:
        time.sleep(1)
        log("## 1. USB-info")
        usb_info(phone)

        log("\n## 2. Feature reports, 3x in rust")
        rounds = []
        for _ in range(3):
            rounds.append(read_all(phone))
            time.sleep(1)
        dump(rounds)

        input("\nPak de hoorn op en druk op Enter.")
        log("\n## 3. Feature reports met de hoorn eraf")
        dump([read_all(phone)])
        input("Leg de hoorn neer en druk op Enter.")

        log("\n## 4. Taal teruglezen (geschreven -> gelezen)")
        test = {"en": 0x0409, "nl": 0x0413, "ca": 0x0403, "kk": 0x043F, "sr-Latn": 0x081A,
                "zh-HK": 0x0C04, **KNOWN_BAD}
        normalizes = False
        for code, lcid in test.items():
            got = readback(phone, lcid)
            log(f"  {code:8} 0x{lcid:04X} -> 0x{got:04X}{'' if got == lcid else '  (ANDERS)'}")
            if code in KNOWN_BAD and got != lcid:
                normalizes = True
        if normalizes:
            log("\n## 4b. De telefoon meldt de taal die hij echt gebruikt: extra talen automatisch")
            for code, lcid in EXTRA.items():
                got = readback(phone, lcid)
                verdict = "ondersteund" if got == lcid else f"-> 0x{got:04X} ({L.code(got)})"
                log(f"  {code:8} 0x{lcid:04X}  {verdict}")
        else:
            log("  De telefoon geeft gewoon terug wat we schrijven: automatisch testen kan niet.")
        phone.set_feature(P.HEARTBEAT)

    Path("notes").mkdir(exist_ok=True)
    Path("notes/feature_read.txt").write_text("\n".join(LOG) + "\n")
    print("\nOpgeslagen in notes/feature_read.txt")


if __name__ == "__main__":
    main()
