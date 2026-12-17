# Snappy for Linux

Press `Print` (or `Shift+Print`), drag a box, then copy the text inside it or take a picture. A Python and Qt version of the Mac app; it shares no code with it.

## Install

Get the code with `git clone https://github.com/beqaabu/Snappy.git`, or download **Source code (tar.gz)** from the [latest release](https://github.com/beqaabu/Snappy/releases/latest) and extract it. Then, from the `linux` folder:

```sh
./install.sh --default   # Print opens Snappy
./install.sh --shift     # Shift+Print opens Snappy; Print keeps GNOME's screenshot tool
./install.sh             # no shortcut: set one yourself
```

It installs for your user only, without root. On GNOME, `--default` and `--shift` set the key for you; on other desktops, set it yourself in your keyboard settings to run `~/.local/bin/snappy-screenshot`. Run the installer again to update or to switch keys.

On Ubuntu or Debian, install these first:

```sh
sudo apt install python3-venv wl-clipboard     # Wayland
sudo apt install python3-venv xclip libxcb-cursor0   # X11
```

`./install.sh --uninstall` removes Snappy and gives `Print` and `Shift+Print` back to GNOME.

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
