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

### Markup

Pick a tool from the bar next to the selection, then draw inside the selection. Click the tool again to go back to moving the selection.

| Tool | Key | |
|---|---|---|
| Arrow | `A` | Drag from the tail to the tip |
| Box | `R` | Drag an outline |
| Pen | `P` | Draw freehand |
| Highlighter | `H` | Drag over text; it stays readable |
| Text | `T` | Click, type, press `Return` |
| Steps | `N` | Click to drop numbered badges |
| Blur | `B` | Drag over anything you want to hide, from pictures and from copied text |

The dot changes the size and the swatches change the colour. Click a mark to select it, then drag to move it, press `Delete` to remove it, or pick another colour or size. Double-click text to edit it. `Ctrl+Z` undoes.

Marks belong to the selection: **Screen** saves the whole screen without them.

Pictures go to `Screenshots` in your Pictures folder and to the clipboard. Recognition runs on your machine with RapidOCR; nothing is uploaded.

On Wayland, Snappy needs your permission to take screenshots. The first time, click **Allow screenshots…** in its window, then allow it in the desktop's own prompt.

Not here yet: the timer, the corner preview, window capture and Settings.

## Test

```sh
PYTHONPATH=. ~/.local/share/snappy-screenshot/venv/bin/python -m unittest discover tests
```
