# Snappy for Linux

Press `Print`, drag a box, then copy the text inside it or take a picture. A Python and Qt version of the Mac app; it shares no code with it.

## Install

```sh
./install.sh --default
```

Installs for your user only, without root, and on GNOME makes the `Print` key open Snappy. On other desktops, set the key yourself to run `~/.local/bin/snappy-screenshot`. Leave out `--default` to keep your current `Print` key. Run it again to update.

On Ubuntu or Debian, install these first:

```sh
sudo apt install python3-venv wl-clipboard     # Wayland
sudo apt install python3-venv xclip libxcb-cursor0   # X11
```

`./install.sh --uninstall` removes Snappy and gives the `Print` key back.

## Use

| Action | How |
|---|---|
| Select | Drag. Drag inside to move, drag the handles to resize. |
| Copy text, or a QR code's link | **Copy text** or `Ctrl+C` |
| Save and copy the picture | **Capture**, `Return`, `Space` or double-click |
| Whole screen | **Screen** or `C` |
| Cancel | `Esc` or right-click |

Pictures go to `Screenshots` in your Pictures folder and to the clipboard. Recognition runs on your machine with RapidOCR; nothing is uploaded.

On Wayland, Snappy needs your permission to take screenshots. The first time, click **Allow screenshots…** in its window, then allow it in the desktop's own prompt.

Not here yet: markup, the timer, the corner preview, window capture and Settings.

## Test

```sh
PYTHONPATH=. python3 -m unittest discover tests
```
