#!/usr/bin/env bash
# Installs the cx300 tools, the udev rule and the cx300d background service.
# Usage: bash install.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
[ -z "$UV" ] && { echo "uv not found: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }

echo "1/4 installing cx300 with uv..."
# With the app extra (Qt, ~670 MB) unless CX300_NO_APP=1; then `cx300 app` opens the browser.
if [ "${CX300_NO_APP:-0}" = "1" ]; then
  "$UV" tool install --force "$DIR"
else
  "$UV" tool install --force "$DIR[app]" || "$UV" tool install --force "$DIR"
fi
BIN="$("$UV" tool dir --bin)"

echo "2/4 udev rules for the phone and the virtual keyboard (asks for your password)..."
echo 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="095d", MODE="0660", TAG+="uaccess"' \
  | sudo tee /etc/udev/rules.d/70-polycom-cx300.rules >/dev/null
sudo rm -f /etc/udev/rules.d/99-polycom-cx300.rules   # old name: too late for uaccess
# Answering calls in an app on Wayland types through a virtual keyboard (/dev/uinput):
# let the logged-in user use it, and load the module at boot.
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"' \
  | sudo tee /etc/udev/rules.d/71-cx300-uinput.rules >/dev/null
echo uinput | sudo tee /etc/modules-load.d/cx300-uinput.conf >/dev/null
sudo modprobe uinput 2>/dev/null || true
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
sudo udevadm trigger --subsystem-match=misc --sysname-match=uinput

echo "3/4 systemd user service..."
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/cx300d.service" <<UNIT
[Unit]
Description=Polycom CX300 handset daemon
After=pipewire-pulse.service pulseaudio.service

[Service]
ExecStart=$BIN/cx300d
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
UNIT

# menu entry for the control panel
mkdir -p "$HOME/.local/share/applications"
rm -f "$HOME/.local/share/applications/cx300-panel.desktop"   # old name
cat > "$HOME/.local/share/applications/cx300.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=CX300
Comment=Control panel and tray icon for the Polycom CX300 desk phone
Exec=$BIN/cx300 app
Icon=phone
Terminal=false
Categories=Utility;Settings;
StartupWMClass=cx300
DESKTOP

echo "4/4 starting..."
systemctl --user daemon-reload
systemctl --user enable cx300d.service
systemctl --user restart cx300d.service   # restart, so an update takes effect
echo
echo "Done."
echo "  Config:  ~/.config/cx300/config.toml  (then: systemctl --user restart cx300d)"
echo "  Logs:    tail -f ~/.local/state/cx300/cx300d.log"
echo "  Panel:   cx300 app   (or 'CX300' in your app menu; cx300 panel opens it in a browser)"
echo "  Test:    $BIN/cx300 monitor"
