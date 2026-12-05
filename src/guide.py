"""Step-by-step guides for what only the user can do, and a popup to show them.

Starting the plugin is a click in MuseScore that the server doesn't script, so
when the plugin can't be reached the tools reply with these steps, for the
assistant to pass on, and show them in a small window on the user's screen.
"""

import os
import platform
import shutil
import subprocess
import time
from typing import List, Optional

PLUGIN_TITLE = "MuseScore API Server"
"""The plugin's title in MuseScore's Plugins menu."""

PLUGIN_STEPS = [
    "Open MuseScore Studio 4.7 or newer (the assistant can do this with "
    "launch_musescore).",
    "Open a score, or create one with File > New.",
    f"Choose Plugins → {PLUGIN_TITLE}. A small plugin window opens: leave "
    "it open while you work with the assistant.",
    "First time only: if the plugin is not in the Plugins menu, enable it "
    "on the Home tab under Plugins. If it is not listed there, copy "
    "musescore-mcp-websocket.qml into your MuseScore Plugins folder "
    "(usually Documents/MuseScore4/Plugins) and restart MuseScore.",
    "Tell the assistant to try again.",
]
"""What the user does to start the plugin."""

INSTALL_STEPS = [
    "Install MuseScore Studio 4.7 or newer from https://musescore.org.",
    "If it is installed somewhere unusual, set MUSESCORE_BIN to its "
    "program file in the MCP server's settings.",
    "Tell the assistant to try again.",
]
"""What the user does when MuseScore can't be found."""

PASSWORD_STEPS = [
    "Copy musescore-mcp-websocket.qml from the MCP server's folder into your "
    "MuseScore Plugins folder again (usually Documents/MuseScore4/Plugins), "
    "replacing the old copy: older copies don't know the password.",
    "Quit MuseScore and open it again (it keeps the old plugin until it "
    f"restarts; the assistant can do this with restart_musescore), then "
    f"choose Plugins → {PLUGIN_TITLE}.",
    "If it still fails, delete the file ~/.musescore-mcp/token and restart "
    "the MCP server (restart Claude); it makes a new password.",
    "Tell the assistant to try again.",
]
"""What the user does when the plugin refuses the server's password."""

POPUP_GAP = 120.0
"""Seconds between two popups, so a run of failing calls shows one."""

_last_popup = 0.0


def numbered(steps: List[str]) -> str:
    """Return the steps as a numbered list, one per line."""
    return "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))


def guide(problem: str, steps: List[str]) -> str:
    """Return an error message: the problem, then the user's steps.

    The last line asks the assistant to pass the steps on, since only the user
    can do them.
    """
    return (
        f"{problem}\n\nWhat to do:\n{numbered(steps)}\n\n"
        "(Assistant: show these steps to the user; they can't be done for "
        "them.)"
    )


def show_popup(title: str, steps: List[str]) -> bool:
    """Show the steps in a small window on the user's screen, if possible.

    Uses a dialog on macOS (osascript), a message box on Windows (PowerShell)
    and zenity or notify-send on Linux. Doesn't wait for the window to close. At
    most one popup per POPUP_GAP seconds; MUSESCORE_MCP_POPUP=0 turns them off.

    Returns:
        shown (bool): Whether a popup was started.
    """
    global _last_popup
    if os.environ.get("MUSESCORE_MCP_POPUP", "1").lower() in (
        "0",
        "false",
        "no",
    ):
        return False
    now = time.monotonic()
    if _last_popup and now - _last_popup < POPUP_GAP:
        return False
    command = popup_command(title, numbered(steps))
    if command is None:
        return False
    try:
        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=platform.system() != "Windows",
        )
    except OSError:
        return False
    _last_popup = now
    return True


def popup_command(title: str, text: str) -> Optional[List[str]]:
    """Return the command that shows a message window on this system."""
    system = platform.system()
    if system == "Darwin":
        script = (
            "on run argv\n"
            "display dialog (item 2 of argv) with title (item 1 of argv) "
            'buttons {"OK"} default button "OK" with icon note\n'
            "end run"
        )
        return ["osascript", "-e", script, title, text]
    if system == "Windows":
        quote = lambda s: "'" + s.replace("'", "''") + "'"  # noqa: E731
        script = (
            "Add-Type -AssemblyName PresentationFramework; "
            f"[System.Windows.MessageBox]::Show({quote(text)}, {quote(title)})"
        )
        return ["powershell", "-NoProfile", "-Command", script]
    if shutil.which("zenity"):
        return [
            "zenity",
            "--info",
            "--title",
            title,
            "--text",
            text,
            "--no-markup",
        ]
    if shutil.which("notify-send"):
        return ["notify-send", title, text]
    return None
