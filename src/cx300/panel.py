"""Local control panel for cx300d: a small web server inside the daemon.

Open it with `cx300 panel`. It listens on 127.0.0.1 only, and every API call needs the
token that the daemon writes to ~/.config/cx300/panel.token at start-up (key mappings run
shell commands, so a random web page must not be able to change them). Requests with a
foreign Host or Origin header are refused as well.
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlparse

from . import actions as A
from . import protocol as P
from .device import CX300Error, describe_devices
from .languages import get_languages
from ._panel_page import PAGE

if TYPE_CHECKING:
    from .daemon import Daemon

TOKEN_FILE = Path("~/.config/cx300/panel.token").expanduser()
DEFAULT_PORT = 8300


class Panel:
    def __init__(self, daemon: "Daemon", port: int = DEFAULT_PORT):
        self.daemon = daemon
        self.port = port
        self.token = secrets.token_urlsafe(18)
        self.listeners: list[queue.Queue] = []
        self.lock = threading.Lock()

    # ---- life cycle ----
    def start(self) -> None:
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(f"{self.port} {self.token}\n")
        panel = self

        class Handler(_Handler):
            pass
        Handler.panel = panel
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    # ---- live events ----
    def broadcast(self, kind: str, **data) -> None:
        msg = json.dumps({"type": kind, "time": time.strftime("%H:%M:%S"), **data})
        with self.lock:
            for q in list(self.listeners):
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    pass

    # ---- state for the page ----
    def state(self) -> dict:
        d = self.daemon
        ph = d.phone
        fields = dict(getattr(ph, "_fields", {}))
        return {
            "connected": ph.is_open,
            "active": ph.active, "route": ph.route, "muted": ph.muted,
            "volume": ph.volume, "volume_step": ph.volume_step, "mic_open": ph.mic_open,
            "display": [fields.get(5, ""), fields.get(10, "")],
            "presence": d.lights.get("presence", "off"),
            "message_led": bool(d.lights.get("message", False)),
            "language": ph.language,
            "phones": describe_devices(),
            "phone_path": ph.path if ph.is_open else None,
            "phone_choice": d.device.get("path", "auto"),
            "info": d.info,
            "audio": d.audio_state(),
            "config": {
                "keys": d.keys,
                "display": {"idle": d.disp.get("idle", ["", ""]),
                            "active": d.disp.get("active", ["", ""])},
                "audio": {k: d.audio.get(k, v) for k, v in
                          (("control", True), ("mute_sink_on_hook", True),
                           ("keep_system_default", True), ("teach_browsers", True))},
            },
            "events": P.ALL_EVENTS,
            "storage": {"free_mb": d.disk_free_mb, "low": d.disk_low, "save_error": d.save_error},
            "actions": d.cfg.get("actions", {}),
            "variables": {"defaults": d.cfg.get("variables", {}), "values": dict(d.actions.values)},
            "triggers": {tid: {**t, "active": tid in d.triggers.active,
                               "app": d.triggers.active.get(tid, {}).get("app", "")}
                         for tid, t in d.cfg.get("triggers", {}).items()},
            "x11": __import__("cx300.x11").x11.available(),
            "steps": A.STEPS,
            "builtins": d.values.listing(),
            "command_variables": {n: {**spec, "value": d.values.command(n)}
                                  for n, spec in d.cfg.get("command_variables", {}).items()},
            "presence_names": [n for n in P.PRESENCE],
            "languages": get_languages(),
        }

    # ---- actions from the page ----
    def action(self, a: dict) -> dict:
        d, ph, kind = self.daemon, self.daemon.phone, a.get("action")
        failures = d.save_failures
        try:
            if kind == "display":
                ph.display(str(a.get("top", "")), str(a.get("bottom", "")))
            elif kind == "restore_display":
                d.show_state()
            elif kind == "presence":
                if a["name"] not in P.PRESENCE:
                    raise ValueError(f"unknown colour {a['name']!r}")
                d.lights["presence"] = a["name"]          # saved, and set on every connect
                d.save_config()
                if ph.is_open:
                    ph.set_presence(a["name"])
            elif kind == "message_led":
                d.lights["message"] = bool(a["on"])
                d.save_config()
                if ph.is_open:
                    ph.set_message_led(d.lights["message"])
            elif kind == "mute":
                ph.set_mute(bool(a["on"]))
            elif kind == "call":
                ph.set_call(bool(a["on"]))
            elif kind == "language":
                d.device["language"] = a["code"]
                used = ph.set_language(a["code"])
                d.save_config()
                return {"ok": True, "used": used}
            elif kind == "set_default":
                which = a["kind"]
                if which not in ("sink", "source"):
                    raise ValueError("kind must be sink or source")
                from . import audio
                if audio._is_cx300(a["name"]) and d.audio.get("keep_system_default", True):
                    return {"ok": False, "error": "The phone can only be the system default with "
                            "'Keep the phone off the system default devices' switched off."}
                audio.set_default(which, a["name"])
            elif kind == "select_phone":
                path = str(a.get("path") or "auto")
                d.device["path"] = path
                d.save_config()
                ph.requested_path = None if path == "auto" else path
                ph.close()                     # the daemon reconnects to the chosen phone
            elif kind == "phone_audio":
                which = a["kind"]              # "sink" or "source"
                if which not in ("sink", "source"):
                    raise ValueError("kind must be sink or source")
                d.audio[which] = str(a.get("name") or "auto")
                d.save_config()
                d._applied = None
                d.apply_audio()
            elif kind == "reload_audio":
                from . import audio
                src, sink = audio.reload()
                d._applied = None
                d.apply_audio()
                if not (src and sink):
                    return {"ok": False, "error": "The phone's sound card wasn't found. Is it plugged "
                            "in? (check: cat /proc/asound/cards)"}
            elif kind == "test_command":
                d.run_binding(a.get("command"), "test from the panel")
            elif kind == "run_action":
                if not d.actions.run(str(a.get("id", "")), "run from the panel"):
                    return {"ok": False, "error": f"no action called {a.get('id')!r} (save it first)"}
            elif kind == "test_trigger":
                d.triggers.fire(str(a.get("id", "")))
            elif kind == "run_steps":           # try an action before saving it
                d.actions.run_steps(A.clean_steps(a.get("steps", [])), str(a.get("name") or "test"))
            elif kind == "refresh_variable":
                d.values.forget(str(a.get("name", "")))
                return {"ok": True, "value": d.values.command(str(a.get("name", "")))}
            elif kind == "preview":              # fill {name}s for the panel's previews
                return {"ok": True, "texts": [d.actions.fill(str(t)) for t in a.get("texts", [])][:20]}
            elif kind == "set_variable":
                d.actions.set(str(a.get("name", "")), a.get("value"))
            elif kind == "save":
                d.update_config(a.get("config", {}))
            else:
                return {"ok": False, "error": f"unknown action {kind!r}"}
        except CX300Error as e:
            return {"ok": False, "error": f"The phone didn't respond: {e}"}
        except (KeyError, ValueError) as e:
            return {"ok": False, "error": str(e)}
        if d.save_failures != failures:                  # a settings save failed in this action
            return {"ok": False, "error": d.save_error}
        return {"ok": True}


class _Handler(BaseHTTPRequestHandler):
    panel: Panel
    server_version = "cx300-panel"

    def log_message(self, *args) -> None:      # keep the daemon log clean
        pass

    # -- checks --
    def _allowed_host(self) -> bool:
        port = self.panel.port
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        ok_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if host not in ok_hosts:
            return False
        return origin is None or origin in {f"http://{h}" for h in ok_hosts}

    def _token_ok(self, query: dict) -> bool:
        given = self.headers.get("X-CX300-Token") or (query.get("token") or [""])[0]
        return secrets.compare_digest(given, self.panel.token)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj).encode(), "application/json")

    # -- routes --
    def do_GET(self) -> None:
        if not self._allowed_host():
            return self._send(403, b"forbidden", "text/plain")
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/":
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if not self._token_ok(q):
            return self._json(403, {"error": "missing or wrong token"})
        if url.path == "/api/state":
            return self._json(200, self.panel.state())
        if url.path == "/api/log":
            from .daemon import LOG_FILE
            try:
                lines = LOG_FILE.read_text(errors="replace").splitlines()[-200:]
            except OSError:
                lines = []
            return self._json(200, {"lines": lines})
        if url.path == "/api/events":
            return self._stream()
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if not self._allowed_host():
            return self._send(403, b"forbidden", "text/plain")
        if not self._token_ok({}):
            return self._json(403, {"error": "missing or wrong token"})
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._json(415, {"error": "send JSON"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(n, 1_000_000)) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"error": "bad JSON"})
        if urlparse(self.path).path == "/api/action":
            return self._json(200, self.panel.action(body))
        self._json(404, {"error": "not found"})

    def _stream(self) -> None:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self.panel.lock:
            self.panel.listeners.append(q)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(f"data: {msg}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with self.panel.lock:
                self.panel.listeners.remove(q)
