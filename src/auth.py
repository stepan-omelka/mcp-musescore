"""The password shared by the MCP server and the MuseScore plugin.

The plugin's WebSocket server listens on every network interface, and the
MuseScore plugin API cannot limit it to this computer. So every command carries
a password, and the plugin refuses commands without the right one.

The server makes the password on first use and keeps it in ~/.musescore-
mcp/token, readable only by the user. The plugin reads the same file, so nobody
has to type or copy it. A program that can read the user's files can still read
it, but a computer elsewhere on the network cannot.
"""

import os
import secrets
import time
from pathlib import Path
from typing import Optional

TOKEN_DIR = ".musescore-mcp"
"""The folder in the user's home folder that holds the password file."""

TOKEN_NAME = "token"
"""The password file's name; the plugin reads ~/.musescore-mcp/token."""


def token_path() -> Path:
    """Return where the password is kept: ~/.musescore-mcp/token.

    The plugin looks in the same place, so this is not configurable.

    Returns:
        path (Path): The password file.
    """
    return Path.home() / TOKEN_DIR / TOKEN_NAME


def _read(path: Path) -> str:
    """Return the password in a file, or "" if the file is missing or empty.

    Args:
        path (Path): The password file.

    Returns:
        token (str): The password, without surrounding whitespace.
    """
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def load_token(path: Optional[Path] = None) -> str:
    """Return the shared password, making one first if there is none.

    A new password is 32 random bytes (43 URL-safe characters). The folder is
    made readable by the user only, and the file is created exclusively, so two
    servers starting at once end up with the same password.

    Args:
        path (Optional[Path]): The password file. Defaults to token_path().

    Returns:
        token (str): The password.
    """
    path = path or token_path()
    token = _read(path)
    if token:
        return token
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    new = secrets.token_urlsafe(32)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        # Another server made it (or left it empty): wait for its password
        for _ in range(20):
            token = _read(path)
            if token:
                return token
            time.sleep(0.05)
        # An empty file left behind: replace it
        path.unlink(missing_ok=True)
        return load_token(path)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(new + "\n")
    return new
