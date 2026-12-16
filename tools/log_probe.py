"""Find out what the event codes in the phone's log (feature report 0x03) mean.

Only reads report 0x03 and sends normal commands (display, LEDs, mute, call, heartbeat).
After each action it checks which new log entries appeared.

Seen so far: 0x48 every ~0.5 s during start-up, 0x34/0x35 at 2.8 s, 0x36 at 21 s,
0x32/0x33 later (during the heartbeat/language tests). Lifting the handset added nothing.

Run with the daemon stopped:  uv run --with . python tools/log_probe.py
Prompts are in Dutch. Results go to log_probe.txt.
"""
import threading
import time
from pathlib import Path

from cx300 import CX300
from cx300 import protocol as P

LOG: list[str] = []


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


class Keepalive:
    def __init__(self, phone: CX300):
        self.phone, self.report, self.paused = phone, P.HEARTBEAT, False
        self._stop = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def set(self, report: bytes) -> None:
        self.report = report
        self.phone.set_feature(report)

    def _loop(self) -> None:
        while not self._stop.wait(5):
            if not self.paused:
                try:
                    self.phone.set_feature(self.report)
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop.set()


class LogWatch:
    def __init__(self, phone: CX300):
        self.phone = phone
        self.last = P.parse_log_page(phone.get_feature(0x03))[1]

    def new_entries(self) -> list[P.LogEntry]:
        """Page through the log until all entries newer than the last check are found."""
        found: dict[int, P.LogEntry] = {}
        newest = self.last
        for _ in range(16):
            _, newest, entries = P.parse_log_page(self.phone.get_feature(0x03))
            for e in entries:
                if e.index > self.last:
                    found[e.index] = e
            if len(found) >= newest - self.last:
                break
        self.last = newest
        return sorted(found.values(), key=lambda e: e.index)


def check(watch: LogWatch, action: str) -> None:
    time.sleep(1)
    new = watch.new_entries()
    codes = ", ".join(f"0x{e.code:02X}" for e in new) or "niets"
    log(f"  {action:42} -> {codes}")


def main() -> None:
    with CX300(heartbeat=False) as phone:
        hb = Keepalive(phone)
        hb.set(P.HEARTBEAT)
        time.sleep(1)

        log("## Volledig logboek nu (nieuwste eerst)")
        for e in phone.read_log():
            log(f"  #{e.index:3}  code 0x{e.code:02X}  op {e.time_ms / 1000:9.1f} s")

        watch = LogWatch(phone)
        log("\n## Automatische acties")
        time.sleep(3)
        check(watch, "niets (3 s wachten)")
        phone.display("log test", "")
        check(watch, "tekst op het scherm")
        phone.set_presence("green")
        check(watch, "ronde LED groen")
        phone.set_presence("off")
        phone.set_mute(True)
        check(watch, "mute aan (via computer)")
        phone.set_mute(False)
        check(watch, "mute uit (via computer)")
        phone.set_call(True)
        check(watch, "gesprek aan (speakerphone)")
        phone.set_call(False)
        check(watch, "gesprek uit")
        hb.set(P.heartbeat("nl"))
        check(watch, "taal naar nl")
        hb.set(P.HEARTBEAT)
        check(watch, "taal terug naar en")
        hb.set(bytes([0x17, 0x09, 0x04, 0x00, 0x00]))
        check(watch, "heartbeat-status 00 00 (upgrade-scherm)")
        hb.set(P.HEARTBEAT)
        check(watch, "heartbeat-status terug naar 01 02")

        log("\n## Heartbeat 75 s stoppen (de telefoon denkt dat de software weg is)")
        print("  Even wachten...")
        hb.paused = True
        time.sleep(75)
        check(watch, "75 s zonder heartbeat")
        hb.paused = False
        hb.set(P.HEARTBEAT)
        time.sleep(2)
        check(watch, "heartbeat weer aan")

        log("\n## Acties van jou")
        for action in ["Pak de hoorn op en leg hem weer neer",
                       "Druk 1x op volume omhoog en 1x omlaag",
                       "Druk op de luidsprekerknop, en nog een keer",
                       "Druk op de 5",
                       "Druk op mute, en nog een keer"]:
            input(f"  {action}, en druk daarna op Enter.")
            check(watch, action)
        hb.stop()

    Path("log_probe.txt").write_text("\n".join(LOG) + "\n")
    print("\nOpgeslagen in log_probe.txt")


if __name__ == "__main__":
    main()
