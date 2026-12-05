"""Write a new score as a MusicXML file, with no MuseScore needed.

create_score uses this to make a piece hands-free: the file opens in MuseScore
(or any notation app) whether or not the plugin is running. Instruments come
from MuseScore's own instrument list (their MusicXML sound ids, clefs and
transpositions), so MuseScore recognises them on import.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

DIVISIONS = 480
"""MusicXML divisions per quarter note, as MuseScore uses."""


@dataclass(frozen=True)
class Instrument:
    """An instrument as MuseScore's instruments.xml defines it.

    Attributes:
        name (str): The part name.
        sound (str): The MusicXML instrument-sound id (MuseScore's musicXMLid).
        clefs (Tuple[str, ...]): One clef per staff: "G", "F", "C3", "G8vb",
            "F8vb" or "PERC".
        chromatic (int): Written-to-sounding transposition in semitones.
        diatonic (int): The same in diatonic steps.
    """

    name: str
    sound: str
    clefs: Tuple[str, ...] = ("G",)
    chromatic: int = 0
    diatonic: int = 0


INSTRUMENTS: Dict[str, Instrument] = {
    "piano": Instrument("Piano", "keyboard.piano", ("G", "F")),
    "electric_piano": Instrument(
        "Electric Piano", "keyboard.piano.electric", ("G", "F")
    ),
    "organ": Instrument("Organ", "keyboard.organ", ("G", "F")),
    "harpsichord": Instrument(
        "Harpsichord", "keyboard.harpsichord", ("G", "F")
    ),
    "harp": Instrument("Harp", "pluck.harp", ("G", "F")),
    "acoustic_guitar": Instrument(
        "Acoustic Guitar", "pluck.guitar.acoustic", ("G8vb",), -12, -7
    ),
    "electric_guitar": Instrument(
        "Electric Guitar", "pluck.guitar.electric", ("G8vb",), -12, -7
    ),
    "bass_guitar": Instrument(
        "Bass Guitar", "pluck.bass.electric", ("F8vb",), -12, -7
    ),
    "drumset": Instrument("Drum Kit", "drum.group.set", ("PERC",)),
    "violin": Instrument("Violin", "strings.violin"),
    "viola": Instrument("Viola", "strings.viola", ("C3",)),
    "cello": Instrument("Violoncello", "strings.cello", ("F",)),
    "contrabass": Instrument(
        "Contrabass", "strings.contrabass", ("F8vb",), -12, -7
    ),
    "flute": Instrument("Flute", "wind.flutes.flute"),
    "oboe": Instrument("Oboe", "wind.reed.oboe"),
    "clarinet": Instrument(
        "Clarinet in B♭", "wind.reed.clarinet.bflat", ("G",), -2, -1
    ),
    "bassoon": Instrument("Bassoon", "wind.reed.bassoon", ("F",)),
    "alto_sax": Instrument(
        "Alto Saxophone", "wind.reed.saxophone.alto", ("G",), -9, -5
    ),
    "tenor_sax": Instrument(
        "Tenor Saxophone", "wind.reed.saxophone.tenor", ("G",), -14, -8
    ),
    "trumpet": Instrument(
        "Trumpet in B♭", "brass.trumpet.bflat", ("G",), -2, -1
    ),
    "horn": Instrument("Horn in F", "brass.french-horn", ("G",), -7, -4),
    "trombone": Instrument("Trombone", "brass.trombone", ("F",)),
    "tuba": Instrument("Tuba", "brass.tuba", ("F",)),
    "voice": Instrument("Voice", "voice.vocals"),
    "soprano": Instrument("Soprano", "voice.soprano"),
    "alto": Instrument("Alto", "voice.alto"),
    "tenor": Instrument("Tenor", "voice.tenor", ("G8vb",), -12, -7),
    "bass": Instrument("Bass", "voice.bass", ("F",)),
}
"""The instruments create_score offers, by name."""

CLEFS = {
    "G": ("G", 2, 0),
    "F": ("F", 4, 0),
    "C3": ("C", 3, 0),
    "G8vb": ("G", 2, -1),
    "F8vb": ("F", 4, -1),
    "PERC": ("percussion", 3, 0),
}
"""Clef name -> (sign, line, octave change)."""

NOTE_TYPES = {
    Fraction(1): "whole",
    Fraction(1, 2): "half",
    Fraction(1, 4): "quarter",
    Fraction(1, 8): "eighth",
    Fraction(1, 16): "16th",
    Fraction(1, 32): "32nd",
    Fraction(1, 64): "64th",
}
"""Undotted note values (as a fraction of a whole note) -> MusicXML type."""

ARTICULATIONS = {
    "accent": "accent",
    "marcato": "strong-accent",
    "staccato": "staccato",
    "tenuto": "tenuto",
    "staccatissimo": "staccatissimo",
    "staccatissimo_wedge": "staccatissimo",
    "staccatissimo_stroke": "spiccato",
    "portato": "detached-legato",
    "stress": "stress",
    "unstress": "unstress",
    "soft_accent": "soft-accent",
}
"""Names (as add_articulation takes them) -> MusicXML <articulations>."""

TECHNICAL = {
    "up_bow": "up-bow",
    "down_bow": "down-bow",
    "harmonic": "harmonic",
    "snap_pizzicato": "snap-pizzicato",
}
"""Names -> MusicXML <technical>."""

ORNAMENTS = {
    "trill": "trill-mark",
    "short_trill": "inverted-mordent",
    "mordent": "mordent",
    "turn": "turn",
    "inverted_turn": "inverted-turn",
}
"""Names -> MusicXML <ornaments>."""

FERMATAS = {
    "fermata": "normal",
    "short_fermata": "angled",
    "long_fermata": "square",
    "very_short_fermata": "double-angled",
    "very_long_fermata": "double-square",
}
"""Names -> MusicXML <fermata> shapes."""

MARKS = sorted({*ARTICULATIONS, *TECHNICAL, *ORNAMENTS, *FERMATAS})
"""Every mark a note may carry."""

DYNAMICS = {"ppp", "pp", "p", "mp", "mf", "f", "ff", "fff", "sf", "sfz", "fp"}

SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

NOTE_NAME = re.compile(r"^([A-Ga-g])(#|b|x|bb)?(-?\d)$")

KEYS = {
    "Cb": -7, "Gb": -6, "Db": -5, "Ab": -4, "Eb": -3, "Bb": -2, "F": -1,
    "C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7,
    "Abm": -7, "Ebm": -6, "Bbm": -5, "Fm": -4, "Cm": -3, "Gm": -2, "Dm": -1,
    "Am": 0, "Em": 1, "Bm": 2, "F#m": 3, "C#m": 4, "G#m": 5, "D#m": 6,
    "A#m": 7,
}  # fmt: skip
"""Key names ("Eb", "F#m") -> fifths."""


class ScoreSpecError(ValueError):
    """The score description can't be written; the message says why."""


Pitch = Union[int, str]


def midi_of(pitch: Pitch) -> int:
    """Return the MIDI number of 60 or a name like "C4", "F#3", "Bb5".

    Raises:
        ScoreSpecError: If the pitch is neither.
    """
    if isinstance(pitch, int) and not isinstance(pitch, bool):
        if not 0 <= pitch <= 127:
            raise ScoreSpecError(f"MIDI pitch {pitch} is out of range 0-127")
        return pitch
    match = NOTE_NAME.match(str(pitch).strip())
    if not match:
        raise ScoreSpecError(
            f"Pitch {pitch!r} is not a MIDI number or a name like C4, F#3, Bb5"
        )
    letter, accidental, octave = match.groups()
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    shift = {None: 0, "#": 1, "x": 2, "b": -1, "bb": -2}[accidental]
    return 12 * (int(octave) + 1) + base[letter.upper()] + shift


def spell(pitch: Pitch, fifths: int) -> Tuple[str, int, int]:
    """Return (step, alter, octave) of a pitch.

    A name keeps its own spelling; a MIDI number is spelled with sharps in sharp
    keys and flats in flat keys.
    """
    named = NOTE_NAME.match(pitch.strip()) if isinstance(pitch, str) else None
    if named:
        letter, accidental, octave = named.groups()
        alter = {None: 0, "#": 1, "x": 2, "b": -1, "bb": -2}[accidental]
        return letter.upper(), alter, int(octave)
    midi = midi_of(pitch)
    name = (FLAT_NAMES if fifths < 0 else SHARP_NAMES)[midi % 12]
    alter = 1 if "#" in name else -1 if "b" in name else 0
    return name[0], alter, midi // 12 - 1


def parse_duration(value: object) -> Fraction:
    """Read a duration: "1/4", "3/8", 0.25 or the names "quarter", "half."...

    Durations are fractions of a whole note; a trailing "." dots a name.

    Raises:
        ScoreSpecError: If the duration can't be read or is not positive.
    """
    names = {v: k for k, v in NOTE_TYPES.items()} | {"16th": Fraction(1, 16)}
    text = str(value).strip().lower()
    dots = len(text) - len(text.rstrip("."))
    base = text.rstrip(".")
    try:
        if base in names:
            length = names[base] * (2 - Fraction(1, 2**dots))
        else:
            length = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise ScoreSpecError(
            f"Duration {value!r} is not a fraction of a whole note like 1/4 "
            "or 3/8, or a name like quarter or half."
        ) from None
    if length <= 0:
        raise ScoreSpecError(f"Duration {value!r} is not positive")
    return length


def note_type(length: Fraction) -> Tuple[str, int]:
    """Return the MusicXML type and dots of a length.

    Raises:
        ScoreSpecError: If no single (dotted) note has that length, e.g. 5/8;
            such a note has to be written as tied notes.
    """
    for base, name in NOTE_TYPES.items():
        for dots in range(3):
            if base * (2 - Fraction(1, 2**dots)) == length:
                return name, dots
    raise ScoreSpecError(
        f"No single note lasts {length} of a whole note: write it as tied "
        "notes (e.g. 1/2 tied to 1/8)"
    )


def _sub(
    parent: ET.Element, tag: str, text: object = None, **attrs: object
) -> ET.Element:
    element = ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})
    if text is not None:
        element.text = str(text)
    return element


@dataclass
class _Part:
    instrument: Instrument
    name: str
    staves: List[List[List[Dict[str, Any]]]]


def _parts(parts: Sequence[Dict[str, Any]]) -> List[_Part]:
    if not parts:
        raise ScoreSpecError("A score needs at least one part")
    out = []
    for i, spec in enumerate(parts):
        key = str(spec.get("instrument", "")).strip().lower().replace(" ", "_")
        if key not in INSTRUMENTS:
            raise ScoreSpecError(
                f"Part {i + 1}: unknown instrument {spec.get('instrument')!r}; "
                f"choose from {', '.join(INSTRUMENTS)}"
            )
        instrument = INSTRUMENTS[key]
        staves = spec.get("staves")
        if staves is None:
            staves = [spec.get("measures") or []]
        if len(staves) > len(instrument.clefs):
            raise ScoreSpecError(
                f"Part {i + 1} ({instrument.name}) has {len(instrument.clefs)} "
                f"staff/staves, not {len(staves)}"
            )
        staves = list(staves) + [[]] * (len(instrument.clefs) - len(staves))
        out.append(
            _Part(instrument, spec.get("name") or instrument.name, staves)
        )
    return out


def _write_note(
    measure: ET.Element,
    event: Dict[str, Any],
    staff: int,
    voice: int,
    fifths: int,
    where: str,
    chromatic: int = 0,
    state: Optional[Dict[str, Any]] = None,
) -> Fraction:
    """Append one note, chord or rest; return its length.

    Pitches are concert (sounding) pitches. On a transposing instrument
    (chromatic != 0) they are written transposed, spelled in the written key.
    `state` carries what the voice's previous note left open: the pitches tied
    into this one ("tied", which get a tie stop) and whether its lyric ended
    with a hyphen ("hyphen", so this syllable is "middle" or "end").
    """
    state = state if state is not None else {}
    tied_in = state.get("tied", set())
    tied_out = set()
    length = parse_duration(event.get("duration", "1/4"))
    kind, dots = note_type(length)
    pitches = event.get("pitches")
    if pitches is None and event.get("pitch") is not None:
        pitches = [event["pitch"]]
    marks = list(event.get("articulations") or [])
    for mark in marks:
        if mark not in MARKS:
            raise ScoreSpecError(
                f"{where}: unknown articulation {mark!r}; choose from "
                + ", ".join(MARKS)
            )
    if event.get("dynamic"):
        if event["dynamic"] not in DYNAMICS:
            raise ScoreSpecError(
                f"{where}: unknown dynamic {event['dynamic']!r}; choose from "
                + ", ".join(sorted(DYNAMICS))
            )
        direction = _sub(measure, "direction", placement="below")
        kind_el = _sub(_sub(direction, "direction-type"), "dynamics")
        _sub(kind_el, event["dynamic"])
        _sub(direction, "staff", staff)
    for n, pitch in enumerate(pitches or [None]):
        note = _sub(measure, "note")
        if n:
            _sub(note, "chord")
        midi = None
        if pitch is None:
            _sub(note, "rest")
        else:
            if chromatic:
                pitch = midi_of(pitch) - chromatic
            midi = midi_of(pitch)
            step, alter, octave = spell(pitch, fifths)
            p = _sub(note, "pitch")
            _sub(p, "step", step)
            if alter:
                _sub(p, "alter", alter)
            _sub(p, "octave", octave)
        _sub(note, "duration", int(length * 4 * DIVISIONS))
        tie_stop = midi is not None and midi in tied_in
        tie_start = midi is not None and bool(event.get("tie"))
        if tie_stop:
            _sub(note, "tie", type="stop")
        if tie_start:
            _sub(note, "tie", type="start")
            tied_out.add(midi)
        _sub(note, "voice", voice)
        _sub(note, "type", kind)
        for _ in range(dots):
            _sub(note, "dot")
        _sub(note, "staff", staff)
        notations = None
        if tie_stop or tie_start:
            notations = _sub(note, "notations")
            if tie_stop:
                _sub(notations, "tied", type="stop")
            if tie_start:
                _sub(notations, "tied", type="start")
        if n == 0 and marks:
            notations = (
                notations if notations is not None else _sub(note, "notations")
            )
            groups = [
                ("articulations", ARTICULATIONS),
                ("technical", TECHNICAL),
                ("ornaments", ORNAMENTS),
            ]
            for tag, table in groups:
                wanted = [table[m] for m in marks if m in table]
                if wanted:
                    group = _sub(notations, tag)
                    for name in wanted:
                        _sub(group, name)
            for m in marks:
                if m in FERMATAS:
                    _sub(notations, "fermata", FERMATAS[m], type="upright")
        if n == 0 and event.get("lyric") and pitch is not None:
            lyric = _sub(note, "lyric", number=1)
            text = str(event["lyric"])
            hyphen = text.endswith("-")
            if state.get("hyphen"):
                syllabic = "middle" if hyphen else "end"
            else:
                syllabic = "begin" if hyphen else "single"
            _sub(lyric, "syllabic", syllabic)
            _sub(lyric, "text", text.rstrip("-"))
            state["hyphen"] = hyphen
    state["tied"] = tied_out
    return length


def build_musicxml(
    parts: Sequence[Dict[str, Any]],
    title: str = "",
    composer: str = "",
    key: str = "C",
    time_signature: str = "4/4",
    tempo: Optional[float] = None,
    measures: Optional[int] = None,
) -> ET.ElementTree:
    """Build a MusicXML score-partwise document.

    Args:
        parts (Sequence[Dict[str, Any]]): One dict per part: "instrument" (a key
            of INSTRUMENTS), optional "name", and its music as "measures" (a
            list of bars, each a list of events) or, for a two-staff instrument,
            "staves" (one such list per staff). An event is {"pitch": 60 or
            "C4"} or {"pitches": [...]} for a chord, or no pitch for a rest,
            with "duration" ("1/4", "3/8", "quarter."...), and optionally "tie",
            "articulations", "lyric" and "dynamic". A bar may also be {"voices":
            [[events], [events]]} for up to four voices.
        title (str): The title.
        composer (str): The composer.
        key (str): The key, e.g. "C", "Eb", "F#m".
        time_signature (str): E.g. "4/4", "6/8".
        tempo (Optional[float]): Quarter notes per minute.
        measures (Optional[int]): Number of bars; defaults to the longest part.
            Bars without music are whole-bar rests.

    Returns:
        tree (ET.ElementTree): The document.

    Raises:
        ScoreSpecError: If something can't be written; the message says what.
    """
    if key not in KEYS:
        raise ScoreSpecError(
            f"Unknown key {key!r}; use a name like C, Eb, F#m ({', '.join(KEYS)})"
        )
    fifths = KEYS[key]
    match = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", time_signature)
    if not match or int(match.group(2)) not in (1, 2, 4, 8, 16, 32):
        raise ScoreSpecError(
            f"Time signature {time_signature!r} is not like 4/4 or 6/8"
        )
    beats, beat_type = int(match.group(1)), int(match.group(2))
    bar_length = Fraction(beats, beat_type)
    specs = _parts(parts)
    longest = max(len(staff) for p in specs for staff in p.staves)
    total = measures if measures is not None else max(longest, 1)
    if total < longest:
        raise ScoreSpecError(
            f"measures={total}, but a part has {longest} bars of music"
        )
    if total < 1:
        raise ScoreSpecError("A score needs at least one bar")

    root = ET.Element("score-partwise", version="4.0")
    if title:
        _sub(_sub(root, "work"), "work-title", title)
    ident = _sub(root, "identification")
    if composer:
        _sub(ident, "creator", composer, type="composer")
    _sub(_sub(ident, "encoding"), "software", "mcp-musescore")
    part_list = _sub(root, "part-list")
    for i, part in enumerate(specs, 1):
        score_part = _sub(part_list, "score-part", id=f"P{i}")
        _sub(score_part, "part-name", part.name)
        inst = _sub(score_part, "score-instrument", id=f"P{i}-I1")
        _sub(inst, "instrument-name", part.instrument.name)
        _sub(inst, "instrument-sound", part.instrument.sound)

    for i, part in enumerate(specs, 1):
        part_el = _sub(root, "part", id=f"P{i}")
        n_staves = len(part.instrument.clefs)
        written_fifths = written_key(fifths, part.instrument.chromatic)
        # Per (staff, voice): ties and hyphenated lyrics left open by its last note
        states: Dict[Tuple[int, int], Dict[str, Any]] = {}
        if part.instrument.clefs == ("PERC",) and any(
            bar for staff in part.staves for bar in staff
        ):
            raise ScoreSpecError(
                f"{part.name}: drum parts are created empty; write the drums "
                "with the note tools once the score is open in MuseScore"
            )
        for m in range(total):
            measure = _sub(part_el, "measure", number=m + 1)
            if m == 0:
                attrs = _sub(measure, "attributes")
                _sub(attrs, "divisions", DIVISIONS)
                _sub(_sub(attrs, "key"), "fifths", written_fifths)
                time = _sub(attrs, "time")
                _sub(time, "beats", beats)
                _sub(time, "beat-type", beat_type)
                if n_staves > 1:
                    _sub(attrs, "staves", n_staves)
                for s, clef_name in enumerate(part.instrument.clefs, 1):
                    sign, line, octave = CLEFS[clef_name]
                    clef = _sub(attrs, "clef", number=s)
                    _sub(clef, "sign", sign)
                    _sub(clef, "line", line)
                    if octave:
                        _sub(clef, "clef-octave-change", octave)
                if part.instrument.chromatic:
                    _write_transpose(attrs, part.instrument)
                if tempo and i == 1:
                    direction = _sub(measure, "direction", placement="above")
                    metronome = _sub(
                        _sub(direction, "direction-type"), "metronome"
                    )
                    _sub(metronome, "beat-unit", "quarter")
                    _sub(metronome, "per-minute", f"{tempo:g}")
                    _sub(direction, "sound", tempo=f"{tempo:g}")
            for s, staff in enumerate(part.staves, 1):
                if s > 1:
                    backup = _sub(measure, "backup")
                    _sub(backup, "duration", int(bar_length * 4 * DIVISIONS))
                bar = staff[m] if m < len(staff) else None
                voices = (
                    bar.get("voices")
                    if isinstance(bar, dict)
                    else [bar]
                    if bar
                    else None
                )
                if not voices:
                    rest = _sub(measure, "note")
                    _sub(rest, "rest", measure="yes")
                    _sub(rest, "duration", int(bar_length * 4 * DIVISIONS))
                    _sub(rest, "voice", (s - 1) * 4 + 1)
                    _sub(rest, "staff", s)
                    continue
                if len(voices) > 4:
                    raise ScoreSpecError(
                        f"{part.name}, bar {m + 1}: at most four voices"
                    )
                for v, events in enumerate(voices):
                    if v:
                        backup = _sub(measure, "backup")
                        _sub(
                            backup, "duration", int(bar_length * 4 * DIVISIONS)
                        )
                    where = f"{part.name}, staff {s}, bar {m + 1}"
                    filled = sum(
                        (
                            _write_note(
                                measure,
                                e,
                                s,
                                (s - 1) * 4 + v + 1,
                                written_fifths,
                                where,
                                part.instrument.chromatic,
                                states.setdefault((s, v), {}),
                            )
                            for e in events
                        ),
                        Fraction(0),
                    )
                    if filled > bar_length:
                        raise ScoreSpecError(
                            f"{where}: the notes last {filled} of a whole note, "
                            f"more than the bar's {bar_length}"
                        )
                    if filled < bar_length:
                        # Fill a short voice up to the barline with rests
                        gap = bar_length - filled
                        for piece in _rest_pieces(gap):
                            _write_note(
                                measure,
                                {"duration": str(piece)},
                                s,
                                (s - 1) * 4 + v + 1,
                                written_fifths,
                                where,
                                state=states.setdefault((s, v), {}),
                            )
            # No explicit final barline: MuseScore draws one at the end of
            # the score by itself, and an explicit one stays put as a
            # double barline in the middle when bars are appended later
    ET.indent(root)
    return ET.ElementTree(root)


def written_key(fifths: int, chromatic: int) -> int:
    """Return the written key of a transposing instrument, in fifths.

    E.g. concert Bb (-2) is C (0) for a clarinet in Bb (chromatic -2).
    """
    shifted = fifths + (-chromatic * 7) % 12
    while shifted > 7:
        shifted -= 12
    while shifted < -7:
        shifted += 12
    return shifted


def _write_transpose(attrs: ET.Element, instrument: Instrument) -> None:
    """Write a transposing instrument's <transpose> (written to sounding).

    MusicXML splits it into whole octaves and the rest: a tenor sax's -14
    semitones (-8 steps) are octave-change -1, chromatic -2, diatonic -1.
    """
    octaves = int(instrument.chromatic / 12)
    transpose = _sub(attrs, "transpose")
    _sub(transpose, "diatonic", instrument.diatonic - 7 * octaves)
    _sub(transpose, "chromatic", instrument.chromatic - 12 * octaves)
    if octaves:
        _sub(transpose, "octave-change", octaves)


def _rest_pieces(gap: Fraction) -> List[Fraction]:
    """Split a gap into note values, largest first (5/8 -> 1/2, 1/8)."""
    pieces = []
    for base in NOTE_TYPES:
        while gap >= base:
            pieces.append(base)
            gap -= base
    if gap:
        raise ScoreSpecError(f"A gap of {gap} can't be filled with rests")
    return pieces


def write_musicxml(path: Path, **spec: Any) -> Path:  # noqa: ANN401
    """Write the score described by `spec` (see build_musicxml) to `path`.

    Returns:
        path (Path): The file written.
    """
    tree = build_musicxml(**spec)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b'<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 '
            b'Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
        )
        tree.write(f, encoding="utf-8", xml_declaration=False)
    return path
