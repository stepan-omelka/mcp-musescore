"""Tools that start MuseScore, open scores and create new ones.

They let Claude launch MuseScore with a file, open another score in the plugin's
window, or write a new score as a file and open it. A new score never needs the
plugin: it is written as MusicXML (and turned into .mscz by MuseScore's command
line when it can be). Starting the plugin is the one click left to the user:
when it isn't running, the reply carries step-by-step instructions and a popup
shows them on the user's screen.
"""

import asyncio
import logging
import shutil
import tempfile
import time
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional, cast

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field

from .. import launch
from ..client import MuseScoreClient
from ..guide import (
    INSTALL_STEPS,
    PLUGIN_STEPS,
    PLUGIN_TITLE,
    guide,
    show_popup,
)
from ..scorewriter import (
    INSTRUMENTS,
    KEYS,
    MARKS,
    ScoreSpecError,
    write_musicxml,
)
from .score_file import open_score_path, reopen_in_place

logger = logging.getLogger("MuseScoreMCP.App")

SCORE_SUFFIXES = {
    ".mscz",
    ".mscx",
    ".musicxml",
    ".mxl",
    ".xml",
    ".mid",
    ".midi",
    ".gp",
    ".gp5",
    ".gpx",
    ".gtp",
    ".kar",
    ".md",
    ".mgu",
    ".sgu",
    ".bww",
    ".ptb",
    ".cap",
    ".capx",
    ".ove",
    ".scw",
    ".bmw",
    ".mei",
}
"""Files MuseScore opens or imports."""

POLL_SECONDS = 2.0

QUIT_SECONDS = 30.0
"""How long restart_musescore waits for MuseScore to quit."""

QUIT_STEPS = [
    "In MuseScore, answer the question it shows (for example whether to "
    "save another score), or quit it yourself (MuseScore Studio → Quit).",
    "Tell the assistant to try again.",
]
"""What the user does when MuseScore does not quit by itself."""


async def wait_for_quit(client: MuseScoreClient, seconds: float) -> bool:
    """Wait up to `seconds` for MuseScore to quit.

    Returns:
        quit (bool): Whether MuseScore no longer runs (or never ran).
    """
    deadline = time.monotonic() + seconds
    while True:
        running = await asyncio.to_thread(launch.is_running)
        if not running:
            return True
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(POLL_SECONDS)


async def plugin_reachable(client: MuseScoreClient) -> bool:
    """Whether the plugin answers right now (it answers a ping with "pong").

    Raises:
        ToolError: If the plugin answers but refuses the password: waiting
            longer would not help.
    """
    reply = await client.send_command("ping")
    if reply.get("unauthorized"):
        raise ToolError(
            reply.get("message") or "MuseScore refused the password"
        )
    return reply.get("status") == "success" and reply.get("result") == "pong"


async def score_is_open(client: MuseScoreClient) -> bool:
    """Whether the plugin has a score open."""
    try:
        await client.request("scoreFileInfo")
        return True
    except ToolError:
        return False


async def wait_for_plugin(client: MuseScoreClient, seconds: float) -> bool:
    """Wait up to `seconds` for the user to start the plugin.

    Shows the steps in a popup first, so the user knows what to click.

    Returns:
        connected (bool): Whether the plugin answered in time.
    """
    deadline = time.monotonic() + seconds
    if await plugin_reachable(client):
        return True
    show_popup(f"Start the {PLUGIN_TITLE} plugin", PLUGIN_STEPS)
    while time.monotonic() < deadline:
        await asyncio.sleep(POLL_SECONDS)
        if await plugin_reachable(client):
            return True
    return False


def plugin_guide() -> str:
    """The steps to give the user when MuseScore opened but the plugin didn't."""
    return guide(
        f"MuseScore is open, but the {PLUGIN_TITLE} plugin isn't running "
        "yet, so the editing tools can't reach the score.",
        PLUGIN_STEPS,
    )


def start_musescore(path: Optional[Path]) -> str:
    """Launch MuseScore, or raise a ToolError with the install steps."""
    try:
        return launch.launch(path)
    except (FileNotFoundError, OSError) as e:
        show_popup("Install MuseScore", INSTALL_STEPS)
        raise ToolError(
            guide(f"MuseScore could not be started: {e}", INSTALL_STEPS)
        ) from e


async def refresh_layout(client: MuseScoreClient) -> None:
    """Have MuseScore lay the open score out again, if the plugin can.

    A score written by MuseScore's command line opens with its lyrics crammed
    together until the first edit; a full layout fixes that. Plugins too old to
    know the command are left alone.
    """
    try:
        await client.request("relayout")
    except ToolError as e:
        logger.info(f"Could not refresh the layout: {e}")


async def open_file(
    client: MuseScoreClient, path: Path, wait_seconds: float
) -> Dict[str, Any]:
    """Open a score file where the plugin can reach it.

    With the plugin running, the open score is saved and closed and the file
    opens in its place (MuseScore 4 would put a second score in a window the
    plugin can't reach). Without it, MuseScore is started (or brought to the
    front) with the file, and the user is shown how to start the plugin.
    """
    if await plugin_reachable(client):
        if await score_is_open(client):
            try:
                current = await open_score_path(client)
            except ToolError as e:
                raise ToolError(
                    f"The open score could not be saved first ({e}). Save or "
                    f"close it in MuseScore, then open {path} again."
                ) from e
            reopened = await reopen_in_place(client, path, fallback=current)
            if not reopened["reopened"]:
                raise ToolError(reopened["next_step"])
        else:
            await client.request("openScore", {"path": str(path)})
        await refresh_layout(client)
        return {"success": True, "path": str(path), "connected": True}

    how = await asyncio.to_thread(start_musescore, path)
    connected = await wait_for_plugin(client, wait_seconds)
    result: Dict[str, Any] = {
        "success": True,
        "path": str(path),
        "launched": how,
        "connected": connected,
    }
    if connected:
        await refresh_layout(client)
    else:
        result["next_step"] = plugin_guide()
    return result


class Event(BaseModel):
    pitch: Optional[int | str] = Field(
        None,
        description='Concert pitch: MIDI number (60) or name ("C4", "F#3", "Bb5")',
    )
    pitches: Optional[List[int | str]] = Field(
        None, description="A chord: several pitches"
    )
    duration: str = Field(
        "1/4",
        description='Fraction of a whole note ("1/4", "3/8") or a name ("quarter", "half.", "eighth")',
    )
    tie: bool = Field(
        False, description="Tie to the next note of the same pitch"
    )
    articulations: Optional[List[str]] = Field(
        None,
        description="Marks on the note, e.g. staccato, accent, fermata, trill",
    )
    lyric: Optional[str] = Field(
        None, description='Syllable; end with "-" to hyphenate to the next'
    )
    dynamic: Optional[str] = Field(
        None, description="pp, p, mp, mf, f, ff, sfz..."
    )


class VoicedBar(BaseModel):
    voices: List[List[Event]] = Field(
        description="Up to four voices, each a list of events filling the bar"
    )


class Part(BaseModel):
    instrument: str = Field(description="One of: " + ", ".join(INSTRUMENTS))
    name: Optional[str] = Field(
        None, description="Part name; defaults to the instrument's"
    )
    measures: Optional[List[List[Event] | VoicedBar]] = Field(
        None,
        description="The music, bar by bar: each bar a list of events (one voice) or {voices: [...]}. Leave out for an empty part.",
    )
    staves: Optional[List[List[List[Event] | VoicedBar]]] = Field(
        None,
        description="For two-staff instruments (piano, organ, harp...): one list of bars per staff, upper first",
    )


def dump(value: object) -> object:
    """Turn the pydantic models back into plain dicts and lists."""
    if isinstance(value, BaseModel):
        return {
            k: dump(v) for k, v in value.model_dump(exclude_none=True).items()
        }
    if isinstance(value, list):
        return [dump(v) for v in value]
    if isinstance(value, dict):
        return {k: dump(v) for k, v in value.items()}
    return value


def setup_app_tools(mcp: FastMCP, client: MuseScoreClient) -> None:
    """Register the tools that start MuseScore and open and create scores.

    Args:
        mcp (FastMCP): The server to register the tools on.
        client (MuseScoreClient): The client the tools send their commands
            through.
    """

    @mcp.tool(
        description=(
            "Start MuseScore on the user's computer (or bring it to the front), "
            "optionally with a score file. The plugin then has to be started by "
            "the user (Plugins → MuseScore API Server): a popup shows them how, "
            "and the tool waits up to wait_seconds for it. If it isn't running "
            "by then, the reply's next_step has the steps: show them to the "
            "user, then call connect_to_musescore."
        ),
        tags={"app"},
    )
    async def launch_musescore(
        path: Annotated[
            Optional[str], "Score file to open, e.g. ~/Music/song.mscz"
        ] = None,
        wait_seconds: Annotated[
            float, "How long to wait for the user to start the plugin"
        ] = 60,
    ):
        if path:
            return await open_file(client, checked_path(path), wait_seconds)
        if await plugin_reachable(client):
            return {
                "success": True,
                "connected": True,
                "launched": "already running",
            }
        how = await asyncio.to_thread(start_musescore, None)
        connected = await wait_for_plugin(client, wait_seconds)
        result: Dict[str, Any] = {
            "success": True,
            "launched": how,
            "connected": connected,
        }
        if not connected:
            result["next_step"] = plugin_guide()
        return result

    @mcp.tool(
        description=(
            "Quit MuseScore and start it again with the score that is open "
            "(saved first), e.g. after the plugin file was updated: MuseScore "
            "keeps the old plugin until it restarts. The user then starts the "
            "plugin again (Plugins → MuseScore API Server): a popup shows them "
            "how, and the tool waits up to wait_seconds for it."
        ),
        tags={"app"},
    )
    async def restart_musescore(
        wait_seconds: Annotated[
            float, "How long to wait for the user to start the plugin"
        ] = 60,
    ):
        path: Optional[Path] = None
        if await plugin_reachable(client):
            if await score_is_open(client):
                try:
                    path = await open_score_path(client)
                except ToolError:
                    # A score never saved has no file: MuseScore asks about
                    # it when quitting, and the user answers
                    path = None
            await client.send_command("quitMuseScore")
            await client.close()
        if not await wait_for_quit(client, QUIT_SECONDS):
            show_popup("Close MuseScore", QUIT_STEPS)
            raise ToolError(
                guide(
                    "MuseScore did not quit: it may be asking about unsaved "
                    "changes.",
                    QUIT_STEPS,
                )
            )
        result = await open_file(client, path, wait_seconds) if path else None
        if result is None:
            how = await asyncio.to_thread(start_musescore, None)
            connected = await wait_for_plugin(client, wait_seconds)
            result = {"success": True, "launched": how, "connected": connected}
            if not connected:
                result["next_step"] = plugin_guide()
        result["restarted"] = True
        return result

    @mcp.tool(
        description=(
            "Open an existing score (.mscz, MusicXML, MIDI, Guitar Pro...) to "
            "work on it. If the plugin is running, the open score is saved and "
            "closed and this one opens in its place; otherwise MuseScore is "
            "started with it and the user is shown how to start the plugin "
            "(see launch_musescore)."
        ),
        tags={"app"},
    )
    async def open_score(
        path: Annotated[str, "The score file"],
        wait_seconds: Annotated[
            float, "How long to wait for the user to start the plugin"
        ] = 60,
    ):
        return await open_file(client, checked_path(path), wait_seconds)

    @mcp.tool(
        description=(
            "Create a new score file and open it in MuseScore: title, composer, "
            "key, time signature, tempo, instruments and number of bars, and "
            "optionally the music itself, bar by bar. Works without the plugin: "
            "the score is written as MusicXML and, for a .mscz path, converted "
            "by MuseScore's command line (if that isn't possible, the .musicxml "
            "is kept and opened instead). Pitches are concert pitch; transposing "
            "instruments are written transposed. Articulations: "
            + ", ".join(MARKS)
            + ". Drum parts are created empty."
        ),
        tags={"app"},
    )
    async def create_score(
        path: Annotated[str, "Where to save it: .mscz (default) or .musicxml"],
        parts: Annotated[
            List[Part], "The instruments, top to bottom, with their music"
        ],
        title: Annotated[str, "Title"] = "",
        composer: Annotated[str, "Composer"] = "",
        key: Annotated[
            str, "Concert key, e.g. C, Eb, F#m. One of: " + ", ".join(KEYS)
        ] = "C",
        time_signature: Annotated[str, "E.g. 4/4, 3/4, 6/8"] = "4/4",
        tempo: Annotated[Optional[float], "Quarter notes per minute"] = None,
        measures: Annotated[
            Optional[int],
            "Number of bars; defaults to the longest part's music",
        ] = None,
        open_in_musescore: Annotated[
            bool, "Open it in MuseScore afterwards"
        ] = True,
        overwrite: Annotated[bool, "Replace an existing file"] = False,
        wait_seconds: Annotated[
            float, "How long to wait for the plugin when MuseScore has to start"
        ] = 60,
    ):
        target = Path(path).expanduser()
        if target.suffix.lower() not in (".mscz", ".musicxml", ".xml"):
            target = target.with_suffix(".mscz")
        if target.exists() and not overwrite:
            raise ToolError(
                f"{target} already exists; pass overwrite=True to replace it"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        # For a .mscz, the MusicXML is written in a folder of its own, so a
        # file of the user's with the same name is never touched
        workdir = (
            Path(tempfile.mkdtemp(prefix="mcp-score-"))
            if target.suffix.lower() == ".mscz"
            else None
        )
        xml = (
            workdir / target.with_suffix(".musicxml").name
            if workdir
            else target
        )
        try:
            write_musicxml(
                xml,
                parts=cast(List[Dict[str, Any]], dump(parts)),
                title=title,
                composer=composer,
                key=key,
                time_signature=time_signature,
                tempo=tempo,
                measures=measures,
            )
        except ScoreSpecError as e:
            if workdir:
                shutil.rmtree(workdir, ignore_errors=True)
            raise ToolError(str(e)) from e
        result: Dict[str, Any] = {"success": True}
        made = target
        if workdir:
            try:
                converted = await asyncio.to_thread(launch.convert, xml, target)
                if not converted:
                    made = target.with_suffix(".musicxml")
                    if made.exists() and not overwrite:
                        made = unused_name(made)
                    shutil.copy(xml, made)
                    result["note"] = (
                        "MuseScore's command line could not make the .mscz, so "
                        f"the score was saved as {made.name}; save it as .mscz "
                        "in MuseScore"
                    )
            finally:
                shutil.rmtree(workdir, ignore_errors=True)
        result["path"] = str(made)
        if open_in_musescore:
            opened = await open_file(client, made, wait_seconds)
            result.update({k: v for k, v in opened.items() if k != "path"})
        return result


def unused_name(path: Path) -> Path:
    """Return path, or "name (2).ext", "name (3).ext"... if it is taken."""
    n = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def checked_path(path: str) -> Path:
    """Return the score file, or raise if it doesn't exist or isn't a score."""
    file = Path(path).expanduser()
    if not file.is_file():
        raise ToolError(f"There is no file {file}")
    if file.suffix.lower() not in SCORE_SUFFIXES:
        raise ToolError(f"MuseScore can't open {file.suffix} files")
    return file.resolve()
