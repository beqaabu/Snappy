"""Points GNOME's Print key at Snappy, or gives it back. Other custom shortcuts are left alone."""
import ast
import subprocess
import sys

SHELL = "org.gnome.shell.keybindings"
MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/snappy/"
ENTRY = f"{MEDIA}.custom-keybinding:{PATH}"


def gsettings(*args):
    return subprocess.run(["gsettings", *args], check=True, capture_output=True, text=True).stdout.strip()


def shortcuts():
    return ast.literal_eval(gsettings("get", MEDIA, "custom-keybindings").removeprefix("@as "))


def main():
    if sys.argv[1] == "set":
        gsettings("set", ENTRY, "name", "Snappy")
        gsettings("set", ENTRY, "command", sys.argv[2])
        gsettings("set", ENTRY, "binding", "Print")
        if PATH not in shortcuts():
            gsettings("set", MEDIA, "custom-keybindings", str([*shortcuts(), PATH]))
        gsettings("set", SHELL, "show-screenshot-ui", "[]")
    else:
        gsettings("set", MEDIA, "custom-keybindings", str([s for s in shortcuts() if s != PATH]))
        gsettings("reset-recursively", ENTRY)
        gsettings("reset", SHELL, "show-screenshot-ui")


main()
