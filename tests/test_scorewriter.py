"""The MusicXML writer behind create_score."""

import xml.etree.ElementTree as ET
from fractions import Fraction

import pytest

from src.scorewriter import (
    ScoreSpecError,
    build_musicxml,
    midi_of,
    note_type,
    parse_duration,
    spell,
    written_key,
)


def root_of(tree):
    root = tree.getroot()
    assert root is not None
    return root


def notes(tree, part=0):
    return root_of(tree).findall("part")[part].iter("note")


def one(element, path):
    """The element at path, which must be there."""
    found = element.find(path)
    assert found is not None, path
    return found


@pytest.mark.parametrize(
    ("value", "length"),
    [
        ("1/4", Fraction(1, 4)),
        ("3/8", Fraction(3, 8)),
        ("quarter", Fraction(1, 4)),
        ("half.", Fraction(3, 4)),
        ("eighth..", Fraction(7, 32)),
        (0.5, Fraction(1, 2)),
    ],
)
def test_durations(value, length):
    assert parse_duration(value) == length


def test_a_length_no_single_note_has_is_refused():
    with pytest.raises(ScoreSpecError, match="tied notes"):
        note_type(Fraction(5, 8))
    assert note_type(Fraction(3, 8)) == ("quarter", 1)


def test_pitches_by_number_and_name():
    assert midi_of("C4") == 60 and midi_of("Bb3") == 58 and midi_of(61) == 61
    assert spell(61, fifths=2) == ("C", 1, 4)
    assert spell(61, fifths=-3) == ("D", -1, 4)
    assert spell("C#4", fifths=-3) == ("C", 1, 4)
    with pytest.raises(ScoreSpecError):
        midi_of("H2")


def test_written_keys_of_transposing_instruments():
    assert written_key(-2, -2) == 0  # Bb concert is C for a Bb clarinet
    assert written_key(-3, -14) == -1  # Eb concert is F for a tenor sax
    assert written_key(0, -9) == 3  # C concert is A for an alto sax
    assert written_key(0, -12) == 0  # guitar: an octave only


def test_score_has_title_parts_key_time_tempo_and_rests():
    tree = build_musicxml(
        parts=[{"instrument": "piano"}, {"instrument": "violin"}],
        title="Sketch",
        composer="Me",
        key="Eb",
        time_signature="3/4",
        tempo=90,
        measures=3,
    )
    root = root_of(tree)
    assert root.findtext("work/work-title") == "Sketch"
    assert root.findtext("identification/creator") == "Me"
    assert [p.findtext("part-name") for p in root.iter("score-part")] == [
        "Piano",
        "Violin",
    ]
    piano = root.findall("part")[0]
    attrs = one(piano, "measure/attributes")
    assert attrs.findtext("key/fifths") == "-3"
    assert attrs.findtext("time/beats") == "3"
    assert attrs.findtext("staves") == "2"
    assert [c.findtext("sign") for c in attrs.findall("clef")] == ["G", "F"]
    assert one(piano, "measure/direction/sound").get("tempo") == "90"
    assert len(piano.findall("measure")) == 3
    # every bar of every staff is a whole-bar rest
    assert all(one(n, "rest").get("measure") == "yes" for n in notes(tree))


def test_notes_chords_ties_marks_lyrics_and_voices():
    tree = build_musicxml(
        parts=[
            {
                "instrument": "piano",
                "staves": [
                    [
                        {
                            "voices": [
                                [
                                    {
                                        "pitches": [60, 64],
                                        "duration": "1/2",
                                        "tie": True,
                                        "articulations": ["accent", "fermata"],
                                    },
                                    {"pitches": [60, 64], "duration": "1/2"},
                                ],
                                [
                                    {
                                        "pitch": "G3",
                                        "duration": "1/1",
                                        "lyric": "la",
                                    }
                                ],
                            ]
                        }
                    ],
                    [
                        [
                            {
                                "pitch": 48,
                                "duration": "1/4",
                                "articulations": ["trill"],
                            }
                        ]
                    ],
                ],
            }
        ]
    )
    all_notes = list(notes(tree))
    first, second = all_notes[0], all_notes[1]
    assert second.find("chord") is not None
    assert one(first, "tie").get("type") == "start"
    assert first.find("notations/articulations/accent") is not None
    assert first.findtext("notations/fermata") == "normal"
    assert second.find("notations/articulations") is None  # marks once a chord
    voice2 = [n for n in all_notes if n.findtext("voice") == "2"]
    assert voice2[0].findtext("lyric/text") == "la"
    lower = [n for n in all_notes if n.findtext("staff") == "2"]
    assert lower[0].find("notations/ornaments/trill-mark") is not None
    # the lower staff's quarter is filled up to the barline with rests
    assert [n.findtext("type") for n in lower] == ["quarter", "half", "quarter"]


def test_transposing_instruments_are_written_transposed():
    tree = build_musicxml(
        parts=[
            {
                "instrument": "clarinet",
                "measures": [[{"pitch": 70, "duration": "1/1"}]],
            }
        ],
        key="Bb",
    )
    part = one(root_of(tree), "part")
    assert part.findtext("measure/attributes/key/fifths") == "0"
    assert part.findtext("measure/attributes/transpose/chromatic") == "-2"
    pitch = one(part, "measure/note/pitch")
    assert (pitch.findtext("step"), pitch.findtext("octave")) == ("C", "5")


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ({"parts": []}, "at least one part"),
        ({"parts": [{"instrument": "kazoo"}]}, "unknown instrument"),
        ({"parts": [{"instrument": "flute"}], "key": "H"}, "Unknown key"),
        (
            {"parts": [{"instrument": "flute"}], "time_signature": "4/5"},
            "not like",
        ),
        (
            {
                "parts": [
                    {"instrument": "drumset", "measures": [[{"pitch": 36}]]}
                ]
            },
            "drum parts are created empty",
        ),
        (
            {
                "parts": [
                    {
                        "instrument": "flute",
                        "measures": [
                            [{"pitch": 72, "articulations": ["wobble"]}]
                        ],
                    }
                ]
            },
            "unknown articulation",
        ),
        (
            {
                "parts": [{"instrument": "flute", "measures": [[], []]}],
                "measures": 1,
            },
            "measures=1",
        ),
        (
            {"parts": [{"instrument": "flute", "staves": [[], []]}]},
            "staff/staves",
        ),
    ],
)
def test_bad_descriptions_are_refused(spec, message):
    with pytest.raises(ScoreSpecError, match=message):
        build_musicxml(**spec)


def test_the_document_is_well_formed(tmp_path):
    from src.scorewriter import write_musicxml

    path = write_musicxml(
        tmp_path / "x.musicxml", parts=[{"instrument": "voice"}], title="A & B"
    )
    text = path.read_text()
    assert text.startswith('<?xml version="1.0"')
    assert (
        ET.fromstring(text.split("\n", 2)[2]).findtext("work/work-title")
        == "A & B"
    )


def test_ties_are_closed_on_the_next_note_across_the_barline():
    tree = build_musicxml(
        parts=[
            {
                "instrument": "flute",
                "measures": [
                    [
                        {"pitch": 72, "duration": "1/2"},
                        {"pitches": [72, 76], "duration": "1/2", "tie": True},
                    ],
                    [{"pitches": [72, 79], "duration": "1/1"}],
                ],
            }
        ]
    )
    played = [n for n in notes(tree) if n.find("rest") is None]
    ties = [[t.get("type") for t in n.findall("tie")] for n in played]
    assert ties == [[], ["start"], ["start"], ["stop"], []]
    assert [
        t.get("type") for t in one(played[3], "notations").findall("tied")
    ] == ["stop"]


def test_hyphenated_lyrics_continue_as_middle_and_end():
    tree = build_musicxml(
        parts=[
            {
                "instrument": "voice",
                "measures": [
                    [
                        {"pitch": 60, "lyric": "Glo-"},
                        {"pitch": 62, "lyric": "ri-"},
                        {"pitch": 64, "lyric": "a"},
                        {"pitch": 65, "lyric": "sing"},
                    ]
                ],
            }
        ]
    )
    assert [n.findtext("lyric/syllabic") for n in notes(tree)] == [
        "begin",
        "middle",
        "end",
        "single",
    ]


def test_staccatissimo_variants_map_to_musicxml_wedge_and_stroke():
    tree = build_musicxml(
        parts=[
            {
                "instrument": "flute",
                "measures": [
                    [
                        {"pitch": 72, "articulations": ["staccatissimo_wedge"]},
                        {
                            "pitch": 72,
                            "articulations": ["staccatissimo_stroke"],
                        },
                    ]
                ],
            }
        ]
    )
    marks = [
        [a.tag for a in n.findall("notations/articulations/*")]
        for n in notes(tree)
        if n.find("rest") is None
    ]
    assert marks == [["staccatissimo"], ["spiccato"]]


def test_no_explicit_final_barline():
    tree = build_musicxml(
        [
            {
                "instrument": "piano",
                "measures": [[{"pitch": "C4", "duration": "whole"}]],
            }
        ]
    )
    assert not list(root_of(tree).iter("barline"))
