"""The two D-Bus services Snappy uses: the screenshot portal and desktop notifications."""
import secrets
from urllib.parse import unquote, urlparse

from jeepney import DBusAddress, MatchRule, MessageType, new_method_call
from jeepney.bus_messages import message_bus
from jeepney.io.blocking import Proxy, open_dbus_connection

APP_ID = "io.github.beqaabu.Snappy"
PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"


class Cancelled(Exception):
    """The user dismissed the request."""


class Refused(Exception):
    """Snappy has no permission to take screenshots, or the desktop wouldn't ask for it."""


def _call(conn, message, timeout=10):
    reply = conn.send_and_get_reply(message, timeout=timeout)
    if reply.header.message_type == MessageType.error:
        raise RuntimeError(" ".join(str(part) for part in reply.body) or "D-Bus call failed")
    return reply.body


def portal_screenshot() -> str:
    """Asks the desktop for a picture of all screens. Returns the path of the file it wrote."""
    with open_dbus_connection("SESSION") as conn:
        try:
            # Newer portals let an unsandboxed app say who it is, so permission is remembered for Snappy.
            registry = DBusAddress(PORTAL_PATH, PORTAL, "org.freedesktop.host.portal.Registry")
            _call(conn, new_method_call(registry, "Register", "sa{sv}", (APP_ID, {})))
        except RuntimeError:
            pass  # older portal

        token = "snappy_" + secrets.token_hex(8)
        sender = conn.unique_name.lstrip(":").replace(".", "_")
        rule = MatchRule(type="signal", interface="org.freedesktop.portal.Request", member="Response",
                         path=f"{PORTAL_PATH}/request/{sender}/{token}")
        Proxy(message_bus, conn).AddMatch(rule)
        with conn.filter(rule) as responses:  # listen before asking, so a fast answer isn't missed
            portal = DBusAddress(PORTAL_PATH, PORTAL, "org.freedesktop.portal.Screenshot")
            options = {"handle_token": ("s", token), "interactive": ("b", False)}
            _call(conn, new_method_call(portal, "Screenshot", "sa{sv}", ("", options)))
            code, results = conn.recv_until_filtered(responses, timeout=120).body
    if code == 1:
        raise Cancelled()
    if code != 0 or "uri" not in results:
        raise Refused()
    return unquote(urlparse(results["uri"][1]).path)


_STORE_NAME = "org.freedesktop.impl.portal.PermissionStore"
_STORE = DBusAddress("/org/freedesktop/impl/portal/PermissionStore", _STORE_NAME, _STORE_NAME)


def has_permission() -> bool:
    """Whether the user has already allowed screenshots."""
    try:
        with open_dbus_connection("SESSION") as conn:
            apps = _call(conn, new_method_call(_STORE, "Lookup", "ss", ("screenshot", "screenshot")))[0]
    except Exception:
        return False  # nobody has been asked yet
    # A portal that can't tell which app is asking files the answer under an empty name.
    return apps.get(APP_ID, apps.get("")) == ["yes"]


def forget_refusal() -> None:
    """Makes the desktop ask again. The portal remembers a refusal, even one where it never showed its prompt."""
    try:
        with open_dbus_connection("SESSION") as conn:
            _call(conn, new_method_call(_STORE, "DeletePermission", "sss", ("screenshot", "screenshot", APP_ID)))
    except Exception:
        pass  # nothing was remembered


NOTIFICATION_MS = 5000
_notifying = []  # connections kept open on purpose, see notify()


def notify(title: str, body: str = "", image: str | None = None) -> None:
    """Shows a notification. GNOME removes it when its sender disconnects, so stay running for NOTIFICATION_MS."""
    hints = {"desktop-entry": ("s", APP_ID)}
    if image:
        hints["image-path"] = ("s", image)
    body = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    address = DBusAddress("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "org.freedesktop.Notifications")
    try:
        conn = open_dbus_connection("SESSION")
        _notifying.append(conn)
        _call(conn, new_method_call(address, "Notify", "susssasa{sv}i", ("Snappy", 0, APP_ID, title, body, [], hints, NOTIFICATION_MS)))
    except Exception:
        print(f"{title}\n{body}".strip())  # no notification service: still say it somewhere
