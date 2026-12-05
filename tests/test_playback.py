"""Playback tools against the mock plugin."""

import pytest
from fastmcp.exceptions import ToolError
from mock_musescore import MockScore
from test_integration import run_with_mock


def test_play_from_a_bar_selects_it_on_every_staff_and_plays():
    async def scenario(c, mock):
        result = (
            await c.call_tool("play", {"start_measure": 3})
        ).structured_content
        assert result["startMeasure"] == "3"
        assert mock.commands[-1] == {
            "action": "playback",
            "params": {"action": "play", "startMeasure": 3, "endMeasure": 3},
        }
        assert mock.score.selected["startStaff"] == 0
        assert mock.score.selected["endStaff"] == 2
        assert mock.score.playback["state"] == "playing"
        assert mock.score.playback["measure"] == 3

    run_with_mock(scenario, MockScore(staves=2, measures=4))


def test_play_without_bars_sends_no_measures():
    async def scenario(c, mock):
        await c.call_tool("play", {})
        assert mock.commands[-1] == {
            "action": "playback",
            "params": {"action": "play"},
        }
        assert mock.score.playback["state"] == "playing"

    run_with_mock(scenario)


def test_pause_stop_and_rewind():
    async def scenario(c, mock):
        await c.call_tool("play", {"start_measure": 2})
        await c.call_tool("pause_playback", {})
        assert mock.score.playback["state"] == "paused"
        await c.call_tool("rewind_playback", {})
        assert mock.score.playback["measure"] == 1
        await c.call_tool("stop_playback", {})
        assert mock.score.playback["state"] == "stopped"

    run_with_mock(scenario)


def test_loop_over_bars_then_play_starts_inside_the_loop():
    async def scenario(c, mock):
        await c.call_tool("toggle_loop", {"start_measure": 2, "end_measure": 3})
        assert mock.score.playback["loop"] == (2, 3)
        await c.call_tool("rewind_playback", {})
        assert mock.score.playback["measure"] == 2
        await c.call_tool("toggle_loop", {})
        assert mock.score.playback["loop"] is None

    run_with_mock(scenario)


@pytest.mark.parametrize(
    ("setting", "key"),
    [
        ("metronome", "metronome"),
        ("count_in", "countin"),
        ("play_repeats", "repeat"),
        ("play_chord_symbols", "play-chord-symbols"),
    ],
)
def test_toggle_playback_setting_switches_it(setting, key):
    async def scenario(c, mock):
        before = mock.score.playback[key]
        await c.call_tool("toggle_playback_setting", {"setting": setting})
        assert mock.score.playback[key] is not before

    run_with_mock(scenario)


def test_play_refuses_a_bar_the_score_does_not_have():
    async def scenario(c, mock):
        with pytest.raises(ToolError):
            await c.call_tool("play", {"start_measure": 9})
        assert mock.score.playback["state"] == "stopped"

    run_with_mock(scenario)


def test_the_plugin_refuses_measures_for_pause():
    async def scenario(c, mock):
        reply = mock.handle_message(
            '{"action": "playback", "params": {"action": "pause", '
            '"startMeasure": 1}}'
        )
        assert "Only play and toggleLoop" in str(reply)

    run_with_mock(scenario)


def test_end_measure_without_start_measure_is_refused():
    async def scenario(c, mock):
        with pytest.raises(ToolError, match="needs a start_measure"):
            await c.call_tool("play", {"end_measure": 3})
        assert mock.score.playback["state"] == "stopped"

    run_with_mock(scenario)


def test_play_from_a_bar_says_it_is_now_selected():
    async def scenario(c, mock):
        result = (
            await c.call_tool("play", {"start_measure": 2, "end_measure": 3})
        ).data
        assert result["selection"] == "selected: bars 2-3"
        one = (await c.call_tool("play", {"start_measure": 2})).data
        assert one["selection"] == "selected: bar 2"

    run_with_mock(scenario)
