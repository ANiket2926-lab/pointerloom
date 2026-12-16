"""One user-selected screenshot on Wayland. Never inject through XWayland."""

import asyncio
import secrets
from pathlib import Path
from urllib.parse import urlsplit, unquote

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus

DESKTOP = "org.freedesktop.portal.Desktop"
REQUEST = "org.freedesktop.portal.Request"
ROOT = "/org/freedesktop/portal/desktop"


def local_file(uri):
    p = urlsplit(uri)
    if p.scheme != "file" or p.netloc not in {"", "localhost"} or not p.path.startswith("/") or p.query or p.fragment:
        raise ValueError("The desktop portal did not provide a local screenshot")
    return Path(unquote(p.path))


async def screenshot():
    """Subscribe before asking so an early portal response cannot be lost."""
    bus = await asyncio.wait_for(MessageBus().connect(), 5)
    token = "pointerloom_" + secrets.token_hex(16)
    predicted = ROOT + "/request/" + bus.unique_name.lstrip(":").replace(".", "_") + "/" + token
    path = predicted
    reply = asyncio.get_running_loop().create_future()

    def receive(m):
        if (
            m.message_type == MessageType.SIGNAL
            and m.interface == REQUEST
            and m.member == "Response"
            and m.path == path
            and not reply.done()
        ):
            reply.set_result(m.body)

    try:
        bus.add_message_handler(receive)
        rule = f"type='signal',sender='{DESKTOP}',interface='{REQUEST}',member='Response'"
        added = await asyncio.wait_for(
            bus.call(
                Message(
                    destination="org.freedesktop.DBus",
                    path="/org/freedesktop/DBus",
                    interface="org.freedesktop.DBus",
                    member="AddMatch",
                    signature="s",
                    body=[rule],
                )
            ),
            5,
        )
        if added.message_type == MessageType.ERROR:
            raise RuntimeError("Desktop portal is unavailable. Choose an image file instead.")
        options = {"handle_token": Variant("s", token), "interactive": Variant("b", True)}
        result = await asyncio.wait_for(
            bus.call(
                Message(
                    destination=DESKTOP,
                    path=ROOT,
                    interface="org.freedesktop.portal.Screenshot",
                    member="Screenshot",
                    signature="sa{sv}",
                    body=["", options],
                )
            ),
            15,
        )
        if result.message_type == MessageType.ERROR:
            raise RuntimeError("Screenshot portal unavailable. Choose an image file instead.")
        path = result.body[0]
        code, values = await asyncio.wait_for(reply, 120)
        if code:
            raise RuntimeError("Screenshot canceled by the desktop")
        return local_file(values["uri"].value)
    except (asyncio.CancelledError, TimeoutError):
        await bus.send(Message(destination=DESKTOP, path=path, interface=REQUEST, member="Close"))
        raise
    finally:
        bus.disconnect()
