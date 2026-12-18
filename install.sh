#!/usr/bin/env bash
# Installs cx300: the tools it uses, cx300 itself (with uv, its own Python), the udev rules
# for the phone and the virtual keyboard, the cx300d background service and a menu entry.
#
# Works on Debian/Ubuntu/Mint, Fedora, Arch/CachyOS/Manjaro and openSUSE; elsewhere it tells
# you which tools to install. Without systemd the daemon starts at login instead.
#
#   bash install.sh                 install or update
#   CX300_NO_APP=1 bash install.sh  without the Qt app (~670 MB); `cx300 app` then opens a browser
#   DRY_RUN=1 bash install.sh       only print what it would do
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
FILES="$DIR/packaging/files"
DRY="${DRY_RUN:-0}"

run() { if [ "$DRY" = 1 ]; then echo "  would run: $*"; else "$@"; fi; }
if [ "$(id -u)" = 0 ]; then ROOT=""
elif command -v sudo >/dev/null; then ROOT="sudo"
elif command -v doas >/dev/null; then ROOT="doas"
else echo "This needs sudo or doas for the udev rules."; exit 1; fi
root() { run $ROOT "$@"; }
root_put() {   # root_put <source> <target>: copy a file as root (mode 644)
  if [ "$DRY" = 1 ]; then echo "  would write $2"; else $ROOT install -Dm644 "$1" "$2"; fi
}
user_put() {   # user_put <source> <target>: copy a file with @BIN@ filled in
  if [ "$DRY" = 1 ]; then echo "  would write $2"; return; fi
  mkdir -p "$(dirname "$2")"
  sed "s|@BIN@|$BIN|g" "$1" > "$2"
}

echo "1/5 tools cx300 uses..."
need=()
{ command -v pactl >/dev/null && command -v paplay >/dev/null; } || need+=(pulse)
command -v notify-send >/dev/null || need+=(notify)
command -v xprop >/dev/null || need+=(xprop)
command -v dbus-monitor >/dev/null || need+=(dbus)
command -v curl >/dev/null || need+=(curl)
if [ ${#need[@]} -gt 0 ]; then
  pkgs=()
  if command -v apt-get >/dev/null; then
    for n in "${need[@]}"; do case $n in
      pulse) pkgs+=(pulseaudio-utils) ;; notify) pkgs+=(libnotify-bin) ;; xprop) pkgs+=(x11-utils) ;;
      dbus) if apt-cache show dbus-bin >/dev/null 2>&1; then pkgs+=(dbus-bin); else pkgs+=(dbus); fi ;;
      curl) pkgs+=(curl) ;; esac; done
    echo "  installing: ${pkgs[*]}"; root apt-get install -y "${pkgs[@]}"
  elif command -v dnf >/dev/null; then
    for n in "${need[@]}"; do case $n in
      pulse) pkgs+=(pulseaudio-utils) ;; notify) pkgs+=(libnotify) ;; xprop) pkgs+=(xprop) ;;
      dbus) pkgs+=(dbus-tools) ;; curl) pkgs+=(curl) ;; esac; done
    echo "  installing: ${pkgs[*]}"; root dnf install -y "${pkgs[@]}"
  elif command -v pacman >/dev/null; then
    for n in "${need[@]}"; do case $n in
      pulse) pkgs+=(libpulse) ;; notify) pkgs+=(libnotify) ;; xprop) pkgs+=(xorg-xprop) ;;
      dbus) pkgs+=(dbus) ;; curl) pkgs+=(curl) ;; esac; done
    echo "  installing: ${pkgs[*]}"; root pacman -S --needed --noconfirm "${pkgs[@]}"
  elif command -v zypper >/dev/null; then
    for n in "${need[@]}"; do case $n in
      pulse) pkgs+=(pulseaudio-utils) ;; notify) pkgs+=(libnotify-tools) ;; xprop) pkgs+=(xprop) ;;
      dbus) pkgs+=(dbus-1-tools) ;; curl) pkgs+=(curl) ;; esac; done
    echo "  installing: ${pkgs[*]}"; root zypper -n install "${pkgs[@]}"
  else
    echo "  Please install these with your package manager: pactl and paplay (PulseAudio tools),"
    echo "  notify-send (libnotify), xprop, dbus-monitor, curl. Missing now: ${need[*]}"
  fi
else
  echo "  all there"
fi

echo "2/5 installing cx300 with uv..."
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
if [ -z "$UV" ]; then
  if [ "$DRY" = 1 ]; then echo "  would install uv from astral.sh"; UV="$HOME/.local/bin/uv"
  else
    read -r -p "  uv (installs cx300 with its own Python) is missing. Install it from astral.sh now? [Y/n] " a
    case "${a:-y}" in [nN]*) echo "  Then install uv yourself: https://docs.astral.sh/uv/"; exit 1 ;; esac
    curl -LsSf https://astral.sh/uv/install.sh | sh
    UV="$HOME/.local/bin/uv"
  fi
fi
if [ "$DRY" = 1 ]; then
  echo "  would run: uv tool install --force \"$DIR[app]\""
  BIN="$HOME/.local/bin"
else
  if [ "${CX300_NO_APP:-0}" = "1" ]; then
    "$UV" tool install --force "$DIR"
  else
    "$UV" tool install --force "$DIR[app]" || "$UV" tool install --force "$DIR"
  fi
  BIN="$("$UV" tool dir --bin)"
fi

echo "3/5 udev rules for the phone and the virtual keyboard (asks for your password)..."
root_put "$FILES/70-polycom-cx300.rules" /etc/udev/rules.d/70-polycom-cx300.rules
root rm -f /etc/udev/rules.d/99-polycom-cx300.rules          # old name: too late for uaccess
root_put "$FILES/71-cx300-uinput.rules" /etc/udev/rules.d/71-cx300-uinput.rules
root_put "$FILES/cx300-uinput.conf" /etc/modules-load.d/cx300-uinput.conf
root modprobe uinput 2>/dev/null || true
root udevadm control --reload-rules
root udevadm trigger --subsystem-match=hidraw
root udevadm trigger --subsystem-match=misc --sysname-match=uinput

echo "4/5 background service..."
if command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
  user_put "$FILES/cx300d.service" "$HOME/.config/systemd/user/cx300d.service"
  run systemctl --user daemon-reload
  run systemctl --user enable cx300d.service
  run systemctl --user restart cx300d.service                # restart, so an update takes effect
  HOW="systemctl --user restart cx300d"
else
  echo "  no systemd user session: cx300d will start at login (XDG autostart)"
  user_put "$FILES/cx300d-autostart.desktop" "$HOME/.config/autostart/cx300d.desktop"
  run pkill -x cx300d || true
  if [ "$DRY" != 1 ]; then nohup "$BIN/cx300d" >/dev/null 2>&1 & fi
  HOW="pkill -x cx300d; nohup cx300d &"
fi

echo "5/5 menu entry..."
rm -f "$HOME/.local/share/applications/cx300-panel.desktop"   # old name
user_put "$FILES/cx300.desktop" "$HOME/.local/share/applications/cx300.desktop"

echo
echo "Done."
echo "  Config:  ~/.config/cx300/config.toml  (after editing by hand: $HOW)"
echo "  Logs:    tail -f ~/.local/state/cx300/cx300d.log"
echo "  Panel:   cx300 app   (or 'CX300' in your app menu; cx300 panel opens it in a browser)"
echo "  Test:    $BIN/cx300 monitor"
