"""Command line tool:  cx300 <command>

  cx300 list                            connected phones
  cx300 monitor                         print every event (Ctrl+C to stop)
  cx300 display "Line 1" ["Line 2"]     text on the display
  cx300 clear                           clear the display
  cx300 led <color>|<0x00-0x0F>         presence LED (see README for colors)
  cx300 led-message on|off              red light on the '1' key
  cx300 mute on|off                     mute the phone (microphone + mute light)
  cx300 call on|off                     start/end a call: switches to the speakerphone
  cx300 info                            firmware, serial, uptime, language
  cx300 log                             the phone's internal event log (slow: ~1 s per 6 entries)
  cx300 charset [--wait] [seconds]      show every character the display can draw
  cx300 panel                           open the control panel in your browser (needs cx300d)
  cx300 app [--hidden]                  the panel in its own window, with a tray icon
  cx300 language [code|LCID]            show or set the language of the phone's own screens
  cx300 language --scan [codes...]      measure which languages the phone has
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
            from . import charset
            top, bottom = (rest[0] if rest else ""), (rest[1] if len(rest) > 1 else "")
            boxes = charset.missing(top + bottom)
            if boxes:
                print(f"Note: the phone shows these as a box: {' '.join(boxes)}", file=sys.stderr)
            with CX300() as p:
                p.display(top, bottom)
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
        elif cmd == "info":
            with CX300() as p:
                i = p.info()
                up = int(i["uptime"])
                print(f"device    {i['path']}  ({i['product']}, serial {i['serial']})")
                print(f"firmware  {i['firmware']}")
                print(f"spec      vendor 0x{i['spec_vendor']:04X}, version {i['spec_version']}")
                print(f"display   {i['display_rows']} rows, {i['display_columns']} columns, "
                      f"fields {i['display_fields']}")
                print(f"id        {i['id']}  (report 0x04)")
                print(f"uptime    {up // 3600}h {up % 3600 // 60}m {up % 60}s")
                print(f"language  {i['language']}")
                print(f"state     active={p.active} device={p.route or 'none'} muted={p.muted}")
        elif cmd == "app":
            try:
                from .app import main as app_main
            except ImportError:
                print("The app needs PySide6 with the web engine. Install cx300 with the app extra:\n"
                      "  uv tool install --force \"/path/to/cx300[app]\"   (install.sh does this)\n"
                      "Opening the panel in your browser instead.")
                return main(["panel"])
            return app_main(rest)
        elif cmd == "panel":
            import json as _json
            import subprocess as _sp
            import urllib.request
            from .panel import TOKEN_FILE
            try:
                port, token = TOKEN_FILE.read_text().split()
            except (OSError, ValueError):
                print("The control panel runs inside the daemon. Start it with:\n"
                      "  systemctl --user start cx300d")
                return 1
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/state",
                                         headers={"X-CX300-Token": token})
            try:
                _json.load(urllib.request.urlopen(req, timeout=3))
            except Exception:  # noqa: BLE001
                print("cx300d doesn't answer. Start it with:  systemctl --user start cx300d\n"
                      "(and check that [panel] enabled = true in ~/.config/cx300/config.toml)")
                return 1
            url = f"http://127.0.0.1:{port}/#{token}"
            print(f"Control panel: {url}")
            try:
                _sp.Popen(["xdg-open", url], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
            except OSError:
                print("Open the address above in your browser.")
        elif cmd == "charset":
            from . import charset
            wait = "--wait" in rest
            nums = [r for r in rest if r.replace(".", "", 1).isdigit()]
            secs = float(nums[0]) if nums else 2.0
            pg = charset.pages(charset.drawable())
            print(f"{len(pg)} pages. " + ("Enter = next page, Ctrl+C = stop."
                                          if wait else f"{secs:g} s per page, Ctrl+C = stop."))
            with CX300() as p:
                try:
                    for n, (top, bottom) in enumerate(pg, 1):
                        p.display(top, bottom)
                        print(f"[{n}/{len(pg)}] {top}\n        {bottom}")
                        if wait:
                            input()
                        else:
                            time.sleep(secs)
                except KeyboardInterrupt:
                    pass
                p.clear()
        elif cmd == "log":
            with CX300() as p:
                up = p.uptime()
                print(f"phone on for {up / 3600:.1f} h; reading the log, ~1 s per 6 entries...")
                for e in p.read_log():
                    ago = up - e.time_ms / 1000
                    print(f"#{e.index:4}  {e.time_ms / 1000:10.3f} s after power-on "
                          f"({ago / 60:6.1f} min ago)  0x{e.code:02X}  {e.text}")
        elif cmd == "language":
            from . import protocol as P
            with CX300() as p:
                if not rest:
                    print(p.get_language())
                elif rest[0] == "--scan":
                    import json
                    from . import languages as L
                    codes = rest[1:] or None
                    print(f"Trying {len(codes or L.LCIDS)} languages...")
                    result = p.scan_languages(codes)
                    supported = sorted(c for c, u in result.items() if u == c)
                    mapped = {c: u for c, u in result.items() if u != c}
                    print(f"Supported ({len(supported)}): {' '.join(supported)}")
                    print(f"Replaced ({len(mapped)}):")
                    for c, u in sorted(mapped.items(), key=lambda x: (str(x[1]), x[0])):
                        print(f"  {c:10} -> {u}")
                    with open("cx300_languages.json", "w") as f:
                        json.dump(result, f, indent=1)
                    print("Saved to cx300_languages.json")
                else:
                    lang = int(rest[0], 0) if rest[0][:1].isdigit() else rest[0]
                    print(f"phone uses: {p.set_language(lang)}")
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
