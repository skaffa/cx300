#!/usr/bin/env bash
# Installeert de cx300-tools, de udev-regel en de cx300d-achtergronddienst.
# Gebruik: bash install.sh   (vanuit of naast de cx300-map)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
[ -z "$UV" ] && { echo "uv niet gevonden: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }

echo "1/4 cx300 installeren met uv..."
"$UV" tool install --force "$DIR"
BIN="$("$UV" tool dir --bin)"

echo "2/4 udev-regel (vraagt om je wachtwoord)..."
echo 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="095d", MODE="0660", TAG+="uaccess"' \
  | sudo tee /etc/udev/rules.d/99-polycom-cx300.rules >/dev/null
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw

echo "3/4 systemd-gebruikersdienst..."
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/cx300d.service" <<UNIT
[Unit]
Description=Polycom CX300 hoorn-daemon
After=pipewire-pulse.service pulseaudio.service

[Service]
ExecStart=$BIN/cx300d
Restart=always
RestartSec=3

[Install]
WantedBy=default.target
UNIT

echo "4/4 starten..."
systemctl --user daemon-reload
systemctl --user enable --now cx300d.service
echo
echo "Klaar."
echo "  Config:      ~/.config/cx300/config.toml  (daarna: systemctl --user restart cx300d)"
echo "  Logboek:     journalctl --user -u cx300d -f"
echo "  Testen:      $BIN/cx300 monitor"
