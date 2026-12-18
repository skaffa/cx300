# Packaging

`files/` holds what both installers put on the system; `@BIN@` is filled in with the folder
of the `cx300` and `cx300d` commands:

| File | Goes to |
|---|---|
| `70-polycom-cx300.rules` | udev: the logged-in user may use the phone's HID interface |
| `71-cx300-uinput.rules`, `cx300-uinput.conf` | udev + module: the virtual keyboard for answering calls on Wayland |
| `cx300d.service` | systemd user service |
| `cx300d-autostart.desktop` | XDG autostart for systems without systemd (install.sh only) |
| `cx300.desktop` | menu entry "CX300" (the app) |

`../install.sh` uses them for a per-user install with uv; `arch/PKGBUILD` for a system package.

## Publishing the AUR package

The AUR needs an account with an SSH key. Once that's there:

```bash
git clone ssh://aur@aur.archlinux.org/cx300-git.git aur-cx300
cp packaging/arch/{PKGBUILD,cx300.install,.SRCINFO} aur-cx300/
cd aur-cx300 && makepkg --printsrcinfo > .SRCINFO && git add -A && git commit -m "cx300-git" && git push
```

It's a `-git` package: it always builds the newest commit from GitHub, so it doesn't need a
new upload for every change, only when the PKGBUILD itself changes.
