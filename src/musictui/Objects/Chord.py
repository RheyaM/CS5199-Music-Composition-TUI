from __future__ import annotations
import math
from .Note import Note


class Chord:
    """Class for Chord objects"""

    def __init__(self, pitch: int, length: float, y: int) -> None:
        self.y = y
        self.length = length
        self.notes = [Note(pitch)]
        self.staccato = False
        self.accent = False

        self.rest = pitch == -1

        self.tie = False

    def add_note(self, pitch: int) -> Note:
        """Add a note to the chord"""
        if self.rest:
            self.notes = []
            self.rest = False

        new_note = Note(pitch)
        self.notes.append(new_note)
        self.notes = sorted(self.notes, key=lambda x: x.pitch)
        self.tie = False

        return new_note

    def remove_note(self, note: Note) -> Note:
        """Remove a note from the chord"""
        if self.rest:
            return self.notes[0]

        index = self.notes.index(note)
        self.notes.pop(index)

        if len(self.notes) == 0:
            self.rest = True
            self.notes.append(Note(-1))
            self.tie = False
            return self.notes[0]

        return self.notes[index - 1 if index > 0 else 0]

    def toggle_staccato(self) -> None:
        """Toggle boolean value of self.staccato"""
        self.staccato = not self.staccato

    def toggle_accent(self) -> None:
        """Toggle boolean value of self.accent"""
        self.accent = not self.accent

    def replace_chord(self, pitch: int) -> Note:
        """Replace the current chord with a single note"""
        self.notes = [Note(pitch)]
        self.rest = pitch == -1
        self.tie = False

        return self.notes[0]

    def toggle_tie(self) -> None:
        """Set True tie to False and vice versa"""
        self.tie = not self.tie

    def get_other_note(self, note: Note, change: int) -> Note | None:
        """Get the next note in a chord in the given direction"""

        current_index = self.notes.index(note)
        new_index = current_index + change

        if len(self.notes) > new_index >= 0:
            return self.notes[new_index]

        return None

    def shift_chord(self, change: int) -> None:
        """Shift the y-coordinate of the chord"""
        self.y += change

    def duplicate_chord(self) -> Chord:
        """Return a copy of the chord"""
        new_chord: Chord = Chord(-1, self.length, self.y)
        new_chord.notes = []

        for note in self.notes:
            new_note = new_chord.add_note(note.pitch)
            new_note.attribute = note.attribute

        new_chord.staccato = self.staccato
        new_chord.accent = self.accent
        new_chord.rest = self.rest

        return new_chord

    def identical(self, next_chord: Chord) -> bool:
        """Determine whether a chord is identical to the given one"""
        i = 0

        if len(self.notes) != len(next_chord.notes):
            return False

        while i < len(self.notes):
            if self.notes[i].pitch != next_chord.notes[i].pitch:
                return False
            if self.notes[i].attribute != next_chord.notes[i].attribute:
                return False
            i += 1

        return True

    def split_chord(self) -> list[Chord]:
        """Split a chord into chords of valid length"""
        chords = []
        length = self.length

        if length in (1, 2, 3, 4):
            return [self]

        while length > 0:
            new_chord = self.duplicate_chord()
            new_length = float(math.floor(length))
            if new_length == 0.0:
                mantissa = math.frexp(length)[0]
                if mantissa == 0.5:
                    new_length = length
                elif math.frexp(length / 1.5)[0] == 0.5:
                    new_length = length
                else:
                    power = math.log(length, 2)
                    new_length = 2.0 ** math.floor(power)

            new_chord.length = new_length
            length -= new_length

            chords.append(new_chord)
            self.length = chords[0].length
            chords[0] = self

        return chords

    def transpose(self, change: int, note: Note, stave_height: int) -> None:
        """Transpose the given note by the given change"""

        if not self.rest:
            pitches = [n.pitch for n in self.notes]
            new_pitch = note.pitch + change

            while new_pitch in pitches and 2 <= new_pitch < stave_height - 2:
                new_pitch = new_pitch + change

            # If new pitch is outside valid stave height
            if new_pitch < 2 or new_pitch >= stave_height - 2:
                return

            note.pitch = new_pitch
            self.notes = sorted(self.notes, key=lambda x: x.pitch)

    def dot(self) -> float:
        """Dot the current chord"""
        # Check if already dotted
        if self.is_dotted():
            return 0

        half_length = self.length / 2
        self.length *= 1.5
        return half_length

    def is_dotted(self) -> bool:
        """Returns True if chord is already dotted"""
        if abs(math.frexp(self.length / 1.5)[0]) == 0.5:
            return True
        return False

    def half_chord(self) -> float:
        """Halve the length of the given chord, or set to the closest power of 2"""
        if self.tie or self.length <= 0.0625:
            return 0
        original = self.length

        if self.length in (3, 4):
            self.length -= 1
            return 1

        if self.is_dotted():
            self.length = 2.0 ** (math.frexp(self.length)[1])
        self.length /= 2

        return original - self.length

    def double_length(self) -> float:
        """Double the length of the chord, or set to the closest power of 2"""
        original = self.length

        if self.tie:
            return 0

        if self.length in (2, 3, 4):
            self.length += 1
            return 1

        if self.is_dotted():
            self.length = 2.0 ** (math.frexp(self.length)[1] - 1)
        self.length *= 2

        return self.length - original
