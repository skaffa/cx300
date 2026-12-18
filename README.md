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
bash cx300/install.sh
```

`install.sh` works on Debian/Ubuntu/Mint, Fedora, Arch/CachyOS/Manjaro and openSUSE. It
installs the tools cx300 uses if they're missing (pactl and paplay, notify-send, xprop,
dbus-monitor, curl) with apt, dnf, pacman or zypper; installs [uv](https://docs.astral.sh/uv/)
if you agree (cx300 runs on uv's own Python, so a broken or missing system Python doesn't
matter); installs `cx300` and `cx300d` with the Qt app; adds the udev rules for the phone and
for the virtual keyboard (asks for your password, `sudo` or `doas`); and starts `cx300d` as a
systemd user service, or at login on systems without systemd. Run it again to update.
`CX300_NO_APP=1` leaves out the Qt app (~670 MB), `DRY_RUN=1` only prints what it would do.

**Arch Linux / CachyOS:** `packaging/arch/` has a PKGBUILD (`cx300-git`) that installs
everything the system way (udev rules, the user service, the menu entry; Qt from the Arch
packages `pyside6` and `qt6-webengine`):

```bash
cd cx300/packaging/arch && makepkg -si
systemctl --user enable --now cx300d
```

To use only the library in your own project: `uv add ./cx300` (or `pip install ./cx300`).

## Command line

```bash
cx300 list                         # connected phones
cx300 monitor                      # print every key / hook / mute event
cx300 display "Hello" "world"      # text on the display (add --keep to keep it visible)
cx300 led green_orange             # presence LED, see "Presence LED" below; raw codes like 0x0B work too
cx300 led-message on               # red light on the '1' key
cx300 mute on                      # mute the phone itself
cx300 call on                      # start a call on the speakerphone
cx300 info                         # firmware, serial, uptime, language
cx300 language nl                  # language of the phone's own screens (--scan: test them all)
cx300 panel                        # control panel in the browser (needs cx300d)
cx300 install-udev                 # print the udev rule for access without sudo
cx300d                             # daemon: handset mutes/unmutes audio, keys run commands
```

Daemon config: `~/.config/cx300/config.toml` (created on first start).
Logs: `tail -f ~/.local/state/cx300/cx300d.log` (also in `journalctl --user -u cx300d`
where your system lets users read their journal)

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

## Control panel

`cx300 panel` opens the panel as a page in your browser, served by
the daemon on 127.0.0.1:8300. It shows the phone live (display, presence light, mute,
microphone in use, volume) and lets you set the key mappings on a keypad, the display
texts, the lights, the language, the audio options and the computer's default output and
input device; changes apply right away and are
saved to `config.toml`. Every API call needs a key that the daemon writes to
`~/.config/cx300/panel.token` at start-up, so other web pages can't change your mappings.
Turn it off with `[panel] enabled = false`.

### The app (own window and tray icon)

`cx300 app` (or "CX300" in the app menu) shows the same panel in its own window, without a
browser, and puts an icon in the tray: a little phone with the presence light in its
colours, red and blinking while the phone rings. The tray menu has the phone's state, mute,
a call on the speaker, the presence light, "stop ringing", "start at login" (starts it hidden
in the tray) and quit. Closing the window keeps the tray icon; starting it again shows the
window. When an app rings (a trigger marked as a call) it also shows a desktop notification.
It follows daemon restarts by itself and says so when cx300d isn't running.

It needs Qt with its web engine (PySide6, about 670 MB): `install.sh` installs cx300 with the
`app` extra (`uv tool install "cx300[app]"`); with `CX300_NO_APP=1` it doesn't, and
`cx300 app` then opens the panel in the browser. Works on X11 and Wayland desktops with a
tray (StatusNotifier/XEmbed).

## Actions and variables

An action is a named list of steps that a key can run instead of a shell command. Make them
in the panel's **Actions** tab, a block editor: drag blocks from the palette into the script,
where they snap under each other (If blocks hold blocks of their own); drag a block back to
the palette to remove it, or click a palette block to add it at the end. Your other actions
are blocks too, so actions can be chained. With the keyboard: Enter on a palette block adds
it, Alt+Up/Down moves the focused block, Delete removes it. Then pick the action for a key
under **Keys** (tap, or held for 1.5 s). In the config a key runs an action with `@` and the action's id: `key_2 = "@busy"`.

| Group | Steps |
|---|---|
| Phone | presence light colour; red light on key 1 on/off/switch; text on the display (for N seconds, or until the phone changes state); display back to normal; mute on/off/switch; call on the speaker on/off/switch |
| Sound | play a sound on the phone (built-in tones: ring, soft ring, ringback, busy, dial tone, beep, double beep, chime; or a sound file), once / 3 times / until stopped / until the phone is picked up, with "always audible" and "wait until done" switches; stop sounds and blinking |
| Computer | system volume louder/quieter/mute; music and video play/pause, next, previous, stop (MPRIS: `playerctl` if installed, otherwise D-Bus directly); open a website, file or program; desktop notification; run a command |
| Flow | wait N ms; run another action; if a variable is / is not / is more than / is less than a value, then … otherwise … |
| Variables | set a variable; switch an on/off variable; add to a number |

Display texts (also the idle and in-use texts), notifications, commands and "open" steps
fill in `{name}` with a value. The panel's **Variables** tab lists them all with their
current value, and every text field has a `{ }` button to pick one. Texts on the display
that use a value are kept up to date every second (`{time}`, `{call_time}`, `{song}` …).

Built in (days and months follow the phone's language):

| Group | Values |
|---|---|
| Time and date | `{time}` time, 14:05; `{time_s}` time with seconds, 14:05:09; `{date}` date, 17-12; `{date_long}` date, 17-12-2026; `{weekday}` day of the week, short; `{weekday_long}` day of the week; `{day}` day of the month; `{month}` month name; `{month_num}` month number; `{year}` year; `{week}` week number |
| Phone | `{device}` handset, Speaker or Headset (empty when idle); `{state}` idle or In use; `{muted}` phone mute on/off; `{mic}` a program uses the phone's microphone: on/off; `{phone_volume}` volume step of the handset/speaker, 7/10; `{presence}` colour of the presence light; `{message}` red light on key 1: on/off |
| Calls | `{call_time}` how long the current call lasts, 3:07 (empty when idle); `{call_start}` when the current call began, 14:02; `{last_call}` how long the previous call lasted; `{calls_today}` calls today (handset, speaker or headset used) |
| Computer | `{hostname}` the computer's name; `{user}` your user name; `{uptime}` how long the computer is on, 3h 12m; `{cpu}` processor use; `{load}` load average (1 minute); `{memory}` memory in use; `{memory_free}` memory free; `{disk}` home disk in use; `{battery}` battery charge (empty without a battery); `{charging}` battery charging: on/off; `{ip}` the computer's network address |
| Sound | `{volume}` system volume; `{sound_muted}` system sound muted: on/off; `{output}` where the computer plays sound |
| Now playing | `{song}` title of what plays now; `{artist}` artist; `{player}` which player (Firefox, Spotify, …); `{playing}` something is playing: on/off |

Your own variables are on/off switches, numbers or texts (`[variables]` in the config holds
their starting values; the current values survive restarts in
`~/.local/state/cx300/variables.json`). A **command variable** shows the output of a command,
run again every N seconds:

```toml
[command_variables]
weather = { command = "curl -s 'wttr.in/?format=%t'", every = 600 }
```

An "if" step can test your variables and the built-in values: `{playing} is on`,
`{phone_volume} is more than 5` (numbers are read from texts like `7/10` or `80%`).

```toml
[variables]
busy = false

[actions.busy]
name = "Busy / free"
steps = [
  { do = "toggle", var = "busy" },
  { do = "if", var = "busy", op = "is", value = true, then = [{ do = "presence", color = "red" }, { do = "display", top = "Busy", bottom = "", seconds = 3 }], else = [{ do = "presence", color = "green" }] },
]
```

(TOML wants each step on one line; the panel writes it that way for you.)
**Sound and ringing.** The CX300 has no ringer of its own (its HID descriptor has no Ringer
usage, and no other project found one): a phone app rings by playing a tone to the phone.
While the handset is down that sound comes out of the phone's speaker, with it lifted it
plays in the handset. A normal sound follows the audio rule (the idle phone is muted, so
you don't hear it). With **always audible** the daemon opens the phone's speaker for that
sound and mutes every other program's sound on the phone meanwhile. "Blink the presence
light" blinks it about once a second (the phone has no blink of its own) until a time or
until the phone is picked up. Picking up stops everything that rings "until picked up".
`{ringing}` and `{sound_playing}` tell whether something rings. The tones are made by the
daemon (16 kHz mono, the phone's own format) and cached in `~/.cache/cx300/tones/`.

Example ("Ring"): show "Incoming call", blink the presence light red until picked up, play
the ring tone until picked up, always audible.

Steps run one after another in the background, so a `wait` never holds up the keys. An
action that runs itself (directly or through others) is stopped and logged.

## Triggers: react to other apps (incoming calls)

A trigger runs an action when words show up somewhere on the computer (panel: **Triggers**
tab, config `[triggers.<id>]`). It watches one source:

- **sound**: the title of a program's sound. Firefox names each sound after its tab, so this
  sees browser tabs that make sound.
- **window**: a window title, also for programs without sound (X11; on Wayland KDE Plasma,
  Hyprland and Sway).
- **notification**: the summary or body of a desktop notification.

It starts when the words appear (sound titles: as soon as PulseAudio reports the change, about
30 ms; window titles: within 0.8 s) and stops when they have been gone for 3 s (a notification:
after `seconds`). `start` and `stop` name the actions to run. A trigger with `call = true`
rings until the phone is picked up: picking up stops it, stops sounds that ring "until picked
up", and presses `answer_keys` in the window that shows the words, then gives focus back.
The tab has to be the front tab of its window. On X11 the daemon asks the window manager and
types through XTest. Wayland doesn't let programs focus or type into other windows, so there
the keys go through a virtual keyboard in the kernel (`/dev/uinput`; install.sh adds a udev
rule for the logged-in user) and the window comes to the front through the desktop: KDE
Plasma (a KWin script over D-Bus that reports back), Hyprland (`hyprctl`), Sway (`swaymsg`)
or GNOME with the extension "Activate Window By Title". Keys are only pressed once the desktop
confirmed the right window is in front, so they never land in another window. Tested on X11
(MATE); the Wayland desktops are untested so far.
`silence` mutes the matching sound on the computer meanwhile. `{incoming_call}`, `{call_app}`
and `{active_triggers}` show the state; the panel's Test button starts a trigger by hand.

The one trigger that comes with it, measured with test calls: Discord sets its tab title to
"Incoming Call" (blinking about once a second) while a voice or video call comes in, never for
calls you make or for messages. There is no signal for "you are calling someone"; being in a
call shows as the phone's microphone in use (`{mic}`).

```toml
[triggers.discord_call]
name = "Discord call"
source = "sound"
match = ["Incoming Call"]
start = "ring"
call = true
answer_keys = "Control_L+Return"
```

## Events

| Event | Trigger | Notes |
|---|---|---|
| `active_on` | Any audio device becomes active: handset lifted, speakerphone or headset turned on | `.active` becomes `True`. Use this for "audio live" |
| `active_off` | No audio device active any more (handset down, speaker/headset off) | `.active` becomes `False` |
| `hook_up` | The handset becomes the active device (normally: handset lifted) | `.offhook` becomes `True`, `.route` is `handset` |
| `hook_down` | The handset stops being the active device | Also fires when you switch to speaker while still holding the handset; audio stays live then (no `active_off`) |
| `speaker` | Speakerphone becomes the active device | Needs the heartbeat (on by default); `.route` becomes `speaker` |
| `headset` | Headset becomes the active device | `.route` becomes `headset` |
| `mute_on` | Mute key pressed, mute LED turns orange | The phone mutes itself; `.muted` becomes `True` |
| `mute_off` | Mute key pressed again, LED off | `.muted` becomes `False` |
| `hold` | Hold key (handset with pause bars, top middle) | Reported ~0.4 s after the press; ignored when the hook moves at the same time (the phone also sends a "hook flash" then) |
| `redial` | Redial key (keypad with arrow, top left) | |
| `delete` | Delete key (arrow with ×, top right) | |
| `key_1` … `key_9`, `key_0` | Number keys | `.key` is `"0"`–`"9"` |
| `key_star` | `*` key | `.key` is `"star"` |
| `key_hash` | `#` key | `.key` is `"hash"` |
| `key_1_long` … `key_hash_long` | A keypad key held down for 1.5 s | Fires after the normal `key_…` event of the same press; `.long` is `True` |
| `key_1_up` … `key_hash_up` | A keypad key let go | Byte 2 goes back to 0; `.released` is `True`. In cx300d a key that has a `_long` command runs its normal command here instead of on press, so holding it runs only the `_long` command |
| `volume` | Volume rocker pressed | `.volume` is 0.0–1.0. The first press only shows the volume screen, so no event; the next presses change it. The phone changes its own volume, this only reports it. Not sent when switching devices (each device keeps its own volume) |
| `mic_open` | An app on the computer starts recording from the phone (Discord, a recorder, ...) | `.mic_open` becomes `True` |
| `mic_closed` | No app records any more | `.mic_open` becomes `False`. Comes when the sound server closes the device: with PulseAudio about 5 s after the app stops |

The volume has 10 steps; bytes 5-6 hold one of `70 0B, 27 10, D1 16, 3B 20, 86 2D, 4E 40, D5 5A,
4E 80, 3C B5, FF FF` (step 1-10, as found by OE4AMW/cx300-control and probonopd, and matching
every value measured here). `phone.volume_step` gives the step.

Every event also carries the current state: `.active`, `.offhook`, `.route`, `.muted`,
`.volume` and `.mic_open` (also available as properties of the phone).
On `open()` the library reads the phone's current state, so starting with the handset already
lifted works. Key events fire on press; `key_…_up` fires on release. Pressing two keys at once only
reports one of them; Speaker and Headset pressed together do nothing at all.

The full list is also available in code as `cx300.ALL_EVENTS`.

## Display

Two lines, proportional font. A line that is too long is cut by the phone and ends in "…".
How much fits depends on the font size chosen in the phone's settings menu (hold 5 while
plugging in, then 2), which the computer can't read:

| Font size | Lowercase | Capitals / digits |
|---|---|---|
| normal (default) | ~30 | ~26 |
| large | ~25 | ~23 |

Text and LEDs only stay visible while the heartbeat runs. Missing characters show as a box.

Which characters the font has was measured by filming every character of the symbol and
script blocks (tools/charset_film.py), plus samples of the rest. The result is in
`cx300.charset`:

```python
from cx300 import charset
charset.status("→")                  # "box": missing; "ok": drawn; None: not tested
charset.missing("Vol → 5 ✓")         # ["→", "✓"]
charset.replace_missing("✓ done", "v")
```

`cx300 display` warns about characters that will show as a box, and `cx300 charset`
shows every character the display can draw, page by page. Highlights:

| Works | Missing (box) |
|---|---|
| ASCII, Latin-1, all of Latin Extended-A, Greek, Cyrillic (Russian, Ukrainian, Serbian, Macedonian), Hebrew, Arabic, Devanagari, Thai, Japanese, Chinese, Korean | most of Latin Extended-B, IPA and Vietnamese, Kazakh letters, Armenian, Georgian, Greek Extended |
| `– — ‘ ’ “ ” „ • … ‰ ※ ‼ € ₣ ₤ ℃ ℉ № ™ Ω Å ⅓ ⅛ Ⅰ–Ⅻ ⅱ–ⅹ` | `₹ ₽ ₿ ⁵–⁹`, most currency |
| arrows `↖ ↗ ↘ ↙ ⇒ ⇔ ⇧` only | `← ↑ → ↓ ↔` and the rest |
| math `∀ ∂ ∃ ∇ ∈ ∏ ∑ √ ∞ ∠ ∧ ∨ ∪ ∫ ∴ ≈ ≠ ≡ ≤ ≥ ≪ ⊂ ⊃ ⊕ ⊥` | `∩`, most others |
| `③–⑳ ⑸–⒇ ⒎–⒛ ⒜–⒳ ⓐ–ⓩ` | `Ⓐ–Ⓩ ⓪–⓾` |
| heavy and mixed box drawing `━ ┃ ┏ ┓ ┗ ┛ ┣ ┫ ┳ ┻ ╋ ╭ ╮ ╯ ╰ ╱ ╲ ╳` | the light ones `─ │ ┌ ┐ └ ┘ ├ ┤ ┬ ┴ ┼` and double `═ ║ ╔ ╗` |
| `▁ ▂ ▃ ▅ ▆ ▇ ▉ ▊ ▋ ▍ ▎ ▏ ▔ ▕ ▣–▩ ▪ ▫ △ ▶ ▷ ▽ ◀ ◁ ◆ ◇ ◈ ◊ ◎ ● ◐ ◑ ◢–◥ ◯` | `▀ ▄ █ ▌ ▐ ░ ▒ ▓ ■ □ ▲ ▼ ○` |
| `★ ☆ ☉ ☎ ☏ ☜ ☞ ♡ ♤ ♧ ♨ ♩ ♬ ♭ ♯` | `☀ ☺ ♠ ♥ ♦ ♣ ♪ ⚠`, dingbats `✓ ✗ ❤`, Braille, emoji |

Devanagari, Thai, Japanese and Korean use a thinner font; with the language set to `ja`
Latin text becomes thin too. Characters outside the BMP (emoji) show as boxes, also when
sent as UTF-16 surrogates. The Private Use Area from U+E000 draws Devanagari ligatures
(the font's own glyphs for joined Hindi letters), not icons.

### Layouts

Besides the two lines there are more layouts, each with its own text fields:

```python
phone.show({5: "Discord", 9: "12:34", 10: "In call"}, layout=7)   # clock top right
phone.show({1: "TL", 2: "BL", 3: "TR", 4: "BR"}, layout=1)         # four corners
```

| Layout | Fields shown |
|---|---|
| 1 | 1 top left, 2 bottom left, 3 top right, 4 bottom right |
| 2 | 5 top, 10 bottom; field 10 shows the *end* of a long text (it is the dialled-number field) |
| 3 | 5 and 6 side by side on top, 10 bottom |
| 4 | 5 and 6 side by side on top, 7 bottom (`display()` uses 5 and 7: both cut at the end with "…") |
| 5 | 6 top left, 9 top right, 10 bottom |
| 6 | 5 top |
| 7 | 5 top left, 9 top right, 10 bottom |

Only write the fields of the layout you use: writing other fields can make the phone
switch back to its own screen (seen with the four corners). Field 8 never shows. In the
four corners, a left text that is too long takes the room first and the right one on that
row is shortened.

The panel (Display) and the config offer three of these per state, as `idle_layout` /
`active_layout`, also from code with `phone.show_screen(name, texts)`:

| Screen | Texts, in order | Layout |
|---|---|---|
| `lines` (default) | top, bottom | 4 (fields 5, 7) |
| `lines_right` | top line, top right, bottom line | 7 (fields 5, 9, 10) |
| `corners` | top left, top right, bottom left, bottom right | 1 (fields 1, 3, 2, 4) |

### The phone's own screens

After plugging in, the start-up screen stays until the computer writes to the display
(the daemon writes "Ready").

The phone draws some screens itself: the handset/speaker/headset icon when a device
becomes active, the volume screen, "Sign in to Microsoft Lync" when no software is
present and "Please upgrade Office Communicator" when the heartbeat's status bytes are
wrong (e.g. `17 09 04 00 00`). They show for a few seconds, then your text comes back.
Their language follows the heartbeat:

```python
phone.set_language("de")          # returns what the phone really uses: "de"
phone.set_language("de-CH")       # -> "de"   (variants become the main language)
phone.set_language("vi")          # -> "en"   (unsupported languages become English)
phone.get_language()              # read back from the phone
cx300.get_languages()             # the 39 languages the phone has
cx300.get_languages("mappings")   # {"de-CH": "de", "eu": "es", "vi": "en", ...}
cx300.get_languages("all")        # every code you can pass
```

Or `CX300(language="nl")`, `language = "nl"` in the daemon config, `cx300 language nl`.
A new script direction or font (Japanese makes Latin text thin) only shows after the
display is redrawn; `set_language` rewrites the current text for that (tested with Hebrew:
the text moves right at once).

Hebrew letters render in every language, and a line that starts with Hebrew is laid out
right-to-left by itself. With the language set to `he`, every line is right-aligned,
also Latin text.

`cx300 language --scan` tries ~190 languages on your phone and saves the result
(`cx300 language --scan de-AT tt` for a few). Measured: 39 languages, 118 codes replaced:
regional variants by the main language, Faroese by Danish, Basque by Spanish, Marathi by
Hindi, Cyrillic Serbian/Belarusian/Tatar by Russian, everything else by English.

<details><summary>All supported languages and replacements</summary>

Supported (39): `ar` `bg` `ca` `cs` `da` `de` `el` `en` `es` `et` `fi` `fr` `he` `hi` `hr`
`hu` `it` `ja` `kk` `ko` `lt` `lv` `nb` `nl` `pl` `pt-BR` `pt-PT` `ro` `ru` `sk` `sl`
`sr-Latn` `sv` `th` `tr` `uk` `zh-CN` `zh-HK` `zh-TW`

| Becomes | Codes |
|---|---|
| `ar` | ar-AE ar-EG ar-IQ ar-MA |
| `da` | fo |
| `de` | de-AT de-CH de-LI de-LU |
| `es` | es-AR es-CL es-CO es-MX es-PE es-VE es-trad eu |
| `fr` | fr-BE fr-CA fr-CH fr-LU fr-MC |
| `hi` | mr |
| `it` | it-CH |
| `nb` | nn |
| `nl` | nl-BE |
| `ru` | az-Cyrl be sr-Cyrl tt uz-Cyrl |
| `sv` | sv-FI |
| `zh-CN` | zh-SG |
| `zh-HK` | zh-MO |
| `en` | the other 84, among them en-GB, en-AU, es-US, ro-MD, ru-MD, hr-BA, sr-Latn-RS, sr-Cyrl-RS, id, vi, ms |

</details>

### What the display can't do

Tested and found not to do anything useful: bits 0, 2 and 3 of the second byte of report
0x16 (each briefly shows the phone's own screens: "Sign in", then the speaker icon),
text attributes (the 2 attribute bits of report 0x14) and bit 2 of report 0x13: with short
and with too-long text they change nothing, also not how a long line is cut (that depends
only on the field: 10 shows the end, 5 and 7 the start with "…"),
drawing your own icons or pictures (there is no report for it), and layouts 8-15 (newly
written text does not show).

The backlight can't be switched from the computer. It comes on with any key or the hook and
goes off 30 s after the last one. Tested while it was off, one at a time: writing text (with
and without selecting the layout), Display Enable off and on, bit FF10 off, the icon bits
FF1A / FF1F / FF20, clearing, and changing the ring light: none lights it. The HID
descriptor has no backlight usage, and Lync has no backlight code either.

## Good to know

- **Tests:** `python -m unittest discover -s tests` replays reports recorded on a real phone.
  `tools/verify.py` (or `curl -sL https://raw.githubusercontent.com/skaffa/cx300/main/test.sh | bash`)
  runs an interactive hardware check.
- **Heartbeat:** the phone expects a "software present" message every ~15 s. Without it,
  text and LEDs disappear and Speaker/Headset only blink. `CX300()` sends it automatically.
- **Volume and Redial LED** are handled by the phone itself; the volume rocker only reports
  the new volume (`volume` event).
- **Permissions:** without the udev rule you need `sudo`. `cx300 install-udev` prints the rule.
- **PulseAudio not picking up the phone:** some setups don't hot-plug USB audio. `audio.ensure()`
  (and the daemon) then load it with `module-alsa-sink` / `module-alsa-source`, without
  making it the system default. The sound settings then show "Polycom CX300" as an output
  and an input, while the phone's card (profile list) says "Off" or disabled: that is
  expected, the two can't use the device at the same time. Don't switch that profile on.
- **System audio stays separate:** the daemon mutes the phone while it's idle, so the phone
  must not be the system's default speaker or microphone, or all sound would go quiet. With
  `keep_system_default = true` (the default) the daemon moves the default to another device
  if the phone is the default. Pick the phone explicitly in the app you call with (Discord:
  Voice & Video settings).
- **Discord in Firefox (the sound you hear):** with `privacy.resistFingerprinting` (on by
  default in Parrot OS) a web page only sees one fake "Internal Speaker". Firefox plays it on
  the device that was the system default when Firefox last read its device list, pins the
  stream there (it can't be moved) and only re-reads that list when a sound device is added
  or removed. With `teach_browsers = true` (the default) the daemon makes the phone the
  default for 2 seconds, adds and removes a dummy sink (`devlist_refresh`) so Firefox reads
  the list again, and puts your default back. It does this when it starts and whenever a
  sound device comes or goes. Other sound that follows the default is on the phone (muted
  while idle) during those 2 seconds. A call started after that plays on the phone: in the
  handset or the phone's speaker, and silent while the handset is down.
- **Apps that ignore the device you pick:** some sound of Discord in Firefox plays on the
  system default even with the phone selected. `route_streams = ["Discord"]` (the default) makes the daemon
  move the sound of matching programs or tab titles to the phone while it's in use, and back
  when you hang up. Other tabs of the same browser stay on the computer. `[]` turns it off;
  the control panel has the same setting under Audio.
  A program can pin a stream to one device (PulseAudio's DONT_MOVE flag; Firefox does this
  for some of its streams). Such a stream can't be moved: the log then says
  `can't be moved ... Invalid argument` once for that stream, and the daemon leaves it alone.
- **Protocol:** see `src/cx300/protocol.py`. Key codes were measured on a real CX300 R2;
  display and LED commands are based on earlier community reverse engineering
  (a GitHub gist by probonopd).

## Presence LED

The round LED has a left and a right half. You send one code and the firmware picks the
pattern, so you can't set each half freely. Only the low 4 bits count (0x13 = 0x03).

| Name | Code | Left / right |
|---|---|---|
| `off` | 0x00 | off (0x07 and 0x09 look off too) |
| `green` | 0x01 | green / green (0x02 is the same) |
| `red` | 0x03 | red / red (0x06 is the same) |
| `orange_red` | 0x04 | orange / red |
| `orange` | 0x05 | orange / orange |
| `green_orange` | 0x08 | green / orange |
| `red_green` | 0x0C | red / green |
| `fade_red_orange` | 0x0A | red at the top, orange at the bottom |
| `fade_lime_yellow` | 0x0B | green/lime at the top, lemon yellow at the bottom |
| `fade_green_yellow` | 0x0D | green at the top, yellow at the bottom |
| `fade_orange_yellow` | 0x0E | orange at the top, yellow at the bottom |
| `fade_warm` | 0x0F | warm orange at the top, warm yellow at the bottom, brighter |

The fades run top to bottom and look the same on both halves; none of them blink.

### Other lights

The same report (0x16) has a second byte with two more controls:

```python
phone.set_message_led(True)   # red handset light on the '1' key (voicemail)
phone.set_mute(True)          # mute the phone itself; False = unmute
```

`set_mute` is a real mute, not just a light: the phone stops sending microphone audio
and lights the mute key, exactly like pressing it. It is sent once, so the mute key
still toggles it afterwards.

`set_presence` and `set_message_led` remember each other's state, so changing one does
not turn the other off. From the command line: `cx300 led-message on|off` and
`cx300 mute on|off`.

### Speakerphone

```python
phone.set_call(True)    # like answering: the phone switches to the speakerphone
phone.set_call(False)   # hang up
```

Lifting the handset during the call moves the audio to the handset. While no call is
active, audio played to the phone also comes out of the speaker, at ringer volume: to
ring, just play a ringtone to the CX300. From the command line: `cx300 call on|off`.

## Feature reports

Read with `phone.get_feature(report_id)` (reading is safe). What they hold, as far as known:

| Report | Size | Content |
|---|---|---|
| 0x03 | 63 | Two kinds of page, see below. Bytes 3-6: uptime in ms (`phone.uptime()`) |
| 0x04 | 7 | Unknown. Not the serial number and not constant: it survives replugs, but changed twice around visits to the settings menu (a few single bits) and not at other visits; it does not hold the volume button rate. `phone.info()["id"]` |
| 0x0A | 46 | Read-only display description (length/type blocks), not decoded |
| 0x11 | 4 | `5e 04 00 02`: Microsoft's USB vendor id (0x045E) and version 2.00; in `phone.info()` |
| 0x12 | 4 | Display: 2 rows, 48 (columns?), all 10 text fields present; in `phone.info()` |
| 0x17 | 4 | Heartbeat: language + status; reads back the language really used |
| 0x18 | 33 | `ff` then zeros, unknown |

### The event log (report 0x03)

```
cx300 log
#  71   22390.694 s after power-on (   0.1 min ago)  0x33  microphone stream stopped
#  70   22382.676 s after power-on (   0.2 min ago)  0x32  microphone stream started
```

Report 0x03 returns an **event log page** (byte 0 = `06`) when it wasn't read for about a
second, otherwise a **status page** (`07`). A log page holds the next 6 entries going back
in time, each `index u16, code u16, time u32` (ms since power-on), after a header with the
uptime and the newest index. A new entry makes the next page start at the newest again.

Measured codes: the log records every start and stop of the two USB audio streams, so it
is a history of when apps used the phone's microphone and speaker.

| Code | Meaning |
|---|---|
| `0x32` / `0x33` | microphone stream started / stopped |
| `0x34` / `0x35` | playback stream started / stopped |

Opening a stream logs "stopped" + "started" in the same millisecond (a reset, then
streaming); closing logs "stopped". With PulseAudio a stream closes about 5 s after the last
app stops. Plugging in logs a burst of them in the first 0.3 s while the computer sets up the
audio interfaces. Not decoded: `0x38` (follows the last playback stop by 0.06-0.16 s),
`0x2B`, `0x46`, `0x3D` (start-up), and `0x48` on a 0.5 s tick during the first ~18 s,
ended by `0x36`. Keys, the hook, LEDs, the speakerphone, language, the heartbeat and losing
it log nothing. The log starts again at every power-on. The status page also holds two more
millisecond clocks and some counters, not decoded.

### The settings menu

Pressing **5** right after plugging the phone in (a short press is enough) opens a built-in
menu: (1) volume button settings, the rate at which the volume changes while a volume key is
held (slow, standard, fast), and (2) more options (font size: normal or large; large also
enlarges the text cx300 shows, see Display). Leave it with `*`.

Pressed very early, the phone starts straight into the menu; a moment later (when the computer
already sees it) it restarts into the menu about 5 s after the key press. In the menu it
reports volume 0 and sends no keys; leaving it sends the real volume again, without a restart.
cx300d logs all of this ("The phone is opening / is in / left its settings menu") and ignores
the key 5 that opens the menu, so an action on key 5 doesn't run by accident.

The values chosen in the menu are not visible in any feature report (tried: all three volume
rates and both font sizes, read back after a replug), and the event log starts again after
the menu.

0x03, 0x04 and 0x18 are writable, but writing them is untested and could change settings
or firmware: the library never does.

## What Lync itself sends (read from its code)

The CX300 was made for Microsoft Lync. Lync Basic 2013 (`lyncentry.exe` from Microsoft's
download centre) builds every report with Windows' HID functions (`HidP_SetUsageValue`,
`HidP_SetUsages`, …), passing usage numbers, inside classes with readable names
(`CHidLcdEncoder`, `CLcdDisplay`, `CHidLedEncoder`). Disassembling `LYNC.UC.DLL` (nothing was
run; `tools/lync_hid.py` repeats it) gives the meaning of several bits we had only measured:

| Report | Usages (page FF99) | Lync's name / use |
|---|---|---|
| 0x13 byte 1 | bit 0 = 0x26, bit 1 = 0x25, bit 2 = FF10, bits 3-6 = FF11 | `DisplayControlReport(layout, FF10, clear, enable)`: 0x26 and 0x25 mirror the HID Alphanumeric Display usages *Display Enable* and *Clear Display*; Lync always sets FF10 |
| 0x14 / 0x15 | 0x81-0x8A field, FF23 attribute, FF22 flag; FF24 last chunk, FF2C text | text per field; Lync names fields as a bit mask, 1 = field 1 … 0x200 = field 10 |
| 0x16 | FF18 value, FF1A / FF1B / FF1F / FF20 on-off, FF1C value | `IconsReport(presence, FF1A, FF1B, FF1F, mic)`: FF18 is the ring light (`SetPresenceLED`), FF1B the message light, FF1C the microphone; Lync calls FF1A and FF1F icons |
| 0x12 (feature) | 0x35, 0x36, fields 0x81-0x8A | rows and columns (as HID Alphanumeric Display *Rows* / *Columns*: 2 and 48) and which fields exist (`ff 07`: 1-10) |
| 0x17 (feature) | 0x64 (16 bit), 0x65 (2 bytes) | the heartbeat: language (LCID) and two status bytes |
| 0x11 (feature) | FF01 (16 bit), FF02 (2 bytes) | read by Lync's display encoder (`GetVendorExtension`) |
| 0x0A (feature) | 0x63 (46 bytes) | display description, read by `CHidLcdEncoderV2::GetDisplayAttributes` |

How Lync uses the screen (`CLcdDisplay`):

- **Not in a call** (`DisplayIdleCallScreen`): layout 1, text in fields 1, 2, 3 and 4: the four
  corners are Lync's own idle screen.
- **In a call** (`SetCallScreen`): layout 2 (`0x13 0x15`), the call state in field 5.
- **Clear** (`ClearScreen`): `0x13 0x0F` (layout 1 + clear) and all icons off.

What Lync puts in the icons report (`CLcdDisplay` keeps the values and sends them with
`IconsReport`): FF18 = its presence colour, FF1B = on while there are voice mails, FF1C = the
microphone as 1 (muted) or -1 (unmuted, `11` in two bits), sent once and then 0 (leave as
it is), which is how cx300 already mutes; FF1A and FF1F are two on/off display properties
whose meaning the code doesn't name.

Lync's heartbeat sends the same two status bytes as cx300, `01 02`, fixed in its code. Report
0x11 is read as a "vendor extension" (FF01 = Microsoft's vendor id 0x045E, FF02 = version); Lync
has two display encoders and uses the newer one's features when that version is 2 or higher.

Lync never touches the generic feature reports 0x03, 0x04 and 0x18 (usage page 0x0A, one data
blob each). Its only other HID traffic is for desk phones with Lync Phone Edition connected by
USB (`CDeskphoneHidManager`: passing the user's sign-in, the hook), and it only takes a device
as such a desk phone when its input and output reports are at least 33 bytes; the CX300's are
8 and at most 18, so that channel isn't it either. What 0x04 and 0x18 are for stays unknown
(a firmware or factory channel would fit, which is why cx300 never writes them).

Text is written exactly as cx300 does: report 0x14 with the field number (usage 0x81-0x8A
minus 0x80), flag FF22 set and attribute 0, then report 0x15 in chunks of 8 UTF-16 characters,
the last one flagged (FF24). Lync only writes to fields that report 0x12 lists (its bit mask
`ff 07` = fields 1-10), and the only thing it does differently for field 10 is leaving its
text out of Lync's own log: that is where the caller's number or name goes, which is also why
field 10 shows the end of a long text.

Lync's presence colours (`CBasicHandsetModel` maps its availability to the ring light):

| Lync status | Code | Light value | Seen on this phone |
|---|---|---|---|
| Available | 3000 | 1 | green |
| Inactive, Busy-idle, Be right back, Away | 4500 / 7500 / 12000 / 15000 | 5 | orange |
| Busy | 6000 | 3 | red |
| Do not disturb | 9000 | 6 | red (looks like busy) |
| Offline, unknown | 18000, 0 | 7 | off |

The inputs Lync reads (its table of 11, by their standard names): Hook Switch, Flash (our
Hold), Speaker Phone, Phone Mute, Send, vendor FF1E, Redial, a button, Speed Dial (our long
press), Voice Mail and vendor FF61 (our "host present" bit, byte 3). It takes FF62 (bytes 4-7:
device, volume, mute) as one 4-byte block and only checks it for changes; FF60 (byte 3 bit 0,
microphone open) it doesn't use. FF1E is byte 1 bit 6 and has never been seen set: cx300d logs
`[ff1e_on]` / `[ff1e_off]` with the raw report if it ever changes.

So during a call the phone expects the call layout. Seen here: with the four corners while the
handset was up, the phone's own handset icon came about 8 s after lifting and stayed (writing
the corners again, even with the layout, did not bring them back). With two lines it goes away
by itself. cx300 therefore doesn't offer the corners for "In use".

## License

MIT
