# cx300

Gebruik een **Polycom CX300 / CX300 R2** USB-telefoon op Linux: hoorn als microfoon/luidspreker,
alle toetsen als events, tekst op het schermpje en het ronde lampje. Pure Python, geen dependencies.

## Installeren

```bash
uv tool install ./cx300          # geeft de commando's `cx300` en `cx300d`
bash cx300/install.sh            # udev-regel + cx300d automatisch starten bij inloggen
```

Alleen de bibliotheek in je eigen project: `uv add ./cx300` (of `pip install ./cx300`).

## Commando's

```bash
cx300 list                         # gevonden telefoons
cx300 monitor                      # toon elke toets / hoorn / mute
cx300 display "Hallo" "wereld"     # tekst op het scherm  (--blijf = zichtbaar houden)
cx300 led groen                    # rond lampje: groen rood roodgeel geel uit
cx300d                             # de daemon (hoorn = dempen, toetsen = commando's)
```

Config van de daemon: `~/.config/cx300/config.toml` (wordt bij de eerste start aangemaakt).
Logboek: `journalctl --user -u cx300d -f`

## Bibliotheek

```python
from cx300 import CX300

with CX300() as phone:                 # opent het apparaat en start de heartbeat
    phone.display("Hallo", "wereld")
    phone.set_presence("groen")

    @phone.on("hook_up")
    def opgepakt(ev):
        print("hoorn op")

    @phone.on("key_5")
    def vijf(ev):
        phone.set_line(1, "je drukte 5")

    phone.run()                        # of:  for ev in phone.events(): ...
```

Events: `hook_up hook_down mute_on mute_off hold redial delete speaker headset key_0..key_9 key_star key_hash`.
Elk `Event` heeft `.name`, `.key`, `.offhook`, `.muted`, `.route` (`handset`/`speaker`/`headset`) en `.raw`.

Geluid (PulseAudio én PipeWire, via `pactl`):

```python
from cx300 import audio
src, sink = audio.ensure()                   # vindt de CX300, voegt hem zo nodig toe
audio.set_mute(src, sink, mic_off=True, speaker_off=False)
```

## Goed om te weten

- **Heartbeat:** de telefoon wil elke ~15 s een "software aanwezig"-bericht. Zonder dat
  verdwijnen tekst en lampjes en flitsen Speaker/Headset alleen. `CX300()` doet dit automatisch.
- **Volume en Redial-lampje** regelt de telefoon zelf; volume geeft geen events.
- **Rechten:** zonder udev-regel heb je `sudo` nodig. `cx300 install-udev` toont de regel.
- Protocol: zie `src/cx300/protocol.py`. Toetscodes gemeten op een echte CX300;
  scherm- en LED-commando's gebaseerd op werk van hobbyisten (gist van probonopd).
