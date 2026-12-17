"""Points GNOME's Print or Shift+Print key at Snappy, or gives it back. Other custom shortcuts are left alone.

    gnome_shortcut.py set COMMAND [Print | <Shift>Print]
    gnome_shortcut.py remove
"""
import ast
import subprocess
import sys

SHELL = "org.gnome.shell.keybindings"
MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/snappy/"
ENTRY = f"{MEDIA}.custom-keybinding:{PATH}"
# GNOME's own action on each key Snappy can take over.
OWNERS = {"Print": "show-screenshot-ui", "<Shift>Print": "screenshot"}


def gsettings(*args):
    return subprocess.run(["gsettings", *args], check=True, capture_output=True, text=True).stdout.strip()


def shortcuts():
    return ast.literal_eval(gsettings("get", MEDIA, "custom-keybindings").removeprefix("@as "))


def main():
    if sys.argv[1] == "set":
        gsettings("set", ENTRY, "name", "Snappy")
        gsettings("set", ENTRY, "command", sys.argv[2])
        key = sys.argv[3] if len(sys.argv) > 3 else "Print"
        gsettings("set", ENTRY, "binding", key)
        if PATH not in shortcuts():
            gsettings("set", MEDIA, "custom-keybindings", str([*shortcuts(), PATH]))
        for other, action in OWNERS.items():
            if other == key:
                gsettings("set", SHELL, action, "[]")
            else:
                gsettings("reset", SHELL, action)
    else:
        gsettings("set", MEDIA, "custom-keybindings", str([s for s in shortcuts() if s != PATH]))
        gsettings("reset-recursively", ENTRY)
        for action in OWNERS.values():
            gsettings("reset", SHELL, action)


main()
