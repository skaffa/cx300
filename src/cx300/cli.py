"""Command line tool:  cx300 <command>

  cx300 list                            connected phones
  cx300 monitor                         print every event (Ctrl+C to stop)
  cx300 display "Line 1" ["Line 2"]     text on the display
  cx300 clear                           clear the display
  cx300 led <color>|<0x00-0x0F>         presence LED (see README for colors)
  cx300 led-message on|off              red light on the '1' key
  cx300 mute on|off                     mute the phone (microphone + mute light)
  cx300 call on|off                     start/end a call: switches to the speakerphone
  cx300 install-udev                    print the udev rule (access without sudo)

Add --keep to `display` or the `led` commands to keep the heartbeat running so the text/LED stays visible.
"""
from __future__ import annotations

import sys
import time

from .device import CX300, CX300Error, find_devices

# Must sort before 73-seat-late.rules, otherwise TAG+="uaccess" has no effect.
UDEV_RULE = 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="095d", MODE="0660", TAG+="uaccess"'


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd = args[0]
    keep = "--keep" in args
    rest = [a for a in args[1:] if a != "--keep"]
    try:
        if cmd == "list":
            print("\n".join(find_devices()) or "No CX300 found.")
        elif cmd == "install-udev":
            print("Run:\n")
            print(f"echo '{UDEV_RULE}' | sudo tee /etc/udev/rules.d/70-polycom-cx300.rules")
            print("sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw")
        elif cmd == "display":
            with CX300() as p:
                p.display(rest[0] if rest else "", rest[1] if len(rest) > 1 else "")
                _keep(keep)
        elif cmd == "clear":
            with CX300() as p:
                p.clear()
        elif cmd == "led":
            with CX300() as p:
                c = rest[0] if rest else "green"
                p.set_presence(int(c, 0) if c[:1].isdigit() else c)
                _keep(keep)
        elif cmd in ("led-message", "mute", "call"):
            arg = (rest[0] if rest else "on").lower()
            with CX300() as p:
                if cmd == "led-message":
                    p.set_message_led(arg == "on")
                elif cmd == "call":
                    p.set_call(arg == "on")
                else:
                    p.set_mute(arg == "on")
                _keep(keep)
        elif cmd == "monitor":
            with CX300() as p:
                print(f"Listening on {p.path} (Ctrl+C to stop)")
                try:
                    for ev in p.events():
                        print(f"{time.strftime('%H:%M:%S')}  {ev.name:<10} active={ev.active} "
                              f"route={ev.route} muted={ev.muted}  raw={ev.raw.hex(' ')}")
                except KeyboardInterrupt:
                    pass
        else:
            print(f"Unknown command {cmd!r}\n{__doc__}")
            sys.exit(2)
    except (CX300Error, ValueError) as e:
        print(f"Error: {e}")
        sys.exit(1)


def _keep(keep: bool) -> None:
    """Keep the process (and its heartbeat) alive so the display/LED stays on."""
    if keep:
        print("Staying visible while this runs (Ctrl+C to stop)")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
