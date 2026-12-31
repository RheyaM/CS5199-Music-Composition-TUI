"""Module providing functionality for converting the notation between different formats"""

import re
import os
import math
from music21 import stream, meter, tempo, articulations, instrument, converter
from music21.stream import Score, Part, Opus
from music21 import note as note21
from music21 import chord as chord21
from music21 import key as key21
from .Objects.Bar import Bar
from .Objects.Chord import Chord
from .Objects.Note import Note
from .Objects.Project import Project
from .Exceptions import (
    InvalidCharException,
    NoLengthGivenException,
    InvalidStringFormat,
    MissingStringFormat,
    InvalidLengthFormat
)


class Representation:
    """Class for converting score to different formats and vice versa"""

    MIDDLE_C: int = 9

    NOTE_DICT: dict[str, int] = {
        "c": MIDDLE_C + 7,
        "d": MIDDLE_C + 6,
        "e": MIDDLE_C + 5,
        "f": MIDDLE_C + 4,
        "g": MIDDLE_C + 3,
        "a": MIDDLE_C + 2,
        "b": MIDDLE_C + 1,
    }
    PITCH_DICT = {v: k for k, v in NOTE_DICT.items()}

    COORDS_TO_PITCH = {0: 0, 1: -2, 2: -4, 3: -5, 4: -7, 5: -9, 6: -10}

    KEY_TO_NOTES: dict[str, list[str]] = {
        "C Major": [],
        "G Major": ["f"],
        "D Major": ["f", "c"],
        "A Major": ["f", "c", "g"],
        "E Major": ["f", "c", "g", "d"],
        "B Major": ["f", "c", "g", "d", "a"],
        "F# Major": ["f", "c", "g", "d", "a", "e"],
        "Db Major": ["b", "e", "a", "d", "g"],
        "Ab Major": ["b", "e", "a", "d"],
        "Eb Major": ["b", "e", "a"],
        "Bb Major": ["b", "e"],
        "F Major": ["b"],
    }

    STAVE_HEIGHT = 26

    KEYS: dict[str, list[int]] = {
        "C Major": [],
        "G Major": [6],
        "D Major": [6, 2],
        "A Major": [6, 2, 5],
        "E Major": [6, 2, 5, 1],
        "B Major": [6, 2, 5, 1, 4],
        "F# Major": [6, 2, 5, 1, 4, 0],
        "Db Major": [3, 0, 4, 1, 5],
        "Ab Major": [3, 0, 4, 1],
        "Eb Major": [3, 0, 4],
        "Bb Major": [3, 0],
        "F Major": [3],
    }

    current_length: float = 0

    @staticmethod
    def score_to_string(proj: Project) -> str:
        """Parsing the score list to a string"""

        score = proj.score
        string = (
            "BPM:"
            + str(proj.bpm)
            + " B:"
            + str(proj.beats)
            + " K:"
            + str(proj.key)
            + " "
        )
        current_len = 0.0

        string += "|"

        for _bar in score:
            for chord in _bar.chords:
                notestr = ""

                for note in chord.notes:
                    notestr += Representation.pitch_to_note(note.pitch)

                    notestr += note.attribute

                if len(chord.notes) > 1:
                    notestr = "<" + notestr + ">"

                if chord.length != current_len:
                    length_string = str(chord.length)

                    if chord.length < 1 < len(length_string):
                        notestr += length_string[1::]
                    else:
                        notestr += str(int(chord.length))
                    current_len = chord.length
                if chord.staccato:
                    notestr += "!"
                if chord.accent:
                    notestr += ">"
                if chord.tie:
                    notestr += "~"

                string += notestr

            string += "|"

        return string

    @staticmethod
    def pitch_to_note(pitch: int) -> str:
        """Convert the pitch to a letter note"""

        if pitch == -1:
            return "r"

        if pitch in Representation.PITCH_DICT.keys():
            return Representation.PITCH_DICT[pitch]

        direction = 0

        while pitch < Representation.MIDDLE_C + 1:
            pitch += 7
            direction += 1
            char = "'"

        while pitch > Representation.MIDDLE_C + 7:
            pitch -= 7
            direction += 1
            char = ","

        note = Representation.PITCH_DICT[pitch] + (char * direction)

        return note

    @staticmethod
    def extract_project_attributes(string: str) -> tuple[str, str, str, str]:
        """Extract bpm, key and time signature from the string"""

        regex = ["BPM:(\d+)\s", "B:(\d)\s", "K:(.+)\s\|"]
        errors = ["BPM:<bpm>", "B:<beats>", "K:<key>"]
        results = ()

        for idx, reg in enumerate(regex):
            match = re.search(reg, string)
            if match is None:
                raise MissingStringFormat(errors[idx])
            results += (match.group(1),)
            string = string[match.end(1) + 1 : :]

        results += (string,)
        return results

    @staticmethod
    def string_to_proj(string: str) -> Project:
        """Parse the given string and create a Project object"""

        score = []

        [bpm_str, beats_str, key, notes] = Representation.extract_project_attributes(
            string
        )
        beats = int(beats_str)
        bpm = int(bpm_str)
        notes = notes.replace(" ", "")

        # While there are still bars to extract
        while len(notes) > 1:
            [_bar, notes] = Representation.extract_bar(notes, beats)
            score.append(_bar)

        proj = Project()
        proj.score = score
        proj.beats = beats
        proj.key = key
        proj.bpm = bpm

        return proj

    @staticmethod
    def extract_bar(substring: str, beats: int) -> tuple[Bar, str]:
        """Given a substring beginning with |, return the first bar extracted,
        and the remaining substring containing the last |"""

        bar_notes = substring[1::]
        _bar = Bar(0, beats)
        _bar.empty_bar()

        while len(bar_notes) > 1:
            ch = bar_notes[0]

            if ch == "|":
                _bar.redo_y()
                return _bar, bar_notes

            if ch == "<":
                [chord, bar_notes] = Representation.extract_chord(bar_notes)
                if chord is None:
                    continue

            elif ch in Representation.NOTE_DICT or ch == "r":
                [pitch, bar_notes] = Representation.get_chord_note(bar_notes)

                [attribute, bar_notes] = Representation.extract_note_attributes(
                    bar_notes
                )

                # Determining the length of the note
                [length, bar_notes] = Representation.extract_length(bar_notes)

                chord = Chord(pitch, length, 0)

                if attribute is not None:
                    chord.notes[0].toggle_attribute(attribute)

            else:
                raise InvalidCharException("Unrecognised character input", ch)

            Representation.current_length = chord.length

            # Extract and add on chord attributes. This happens for any number of notes in the chord
            [chord_attributes, bar_notes] = Representation.extract_chord_attributes(
                bar_notes
            )
            if "!" in chord_attributes:
                chord.staccato = True
            if "~" in chord_attributes:
                chord.tie = True
            if ">" in chord_attributes:
                chord.accent = True

            _bar.chords.append(chord)

        _bar.redo_y()
        return _bar, bar_notes

    @staticmethod
    def extract_chord_attributes(substring: str) -> tuple[list[str], str]:
        """Extract chord specific attributes (staccato, accents, and ties)"""

        attributes = ["!", ">", "~"]
        chord_attributes = []

        while len(substring) > 0 and substring[0] in attributes:
            chord_attributes.append(substring[0])
            substring = substring[1::]

        return chord_attributes, substring

    @staticmethod
    def extract_length(substring: str) -> tuple[float, str]:
        """Extract the length from a substring beginning with the length"""

        length = re.search("^([0-9\.]+).*", substring)

        if length:
            try:
                length_float = float(length.group(1))

            except:
                open("log.txt", "a").write(f"\nNot a float {length.group(1)}")
                raise InvalidLengthFormat(length.group(1))

            if math.frexp(length_float)[0] != 0.5 and math.frexp(length_float / 1.5)[1] != 0.5:
                open("log.txt", "a").write(f"\nNot a valid length {length_float}")
                raise InvalidLengthFormat(str(length_float))
            # try:
            if length.group(1)[0] == ".":
                return float(length.group(1)), substring[length.end(1) : :]
            return float(length.group(1)), substring[length.end(1) : :]
            # except:
            #     raise InvalidLengthFormat(length.group(1))
        if Representation.current_length == 0:
            raise NoLengthGivenException()
        return Representation.current_length, substring

    @staticmethod
    def extract_octave_indicators(substring: str) -> tuple[int, str]:
        """Given a substring beginning with ' or , extract the octave indicators"""

        indicators = re.search("^([',\,]+).*", substring)
        if indicators:
            number = len(indicators.group(1))
            if indicators.group(1)[0] == ",":
                number *= -1

            return number, substring[indicators.end(1) : :]

        return 0, substring

    @staticmethod
    def get_chord_note(substring: str) -> tuple[int, str]:
        """Given a substring beginning with a note, get the chord"""

        note = substring[0]

        [octave_indicators, substring] = Representation.extract_octave_indicators(
            substring[1 : len(substring)]
        )

        if note in Representation.NOTE_DICT:
            pitch = Representation.NOTE_DICT[note]
            pitch -= 7 * octave_indicators

            pitch = max(pitch, 2)
            pitch = min(Representation.STAVE_HEIGHT - 3, pitch)

            return pitch, substring

        elif note == "r":
            pitch = -1
            return pitch, substring

        raise InvalidCharException("Note character expected,\ninstead of: " + note)

    @staticmethod
    def extract_note_attributes(substring: str) -> list[str]:
        """Extract note attributes (#, b, natural)"""

        if len(substring) == 0:
            return ["", substring]

        if substring[0] in ["#", "-", "n"]:
            return [substring[0], substring[1::]]
        return ["", substring]

    @staticmethod
    def extract_chord(substring: str) -> tuple[Chord | None, str]:
        """Given a substring beginning with "<", extract the chord"""

        notes = re.search("^<([a-z',#-]+)>.*", substring)
        if notes is None:
            return None, substring[1::]

        chord = Chord(-1, 0, 0)
        chord.remove_note(chord.notes[0])

        substring = substring[notes.start(1) : :]
        ch = substring[0]

        while ch != ">":
            [pitch, substring] = Representation.get_chord_note(substring)

            note = chord.add_note(pitch)

            [attribute, substring] = Representation.extract_note_attributes(substring)
            note.toggle_attribute(attribute)

            ch = substring[0]

        [length, substring] = Representation.extract_length(substring[1::])

        chord.length = length
        Representation.current_length = length

        # Return the substring after the '>' and optional length indicator
        return chord, substring

    @staticmethod
    def score_to_lilypond(proj: Project) -> str:
        """Convert a score to lilypond notation"""
        beats = proj.beats
        key = proj.key
        bpm = proj.bpm

        string = '\\version "2.26.0"{ \\fixed c\' { \\numericTimeSignature '

        if proj.key[1] == "b" or proj.key == "F Major":
            to_make_sharp = []
            to_make_flat = Representation.KEY_TO_NOTES[proj.key]

        else:
            to_make_flat = []
            to_make_sharp = Representation.KEY_TO_NOTES[proj.key]

        string += f"\\time {beats}/4 "

        [_pitch, mode] = key.split(" ")
        _pitch = _pitch.replace("#", "is").replace("b", "es").lower()
        string += f"\\key {_pitch} \\{mode.lower()} "

        string += f"\\tempo 4 = {bpm}"

        current_length = ""

        chord_list = proj.chords()

        for chord in chord_list:
            chordstr = ""
            for note in chord.notes:
                notestr = Representation.pitch_to_note(note.pitch)

                if note.sharp() or notestr[0] in to_make_sharp:
                    notestr = notestr[0] + "is" + notestr[1::]
                elif note.flat() or notestr[0] in to_make_flat:
                    notestr = notestr[0] + "es" + notestr[1::]

                chordstr += " " + notestr

            if len(chord.notes) > 1:
                chordstr = "<" + chordstr + ">"

            lilypond_length = current_length

            # Convert to lilypond length convention
            # If the chord is shorter than a crochet
            length = 2.0 ** math.floor(math.log2(chord.length))
            if length < 1:
                lilypond_length = str(int((1 / length) * 4))
            else:
                converted_length = {1: "4", 4: "1", 3: "2.", 2: "2"}.get(int(length))
                if converted_length:
                    lilypond_length = converted_length

            if chord.is_dotted():
                lilypond_length += "."

            if lilypond_length != current_length:
                chordstr += lilypond_length
                current_length = lilypond_length

            if chord.tie:
                chordstr += "~"

            if chord.accent:
                chordstr += "->"

            if chord.staccato:
                chordstr += "\\staccato"

            string += chordstr + " "

        return string + "}}"

    @staticmethod
    def score_to_xml_or_midi(
        proj: Project, file: str, file_type: str, bar_index: int = 0
    ) -> str:
        """Export the score to Exports/ as a musicxml or MIDI file"""
        s = Representation.score_to_stream(proj, file_type, bar_index)
        if file_type == "midi":
            s = s.stripTies().flatten()

        if not os.path.isdir("./Exports"):
            os.makedirs("./Exports")

        file_name = file.replace(".txt", "") if file != "" else "Untitled"

        if bar_index > 0:
            file_name += f"_Bar{bar_index + 1}"

        suffix = ".midi" if file_type == "midi" else ".mxl"
        music_file = "Exports/" + file_name + suffix
        s.write(file_type, fp=music_file)

        return music_file

    @staticmethod
    def score_to_stream(
        proj: Project, file_type: str, bar_index: int = 0
    ) -> stream.Stream:
        """Conversion from a Project object to an Stream object"""
        chord_list = proj.chords(bar_index)

        s: stream.Stream = stream.Stream()
        s.insert(0.0, meter.TimeSignature(str(proj.beats) + "/4"))
        s.insert(0, instrument.ElectricPiano())
        split = proj.key.split(" ")
        s.insert(0.0, key21.Key(split[0], split[1].lower()))
        s.insert(0.0, tempo.MetronomeMark(proj.bpm))

        length = 0.0

        for chord in chord_list:
            note_pitches = Representation.chord_to_pitches(chord, proj.key)
            if note_pitches is None:
                r = note21.Rest(chord.length)
                s.append(r)
                continue

            length += chord.length
            if chord.tie:
                continue

            c = chord21.Chord()

            standardised_list = [pitch + 69 for pitch in note_pitches]
            for pitch in standardised_list:
                n = note21.Note(pitch)

                n.volume = 80
                if chord.accent and file_type == "midi":
                    n.volume = 120

                c.add(n)

            c.duration.quarterLength = length
            if chord.staccato:
                c.articulations.append(articulations.Staccato())
            if chord.accent:
                c.articulations.append(articulations.Accent())

            s.append(c)
            if chord.staccato and file_type == "midi":
                c.duration.quarterLength = 0.0625
                s.append(note21.Rest(length - 0.0625))

            length = 0

        return s

    @staticmethod
    def chord_to_pitches(chord: Chord, key: str) -> list[int] | None:
        """Standardise all notes to linear scale including flats and sharps"""

        xvalues = []
        for note in chord.notes:
            if note.pitch == -1:
                return None

            pitch = note.pitch - 11

            to_multiply = pitch // 7
            standardised = pitch - (to_multiply * 7)
            dict_pitch = Representation.COORDS_TO_PITCH[standardised]

            dict_pitch -= 12 * to_multiply
            standardised = note.pitch - (7 * (note.pitch // 7))

            if note.sharp():
                dict_pitch += 1

            elif note.flat():
                dict_pitch -= 1

            elif standardised in Representation.KEYS[key] and not note.natural():
                if key[1] == "b" or key == "F Major":
                    dict_pitch -= 1
                else:
                    dict_pitch += 1

            xvalues.append(dict_pitch)

        return xvalues

    @staticmethod
    def xml_to_proj(file_name: str) -> Project:
        """Given a file name, parse the musicxml file and produce a project"""

        score = converter.parse(file_name)
        new_proj = Representation.stream_to_proj(score)

        return new_proj

    @staticmethod
    def get_music21_key(obj: key21.Key | key21.KeySignature) -> str:
        """Get the key string corresponding to the music21 Key object"""
        if isinstance(obj, key21.Key):
            as_key = obj
        else:
            as_key = obj.asKey(mode="major")

        key_string = str(as_key.tonic) + " " + as_key.type.capitalize()

        while key_string not in Representation.KEY_TO_NOTES:
            enharmonic_tonic = as_key.tonic.getEnharmonic()
            if enharmonic_tonic is None:
                return "C Major"
            as_key = key21.Key(enharmonic_tonic, as_key.mode)
            key_string = (
                str(as_key.tonic).replace("-", "b") + " " + as_key.type.capitalize()
            )

        return key_string

    @staticmethod
    def stream_to_proj(score: Score | Part | Opus | stream.Stream) -> Project:
        """Given a file name, parse the musicxml file and produce a project"""

        proj = Project()
        proj.key = "C Major"

        chord_list = []

        for obj in score.recurse():
            if isinstance(obj, tempo.MetronomeMark):
                bpm = obj.getQuarterBPM()
                if bpm is None:
                    proj.bpm = 120
                else:
                    proj.bpm = int(bpm)
                continue
            if isinstance(obj, (key21.Key, key21.KeySignature)):
                proj.key = Representation.get_music21_key(obj)
                continue
            if isinstance(obj, meter.TimeSignature):
                proj.beats = int(obj.ratioString[0])
                continue
            if isinstance(obj, (note21.Note, chord21.Chord, note21.Rest)):
                chord_list.append(Representation.add_chord_object(obj, proj.key))

        proj.score = Project.resort_chord_list(chord_list, proj.beats)

        proj.redo_all_ys()

        return proj

    @staticmethod
    def add_chord_object(obj: note21.Note | chord21.Chord, key: str) -> Chord:
        """Given a note21 or chord21 object, construct and return a Chord"""
        chord = Chord(-1, 1, 0)
        if isinstance(obj, note21.Note):
            Representation.add_note_object(obj, chord, key)

        elif isinstance(obj, chord21.Chord):
            for n in obj.notes:
                Representation.add_note_object(n, chord, key)

        if obj.tie:
            chord.tie = True

        chord.length = float(obj.quarterLength)
        for articulation in obj.articulations:
            if isinstance(articulation, articulations.Staccato):
                chord.staccato = True
            if isinstance(articulation, articulations.Accent):
                chord.accent = True

        return chord

    @staticmethod
    def add_note_object(obj: note21.Note, chord: Chord, key: str) -> Note:
        """Given a note21 object and a Chord, add the note to the chord"""
        note_name = obj.name
        pitch = Representation.NOTE_DICT[note_name[0].lower()]

        change = -1 if obj.octave > 4 else 1

        for i in range(abs(int(obj.octave) - 4)):
            pitch += 7 * change

        note = chord.add_note(pitch)

        if (
            note_name[-1] in ["-", "#"]
            and note_name[0].lower() not in Representation.KEY_TO_NOTES[key]
        ):
            note.attribute = note_name[-1]

        return note
