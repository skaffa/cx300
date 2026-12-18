"""Actions: validation, the config writer, and the step runner (with a fake phone)."""
import tomllib
import types
import unittest
from unittest import mock

from cx300 import actions as A
from cx300 import daemon


class FakePhone:
    def __init__(self):
        self.is_open, self.active, self.route, self.muted = True, False, None, False
        self.calls = []

    def set_presence(self, c): self.calls.append(("presence", c))
    def set_message_led(self, on): self.calls.append(("message", on))
    def display(self, a, b): self.calls.append(("display", a, b))
    def set_mute(self, on): self.calls.append(("mute", on))
    def set_call(self, on): self.calls.append(("call", on))


def make(actions=None, variables=None, tmp=None):
    d = types.SimpleNamespace(cfg={"actions": actions or {}, "variables": variables or {}},
                              lights={}, phone=FakePhone(), save_config=lambda: None,
                              show_state=lambda: None, on_variables_changed=lambda: None)
    with mock.patch.object(A, "STATE_FILE", tmp or A.Path("/nonexistent/cx300/variables.json")):
        a = A.Actions(d, lambda m: None)
    a.save_values = lambda: None
    return d, a


class ValidationTests(unittest.TestCase):
    def test_defaults_filled_and_unknown_fields_dropped(self):
        st = A.clean_steps([{"do": "display", "top": "Hi", "junk": 1}])
        self.assertEqual(st, [{"do": "display", "top": "Hi", "bottom": "", "seconds": 0}])

    def test_bad_select_and_unknown_step(self):
        with self.assertRaises(ValueError):
            A.clean_steps([{"do": "presence", "color": "purple"}])
        with self.assertRaises(ValueError):
            A.clean_steps([{"do": "explode"}])

    def test_nested_if_and_number_clamped(self):
        st = A.clean_steps([{"do": "if", "var": "x", "then": [{"do": "wait", "ms": 999999}]}])
        self.assertEqual(st[0]["then"][0]["ms"], A.MAX_WAIT_MS)

    def test_ids(self):
        self.assertEqual(A.slug("Busy light!"), "busy_light")
        with self.assertRaises(ValueError):
            A.clean_actions({"Bad Id": {"steps": []}})


class ConfigWriterTests(unittest.TestCase):
    def test_round_trip(self):
        cfg = {"keys": {"key_1": "@busy"}, "variables": {"busy": False, "calls": 0},
               "actions": {"busy": {"name": "Busy", "steps": A.clean_steps([
                   {"do": "toggle", "var": "busy"},
                   {"do": "if", "var": "busy", "value": True,
                    "then": [{"do": "presence", "color": "red"}], "else": [{"do": "display", "top": 'Say "hi"'}]}])}}}
        back = tomllib.loads(daemon.dump_config(cfg))
        self.assertEqual(back["actions"], cfg["actions"])
        self.assertEqual(back["variables"], cfg["variables"])
        self.assertEqual(back["keys"], cfg["keys"])

    def test_default_config_parses(self):
        tomllib.loads(daemon.DEFAULT_CONFIG)


class RunnerTests(unittest.TestCase):
    def run_now(self, a, steps):
        a._steps(A.clean_steps(steps), 0, ["t"])

    def test_toggle_and_if(self):
        d, a = make(variables={"busy": False})
        steps = [{"do": "toggle", "var": "busy"},
                 {"do": "if", "var": "busy", "value": True,
                  "then": [{"do": "presence", "color": "red"}], "else": [{"do": "presence", "color": "green"}]}]
        self.run_now(a, steps)
        self.assertEqual(d.phone.calls[-1], ("presence", "red"))
        self.run_now(a, steps)
        self.assertEqual(d.phone.calls[-1], ("presence", "green"))
        self.assertEqual(d.lights["presence"], "green")

    def test_counter_and_display_text(self):
        d, a = make(variables={"calls": 0})
        self.run_now(a, [{"do": "add", "var": "calls", "amount": 2},
                         {"do": "display", "top": "Calls: {calls}", "bottom": "{unknown}"}])
        self.assertEqual(d.phone.calls[-1], ("display", "Calls: 2", "{unknown}"))
        self.assertTrue(a.custom_display)

    def test_message_toggle_and_mute(self):
        d, a = make()
        self.run_now(a, [{"do": "message_led", "state": "toggle"}, {"do": "mute", "state": "toggle"}])
        self.assertEqual(d.phone.calls, [("message", True), ("mute", True)])

    def test_run_action_and_loop_guard(self):
        d, a = make(actions=A.clean_actions({
            "red": {"steps": [{"do": "presence", "color": "red"}]},
            "loop": {"steps": [{"do": "run_action", "action": "loop"}]}}))
        self.run_now(a, [{"do": "run_action", "action": "red"}])
        self.assertEqual(d.phone.calls, [("presence", "red")])
        with self.assertRaises(RuntimeError):
            a._steps(a.actions["loop"]["steps"], 0, ["loop"])

    def test_set_coerces_to_variable_type(self):
        d, a = make(variables={"busy": False, "n": 0, "who": ""})
        a.set("busy", "on"); a.set("n", "4"); a.set("who", 5)
        self.assertEqual(a.values, {"busy": True, "n": 4, "who": "5"})
        with self.assertRaises(ValueError):
            a.set("nope", 1)

    def test_compare(self):
        d, a = make(variables={"n": 3})
        self.assertTrue(a.test({"var": "n", "op": "is more than", "value": 2}))
        self.assertFalse(a.test({"var": "n", "op": "is less than", "value": 2}))
        self.assertTrue(a.test({"var": "n", "op": "is not", "value": "4"}))


class BindingTests(unittest.TestCase):
    def test_at_runs_action_else_shell(self):
        ran, shell = [], []
        fake = types.SimpleNamespace(actions=types.SimpleNamespace(run=lambda i, s: ran.append(i)))
        with mock.patch.object(daemon, "run_cmd", shell.append):
            daemon.Daemon.run_binding(fake, "@busy", "key_1")
            daemon.Daemon.run_binding(fake, "echo hi", "key_2")
        self.assertEqual((ran, shell), (["busy"], ["echo hi"]))


if __name__ == "__main__":
    unittest.main()


class PlayerctlFallbackTests(unittest.TestCase):
    def test_builtin_media_when_playerctl_missing(self):
        got, shell = [], []
        fake = types.SimpleNamespace(actions=None)
        with mock.patch.object(daemon.shutil, "which", lambda n: None), \
                mock.patch.object(daemon.A, "media", lambda c, log: got.append(c)), \
                mock.patch.object(daemon, "run_cmd", shell.append):
            daemon.Daemon.run_binding(fake, "playerctl play-pause")
            daemon.Daemon.run_binding(fake, "playerctl next")
            daemon.Daemon.run_binding(fake, "playerctl -p spotify next")    # options: leave it alone
        self.assertEqual(got, ["play/pause", "next"])
        self.assertEqual(shell, ["playerctl -p spotify next"])


class BuiltinValueTests(unittest.TestCase):
    def setUp(self):
        from cx300 import variables as V
        self.V = V
        self.d, self.a = make(variables={"busy": True})
        self.d.device = {"language": "nl"}
        self.d.phone.language = "nl"
        self.d.phone.volume = 0.5
        self.d.phone.volume_step = 7
        self.d.calls = {"start": None, "last": "1:05"}
        self.d.calls_today = lambda: 2
        self.d.values = V.Values(self.d, lambda m: None)

    def test_fill_mixes_own_builtin_and_unknown(self):
        out = self.a.fill("{busy} {phone_volume} {last_call} {calls_today} {nope}")
        self.assertEqual(out, "on 7/10 1:05 2 {nope}")

    def test_weekday_follows_phone_language(self):
        self.assertIn(self.a.fill("{weekday_long}"), self.V.DAYS["nl"])

    def test_if_on_builtin_compares_text_and_numbers(self):
        self.assertTrue(self.a.test({"var": "phone_volume", "op": "is more than", "value": "5"}))
        self.assertTrue(self.a.test({"var": "state", "op": "is", "value": "idle"}))
        self.assertFalse(self.a.test({"var": "muted", "op": "is", "value": True}))

    def test_command_variable(self):
        self.d.cfg["command_variables"] = {"greet": {"command": "echo  hello   world", "every": 60}}
        self.assertEqual(self.a.fill("{greet}!"), "hello world!")

    def test_names_cannot_shadow_builtins(self):
        with self.assertRaises(ValueError):
            A.clean_variables({"time": 1})
        with self.assertRaises(ValueError):
            A.clean_command_variables({"busy": {"command": "x"}}, taken={"busy": True})

    def test_mmss(self):
        self.assertEqual((self.V.mmss(65), self.V.mmss(3725)), ("1:05", "1:02:05"))


class VolumeStepTests(unittest.TestCase):
    def test_measured_values_map_to_steps(self):
        from cx300.protocol import volume_step
        # bytes 5-6 seen on this phone: 3B 20, 4E 40, D5 5A, 3C B5, FF FF
        for raw, step in ((0x203B, 4), (0x404E, 6), (0x5AD5, 7), (0xB53C, 9), (0xFFFF, 10), (0, 1)):
            self.assertEqual(volume_step(raw / 0xFFFF), step)


class SoundTests(unittest.TestCase):
    def test_tones_are_16khz_mono_wavs(self):
        import tempfile, wave
        from cx300 import sounds as S
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(S, "CACHE", A.Path(tmp)):
            for name in S.TONES:
                with wave.open(str(S.tone_file(name))) as w:
                    self.assertEqual((w.getframerate(), w.getnchannels(), w.getsampwidth()), (16000, 1, 2))
                    self.assertGreater(w.getnframes(), 0)

    def test_play_step_arguments(self):
        d, a = make()
        calls = []
        d.sounds = types.SimpleNamespace(resolve=lambda s, f: f"<{s}>",
                                         play=lambda *args, **kw: calls.append((args, kw)),
                                         stop_all=lambda: calls.append("stop"))
        a._steps(A.clean_steps([{"do": "play_sound", "sound": "ring", "repeat": "until picked up", "force": "on"},
                                {"do": "stop_sound"}]), 0, ["t"])
        self.assertEqual(calls[0], (("<ring>",), {"times": None, "until_answer": True, "force": True, "wait": False}))
        self.assertEqual(calls[1], "stop")

    def test_force_opens_speaker_and_mutes_other_streams(self):
        from cx300 import sounds as S
        muted, applied = [], []
        d = types.SimpleNamespace(_names=("cx300_in", "cx300_uit"), phone=types.SimpleNamespace(active=False),
                                  apply_audio=lambda: applied.append(1), on_variables_changed=lambda: None)
        snd = S.Sounds(d, lambda m: None)
        streams = [{"index": "7", "sink": "cx300_uit", "app": "Firefox", "name": "Discord"},
                   {"index": "8", "sink": "alsa_output.pc", "app": "java", "name": "x"},
                   {"index": "9", "sink": "cx300_uit", "app": S.APP, "name": "ours"}]
        with mock.patch.object(S.audio, "streams", lambda: streams), \
                mock.patch.object(S.audio, "_out", lambda cmd: muted.append(cmd[2:])):
            snd._open_speaker()
            snd._close_speaker()
        self.assertEqual(muted, [["7", "1"], ["7", "0"]])     # only the other program on the phone
        self.assertEqual(len(applied), 2)

    def test_ringing_needs_no_ring_when_already_picked_up(self):
        from cx300 import sounds as S
        d = types.SimpleNamespace(_names=(None, None), phone=types.SimpleNamespace(active=True),
                                  on_variables_changed=lambda: None)
        snd = S.Sounds(d, lambda m: None)
        snd.play(A.Path("/dev/null"), times=None, until_answer=True)
        self.assertFalse(snd.any)


class TriggerTests(unittest.TestCase):
    """Words in a sound title, window title or notification run actions."""

    def make(self, rules=None, active=False, actions=("ring", "done")):
        import threading
        from cx300 import triggers as T
        ran, stopped = [], []
        d = types.SimpleNamespace(
            cfg={"triggers": T.clean_triggers(rules if rules is not None else dict(T.PRESETS)),
                 "actions": {a: {"name": a, "steps": []} for a in actions}},
            phone=types.SimpleNamespace(active=active),
            actions=types.SimpleNamespace(run=lambda i, src: ran.append(i), custom_display=False),
            sounds=types.SimpleNamespace(stop_all=lambda only_ringing=False: stopped.append(only_ringing),
                                         resolve=lambda s: s, play=lambda *a, **k: ran.append("tone"),
                                         blink=lambda *a, **k: ran.append("blink")),
            on_variables_changed=lambda: None, show_state=lambda: None)
        t = T.Triggers.__new__(T.Triggers)           # without its background threads
        t.d, t.log, t.lock, t.active, t._silenced = d, (lambda m: None), threading.Lock(), {}, {}
        return T, t, ran, stopped

    def test_discord_preset_rings_once_and_stops(self):
        T, t, ran, stopped = self.make()
        self.assertEqual(t.find(["Incoming Call"], "Incoming Call"), "Incoming Call")
        self.assertIsNone(t.find(["Incoming Call"], "(46) Discord | @Gerwen"))
        t.seen("discord_call", "Firefox", "Incoming Call")
        t.seen("discord_call", "Firefox", "Incoming Call")      # blinking: the same call
        self.assertEqual(ran, ["ring"])
        self.assertTrue(t.incoming_call)
        self.assertEqual(t.call_app, "Firefox")
        t.end("discord_call", "the words are gone")
        self.assertEqual(stopped, [True])
        self.assertFalse(t.incoming_call)

    def test_start_and_stop_actions_for_a_plain_trigger(self):
        rules = {"build": {"name": "Build done", "source": "notification", "match": "build finished, tests passed",
                           "start": "ring", "stop": "done", "seconds": 5}}
        T, t, ran, stopped = self.make(rules)
        t.notification("Terminal", "Build finished", "")
        t.end("build", "time is up")
        self.assertEqual(ran, ["ring", "done"])
        self.assertEqual(stopped, [])                          # not a call: nothing to stop ringing
        self.assertEqual(t.rules["build"]["match"], ["build finished", "tests passed"])

    def test_call_not_while_on_the_phone_and_builtin_ring(self):
        T, t, ran, _ = self.make(active=True)
        t.seen("discord_call", "Firefox", "Incoming Call")
        self.assertEqual(ran, [])
        T, t, ran, _ = self.make({"x": {"source": "window", "match": ["Calling"], "call": True}})
        t.seen("x", "Zoom", "Calling")
        self.assertEqual(ran, ["tone", "blink"])

    def test_pick_up_answers_in_the_window(self):
        T, t, ran, _ = self.make()
        pressed = []
        t.seen("discord_call", "Firefox", "Incoming Call")
        with mock.patch.object(T.focus, "press_in", lambda w, k: pressed.append((w, tuple(k))) or (True, "test")), \
                mock.patch.object(T.threading, "Thread", lambda target, args, daemon: types.SimpleNamespace(start=lambda: target(*args))):
            t.answered()
        self.assertEqual(pressed, [("Incoming Call", ("Control_L", "Return"))])
        self.assertFalse(t.incoming_call)

    def test_own_notifications_and_bad_rules(self):
        from cx300 import triggers as T
        rules = {"n": {"source": "notification", "match": ["test"], "start": "ring"}}
        _, t, ran, _ = self.make(rules)
        t.notification("CX300", "test", "")
        self.assertEqual(ran, [])
        with self.assertRaises(ValueError):
            T.clean_triggers({"x": {"source": "telepathy"}})
        with self.assertRaises(ValueError):
            T.clean_triggers({"Bad Id": {}})

    def test_config_round_trip(self):
        from cx300 import triggers as T
        cfg = {"triggers": T.clean_triggers(dict(T.PRESETS))}
        self.assertEqual(tomllib.loads(daemon.dump_config(cfg))["triggers"], cfg["triggers"])



class FocusTests(unittest.TestCase):
    """Answering in a window: X11 directly, Wayland via the desktop plus a virtual keyboard."""

    def env(self, **kw):
        base = {"XDG_SESSION_TYPE": "", "WAYLAND_DISPLAY": "", "DISPLAY": "", "XDG_CURRENT_DESKTOP": "",
                "HYPRLAND_INSTANCE_SIGNATURE": "", "SWAYSOCK": ""}
        base.update(kw)
        return mock.patch.dict("os.environ", {k: v for k, v in base.items()}, clear=False)

    def test_detects_session_and_desktop(self):
        from cx300 import focus as F
        with self.env(XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="KDE"):
            self.assertEqual((F.session(), F.desktop()), ("wayland", "kde"))
        with self.env(XDG_SESSION_TYPE="wayland", HYPRLAND_INSTANCE_SIGNATURE="x"):
            self.assertEqual(F.desktop(), "hyprland")
        with self.env(XDG_SESSION_TYPE="x11", DISPLAY=":0", XDG_CURRENT_DESKTOP="MATE"):
            self.assertEqual(F.session(), "x11")

    def test_wayland_presses_only_after_the_window_is_in_front(self):
        from cx300 import focus as F
        pressed = []
        with self.env(XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="KDE"), \
                mock.patch.object(F.uinput, "available", lambda: True), \
                mock.patch.object(F.uinput, "press", lambda *k: pressed.append(k) or True), \
                mock.patch.object(F.time, "sleep", lambda s: None), \
                mock.patch.dict(F.BACKENDS, {"kde": lambda t: (False, "no window shows it", None)}):
            ok, why = F.press_in("Incoming Call", ["Control_L", "Return"])
        self.assertFalse(ok)
        self.assertEqual(pressed, [])                       # never typed blind
        with self.env(XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="KDE"), \
                mock.patch.object(F.uinput, "available", lambda: True), \
                mock.patch.object(F.uinput, "press", lambda *k: pressed.append(k) or True), \
                mock.patch.object(F.time, "sleep", lambda s: None), \
                mock.patch.object(F, "_kde_restore", lambda prev: None), \
                mock.patch.dict(F.BACKENDS, {"kde": lambda t: (True, "KWin focused it", "42")}):
            ok, why = F.press_in("Incoming Call", ["Control_L", "Return"])
        self.assertTrue(ok)
        self.assertEqual(pressed, [("Control_L", "Return")])

    def test_unknown_wayland_desktop_says_so(self):
        from cx300 import focus as F
        with self.env(XDG_SESSION_TYPE="wayland", XDG_CURRENT_DESKTOP="Weston"):
            ok, why = F.press_in("Incoming Call", ["Return"])
        self.assertFalse(ok)
        self.assertIn("weston", why)

    def test_uinput_key_names(self):
        from cx300 import uinput as U
        self.assertEqual([U.code(k) for k in ("Control_L", "Return", "ctrl", "Escape", "q")], [29, 28, 29, 1, 16])
        self.assertIsNone(U.code("NoSuchKey"))

    def test_kwin_script_reports_back(self):
        from cx300 import focus as F
        js = F.KWIN_FIND % ('"incoming call"', F.BUS_NAME, F.BUS_NAME)
        self.assertIn("callDBus", js)
        self.assertIn("activeWindow", js)
        self.assertIn("activeClient", js)              # Plasma 5 too


class StorageTests(unittest.TestCase):
    """A full disk must never leave an empty or half config behind."""

    def test_atomic_write_keeps_old_file_on_error_and_makes_backup(self):
        import errno, tempfile
        from cx300 import storage
        with tempfile.TemporaryDirectory() as tmp:
            path = A.Path(tmp) / "config.toml"
            storage.atomic_write(path, "a = 1\n")
            storage.atomic_write(path, "a = 2\n", backup=True)
            self.assertEqual(path.read_text(), "a = 2\n")
            self.assertEqual((A.Path(tmp) / "config.toml.bak").read_text(), "a = 1\n")
            real_open = open
            def full(f, mode="r", *a, **k):
                if str(f).endswith(".tmp") and "w" in mode:
                    raise OSError(errno.ENOSPC, "No space left on device")
                return real_open(f, mode, *a, **k)
            with mock.patch("builtins.open", full):
                with self.assertRaises(OSError) as cm:
                    storage.atomic_write(path, "a = 3\n", backup=True)
            self.assertEqual(storage.explain(cm.exception), "the disk is full")
            self.assertEqual(path.read_text(), "a = 2\n")             # untouched
            self.assertFalse((A.Path(tmp) / "config.toml.tmp").exists())

    def test_load_config_falls_back_to_backup(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = A.Path(tmp) / "config.toml"
            path.write_text("")                                         # emptied by a full disk
            (A.Path(tmp) / "config.toml.bak").write_text('[keys]\nkey_1 = "@busy"\n')
            with mock.patch.object(daemon, "config_path", lambda: path), \
                    mock.patch.object(daemon, "log", lambda m: None):
                self.assertEqual(daemon.load_config()["keys"]["key_1"], "@busy")

    def test_failed_save_is_reported(self):
        import errno
        warned = []
        d = types.SimpleNamespace(cfg={"keys": {}}, save_failures=0, save_error=None, _warned=set(), panel=None)
        d.warn_user = lambda kind, text: warned.append((kind, text))
        def boom(*a, **k):
            raise OSError(errno.ENOSPC, "No space left on device")
        with mock.patch.object(daemon.storage, "atomic_write", boom), mock.patch.object(daemon, "log", lambda m: None):
            ok = daemon.Daemon.save_config(d)
        self.assertFalse(ok)
        self.assertEqual(d.save_failures, 1)
        self.assertIn("disk is full", d.save_error)
        self.assertEqual(warned[0][0], "save")


class SpeakerVolumeTests(unittest.TestCase):
    """Recorded on this phone: speakerphone volume up to the top and down again."""

    def test_speaker_scale_and_boost(self):
        from cx300.protocol import ReportParser, volume_step
        p = ReportParser(host_expected=True)
        p.prime(bytes.fromhex("0100000200d55a00"))
        seen = []
        for hx in ["0101000250d55a00", "01010002504e8000", "01010002503cb500", "0101000250ffff00",
                   "0101000251ffff00", "0101000252ffff00", "0101000251ffff00", "01010002504e4000"]:
            evs = p.feed(bytes.fromhex(hx))
            self.assertEqual(p.route, "speaker")              # 0x51/0x52 is still the speaker
            seen.append((volume_step(p.volume, p.route, p.boost), [e.name for e in evs]))
        self.assertEqual([s for s, _ in seen], [5, 6, 7, 8, 9, 10, 9, 4])
        self.assertIn("volume", seen[4][1])                   # the boost steps are volume changes
        self.assertNotIn("active_off", [n for _, ns in seen for n in ns])
        self.assertEqual(volume_step(0x5AD5 / 0xFFFF, "handset"), 7)


class DisplayLayoutTest(unittest.TestCase):
    """display() uses layout 4 (fields 5 and 7): layout 2's bottom field shows the end of a
    long text, layout 4's shows the start and the phone cuts it with "…" (seen on the phone)."""

    def phone(self):
        from cx300.device import CX300
        ph = CX300(heartbeat=False)
        ph.sent = []
        ph.write = ph.sent.append
        return ph

    def test_two_lines_use_layout_4(self):
        ph = self.phone()
        ph.display("Now playing", "Bohemian Rhapsody")
        self.assertEqual(ph.sent[0], bytes([0x13, 0x05 | 4 << 3]))
        fields = [p[1] for p in ph.sent if p[0] == 0x14]
        self.assertEqual(fields, [5, 6, 7])

    def test_set_line_keeps_the_other_line(self):
        ph = self.phone()
        ph.display("top", "bottom")
        ph.sent.clear()
        ph.set_line(1, "new bottom")
        self.assertEqual([p[1] for p in ph.sent if p[0] == 0x14], [7])
        self.assertEqual(ph._fields[5], "top")


class SettingsMenuTest(unittest.TestCase):
    """The phone's own settings menu, replayed from what was measured on the phone."""

    def ev(self, name, key=None, released=False, volume=0.0):
        return types.SimpleNamespace(name=name, key=key, released=released, volume=volume)

    def test_start_report(self):
        from cx300.protocol import settings_menu
        self.assertTrue(settings_menu(bytes.fromhex("0100060001ffff00")))      # measured
        self.assertFalse(settings_menu(bytes.fromhex("0100000000d55a00")))     # normal start
        self.assertFalse(settings_menu(bytes.fromhex("0100030000000000")))     # another key
        self.assertFalse(settings_menu(None))

    def test_short_press_after_power_on(self):
        from cx300.protocol import SettingsMenu
        m = SettingsMenu()
        self.assertIsNone(m.connected(bytes.fromhex("0100000000000000"), 0))
        self.assertEqual(m.event(self.ev("key_5", "5"), uptime=1.2, now=1), "opening")
        self.assertEqual(m.event(self.ev("key_5_up", "5", released=True), 1.5, 1.3), "ignore")
        self.assertEqual(m.connected(bytes.fromhex("0100000000000000"), 9), "inside")   # restarted
        self.assertIsNone(m.event(self.ev("hook_up"), 3, 10))
        self.assertEqual(m.event(self.ev("volume", volume=1.0), 24, 31), "left")         # left with *
        self.assertFalse(m.inside)

    def test_started_straight_into_the_menu(self):
        from cx300.protocol import SettingsMenu
        m = SettingsMenu()                     # measured: no key 5 seen, no restart, volume 0
        self.assertIsNone(m.connected(bytes.fromhex("0100000000000000"), 0))
        self.assertEqual(m.check(0.0), "inside")
        self.assertIsNone(m.check(0.0))                                             # once
        self.assertEqual(m.event(self.ev("volume", volume=1.0), 19, 18), "left")

    def test_normal_start_is_not_the_menu(self):
        from cx300.protocol import SettingsMenu
        m = SettingsMenu()
        m.connected(bytes.fromhex("0100000000000000"), 0)
        self.assertIsNone(m.event(self.ev("volume", volume=1.0), 1.5, 1.5))      # volume came
        self.assertIsNone(m.check(1.0))

    def test_short_visit_left_before_the_check(self):
        from cx300.protocol import SettingsMenu
        m = SettingsMenu()                     # measured: volume came back 7 s after power-on
        m.connected(bytes.fromhex("0100000000000000"), 0)
        self.assertEqual(m.event(self.ev("volume", volume=1.0), uptime=7.5, now=5), "left")
        self.assertIsNone(m.check(1.0))

    def test_key_5_later_is_a_normal_key(self):
        from cx300.protocol import SettingsMenu
        m = SettingsMenu()
        m.connected(bytes.fromhex("0100000001ffff00"), 0)
        self.assertIsNone(m.event(self.ev("key_5", "5"), uptime=80, now=80))
        self.assertIsNone(m.connected(bytes.fromhex("0100000000000000"), 200))  # plain replug later

    def test_key_5_is_ignored_while_the_menu_starts(self):
        from cx300.protocol import SettingsMenu
        d = daemon.Daemon.__new__(daemon.Daemon)
        d.menu = SettingsMenu()
        d.menu.connected(bytes.fromhex("0100060001ffff00"), 0)
        d.run_binding = mock.Mock()
        with mock.patch.object(daemon, "log"):
            d.handle(self.ev("key_5", "5"))
        d.run_binding.assert_not_called()


class CardProfileTest(unittest.TestCase):
    """After a replug PulseAudio switches the phone's card on again; with our own module sink
    the daemon switches it off (both can't use the device). Output as pactl prints it here."""

    MODULES = ("51\tmodule-alsa-sink\tdevice=plughw:CARD=CX300 sink_name=cx300_uit\t\n"
               "53\tmodule-alsa-source\tdevice=plughw:CARD=CX300 source_name=cx300_in\t\n")
    CARDS = ("Card #0\n\tName: alsa_card.pci-0000_00_1b.0\n\tActive Profile: output:analog-stereo\n"
             "Card #5\n\tName: alsa_card.usb-Polycom__Inc._Polycom_CX300_41471109122-00\n"
             "\tActive Profile: {profile}\n")

    def run_with(self, modules, profile):
        from cx300 import audio
        calls = []

        def out(cmd):
            calls.append(cmd)
            if cmd[:3] == ["pactl", "list", "short"]:
                return modules
            if cmd[:3] == ["pactl", "list", "cards"]:
                return self.CARDS.format(profile=profile)
            return ""
        with mock.patch.object(audio, "_out", out):
            result = audio.card_profile_off()
        return result, [c for c in calls if "set-card-profile" in c]

    def test_switched_on_after_replug(self):
        result, sets = self.run_with(self.MODULES, "output:analog-stereo+input:mono-fallback")
        self.assertEqual(sets, [["pactl", "set-card-profile",
                                 "alsa_card.usb-Polycom__Inc._Polycom_CX300_41471109122-00", "off"]])
        self.assertIn("-> off", result)

    def test_already_off(self):
        self.assertEqual(self.run_with(self.MODULES, "off"), (None, []))

    def test_without_our_sink_the_card_stays(self):
        # PipeWire, or auto_load off: the card IS the phone's sound device
        self.assertEqual(self.run_with("12\tmodule-udev-detect\t\n", "output:analog-stereo"), (None, []))

    def test_other_cards_are_left_alone(self):
        result, sets = self.run_with(self.MODULES, "off")
        self.assertFalse(any("pci-0000" in " ".join(c) for c in sets))


class ScreenLayoutTest(unittest.TestCase):
    """The panel's screens: two lines, four corners, lines with a text at the top right."""

    def phone(self):
        from cx300.device import CX300
        ph = CX300(heartbeat=False)
        ph.sent = []
        ph.write = ph.sent.append
        return ph

    def fields(self, ph):
        return [p[1] for p in ph.sent if p[0] == 0x14]

    def test_corners_use_layout_1_fields_1_to_4(self):
        ph = self.phone()
        ph.show_screen("corners", ["TL", "TR", "BL", "BR"])
        self.assertEqual(ph.sent[0], bytes([0x13, 0x05 | 1 << 3]))
        self.assertEqual(self.fields(ph), [1, 3, 2, 4])           # only these: others bring back the phone's own screen
        self.assertEqual(ph._fields, {1: "TL", 3: "TR", 2: "BL", 4: "BR"})

    def test_lines_right_and_lines(self):
        ph = self.phone()
        ph.show_screen("lines_right", ["Ready", "12:34", "Discord"])
        self.assertEqual(ph.sent[0], bytes([0x13, 0x05 | 7 << 3]))
        self.assertEqual(self.fields(ph), [5, 9, 10])
        ph.sent.clear()
        ph.show_screen("lines", ["a", "b"])
        self.assertEqual(self.fields(ph), [5, 6, 7])

    def test_unknown_screen(self):
        with self.assertRaises(ValueError):
            self.phone().show_screen("diagonal", ["x"])

    def test_daemon_saves_and_shows_a_layout(self):
        from cx300.protocol import SCREENS
        d = daemon.Daemon.__new__(daemon.Daemon)
        d.disp = {"idle": ["Ready", ""]}
        d.keys, d.audio, d._shown = {}, {}, None
        d.save_config = lambda: True
        d.show_state = lambda: None
        d.apply_audio = lambda: None
        with mock.patch.object(daemon, "log"):
            daemon.Daemon.update_config(d, {"display": {"idle": ["a", "b", "c", "d", "e"], "idle_layout": "corners",
                                                         "active_layout": "nonsense"}})
        self.assertEqual(d.disp["idle"], ["a", "b", "c", "d"])
        self.assertEqual(d.disp["idle_layout"], "corners")
        self.assertNotIn("active_layout", d.disp)
        self.assertIn("corners", SCREENS)
        with mock.patch.object(daemon, "log"):
            daemon.Daemon.update_config(d, {"display": {"active_layout": "corners"}})
        self.assertEqual(d.disp["active_layout"], "lines_right")       # no corners during a call
