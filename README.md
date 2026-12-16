# cx300

Use a **Polycom CX300 / CX300 R2** USB desk phone on Linux: the handset as microphone and
speaker, every key as an event, text on the display and control of the round presence LED.
Pure Python, no dependencies.

The CX300 was made for Microsoft Lync / Skype for Business and is now cheap second-hand.
It shows up as a normal USB sound card plus a HID device, so it works on any Linux distro
with PulseAudio or PipeWire.

## Install

```bash
git clone https://github.com/skaffa/cx300
bash cx300/install.sh      # installs `cx300` + `cx300d`, udev rule, autostart service
```

Requires [uv](https://docs.astral.sh/uv/). To use only the library in your own project:
`uv add ./cx300` (or `pip install ./cx300`).

## Command line

```bash
cx300 list                         # connected phones
cx300 monitor                      # print every key / hook / mute event
cx300 display "Hello" "world"      # text on the display (add --keep to keep it visible)
cx300 led green                    # presence LED: green red red_yellow yellow off
cx300 install-udev                 # print the udev rule for access without sudo
cx300d                             # daemon: handset mutes/unmutes audio, keys run commands
```

Daemon config: `~/.config/cx300/config.toml` (created on first start).
Logs: `journalctl --user -u cx300d -f`

## Library

```python
from cx300 import CX300

with CX300() as phone:                 # opens the device and starts the heartbeat
    phone.display("Hello", "world")
    phone.set_presence("green")

    @phone.on("hook_up")
    def picked_up(ev):
        print("handset lifted")

    @phone.on("key_5")
    def five(ev):
        phone.set_line(1, "you pressed 5")

    phone.run()                        # or:  for ev in phone.events(): ...
```

Every `Event` has `.name`, `.key`, `.offhook`, `.muted`, `.route` (`handset` / `speaker` / `headset`) and `.raw`.
Use `"*"` with `phone.on()` to receive every event.

## Events

| Event | Trigger | Notes |
|---|---|---|
| `hook_up` | Handset lifted from the cradle | `.offhook` becomes `True`, `.route` is `handset` |
| `hook_down` | Handset placed back on the cradle | `.offhook` becomes `False` |
| `mute_on` | Mute key pressed, mute LED turns orange | The phone mutes itself; `.muted` becomes `True` |
| `mute_off` | Mute key pressed again, LED off | `.muted` becomes `False` |
| `hold` | Hold key (handset with pause bars, top middle) | |
| `redial` | Redial key (keypad with arrow, top left) | |
| `delete` | Delete key (arrow with ×, top right) | |
| `speaker` | Speaker key (loudspeaker icon) | With the heartbeat on, the phone toggles its LED and switches to speakerphone; `.route` becomes `speaker` |
| `headset` | Headset key (headset icon) | Same as `speaker`, for a headset on the headset jack; `.route` becomes `headset` |
| `key_1` … `key_9`, `key_0` | Number keys | `.key` is `"0"`–`"9"` |
| `key_star` | `*` key | `.key` is `"star"` |
| `key_hash` | `#` key | `.key` is `"hash"` |

Key events fire on press, not on release. Not available as events: the **volume rocker**
(the phone changes its own volume) and the **round presence light** (an LED, not a button).

The full list is also available in code as `cx300.ALL_EVENTS`.

Audio (PulseAudio and PipeWire, via `pactl`):

```python
from cx300 import audio

src, sink = audio.ensure()             # finds the CX300, adds it if the sound server didn't
audio.set_mute(src, sink, mic_off=True, speaker_off=False)
```

## Good to know

- **Heartbeat:** the phone expects a "software present" message every ~15 s. Without it,
  text and LEDs disappear and Speaker/Headset only blink. `CX300()` sends it automatically.
- **Volume and Redial LED** are handled by the phone itself; the volume rocker sends no events.
- **Permissions:** without the udev rule you need `sudo`. `cx300 install-udev` prints the rule.
- **PulseAudio not picking up the phone:** some setups don't hot-plug USB audio. `audio.ensure()`
  (and the daemon) then load it with `module-alsa-sink` / `module-alsa-source`.
- **Protocol:** see `src/cx300/protocol.py`. Key codes were measured on a real CX300 R2;
  display and LED commands are based on earlier community reverse engineering
  (a GitHub gist by probonopd).

## License

MIT
