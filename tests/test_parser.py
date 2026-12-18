"""Parser tests using reports recorded on a real CX300 R2 (see tools/verify.py).

Run:  python -m unittest discover -s tests      (or: uv run python -m unittest discover -s tests)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cx300.protocol import HOLD_DEBOUNCE, ReportParser, parse_log_page  # noqa: E402

IDLE_HOST = "01 00 00 02 00 3C B5 00"
HANDSET_HOST = "01 01 00 02 40 D5 5A 00"


def b(h: str) -> bytes:
    return bytes.fromhex(h)


def run(parser: ReportParser, reports, start=0.0, step=0.05):
    """Feed reports with fake timestamps; return list of event-name lists per report."""
    out = []
    t = start
    for r in reports:
        out.append([e.name for e in parser.feed(b(r), now=t)])
        t += step
    return out, t


class HostModeTests(unittest.TestCase):
    """Heartbeat running: byte 3 has 0x02."""

    def parser(self, initial: str) -> ReportParser:
        p = ReportParser()
        p.prime(b(initial))
        return p

    def test_pickup_and_hangup(self):
        p = self.parser(IDLE_HOST)
        evs, t = run(p, ["01 03 00 02 40 D5 5A 00", HANDSET_HOST, IDLE_HOST])
        self.assertEqual(evs[0], ["active_on", "hook_up"])
        self.assertEqual(evs[1], [])
        self.assertEqual(evs[2], ["hook_down", "active_off"])
        self.assertEqual(p.poll(now=t + 1), [], "hook flash must not produce a Hold event")

    def test_speaker_while_holding_handset_keeps_audio_active(self):
        p = self.parser(HANDSET_HOST)
        evs, _ = run(p, ["01 01 00 02 50 3C B5 00", HANDSET_HOST, IDLE_HOST])
        self.assertEqual(evs[0], ["hook_down", "speaker"])   # handset no longer the device...
        self.assertNotIn("active_off", evs[0])                # ...but audio stays live
        self.assertEqual(evs[1], ["hook_up"])
        self.assertEqual(evs[2], ["hook_down", "active_off"])

    def test_speaker_with_handset_down(self):
        p = self.parser(IDLE_HOST)
        evs, _ = run(p, ["01 01 00 02 50 3C B5 00", IDLE_HOST])
        self.assertEqual(evs[0], ["active_on", "speaker"])
        self.assertEqual(evs[1], ["active_off"])
        self.assertFalse(p.active)

    def test_hangup_with_hook_flash_and_headset_fallback(self):
        p = self.parser(HANDSET_HOST)
        evs, t = run(p, ["01 03 00 02 40 D5 5A 00", HANDSET_HOST,
                         "01 00 00 02 00 4E 40 00", "01 01 00 02 60 4E 40 00"])
        self.assertEqual(evs[2], ["hook_down", "active_off"])
        self.assertEqual(evs[3], ["active_on", "headset"])
        self.assertEqual(p.poll(now=t + 1), [], "hook flash must not produce a Hold event")

    def test_real_hold_press(self):
        p = self.parser(HANDSET_HOST)
        run(p, ["01 03 00 02 40 D5 5A 00", HANDSET_HOST])
        self.assertEqual(p.poll(now=0.1), [])
        self.assertEqual([e.name for e in p.poll(now=HOLD_DEBOUNCE + 0.01)], ["hold"])

    def test_mute_off_hook(self):
        p = self.parser(IDLE_HOST)
        evs, _ = run(p, [HANDSET_HOST, "01 11 00 02 40 D5 5A 00",
                         "01 11 00 02 40 D5 5A 01", "01 01 00 02 40 D5 5A 01",
                         "01 11 00 02 40 D5 5A 00"])
        self.assertEqual(evs[0], ["active_on", "hook_up"])
        self.assertEqual(evs[1], [])
        self.assertEqual(evs[2], ["mute_on"])
        self.assertEqual(evs[3], [])
        self.assertEqual(evs[4], ["mute_off"])

    def test_startup_state_from_prime(self):
        p = self.parser("01 01 00 02 40 D5 5A 00")
        self.assertTrue(p.active)
        self.assertTrue(p.offhook)
        self.assertEqual(p.route, "handset")


class RecordedLeftoversTests(unittest.TestCase):
    """Reports recorded with tools/leftovers.py."""

    def test_long_press(self):
        p = ReportParser(host_expected=True)
        p.prime(b("01 00 00 02 00 4e 40 00"))
        evs, _ = run(p, ["01 00 02 02 00 4e 40 00", "01 08 02 02 00 4e 40 00",
                         "01 00 00 02 00 4e 40 00"])
        self.assertEqual(evs, [["key_1"], ["key_1_long"], ["key_1_up"]])

    def test_long_event_key(self):
        p = ReportParser(host_expected=True)
        p.prime(b("01 00 00 02 00 4e 40 00"))
        p.feed(b("01 00 0c 02 00 4e 40 00"))
        ev = p.feed(b("01 08 0c 02 00 4e 40 00"))[0]
        self.assertEqual((ev.key, ev.long), ("hash", True))

    def test_volume_steps(self):
        p = ReportParser(host_expected=True)
        p.prime(b("01 00 00 02 00 d5 5a 01"))
        evs, _ = run(p, ["01 00 00 02 00 4e 80 01", "01 00 00 02 00 3c b5 01",
                         "01 00 00 02 00 ff ff 01"])
        self.assertEqual(evs, [["volume"], ["volume"], ["volume"]])
        self.assertEqual(p.volume, 1.0)

    def test_device_switch_is_not_a_volume_event(self):
        p = ReportParser(host_expected=True)
        p.prime(b("01 00 00 02 00 d5 5a 00"))
        evs, _ = run(p, ["01 01 00 02 40 4e 40 00"])
        self.assertEqual(evs, [["active_on", "hook_up"]])

    def test_mic_open(self):
        p = ReportParser(host_expected=True)
        p.prime(b("01 00 00 02 00 4e 40 00"))
        evs, _ = run(p, ["01 00 00 03 00 4e 40 00", "01 00 00 02 00 4e 40 00"])
        self.assertEqual(evs, [["mic_open"], ["mic_closed"]])


class LogPageTests(unittest.TestCase):
    """Feature report 0x03 pages recorded with tools/log_dump.py."""

    LOG = ("06 01 04 67 af 55 01 47 00 00 00 47 00 33 00 a6 a7 55 01 46 00 32 00 54 88 55 01 "
           "45 00 33 00 54 88 55 01 44 00 33 00 72 ec 50 01 43 00 32 00 24 cd 50 01 "
           "42 00 33 00 24 cd 50 01 00 00 00 00")
    STATUS = ("07 01 04 33 88 55 01 44 00 00 00 03 11 03 aa 07 0d aa aa 79 6c 55 01 fc ff ff ff "
              "92 42 55 01 03 50 00 00 00 00 00 00 a5 38 55 01 0c 00 00 00 01 70 00 00 "
              "00 00 00 00 48 1f 00 00 b2 00 00 00")

    def test_log_page(self):
        uptime, newest, entries = parse_log_page(b(self.LOG))
        self.assertEqual((uptime, newest), (22392679, 71))
        self.assertEqual([(e.index, e.code) for e in entries[:3]],
                         [(71, 0x33), (70, 0x32), (69, 0x33)])
        # mic opened 10.0 s and closed 2.0 s before the read (3 s recording + 5 s idle)
        self.assertEqual(uptime - entries[1].time_ms, 10003)
        self.assertEqual(uptime - entries[0].time_ms, 1985)

    def test_status_page_is_not_a_log(self):
        self.assertIsNone(parse_log_page(b(self.STATUS)))


class CharsetTests(unittest.TestCase):
    """Spot checks of the measured character table (tools/charset_film.py)."""

    def test_known(self):
        from cx300 import charset
        for ch in "aé€жΩא↖⇒┏▁●★☎ⓐ③":
            self.assertEqual(charset.status(ch), "ok", ch)
        for ch in "→✓┌▄█Ա😀":
            self.assertEqual(charset.status(ch), "box", ch)
        self.assertIsNone(charset.status("\u0800"))     # not tested

    def test_helpers(self):
        from cx300 import charset
        self.assertEqual(charset.missing("a → b → ✓"), ["→", "✓"])
        self.assertEqual(charset.replace_missing("✓ ok", "v"), "v ok")


class StartupTests(unittest.TestCase):
    """Bug seen on a real phone: daemon started while the phone was not (yet) in host mode,
    the handset on the hook and its volume in bytes 5-6 -> "Handset" shown, mic live."""

    NOT_YET_HOST = "01 00 00 00 00 D5 5A 00"

    def test_heartbeat_never_uses_volume_guess(self):
        p = ReportParser(host_expected=True)
        p.prime(b(self.NOT_YET_HOST))
        self.assertFalse(p.active)
        self.assertIsNone(p.route)

    def test_then_host_mode_report_still_works(self):
        p = ReportParser(host_expected=True)
        p.prime(b(self.NOT_YET_HOST))
        evs, _ = run(p, [HANDSET_HOST, IDLE_HOST])
        self.assertEqual(evs[0], ["active_on", "hook_up"])
        self.assertEqual(evs[1], ["hook_down", "active_off"])

    def test_reset_keeps_host_expected(self):
        p = ReportParser(host_expected=True)
        p.reset()
        self.assertTrue(p.host_expected)


class LegacyModeTests(unittest.TestCase):
    """No heartbeat: byte 3 is 0x00, state only from the route id in bytes 5-6."""

    def test_hook_from_route_id(self):
        p = ReportParser()
        p.prime(b("01 00 00 00 00 3C B5 00"))
        evs, _ = run(p, ["01 01 00 00 40 D5 5A 00", "01 00 00 00 00 D5 5A 00",
                         "01 00 00 00 00 3C B5 00"])
        self.assertEqual(evs[0], ["active_on", "hook_up"])
        self.assertEqual(evs[1], [])
        self.assertEqual(evs[2], ["hook_down", "active_off"])

    def test_keys(self):
        p = ReportParser()
        p.prime(b("01 00 00 00 00 3C B5 00"))
        codes = {"02": "key_1", "0A": "key_9", "01": "key_0", "0B": "key_star", "0C": "key_hash"}
        for code, name in codes.items():
            evs, _ = run(p, [f"01 00 {code} 00 00 3C B5 00", "01 00 00 00 00 3C B5 00"])
            self.assertEqual(evs, [[name], [name + "_up"]])

    def test_redial_delete(self):
        p = ReportParser()
        p.prime(b("01 00 00 00 00 3C B5 00"))
        evs, _ = run(p, ["01 04 00 00 00 3C B5 00", "01 00 00 00 00 3C B5 00",
                         "01 20 00 00 00 3C B5 00", "01 00 00 00 00 3C B5 00"])
        self.assertEqual(evs, [["redial"], [], ["delete"], []])


if __name__ == "__main__":
    unittest.main()


class RoutingTests(unittest.TestCase):
    """Moving program sound to the phone (Discord in Firefox ignores the chosen device)."""

    SINKS = ("0\talsa_output.pci-0000_00_1b.0.analog-stereo\tmodule-alsa-card.c\ts16le 2ch 48000Hz\tRUNNING\n"
             "11\tcx300_uit\tmodule-alsa-sink.c\ts16le 1ch 16000Hz\tSUSPENDED\n")
    INPUTS = ("Sink Input #1255\n\tDriver: protocol-native.c\n\tSink: 0\n\tProperties:\n"
              "\t\tmedia.name = \"Playback Stream\"\n\t\tapplication.name = \"java\"\n\n"
              "Sink Input #1302\n\tDriver: protocol-native.c\n\tSink: 0\n\tProperties:\n"
              "\t\tmedia.name = \"(42) Discord | Friends\"\n\t\tapplication.name = \"Firefox\"\n\n"
              "Sink Input #1310\n\tSink: 11\n\tProperties:\n"
              "\t\tmedia.name = \"YouTube\"\n\t\tapplication.name = \"Firefox\"\n")

    def setUp(self):
        from unittest import mock
        from cx300 import audio
        self.audio = audio
        out = lambda cmd: self.SINKS if cmd[:4] == ["pactl", "list", "short", "sinks"] else (
            self.INPUTS if cmd[:3] == ["pactl", "list", "sink-inputs"] else "")
        from cx300 import daemon
        self.p = [mock.patch.object(audio, "_out", out),
                  mock.patch.object(audio, "default", lambda kind: "alsa_output.pci-0000_00_1b.0.analog-stereo"),
                  mock.patch.object(daemon, "log", lambda msg: None)]   # keep the real log clean
        for p in self.p:
            p.start()
        self.moves = []
        self.p.append(mock.patch.object(audio, "move_stream", lambda i, s: self.moves.append((i, s))))
        self.p[-1].start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_streams_parsed(self):
        s = self.audio.streams()
        self.assertEqual([(x["index"], x["sink"], x["app"]) for x in s],
                         [("1255", "alsa_output.pci-0000_00_1b.0.analog-stereo", "java"),
                          ("1302", "alsa_output.pci-0000_00_1b.0.analog-stereo", "Firefox"),
                          ("1310", "cx300_uit", "Firefox")])
        self.assertEqual(s[1]["name"], "(42) Discord | Friends")

    def _daemon(self):
        import types
        from cx300 import daemon
        fake = types.SimpleNamespace(audio={"route_streams": ["Discord"]}, _names=("cx300_in", "cx300_uit"),
                                     _route_apps=set(), phone=types.SimpleNamespace(is_open=True, active=True))
        return daemon.Daemon.route_streams, fake

    def test_in_use_moves_discord_to_phone_and_other_tab_off_it(self):
        route, d = self._daemon()
        route(d)
        self.assertEqual(self.moves, [("1302", "cx300_uit"),
                                      ("1310", "alsa_output.pci-0000_00_1b.0.analog-stereo")])

    def test_idle_keeps_discord_on_computer(self):
        route, d = self._daemon()
        d.phone.active = False
        route(d)
        self.assertEqual(self.moves, [("1310", "alsa_output.pci-0000_00_1b.0.analog-stereo")])

    def test_pinned_stream_logged_once_and_not_retried(self):
        """A stream its program pinned to a device (DONT_MOVE) is reported once, not retried."""
        from unittest import mock
        from cx300 import daemon
        tries, lines = [], []
        def move(i, s):
            tries.append((i, s))
            return "Invalid argument" if i == "1302" else None
        with mock.patch.object(self.audio, "move_stream", move), \
                mock.patch.object(daemon, "log", lines.append):
            route, d = self._daemon()
            route(d)
            route(d)
        self.assertEqual(tries.count(("1302", "cx300_uit")), 1)
        stuck = [l for l in lines if "can't be moved" in l]
        self.assertEqual(len(stuck), 1)
        self.assertIn("Invalid argument", stuck[0])
        self.assertFalse(any("-> the phone" in l for l in lines))

    def test_off_when_list_empty(self):
        route, d = self._daemon()
        d.audio["route_streams"] = []
        route(d)
        self.assertEqual(self.moves, [])


class TeachBrowsersTests(unittest.TestCase):
    """Firefox re-reads its device list while the phone is the default, then it's put back."""

    def run_teach(self, default_sink, fail_load=False):
        from unittest import mock
        from cx300 import audio
        calls, state = [], {"sink": default_sink}
        def out(cmd):
            calls.append(cmd[1])
            if cmd[1] == "load-module":
                if fail_load:
                    raise RuntimeError("boom")
                return "55\n"
            return ""
        def set_default(kind, name):
            calls.append(f"default={name}")
            state["sink"] = name
        with mock.patch.object(audio, "_out", out), \
                mock.patch.object(audio, "default", lambda kind: state["sink"]), \
                mock.patch.object(audio, "set_default", set_default):
            try:
                done = audio.teach_browsers("cx300_uit", hold=0)
            except RuntimeError:
                done = "raised"
        return done, calls, state["sink"]

    def test_order_and_restore(self):
        done, calls, final = self.run_teach("alsa_output.pc")
        self.assertTrue(done)
        self.assertEqual(calls, ["default=cx300_uit", "load-module", "unload-module",
                                 "default=alsa_output.pc"])
        self.assertEqual(final, "alsa_output.pc")

    def test_default_restored_on_error(self):
        done, calls, final = self.run_teach("alsa_output.pc", fail_load=True)
        self.assertEqual(done, "raised")
        self.assertEqual(final, "alsa_output.pc")

    def test_nothing_when_phone_already_default(self):
        done, calls, _ = self.run_teach("cx300_uit")
        self.assertFalse(done)
        self.assertEqual(calls, [])


class HeldKeyTests(unittest.TestCase):
    """A key with a held command: the normal command waits for release."""

    def setUp(self):
        import types
        from unittest import mock
        from cx300 import daemon
        from cx300.protocol import Event
        self.ran = []
        self.p = [mock.patch.object(daemon, "run_cmd", lambda c: c and self.ran.append(c)),
                  mock.patch.object(daemon, "log", lambda m: None)]
        for x in self.p:
            x.start()
        self.d = types.SimpleNamespace(panel=None, keys={"key_1": "short", "key_1_long": "long", "key_2": "two"},
                                       apply_audio=lambda: None, show_state=lambda: None,
                                       _route_evt=types.SimpleNamespace(set=lambda: None),
                                       run_binding=lambda c, src="": daemon.run_cmd(c),
                                       menu=__import__("cx300.protocol").protocol.SettingsMenu())
        self.handle = lambda name: daemon.Daemon.handle(self.d, Event(name, False, False, False, None))

    def tearDown(self):
        for x in self.p:
            x.stop()

    def test_short_press_runs_on_release(self):
        self.handle("key_1")
        self.assertEqual(self.ran, [])
        self.handle("key_1_up")
        self.assertEqual(self.ran, ["short"])

    def test_hold_runs_only_long(self):
        for n in ("key_1", "key_1_long", "key_1_up"):
            self.handle(n)
        self.assertEqual(self.ran, ["long"])

    def test_key_without_long_runs_on_press(self):
        self.handle("key_2")
        self.assertEqual(self.ran, ["two"])
        self.handle("key_2_up")
        self.assertEqual(self.ran, ["two"])


class UnknownBitTests(unittest.TestCase):
    def test_ff1e_is_reported(self):
        from cx300.protocol import ReportParser
        p = ReportParser(host_expected=True)
        p.prime(bytes.fromhex("0100000201ffff00"))
        names = [e.name for e in p.feed(bytes.fromhex("0140000201ffff00"))]
        self.assertEqual(names, ["ff1e_on"])
        names = [e.name for e in p.feed(bytes.fromhex("0100000201ffff00"))]
        self.assertEqual(names, ["ff1e_off"])
