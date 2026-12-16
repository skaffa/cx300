"""Command line tool:  cx300 <command>

  cx300 display "Regel 1" ["Regel 2"]   tekst op het scherm
  cx300 clear                           scherm leeg
  cx300 led groen|rood|roodgeel|geel|uit   rond lampje
  cx300 monitor                         toon alle events (Ctrl+C om te stoppen)
  cx300 list                            gevonden apparaten
  cx300 install-udev                    print de udev-regel (toegang zonder sudo)
"""
from __future__ import annotations

import sys
import time

from .device import CX300, CX300Error, find_devices

UDEV_RULE = 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="095d", MODE="0660", TAG+="uaccess"'


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd, rest = args[0], args[1:]
    try:
        if cmd == "list":
            print("\n".join(find_devices()) or "Geen CX300 gevonden.")
        elif cmd == "install-udev":
            print("Voer uit:\n")
            print(f"echo '{UDEV_RULE}' | sudo tee /etc/udev/rules.d/99-polycom-cx300.rules")
            print("sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw")
        elif cmd == "display":
            with CX300() as p:
                p.display(rest[0] if rest else "", rest[1] if len(rest) > 1 else "")
                _hold(p, rest)
        elif cmd == "clear":
            with CX300() as p:
                p.clear()
        elif cmd == "led":
            with CX300() as p:
                p.set_presence(rest[0] if rest else "groen")
                _hold(p, rest)
        elif cmd == "monitor":
            with CX300() as p:
                print(f"Luistert op {p.path} (Ctrl+C om te stoppen)")
                try:
                    for ev in p.events():
                        print(f"{time.strftime('%H:%M:%S')}  {ev.name:<10} offhook={ev.offhook} "
                              f"muted={ev.muted} route={ev.route}  raw={ev.raw.hex(' ')}")
                except KeyboardInterrupt:
                    pass
        else:
            print(f"Onbekend commando {cmd!r}\n{__doc__}")
            sys.exit(2)
    except (CX300Error, ValueError) as e:
        print(f"Fout: {e}")
        sys.exit(1)


def _hold(p: CX300, rest: list[str]) -> None:
    """With --blijf, keep the heartbeat running so text/LED stay visible."""
    if "--blijf" in rest:
        print("Blijft zichtbaar zolang dit draait (Ctrl+C om te stoppen)")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
