"""Find, launch and drive the MuseScore app from the MCP server.

The server runs on the user's computer, so it can start MuseScore itself and
turn a MusicXML file into a .mscz with MuseScore's command line. Starting the
plugin stays a click for the user (see guide.py): scripting MuseScore's menus
would break with every change to them.
"""

import glob
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional


def system() -> str:
    """Return "Darwin", "Windows" or "Linux" (a function so tests can fake it)."""
    return platform.system()


def find_app_bundle() -> Optional[Path]:
    """Return the MuseScore .app bundle on macOS, newest name first, or None."""
    roots = ["/Applications", str(Path.home() / "Applications")]
    for root in roots:
        for pattern in (
            "MuseScore Studio*.app",
            "MuseScore 4*.app",
            "MuseScore*.app",
        ):
            found = sorted(glob.glob(os.path.join(root, pattern)), reverse=True)
            if found:
                return Path(found[0])
    return None


def find_musescore() -> Optional[str]:
    """Find the MuseScore executable.

    Looks at $MUSESCORE_BIN first, then the usual install places of each system,
    then the PATH.

    Returns:
        binary (Optional[str]): The executable, or None if none was found.
    """
    env = os.environ.get("MUSESCORE_BIN")
    if env:
        return None if env == "none" else env
    candidates: List[str] = []
    os_name = system()
    if os_name == "Darwin":
        bundle = find_app_bundle()
        if bundle:
            candidates.append(str(bundle / "Contents" / "MacOS" / "mscore"))
    elif os_name == "Windows":
        for root in (
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ):
            candidates += sorted(
                glob.glob(
                    os.path.join(root, "MuseScore*", "bin", "MuseScore*.exe")
                ),
                reverse=True,
            )
    else:
        for folder in ("~/Applications", "~/.local/bin", "~/bin", "/opt"):
            candidates += sorted(
                glob.glob(
                    os.path.join(
                        os.path.expanduser(folder), "MuseScore*.AppImage"
                    )
                ),
                reverse=True,
            )
    for name in (
        "mscore4portable",
        "musescore4",
        "mscore4",
        "mscore",
        "musescore",
    ):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    for candidate in candidates:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def launch(path: Optional[Path] = None) -> str:
    """Start MuseScore, opening `path` if given. Returns at once.

    On macOS the app is opened with `open -a`, which also brings a running
    MuseScore to the front and opens the file there.

    Returns:
        how (str): What was started, for the tool's reply.

    Raises:
        FileNotFoundError: If MuseScore can't be found.
    """
    files = [str(path)] if path else []
    if system() == "Darwin":
        bundle = find_app_bundle()
        if bundle is None:
            raise FileNotFoundError(
                "MuseScore is not in /Applications; install MuseScore Studio "
                "from musescore.org"
            )
        subprocess.run(["open", "-a", str(bundle), *files], check=True)
        return f"opened {bundle.name}"
    binary = find_musescore()
    if binary is None:
        raise FileNotFoundError(
            "MuseScore was not found; install it from musescore.org or set "
            "MUSESCORE_BIN to its executable"
        )
    windows = system() == "Windows"
    subprocess.Popen(
        [binary, *files],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
        if windows
        else 0,
        start_new_session=not windows,
    )
    return f"started {binary}"


def is_running() -> bool:
    """Whether a MuseScore process is running on this computer.

    Looks for the app's executable with pgrep (macOS, Linux) or tasklist
    (Windows). When that can't be checked, says False.

    Returns:
        running (bool): Whether MuseScore runs.
    """
    try:
        if system() == "Windows":
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq MuseScore4.exe"],
                capture_output=True,
                text=True,
                check=False,
            ).stdout
            return "MuseScore4.exe" in out
        bundle = find_app_bundle() if system() == "Darwin" else None
        pattern = (
            f"{bundle}/Contents/MacOS/"
            if bundle
            else os.path.basename(find_musescore() or "mscore")
        )
        found = subprocess.run(
            ["pgrep", "-f", pattern], capture_output=True, check=False
        )
        return found.returncode == 0
    except OSError:
        return False


def convert(source: Path, target: Path, timeout: float = 120) -> bool:
    """Convert a score file with MuseScore's command line (e.g. to .mscz).

    Runs without a window, next to a MuseScore that is already open. MuseScore
    writes to a temporary name first, so a failed conversion never leaves an
    older `target` looking like the result.

    Returns:
        converted (bool): Whether `target` was written.
    """
    binary = find_musescore()
    if binary is None:
        return False
    # A folder of its own, so the file keeps its final name: MuseScore names
    # the score inside a .mscz after the file it writes
    work = Path(
        tempfile.mkdtemp(
            prefix=f".{target.stem}.converting-", dir=target.parent
        )
    )
    partial = work / target.name
    try:
        try:
            subprocess.run(
                [binary, "-o", str(partial), str(source)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        if not (partial.is_file() and partial.stat().st_size > 0):
            return False
        os.replace(partial, target)
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)
