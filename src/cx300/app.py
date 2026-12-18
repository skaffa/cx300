"""cx300 app: the control panel in its own window, with a tray icon.

The window shows the same panel the browser shows (one code base), so it needs cx300d to be
running. The tray icon has the colour of the presence light and turns red while the phone
rings; its menu has mute, a call on the speaker, the presence light, "stop ringing" and
"start at login". Closing the window keeps the icon; "Quit" ends the app (not the daemon).

Needs PySide6 with the web engine: install cx300 with the "app" extra (install.sh does).
Run: cx300 app [--hidden]   (--hidden: start in the tray, as at login)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import (QLocalServer, QLocalSocket, QNetworkAccessManager, QNetworkReply,
                               QNetworkRequest)
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

from .panel import TOKEN_FILE
from .protocol import PRESENCE

APP_ID = f"cx300-app-{os.getuid()}"
AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / "cx300.desktop"
WEB_DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "cx300" / "web"
COLOURS = {"g": "#3ddc97", "r": "#ff5d52", "o": "#ff9a3c", "y": "#f4d03f", "l": "#b5e35a", "w": "#f29b38", "v": "#f5c04a"}
LED = {"off": None, "green": "gg", "red": "rr", "orange": "oo", "orange_red": "or", "green_orange": "go",
       "red_green": "rg", "fade_red_orange": "ro", "fade_lime_yellow": "ly", "fade_green_yellow": "gy",
       "fade_orange_yellow": "oy", "fade_warm": "wv"}


def pretty(name: str) -> str:
    if name == "fade_warm":
        return "Warm glow"
    fade = name.startswith("fade_")
    parts = name.removeprefix("fade_").split("_")
    t = (" → " if fade else " / ").join(parts)
    return t[:1].upper() + t[1:]


def token() -> tuple[int, str] | None:
    try:
        port, tok = TOKEN_FILE.read_text().split()[:2]
        return int(port), tok
    except (OSError, ValueError):
        return None


def draw_icon(presence: str = "off", connected: bool = True, ringing: bool = False, size: int = 64) -> QIcon:
    """The phone mark: slate tile, a little display, and the presence light in its colours."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 64
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ff5d52" if ringing else "#3a3f46"))
    p.drawRoundedRect(QRectF(2 * s, 2 * s, 60 * s, 60 * s), 14 * s, 14 * s)
    p.setBrush(QColor("#e9eef7" if connected else "#5a6068"))
    p.drawRoundedRect(QRectF(11 * s, 12 * s, 42 * s, 15 * s), 3 * s, 3 * s)
    p.setBrush(QColor("#1b1e22"))
    for i in range(3):                                   # a hint of keys
        p.drawRoundedRect(QRectF((11 + i * 15) * s, 33 * s, 12 * s, 7 * s), 2 * s, 2 * s)
    led = LED.get(presence) if connected else None
    r = QRectF(38 * s, 42 * s, 18 * s, 18 * s)
    p.setBrush(QColor("#15181c"))
    p.drawEllipse(r.adjusted(-2 * s, -2 * s, 2 * s, 2 * s))
    if led:
        p.setBrush(QColor(COLOURS[led[0]]))
        p.drawPie(r, 90 * 16, 180 * 16)                  # left half
        p.setBrush(QColor(COLOURS[led[1]]))
        p.drawPie(r, 270 * 16, 180 * 16)                 # right half
    else:
        p.setBrush(QColor("#2a2e35"))
        p.drawEllipse(r)
    p.end()
    return QIcon(pm)


class Window(QMainWindow):
    def __init__(self, app: "App"):
        super().__init__()
        self.app = app
        self.setWindowTitle("CX300")
        self.setWindowIcon(draw_icon("green"))
        self.resize(1320, 860)
        WEB_DATA.mkdir(parents=True, exist_ok=True)
        self.profile = QWebEngineProfile("cx300", self)      # remembers the chosen tab etc.
        self.profile.setPersistentStoragePath(str(WEB_DATA))
        self.profile.setCachePath(str(WEB_DATA / "cache"))
        self.profile.settings().setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
        self.view = QWebEngineView(self)
        self.view.setPage(QWebEnginePage(self.profile, self.view))
        self.view.page().setBackgroundColor(QColor("#0b0c0e"))
        self.setCentralWidget(self.view)
        self.loaded_token: str | None = None
        self.loads = 0

    def show_panel(self, port: int, tok: str) -> None:
        if tok == self.loaded_token:
            return
        self.loaded_token = tok
        self.loads += 1                                  # a new query forces a real reload
        self.view.load(QUrl(f"http://127.0.0.1:{port}/?app={self.loads}#{tok}"))

    def show_offline(self) -> None:
        if self.loaded_token == "":
            return
        self.loaded_token = ""
        self.view.setHtml("""<html><body style="margin:0;height:100vh;display:grid;place-items:center;
            background:#0b0c0e;color:#ededf0;font:14px system-ui,Cantarell,sans-serif">
            <div style="max-width:420px;line-height:1.5"><h2 style="font-weight:600;margin:0 0 8px">cx300d isn't running</h2>
            <p style="color:#8b919b;margin:0">The panel comes from the daemon. Start it with
            <code style="color:#ededf0">systemctl --user start cx300d</code>; this window connects by itself.</p></div>
            </body></html>""")

    def closeEvent(self, ev) -> None:                    # keep running in the tray
        if self.app.tray.isVisible():
            ev.ignore()
            self.hide()
        else:
            ev.accept()
            self.app.qt.quit()


class App:
    def __init__(self, hidden: bool):
        self.qt = QApplication.instance() or QApplication(sys.argv)
        self.qt.setApplicationName("CX300")
        self.qt.setDesktopFileName("cx300")
        self.qt.setQuitOnLastWindowClosed(False)
        self.net = QNetworkAccessManager()
        self.state: dict = {}
        self.blink = False
        self.was_ringing = False
        self.warned = ""
        self.window = Window(self)
        self.tray = QSystemTrayIcon(draw_icon(), self.qt)
        self.tray.setToolTip("CX300")
        self.tray.activated.connect(self.on_tray)
        self.build_menu()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.server = QLocalServer()
        QLocalServer.removeServer(APP_ID)
        self.server.listen(APP_ID)
        self.server.newConnection.connect(self.on_second_start)
        self.timer = QTimer()
        self.timer.timeout.connect(self.poll)
        self.timer.start(1000)
        self.poll()
        if not hidden or not self.tray.isVisible():
            self.show_window()

    # ---- window ----
    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def on_tray(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.window.isVisible() and self.window.isActiveWindow():
                self.window.hide()
            else:
                self.show_window()

    def on_second_start(self) -> None:
        conn = self.server.nextPendingConnection()
        if conn:
            conn.close()
        self.show_window()

    # ---- daemon API ----
    def request(self, path: str, body: dict | None = None, done=None) -> None:
        t = token()
        if not t:
            return
        req = QNetworkRequest(QUrl(f"http://127.0.0.1:{t[0]}{path}"))
        req.setRawHeader(b"X-CX300-Token", t[1].encode())
        req.setTransferTimeout(3000)
        if body is None:
            reply = self.net.get(req)
        else:
            req.setHeader(QNetworkRequest.ContentTypeHeader, "application/json")
            reply = self.net.post(req, QByteArray(json.dumps(body).encode()))

        def finished():
            ok = reply.error() == QNetworkReply.NoError
            data = bytes(reply.readAll()) if ok else b""
            reply.deleteLater()
            if done:
                done(json.loads(data) if ok and data else None)
        reply.finished.connect(finished)

    def act(self, body: dict) -> None:
        self.request("/api/action", body, lambda r: self.poll())

    def poll(self) -> None:
        t = token()
        self.request("/api/state", done=lambda s: self.on_state(s, t))

    def on_state(self, s: dict | None, t) -> None:
        if not s or not t:
            self.state = {}
            self.window.show_offline()
            self.tray.setIcon(draw_icon(connected=False))
            self.tray.setToolTip("CX300: cx300d isn't running")
            self.update_menu()
            return
        self.state = s
        self.window.show_panel(*t)
        b = {x["name"]: x["value"] for x in s.get("builtins", [])}
        ringing = b.get("ringing") == "on" or b.get("incoming_call") == "on"
        self.blink = not self.blink if ringing else False
        self.tray.setIcon(draw_icon(s.get("presence", "off"), s.get("connected", False), ringing and self.blink))
        where = {"handset": "handset", "speaker": "speaker", "headset": "headset"}.get(s.get("route") or "", "")
        status = ("not connected" if not s.get("connected") else
                  f"in use ({where})" if s.get("active") else "idle")
        self.tray.setToolTip(f"CX300: {status}" + (" · muted" if s.get("muted") else "")
                             + (f" · ringing ({b.get('call_app') or 'phone'})" if ringing else ""))
        if ringing and not self.was_ringing and b.get("incoming_call") == "on":
            self.tray.showMessage("Incoming call", f"{b.get('call_app') or 'An app'} is ringing. Pick up the phone to answer.",
                                  draw_icon("red", True, True), 8000)
        self.was_ringing = ringing
        st = s.get("storage") or {}
        warn = st.get("save_error") or (f"Your disk is nearly full ({round(st.get('free_mb') or 0)} MB left). "
                                        "Settings may not be saved." if st.get("low") else "")
        if warn and warn != self.warned:
            self.tray.showMessage("CX300", warn, QSystemTrayIcon.Warning, 10000)
        self.warned = warn
        self.update_menu()

    # ---- tray menu ----
    def build_menu(self) -> None:
        m = QMenu()
        self.a_open = m.addAction("Open panel", self.show_window)
        m.addSeparator()
        self.a_status = m.addAction("")
        self.a_status.setEnabled(False)
        self.a_mute = m.addAction("Mute", lambda: self.act({"action": "mute", "on": not self.state.get("muted")}))
        self.a_mute.setCheckable(True)
        self.a_call = m.addAction("Start call on speaker", self.toggle_call)
        self.a_stop = m.addAction("Stop ringing", lambda: self.act(
            {"action": "run_steps", "name": "stop from the tray", "steps": [{"do": "stop_sound"}, {"do": "restore_display"}]}))
        self.m_light = m.addMenu("Presence light")
        group = QActionGroup(self.m_light)
        self.light_actions = {}
        for name in PRESENCE:
            a = self.m_light.addAction(draw_icon(name, True, False, 32), "Off" if name == "off" else pretty(name))
            a.setCheckable(True)
            a.setActionGroup(group)
            a.triggered.connect(lambda _=False, n=name: self.act({"action": "presence", "name": n}))
            self.light_actions[name] = a
        m.addSeparator()
        self.a_login = m.addAction("Start at login", self.toggle_autostart)
        self.a_login.setCheckable(True)
        m.addAction("Quit", self.qt.quit)
        self.menu = m
        self.tray.setContextMenu(m)
        self.update_menu()

    def update_menu(self) -> None:
        s, up = self.state, bool(self.state)
        connected = up and s.get("connected")
        self.a_status.setText("cx300d isn't running" if not up else
                              "Phone not connected" if not connected else
                              ("In use" if s.get("active") else "Idle") + (", muted" if s.get("muted") else ""))
        for a in (self.a_mute, self.a_call, self.a_stop, self.m_light.menuAction()):
            a.setEnabled(bool(connected))
        self.a_mute.setChecked(bool(s.get("muted")))
        in_call = s.get("active") and s.get("route") == "speaker"
        self.a_call.setText("End speaker call" if in_call else "Start call on speaker")
        self.a_call.setEnabled(bool(connected) and (in_call or not s.get("active")))
        b = {x["name"]: x["value"] for x in s.get("builtins", [])} if up else {}
        self.a_stop.setVisible(b.get("ringing") == "on" or b.get("sound_playing") == "on")
        if s.get("presence") in self.light_actions:
            self.light_actions[s["presence"]].setChecked(True)
        self.a_login.setChecked(AUTOSTART.exists())

    def toggle_call(self) -> None:
        s = self.state
        self.act({"action": "call", "on": not (s.get("active") and s.get("route") == "speaker")})

    def toggle_autostart(self) -> None:
        if AUTOSTART.exists():
            AUTOSTART.unlink()
        else:
            AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            exe = shutil.which("cx300") or "cx300"
            AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=CX300\n"
                                 "Comment=Tray icon and control panel for the Polycom CX300\n"
                                 f"Exec={exe} app --hidden\nIcon=phone\nTerminal=false\n"
                                 "X-GNOME-Autostart-enabled=true\n")
        self.update_menu()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    sock = QLocalSocket()                                # already running: show that one
    sock.connectToServer(APP_ID)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0
    app = App(hidden="--hidden" in argv)
    return app.qt.exec()


if __name__ == "__main__":
    sys.exit(main())
