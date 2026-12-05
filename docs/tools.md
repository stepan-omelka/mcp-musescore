# Tool reference

[Overview](../README.md) · [Setup](setup.md) · [Tools](tools.md) · [Repeats & drum charts](drum-charts.md) · [Skills](skills.md) · [Development](development.md) · [Troubleshooting](troubleshooting.md)

Bars are named as printed in the score, the way the user names them, and staff indices are 0-based throughout. Ranges are inclusive (`start_measure`..`end_measure`, `first_staff`..`last_staff`). A pickup bar is bar 0. A number printed on two bars (a split bar, or a section that counts from 1 again) is `12a` and `12b`; a bare `12` is then refused with a question. A bar that isn't printed (e.g. 10 after `number_bars_as_played` jumps from 8 to 17) is refused with the score's numbering. Tools reply in printed bars too; positions in the score stay inside the server.

Repeats, drum charts and drum notation have [their own page](drum-charts.md).

## Starting MuseScore, Opening & Creating Scores
- `launch_musescore(path, wait_seconds)` - Start MuseScore on the user's computer (or bring it to the front), optionally with a score file. macOS opens the app from `/Applications`; Windows and Linux start the program found in the usual install places, on the PATH, or at `$MUSESCORE_BIN`. Then it waits up to `wait_seconds` (default 60) for the user to start the plugin, which a popup asks them to do; if they haven't, the reply's `next_step` has the steps for the assistant to pass on
- `restart_musescore(wait_seconds)` - Quit MuseScore and start it again with the open score, saved first. Use it after the plugin file changed: MuseScore keeps the old plugin in memory until it restarts. MuseScore still asks about other unsaved scores; if it doesn't quit within 30 seconds, the reply says what the user has to answer. Then the user starts the plugin again, as with `launch_musescore`
- `open_score(path, wait_seconds)` - Open an existing score (.mscz, MusicXML, MIDI, Guitar Pro and the other formats MuseScore imports). With the plugin running, the open score is saved and closed and this one opens in its place (MuseScore 4 would put a second score in a window the plugin can't reach); without it, MuseScore is started with the file
- `create_score(path, parts, title, composer, key, time_signature, tempo, measures, open_in_musescore, overwrite)` - Write a new score and open it. It needs no plugin: the server writes MusicXML and, for a `.mscz` path, converts it with MuseScore's command line (if that isn't possible, the `.musicxml` is kept and opened). `parts` lists the instruments top to bottom (`piano`, `electric_piano`, `organ`, `harpsichord`, `harp`, `acoustic_guitar`, `electric_guitar`, `bass_guitar`, `drumset`, `violin`, `viola`, `cello`, `contrabass`, `flute`, `oboe`, `clarinet`, `bassoon`, `alto_sax`, `tenor_sax`, `trumpet`, `horn`, `trombone`, `tuba`, `voice`, `soprano`, `alto`, `tenor`, `bass`), each optionally with its music, bar by bar: `{"instrument": "flute", "measures": [[{"pitch": "C5", "duration": "1/4", "articulations": ["staccato"]}, {"pitches": [72, 76], "duration": "half."}]]}`. An event is a note (`pitch`: MIDI number or name like `"F#4"`, concert pitch), a chord (`pitches`) or a rest (neither), with a `duration` (fraction of a whole note, `"1/4"`, `"3/8"`, or `"quarter"`, `"half."`), and optionally `tie`, `articulations` (`accent`, `down_bow`, `fermata`, `harmonic`, `inverted_turn`, `long_fermata`, `marcato`, `mordent`, `portato`, `short_fermata`, `short_trill`, `snap_pizzicato`, `soft_accent`, `staccatissimo`, `staccatissimo_wedge`, `staccato`, `stress`, `tenuto`, `trill`, `turn`, `unstress`, `up_bow`, `very_long_fermata`, `very_short_fermata`), `lyric` (end with `-` to hyphenate) and `dynamic`. A bar may be `{"voices": [[...], [...]]}` for up to four voices; two-staff instruments take `"staves": [upper bars, lower bars]`. Short bars are filled with rests; overfull bars are refused. Transposing instruments are written transposed and in their written key. Drum parts are created empty

### What still needs the user, and why
- **Starting the plugin** (Plugins → MuseScore API Server) once per MuseScore session. MuseScore 4 has no way to start a plugin by itself, and scripting its menus would break with each change to them, so the server doesn't. When a tool can't reach the plugin, its error lists the steps (for the assistant to show the user) and a popup shows them on screen: a dialog on macOS, a message box on Windows, zenity or notify-send on Linux. At most one popup every two minutes; `MUSESCORE_MCP_POPUP=0` turns them off.
- **First time only**: installing the plugin file and enabling it in MuseScore's plugin manager ([Setup](setup.md)).
- **Installing MuseScore**: if it can't be found, the error and a popup say where to get it.

## Reading the Score
- `get_score(start_measure, end_measure, staves, format)` - Read the score as LilyPond (`format="json"` for the raw analysis), 16 measures at a time by default, optionally only some staves. Each staff is reported with its instrument name, and markings such as dynamics and chord symbols are listed per measure, along with the measure's own markers (Segno, Coda, To Coda, Fine), jumps (D.S. al Coda…) and line, page and section breaks. A chord symbol imported from MusicXML shows as `Harmony (name not readable: save the score, close it and open it again; saving alone is not enough)` until then
- `render(page, measures)` - Show the score as MuseScore engraves it, as an image, to check layout that the text can't show: overlapping chord symbols, marker placement, system breaks, spacing. `page=N` gives a whole page (default page 1), fitted to 1568 px; `measures="5-8"` crops those bars at 25 px per staff space, with everything attached to them (chord symbols, texts, lyrics, markers such as a To Coda past the barline) and a small margin, as they stand on their systems: the systems are cut in one piece per page (what stands between them shows once, and nothing of the systems above and below), and their other bars are left blank. Bars inside a multi-measure rest can't be cropped; render their page instead. `measures` names bars as printed in the score, and so does the caption
- `ping_musescore()` - Test connection to MuseScore
- `connect_to_musescore()` - Establish WebSocket connection

## Navigation & Cursor Control
- `get_cursor_info()` - Get current cursor position and selection info
- `go_to_measure(measure)` - Select a measure on every staff and move the cursor to its first beat on staff 0. The next cursor tool (`add_note`, `add_rest`, `add_lyrics`, `set_time_signature`...) acts there; follow with `next_staff()` to write on another staff
- `go_to_beginning_of_score()` / `go_to_final_measure()` - Navigate to start/end; `go_to_final_measure` selects the last measure on every staff, as `go_to_measure` does
- `next_element()` / `prev_element()` - Move cursor element by element
- `next_staff()` / `prev_staff()` - Move between staves; at the last or first staff they fail with an error, as `next_element()` and `prev_element()` do at the end or start of the score
- `select_current_measure()` - Select the whole measure the cursor is in, on every staff (the cursor moves to its first beat on staff 0)
- `select_custom_range(start_tick, end_tick, start_staff, end_staff)` - Slicing tool to extract cross-measure, multi-staff phrasing. `end_staff` is exclusive, so staff 2 alone is `start_staff=2, end_staff=3`

Navigation results come back as LilyPond with measure, beat and staff metadata.

## Polyphony & LilyPond Integration
- **Temporal Rhythm Padding**: Voices with gaps or rests automatically receive LilyPond spacer sequences (`s4.`) to hold their mathematical place accurately.
- **Concurrent Voice Rendering**: Full 4-voice (`\voiceOne`, `\voiceTwo`, etc.) arrays correctly structured and sharded per staff for advanced Agent processing.
- **Bar markers**: every bar ends with a bar check and a `% bar N` comment, N as printed in the score, so bars are easy to compare.

## Note & Rest Creation
- `add_note(pitch, duration, advance_cursor_after_action, add_to_chord)` - Add notes with MIDI pitch. Sequential notes write a melody; set `add_to_chord=True` to stack a pitch on the current chord. Advancing moves the cursor past the whole note, also when MuseScore splits it into tied notes at a barline, and at the end of the score a measure is appended so the next note has a place.
- `add_tie(pitches)` - Tie notes of the chord at the cursor to the same pitches in the next chord. By default every pitch that is in both chords is tied; pass `pitches` to tie only some (e.g. `[60, 64]` ties C and E of C–E–G into C–E–A). The cursor then moves to the second chord, so calling it again continues a tie chain. Write both chords completely before tying: MuseScore treats tied chords as one, so a pitch added afterwards with `add_to_chord` is also added, tied, to the first chord. Fails without changing the score when no pitch can be tied. `get_score` shows ties as `~` in LilyPond and as `tieForward`/`tieBack` per note in JSON.
- `add_tied_note(duration, pitches, extra_pitches, advance_cursor_after_action)` - Write the next note or chord tied to the chord before the cursor, like `+` in MuseScore's note input. By default every pitch of the chord before is continued; `pitches` ties only some, and `extra_pitches` adds new pitches to the chord without a tie (C–E–G into C–E–A: `pitches=[60, 64], extra_pitches=[69]`). A note longer than the rest of the bar is split at the barline into tied notes.
- `add_rest(duration, advance_cursor_after_action)` - Add rests
- `add_tuplet(duration, ratio, advance_cursor_after_action)` - Add an empty tuplet (triplets, etc.); `duration` is its total length, e.g. a quarter for a triplet of eighths. By default the cursor stays on its first slot, so the following `add_note` calls fill it slot by slot; with `advance_cursor_after_action=True` it moves past the whole tuplet
- `add_lyrics(lyrics, verse)` - Add lyric syllables to consecutive notes from the cursor, one entry per note (rests are skipped). End a syllable with `-` to hyphenate it to the next one; use `"_"` for a note that holds the previous syllable (a melisma), which then gets an extender line. For example, "Glo-ri-a" sung over five notes, with "ri" held for three: `["Glo-", "ri", "_", "_", "a"]`

## Articulations, Ornaments & Fermatas
- `add_articulation(start_measure, end_measure, symbol, drums, pitches, first_staff, last_staff, start_beat, end_beat)` - Add an articulation, ornament or fermata to every chord starting in the range (or only those with the given drums or pitches). Articulations: `staccato`, `staccatissimo` (also `staccatissimo_wedge`, `staccatissimo_stroke`), `tenuto`, `portato`, `accent`, `marcato`, `accent_staccato`, `marcato_staccato`, `marcato_tenuto`, `tenuto_accent`, `stress`, `unstress`, `soft_accent`; strings: `up_bow`, `down_bow`, `harmonic`, `snap_pizzicato`, `left_hand_pizzicato`; ornaments: `trill`, `short_trill` (upper mordent), `mordent`, `turn`, `inverted_turn`, `tremblement`; fermatas, which rests get too: `fermata`, `short_fermata`, `long_fermata`, `very_short_fermata`, `very_long_fermata`; drums: `half_open`, `open`, `closed`. Chords that already have it are left alone. `get_score` lists them per chord under `articulations` (fermatas under `fermata`) and writes them as LilyPond marks (`-.`, `->`, `\trill`, `\fermata`...); `stress`, `unstress` and `soft_accent` have no LilyPond mark of their own and show as `\espressivo`
- `remove_articulations(start_measure, end_measure, symbols, drums, pitches, first_staff, last_staff)` - Take them off again by name (default: the hi-hat symbols)

## Measures, Time & Tempo
- `insert_measure()` - Insert measure at current position
- `append_measure(count)` - Add measures to end of score
- `delete_selection(measure)` - Delete current selection or specific measure
- `delete_measures(start_measure, end_measure)` - Remove whole measures on every staff (later measures are renumbered; works with multi-measure rests on, and reports an error if MuseScore deleted fewer measures)
- `set_time_signature(numerator, denominator)` - Change time signature
- `set_tempo(bpm, measure)` - Add a tempo marking at the cursor or at a measure
- `undo()` - Undo last action

## Playback
MuseScore's own playback, as its toolbar does it, so the user hears the score. MuseScore's plugin API can't read whether the score is playing or whether a setting is on, so these tools report what was asked, not the resulting state.
- `play(start_measure, end_measure)` - Play from a bar (selected on every staff, so every staff sounds), or from the selection or cursor. If the score is already playing it jumps there and keeps playing; it never pauses
- `pause_playback()` - Pause, keeping the playback position
- `stop_playback()` - Stop playback
- `rewind_playback()` - Back to the start of the score, or of the loop when a loop is on
- `toggle_loop(start_measure, end_measure)` - Turn loop playback on over those bars (or the selection, or the whole score), or off when a loop is on. To loop bars 5-8: `toggle_loop(5, 8)`, then `play(5)`
- `toggle_playback_setting(setting)` - Switch `metronome`, `count_in`, `play_repeats` or `play_chord_symbols` on or off

## Staves & Instruments
- `add_instrument(instrument_id)` - Add a staff/instrument
- `set_staff_mute(staff, mute)` - Mute or unmute a staff's playback (all four voices); the staff stays visible
- `set_instrument_sound(staff, instrument_id)` - Replace the staff's instrument with one from MuseScore's list (e.g. `violin`, `alto-saxophone`): its sound, name, clef and transposition change, the notes stay. An unknown id is refused

## Highlighting & Coloring
- `highlight_notes(start_measure, end_measure, first_staff, last_staff, drums, pitches, start_beat, end_beat, color, opacity)` - Highlighter-pen box around individual hits: as wide as the note, as tall as the whole staff (taller if the note sits above or below it). Pick notes in a chord by drum name (`drums=["crash"]`, `["kick", "snare"]`, `["hi-hat"]`, `["ride"]`, `["tom"]`) or MIDI pitch. Hits close enough to touch share one box
- `highlight_symbols(start_measure, end_measure, first_staff, last_staff, kinds, mode, color, opacity, clear)` - Time signatures, repeat barlines (with their dots) and measure-repeat signs: a pastel light-blue box around each (`mode="highlight"`) or the symbol itself recolored (`mode="color"`)
- `highlight_markings(start_measure, end_measure, first_staff, last_staff, types, color, opacity)` - Translucent box behind each dynamic (f, mf, ff) or other marking (staff text, tempo...)
- `highlight_bars(start_measure, end_measure, first_staff, last_staff, color, opacity, start_beat, end_beat)` - Full-height band over whole bars of a staff, following the bars across line breaks
- `add_label(measure, text, staff, background, border)` - Label in a colored box at a measure, e.g. "Groove x7" or "Fill"
- `set_score_header(title, subtitle, composer, lyricist, part_name, score_path)` - Tidy the title frame, e.g. subtitle "Drum chart" and a short part name ("Drums") instead of a long one that runs into the title
- `set_end_notes(lines, heading, score_path)` - Print notes after the last bar, e.g. how the chart differs from the original, so they end up in the PDF
- `set_song_structure(rows, heading, song, artist, score_path)` - Print the song structure (song and artist, then section, bar count, groove, fills) as a table on its own page at the end
- `add_text(measure, text, staff, beat, size, italic, bold, color, placement, kind)` - Free text with its own look; by default a small, italic, light-grey cue above the staff, e.g. the first words of each section as a reminder for the player
- `color_range(start_measure, end_measure, first_staff, last_staff, color, voices, start_beat, end_beat)` / `clear_color(...)` - Recolor the notes and rests themselves (grace notes such as flams included), or reset them to black
- `clear_highlights(start_measure, end_measure, first_staff, last_staff, kinds)` - Remove highlight boxes and bands, marking boxes and labels (note colors are reset with `clear_color`)
- `remove_annotations(start_measure, end_measure, first_staff, last_staff, kinds, contains, exact, beat)` - Remove added texts, labels, rehearsal marks, tempo markings, voltas, markers (Segno, Coda, To Coda, Fine), jumps (D.C., D.S.…), chord symbols or breaks, optionally only those containing (or equal to) a given text, e.g. the `**` marks, or only what is on one beat of each bar (`beat=3`; markers, jumps, voltas and breaks have no beat and stay)

Everything these tools add can be taken off again, so a chart can be refined step by step; the drum-chart skill lists how to undo each step.

| To mark... | Use |
|---|---|
| Single hits or notes (e.g. crashes) | `highlight_notes` |
| Time signatures, repeat signs | `highlight_symbols` |
| Dynamics and other markings | `highlight_markings` |
| Whole bars | `highlight_bars` |
| A named section | `add_label` or `add_rehearsal_mark` |
| Segno, Coda, To Coda, Fine, D.C., D.S. | `add_marker` |
| A cue or note to the player | `add_text` |
| The notes' own color | `color_range` |

`start_beat`/`end_beat` limit coloring and highlighting to part of a bar: `start_beat=3, end_beat=4` covers beats 3 and 4, and `3.5` means the "and" of beat 3. A beat follows the time signature's denominator (a quarter in 4/4, an eighth in 6/8). Highlight boxes are sized to the layout at the moment they are drawn; after big layout changes, clear them and highlight again.

## Chord Symbols
- `set_chord_symbol(measure, chord, beat, staff)` - Set the chord symbol on a beat (default beat 1, staff 0): adds one, or changes the one there and returns its old name under `replaced`. MuseScore reads the name as when typed (`Bb7`, `F#m7b5`, `C/E`). On a beat that no note or rest starts on (inside a half note, say), a chord symbol already there can be changed, but a plugin can't add a new one: that is refused, with the beats that have one, and the user can add it in MuseScore by hand
- `move_chord_symbol(measure, to_measure, beat, to_beat, staff)` - Move a chord symbol, keeping its name (MuseScore can only delete and add it again, so a moved chord symbol loses any position or font set on it by hand). Chord symbols imported from MusicXML have no readable name until the score is saved, closed and opened again (saving alone is not enough; `get_score` says so); those are refused, so ask the user for the name and use `set_chord_symbol` instead. A target beat that already has a chord symbol, or that no note or rest starts on, is refused too
- Remove chord symbols with `remove_annotations(kinds=["chord_symbols"])`; `contains="G7", exact=True` removes only the G7s, `start_measure=26, end_measure=26, beat=3` only the one on beat 3 of bar 26 (also when its name is not readable)

## Element Properties
- `find_elements(kinds, start_measure, end_measure, first_staff, last_staff, beat, contains, exact)` - Find chord symbols, markers, jumps, texts, boxed labels, rehearsal marks and tempo markings (the whole score by default), each with its bar, beat, staff, text and the properties `set_properties` changes: `placement`, `align`, `fontSize` and `offset` (`[x, y]` in staff spaces, y downwards). Markers and jumps belong to the bar and have no beat
- `set_properties(... same selection ..., placement, align, font_size, offset, move_by, reset)` - Change every element `find_elements` finds with the same selection, e.g. all chord symbols of bars 9-16 one space down (`kinds=["chord_symbols"], start_measure=9, end_measure=16, move_by=[0, 1]`). `offset` replaces the offset, `move_by` adds to it, `reset` puts properties back to the style's value. When `placement` changes, MuseScore also takes the style's offset for that side, and `move_by` is added after that. Refused when nothing matches; the reply lists the elements as they are afterwards

## Layout
- `add_break(measure, kind)` - End a system (`line`, the default), page or section after a bar, as from the Breaks & spacers palette. A break of that kind the bar already has is refused. `get_score` lists breaks under `[Markings]`
- `set_measures_per_system(per_system, start_measure, end_measure, method)` - The same number of bars on every system over a range (the whole score by default). `method="locks"` (default) works as Format → Measures per system: system locks, which keep each system's bars when bars before them change. `method="breaks"` puts a system break after every N bars instead (none after the last bar of the score). Either way the range's system breaks and locks are removed first, so the result is exactly N bars a system; `per_system=0` only removes them, back to MuseScore's own layout. Page and section breaks stay. The reply's `systems` gives each system's first and last bar as laid out afterwards
- `set_measure_stretch(stretch, start_measure, end_measure)` - Make bars wider or narrower, as Format → Stretch does: 1 is MuseScore's own width, 1.5 half as wide again
- Remove breaks with `remove_annotations(kinds=["breaks"])`

## Score Style
- `get_style(keys)` - Read style settings (Format → Style) by MuseScore's internal key, e.g. `createMultiMeasureRests`; keys MuseScore doesn't have are listed under `unknown`
- `set_style(styles)` - Change style settings, given as `{key: value}`. An unknown key is refused (the settings before it stay applied), and each value is returned as MuseScore reads it back

## Batch Operations
- `processSequence(sequence)` - Execute multiple plugin commands in one call (camelCase action names, see the tool description). The first step that fails stops the sequence and is reported as an error naming the step; the steps before it stay applied

## Version requirements

MuseScore 4.7 is the minimum version; MuseScore 3 is not supported. CI runs the full test suite on MuseScore 4.7.0 and on the latest release.

On MuseScore 4.6, most tools work, but some do not: `clear_highlights` and `remove_annotations` (for voltas) find nothing to remove, and `make_part_score(in_place=True)` needs plugin functions added in 4.7.

| Feature | MuseScore |
|---|---|
| All tools | 4.7+ |
| `add_volta` | Works on 4.7.6; if no volta appears on another version, undo and use the palette: the bars are left selected |

## Examples

These show the tool calls Claude makes; in practice you just describe what you want.

### Creating a Simple Melody

```python
await go_to_beginning_of_score()

# Add notes (MIDI pitch: 60=C, 62=D, 64=E, etc.)
await add_note(60, {"numerator": 1, "denominator": 4}, True)  # Quarter note C
await add_note(64, {"numerator": 1, "denominator": 4}, True)  # Quarter note E
await add_note(67, {"numerator": 1, "denominator": 4}, True)  # Quarter note G
await add_note(72, {"numerator": 1, "denominator": 2}, True)  # Half note C

# Add lyrics to those four notes
await go_to_beginning_of_score()
await add_lyrics(["Do", "Mi", "Sol", "Do"])
```

### Batch Operations

```python
# Use sequence processing for complex operations
sequence = [
    {"action": "goToBeginningOfScore", "params": {}},
    {"action": "addNote", "params": {"pitch": 60, "duration": {"numerator": 1, "denominator": 4}, "advanceCursorAfterAction": True}},
    {"action": "addNote", "params": {"pitch": 64, "duration": {"numerator": 1, "denominator": 4}, "advanceCursorAfterAction": True}},
    {"action": "addRest", "params": {"duration": {"numerator": 1, "denominator": 4}, "advanceCursorAfterAction": True}}
]
await processSequence(sequence)
```

### Marking Up a Score

```python
await highlight_notes(start_measure=1, end_measure=94, drums=["crash"])     # every crash hit
await highlight_symbols(kinds=["repeat_barlines", "time_signatures"])       # pastel light blue
await highlight_markings(types=["Dynamic"])                                 # f, mf, ff
await color_range(start_measure=13, first_staff=19, last_staff=19,
                  start_beat=3, end_beat=4, color="#2ca02c")               # a fill on beats 3-4
await add_label(measure=6, text="Groove x7")
await clear_highlights()                                                    # remove them all again
```

## MIDI Pitch Reference

Common MIDI pitch values for reference:
- **Middle C**: 60
- **C Major Scale**: 60, 62, 64, 65, 67, 69, 71, 72
- **Chromatic**: C=60, C#=61, D=62, D#=63, E=64, F=65, F#=66, G=67, G#=68, A=69, A#=70, B=71
- **Drums (General MIDI)**: kick 36, snare 38, closed hi-hat 42, open hi-hat 46, crash 49/57, ride 51, toms 41-50

## Duration Reference

Duration format: `{"numerator": int, "denominator": int}`
- **Whole note**: `{"numerator": 1, "denominator": 1}`
- **Half note**: `{"numerator": 1, "denominator": 2}`
- **Quarter note**: `{"numerator": 1, "denominator": 4}`
- **Eighth note**: `{"numerator": 1, "denominator": 8}`
- **Dotted quarter**: `{"numerator": 3, "denominator": 8}`
