"""Playback tools for MuseScore MCP."""

from typing import Annotated, Literal, Optional

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from ..bars import BAR_HELP, Bar, bar_numbers, send
from ..client import MuseScoreClient

NO_STATE = (
    " MuseScore's plugin API can't tell whether the score is playing, so the "
    "reply says what was asked, not what is playing now."
)

SETTINGS = {
    "metronome": "toggleMetronome",
    "count_in": "toggleCountIn",
    "play_repeats": "togglePlayRepeats",
    "play_chord_symbols": "togglePlayChordSymbols",
}
"""The playback settings toggle_playback_setting can switch, by plugin action."""


def setup_playback_tools(mcp: FastMCP, client: MuseScoreClient) -> None:
    """Register the playback tools.

    Args:
        mcp (FastMCP): The server to register the tools on.
        client (MuseScoreClient): The client the tools send their commands
            through.
    """

    async def playback(
        action: str, start: Optional[Bar] = None, end: Optional[Bar] = None
    ):
        if start is None and end is None:
            return await client.request("playback", {"action": action})
        if start is None:
            raise ToolError(
                "end_measure needs a start_measure too (without one, playback "
                "starts from the selection)"
            )
        bars = await bar_numbers(client)
        first, last = bars.bounds(start, end)
        return await send(
            client,
            bars,
            "playback",
            {"action": action, "startMeasure": first, "endMeasure": last},
        )

    @mcp.tool(
        description=(
            "Play the score in MuseScore, as its Play button does, so the "
            "user hears it. With start_measure, playback starts at that bar "
            "(the bars are selected on every staff, so every staff sounds, and "
            "stay selected); "
            "without, it starts from the selection or cursor. If the score "
            "is already playing it jumps there and keeps playing. To hear "
            "only some bars over and over, call toggle_loop with them first."
            + NO_STATE
        ),
        tags={"playback"},
    )
    async def play(
        start_measure: Annotated[
            Optional[Bar],
            f"Bar to start at, {BAR_HELP}. Defaults to the selection.",
        ] = None,
        end_measure: Annotated[
            Optional[Bar],
            "Last bar to select with start_measure. Playback does not stop "
            "there unless a loop is on. Defaults to start_measure.",
        ] = None,
    ):
        return await playback("play", start_measure, end_measure)

    @mcp.tool(
        description=(
            "Pause playback in MuseScore, keeping the playback position. "
            "Does nothing if the score is not playing."
        ),
        tags={"playback"},
    )
    async def pause_playback():
        return await playback("pause")

    @mcp.tool(
        description="Stop playback in MuseScore.",
        tags={"playback"},
    )
    async def stop_playback():
        return await playback("stop")

    @mcp.tool(
        description=(
            "Move the playback position back to the start of the score (or "
            "of the loop, when a loop is on)."
        ),
        tags={"playback"},
    )
    async def rewind_playback():
        return await playback("rewind")

    @mcp.tool(
        description=(
            "Turn loop playback on or off, as MuseScore's Loop button does. "
            "With start_measure (and end_measure), a loop that is off is "
            "turned on over those bars; a loop that is on is turned off, so "
            "call it again to loop the new bars." + NO_STATE
        ),
        tags={"playback"},
    )
    async def toggle_loop(
        start_measure: Annotated[
            Optional[Bar],
            f"First bar of the loop, {BAR_HELP}. Defaults to the selection, "
            "or the whole score.",
        ] = None,
        end_measure: Annotated[
            Optional[Bar],
            "Last bar of the loop, inclusive. Defaults to start_measure.",
        ] = None,
    ):
        return await playback("toggleLoop", start_measure, end_measure)

    @mcp.tool(
        description=(
            "Switch a playback setting on or off, as MuseScore's playback "
            "toolbar does: the metronome, the count-in before playback, "
            "playing repeats, or playing chord symbols." + NO_STATE
        ),
        tags={"playback"},
    )
    async def toggle_playback_setting(
        setting: Annotated[
            Literal[
                "metronome", "count_in", "play_repeats", "play_chord_symbols"
            ],
            "The setting to switch",
        ],
    ):
        return await playback(SETTINGS[setting])
