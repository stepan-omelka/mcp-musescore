"""Articulations, ornaments and fermatas: the tools against the mock plugin."""

from typing import get_args

import pytest
from fastmcp.exceptions import ToolError
from mock_musescore import MockMuseScore, MockScore
from test_integration import run_with_mock

from src.types.action_types import ArticulationName
from src.utils.lilypond_converter import (
    LILYPOND_ARTICULATIONS,
    process_element,
)

QUARTER = {"numerator": 1, "denominator": 4}


def melody_score(*pitches_or_rests):
    """One bar of quarters: a MIDI pitch is a note, None a rest."""
    mock = MockMuseScore(MockScore(measures=2))
    for pitch in pitches_or_rests:
        action = "addRest" if pitch is None else "addNote"
        params = {"duration": QUARTER, "advanceCursorAfterAction": True}
        if pitch is not None:
            params["pitch"] = pitch
        mock.process_command({"action": action, "params": params})
    mock.score.cursor_tick = 0
    return mock.score


def first_bar(mock):
    return [e for e in mock.score.elements[0] if e["startTick"] < 1920]


def test_every_name_has_a_lilypond_mark():
    assert set(get_args(ArticulationName)) == set(LILYPOND_ARTICULATIONS)


@pytest.mark.parametrize(
    "name", ["staccato", "portato", "staccatissimo", "up_bow", "trill"]
)
def test_add_articulation_marks_every_chord_in_the_range(name):
    async def scenario(c, mock):
        result = (
            await c.call_tool(
                "add_articulation", {"start_measure": 1, "symbol": name}
            )
        ).data
        assert result["added"] == 3
        chords = [e for e in first_bar(mock) if e["name"] == "Chord"]
        assert all(e["articulations"] == [name] for e in chords)

    run_with_mock(scenario, melody_score(60, 62, None, 64))


def test_add_articulation_is_idempotent_and_marks_stack():
    async def scenario(c, mock):
        for name in ("accent", "staccato", "accent"):
            await c.call_tool(
                "add_articulation", {"start_measure": 1, "symbol": name}
            )
        assert first_bar(mock)[0]["articulations"] == ["accent", "staccato"]

    run_with_mock(scenario, melody_score(60, 62, 64, 65))


def test_a_fermata_goes_on_rests_too_and_on_one_beat():
    async def scenario(c, mock):
        await c.call_tool(
            "add_articulation",
            {
                "start_measure": 1,
                "symbol": "long_fermata",
                "start_beat": 3,
                "end_beat": 4,
            },
        )
        assert [e.get("fermata") for e in first_bar(mock)] == [
            None,
            None,
            "long_fermata",
            "long_fermata",
        ]

    run_with_mock(scenario, melody_score(60, 62, None, 64))


def test_with_pitches_a_fermata_skips_rests():
    async def scenario(c, mock):
        await c.call_tool(
            "add_articulation",
            {"start_measure": 1, "symbol": "fermata", "pitches": [64]},
        )
        assert [e.get("fermata") for e in first_bar(mock)] == [
            None,
            None,
            None,
            "fermata",
        ]

    run_with_mock(scenario, melody_score(60, 62, None, 64))


def test_remove_articulations_takes_off_only_the_named_ones():
    async def scenario(c, mock):
        for name in ("staccato", "trill", "fermata"):
            await c.call_tool(
                "add_articulation", {"start_measure": 1, "symbol": name}
            )
        gone = (
            await c.call_tool(
                "remove_articulations",
                {"start_measure": 1, "symbols": ["trill", "fermata"]},
            )
        ).data
        assert gone["removed"] == 2 + 2  # two trills, two fermatas
        bar = first_bar(mock)
        assert [e.get("articulations") for e in bar] == [["staccato"]] * 2
        assert not any("fermata" in e for e in bar)

    run_with_mock(scenario, melody_score(60, 62))


def test_get_score_shows_the_marks_in_lilypond():
    async def scenario(c, mock):
        for name in ("staccato", "fermata"):
            await c.call_tool(
                "add_articulation",
                {"start_measure": 1, "symbol": name, "end_beat": 1},
            )
        text = (await c.call_tool("get_score", {})).content[0].text
        assert "c'4-.\\fermata" in text

    run_with_mock(scenario, melody_score(60, 62, 64, 65))


def test_an_unknown_articulation_is_refused():
    async def scenario(c, mock):
        with pytest.raises(ToolError):
            await c.call_tool(
                "add_articulation", {"start_measure": 1, "symbol": "wobble"}
            )

    run_with_mock(scenario, melody_score(60))


@pytest.mark.parametrize(
    ("element", "lilypond"),
    [
        (
            {
                "name": "Chord",
                "durationTicks": 480,
                "notes": [{"pitchMidi": 60}],
                "articulations": ["accent", "tenuto"],
            },
            "c'4->--",
        ),
        (
            {
                "name": "Chord",
                "durationTicks": 960,
                "notes": [{"pitchMidi": 60, "tieForward": True}],
                "articulations": ["trill"],
            },
            "c'2~\\trill",
        ),
        (
            {"name": "Rest", "durationTicks": 1920, "fermata": "fermata"},
            "r1\\fermata",
        ),
        (
            {
                "name": "Chord",
                "durationTicks": 480,
                "notes": [{"pitchMidi": 60}, {"pitchMidi": 64}],
                "articulations": ["symbol 9999"],
            },
            "<c' e'>4",
        ),
    ],
)
def test_lilypond_marks(element, lilypond):
    assert process_element(element) == lilypond


def test_a_fermata_of_another_kind_is_replaced_and_one_is_kept():
    async def scenario(c, mock):
        for name in ("fermata", "long_fermata", "long_fermata"):
            added = (
                await c.call_tool(
                    "add_articulation",
                    {"start_measure": 1, "symbol": name, "start_beat": 4},
                )
            ).data["added"]
        assert added == 0
        assert [e.get("fermata") for e in first_bar(mock)] == [
            None,
            None,
            None,
            "long_fermata",
        ]

    run_with_mock(scenario, melody_score(60, 62, 64, 65))


def test_a_fermata_goes_on_one_voice_per_beat():
    score = melody_score(60, 62, 64, 65)
    score.elements[0].append(
        {
            "name": "Rest",
            "startTick": 1440,
            "durationTicks": 480,
            "voice": 1,
        }
    )

    async def scenario(c, mock):
        result = (
            await c.call_tool(
                "add_articulation",
                {"start_measure": 1, "symbol": "fermata", "start_beat": 4},
            )
        ).data
        assert result["added"] == 1
        beat4 = [e for e in mock.score.elements[0] if e["startTick"] == 1440]
        assert sum("fermata" in e for e in beat4) == 1

    run_with_mock(scenario, score)


def test_rest_fallback_keeps_its_marks_in_lilypond():
    chord_without_pitches = {
        "name": "Chord",
        "durationTicks": 480,
        "notes": [],
        "fermata": "fermata",
    }
    assert process_element(chord_without_pitches) == "r4\\fermata"
