"""Staff and instrument tools for MuseScore MCP."""

from typing import Annotated

from fastmcp import FastMCP

from ..client import MuseScoreClient


def setup_staff_instruments_tools(
    mcp: FastMCP, client: MuseScoreClient
) -> None:
    """Register the staff and instrument tools.

    Args:
        mcp (FastMCP): The server to register the tools on.
        client (MuseScoreClient): The client the tools send their commands
            through.
    """

    @mcp.tool(
        description="Add a new staff/instrument to the score.",
        tags={"staff"},
    )
    async def add_instrument(
        instrument_id: Annotated[str, "ID of the instrument to add"],
    ):
        return await client.request(
            "addInstrument", {"instrumentId": instrument_id}
        )

    @mcp.tool(
        description="Mute or unmute a staff's playback (all four voices). The staff stays visible.",
        tags={"staff"},
    )
    async def set_staff_mute(
        staff: Annotated[int, "Staff number (0-based)"],
        mute: Annotated[bool, "True to mute, False to unmute"],
    ):
        return await client.request(
            "setStaffMute", {"staff": staff, "mute": mute}
        )

    @mcp.tool(
        description=(
            "Replace the instrument of a staff's part with one from MuseScore's "
            "instrument list, e.g. violin, alto-saxophone, electric-guitar: its "
            "sound, name, clef and transposition change; the notes stay."
        ),
        tags={"staff"},
    )
    async def set_instrument_sound(
        staff: Annotated[int, "Staff number (0-based)"],
        instrument_id: Annotated[str, "MuseScore instrument id, e.g. violin"],
    ):
        return await client.request(
            "setInstrumentSound",
            {"staff": staff, "instrumentId": instrument_id},
        )
