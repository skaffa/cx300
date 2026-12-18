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


class CallTests(unittest.TestCase):
    """Ring the phone while an app rings (Discord's tab title 'Incoming Call')."""

    def make(self, active=False, actions=None):
        import threading
        from cx300 import calls as C
        ran, stopped = [], []
        d = types.SimpleNamespace(
            cfg={"calls": {}, "actions": actions if actions is not None else {"ring": {"name": "Ring", "steps": []}}},
            phone=types.SimpleNamespace(active=active),
            actions=types.SimpleNamespace(run=lambda i, src: ran.append(i), custom_display=False),
            sounds=types.SimpleNamespace(stop_all=lambda only_ringing=False: stopped.append(only_ringing),
                                         resolve=lambda s: s, play=lambda *a, **k: ran.append("tone"),
                                         blink=lambda *a, **k: ran.append("blink")),
            on_variables_changed=lambda: None, show_state=lambda: None)
        c = C.Calls.__new__(C.Calls)                 # without its background threads
        c.d, c.log, c.lock, c.call, c._silenced = d, (lambda m: None), threading.Lock(), None, set()
        return C, c, ran, stopped

    def test_title_starts_ringing_once_and_ends_when_gone(self):
        C, c, ran, stopped = self.make()
        self.assertEqual(c.match_title("Incoming Call"), "Incoming Call")
        self.assertIsNone(c.match_title("(46) Discord | @Gerwen"))
        c.seen("Firefox", "Incoming Call", "title")
        c.seen("Firefox", "Incoming Call", "title")          # blinking: still the same call
        self.assertEqual(ran, ["ring"])
        self.assertTrue(c.incoming)
        c.end("the app stopped ringing")
        self.assertEqual(stopped, [True])
        self.assertFalse(c.incoming)

    def test_no_ring_while_already_on_the_phone(self):
        C, c, ran, _ = self.make(active=True)
        c.seen("Firefox", "Incoming Call", "title")
        self.assertEqual(ran, [])

    def test_builtin_ring_without_action(self):
        C, c, ran, _ = self.make(actions={})
        c.d.cfg["calls"]["action"] = ""
        c.seen("Firefox", "Incoming Call", "title")
        self.assertEqual(ran, ["tone", "blink"])

    def test_pick_up_answers_in_the_app(self):
        C, c, ran, _ = self.make()
        pressed = []
        c.seen("Firefox", "Incoming Call", "title")
        with mock.patch.object(C.x11, "available", lambda: True), \
                mock.patch.object(C.x11, "press_in", lambda t, *k: pressed.append((t, k)) or True), \
                mock.patch.object(C.threading, "Thread", lambda target, args, daemon: types.SimpleNamespace(start=lambda: target(*args))):
            c.answered()
        self.assertEqual(pressed, [("Incoming Call", ("Control_L", "Return"))])
        self.assertFalse(c.incoming)

    def test_notification_words(self):
        C, c, ran, _ = self.make()
        c.d.cfg["calls"]["notifications"] = ["is calling"]
        c._notification("Signal", "Alice is calling", "")
        self.assertEqual(ran, ["ring"])
        C2, c2, ran2, _ = self.make()
        c2._notification("Signal", "New message", "hi")
        self.assertEqual(ran2, [])
