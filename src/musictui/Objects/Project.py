from .Bar import Bar
from .Chord import Chord


class Project:
    """Project class containing a project, its score, and its characteristics"""

    def __init__(self) -> None:
        self.beats = 4
        self.score = [Bar(15, self.beats), Bar(41, self.beats)]
        self.key = "C Major"
        self.bpm = 120

    def get_pad_index(self, bar_index: int) -> int:
        """Return the pad of the current bar"""
        return self.score[bar_index].pad

    def create_new_bar(self) -> Bar:
        """Create a new, empty bar"""

        new_y = self.score[-1].endy
        self.score.append(Bar(new_y, self.beats))

        return self.score[-1]

    def get_bar(self, bar_index: int) -> Bar:
        """Return the current bar object"""
        return self.score[bar_index]

    def move_left(
        self, bar_index: int, chord: Chord
    ) -> tuple[int | None, Chord | None]:
        """Given a bar and chord, return the previous chord, regardless of which bar it's in"""
        # Check the current Bar
        prev_chord = self.score[bar_index].get_prev_chord(chord)

        if prev_chord:
            return bar_index, prev_chord

        # Is there a previous Bar?
        if bar_index > 0:
            prev_chord = self.score[bar_index - 1].get_last_chord()
            return bar_index - 1, prev_chord

        # If not, return None
        return None, None

    def move_right(
        self, bar_index: int, chord: Chord
    ) -> tuple[int | None, Chord | None]:
        """Given a bar and chord, return the next chord along, regardless of which bar it's in"""

        # Check the current Bar
        next_chord = self.score[bar_index].get_next_chord(chord)

        if next_chord:
            return bar_index, next_chord

        # Is there a next Bar? Then return the first chord of that Bar
        if bar_index < len(self.score) - 1:
            return bar_index + 1, self.score[bar_index + 1].chords[0]

        # If not, return None
        return None, None

    def clear_project(self) -> None:
        """Reset a project's score to two empty bars"""
        first_bar = Bar(15, self.beats)
        self.score = [first_bar, Bar(first_bar.endy, self.beats)]

    def delete_prev_tie(self, current_bar: int, current_chord: Chord) -> bool:
        """Remove the tie from the chord preceding the given one"""
        [prev_bar, prev_chord] = self.move_left(current_bar, current_chord)
        if prev_bar is not None and prev_chord is not None:
            prev_chord.tie = False
            return True
        return False

    def chords(self, bar_index: int = 0) -> list[Chord]:
        """Returns a list of all chords in the score without bars"""
        chord_list = []
        for _bar in self.score[bar_index::]:
            chord_list.extend(_bar.chords)

        return chord_list

    def closest_note(
        self, std_pitch: int, stave_height: int, current_bar: int, current_chord: Chord
    ) -> int | None:
        """Given a note, determines the smartest pitch considering existing or previous notes"""

        # Determine the comparison note
        if not current_chord.rest:
            high = current_chord.notes[0].pitch
        else:
            [prev_bar, prev_chord] = self.move_left(current_bar, current_chord)
            high = (
                13
                if (prev_bar is None or prev_chord is None or prev_chord.rest)
                else prev_chord.notes[0].pitch
            )

        # Which direction to shift the note in
        direction = -1 if std_pitch > high else 1

        while abs(std_pitch - high) > 3:
            std_pitch += 7 * direction

        note_pitches = [note.pitch for note in current_chord.notes]

        # If the ideal pitch is not already on the stave
        if std_pitch not in note_pitches and 2 <= std_pitch <= stave_height - 2:
            return std_pitch

        # Otherwise, determine the next best pitch
        upper, lower = std_pitch, std_pitch
        while upper >= 2 or lower <= stave_height - 2:
            upper += -7
            lower += 7

            if upper >= 2 and upper not in note_pitches:
                return upper

            if lower <= stave_height - 2 and lower not in note_pitches:
                return lower
        return None

    def redo_bar_lengths(self, length: int) -> None:
        """Given a length, set a new score with bars of the given length and appropriately
        added rests"""

        self.score = Project.resort_chord_list(self.chords(), length)

    @staticmethod
    def resort_chord_list(chord_list: list[Chord], new_beats: int) -> list[Bar]:
        """Given a list of chords and beats per bar, resort the existing chords into bars.
        Return the new score"""
        new_score: list[Bar] = []
        bar_index = 0

        while len(chord_list) > 0:
            chord = chord_list[0]

            # Create a new bar if needed
            if bar_index == len(new_score):
                new_score.append(Bar(0, new_beats))
                new_score[-1].empty_bar()

            _bar = new_score[bar_index]
            _bar.chords.append(chord)

            # If the bar length exceeds new_beats
            if _bar.total_length() > new_beats:
                remainder = _bar.total_length() - new_beats
                new_chord = chord.duplicate_chord()
                new_chord.length = remainder
                chords_to_add = new_chord.split_chord()

                for c in chords_to_add[:-2]:
                    if not c.rest:
                        c.tie = True

                chord.length -= remainder
                _bar.chords = _bar.chords[0:-1] + chord.split_chord()

                if not chord.rest:
                    chord.tie = True
                chord_list = chord_list[:1] + chords_to_add + chord_list[1:]

            # A bar that exceeded length will have the correct length by this point
            if _bar.total_length() == new_beats:
                bar_index += 1

            chord_list.pop(0)

        new_score[0].y = 15
        new_score = Project.trailing_rests(new_score, new_beats)

        return new_score

    @staticmethod
    def length_of_chords(chord_list: list[Chord]) -> float:
        """Calculate the total length of the given list of chords"""
        return sum([chord.length for chord in chord_list])

    def redo_all_ys(self) -> None:
        """Redo y values of all Bars in the Project"""
        self.score[0].y = 15
        idx = 0

        for idx, _bar in enumerate(self.score):
            if idx > 0:
                if _bar.y != self.score[idx - 1].endy:
                    _bar.shift_bar(self.score[idx - 1].endy - _bar.y)
            _bar.redo_y()

    def remove_chords(self, chord: Chord, space: float) -> int:
        """Removes chords from .score that sum to the given length, starting from the
        chord after the given chord. Returns bar index of given chord"""

        chord_list = self.chords()
        idx = chord_list.index(chord) + 1

        while space > 0 and idx < len(chord_list):
            current_chord = chord_list[idx]

            if current_chord.length > space:
                duplicate = current_chord.duplicate_chord()
                duplicate.length = current_chord.length - space
                chord_list[idx:idx] = duplicate.split_chord()

            space -= current_chord.length
            chord_list.remove(current_chord)

        self.score = Project.resort_chord_list(chord_list, self.beats)

        return self.find_chord_bar(chord)

    @staticmethod
    def trailing_rests(score: list[Bar], beats: int) -> list[Bar]:
        """Add trailing rests to the end of the score"""

        last_bar = score[-1]
        if last_bar.total_length() < beats:
            new_chord = Chord(-1, beats - last_bar.total_length(), 0)
            rests_to_add = new_chord.split_chord()
            last_bar.chords = last_bar.chords + rests_to_add

        return score

    def insert_rests(self, chord: Chord, space: float, direction: int) -> int:
        """Insert rests in the given direction"""

        chord_list = self.chords()
        idx = chord_list.index(chord) + direction

        rests = Chord(-1, space, 0).split_chord()
        rests = sorted(rests, key=lambda c: c.length)

        chord_list[idx:idx] = rests

        self.score = Project.resort_chord_list(chord_list, self.beats)
        self.redo_all_ys()

        return self.find_chord_bar(chord)

    def find_chord_bar(self, chord: Chord) -> int:
        """Get the index of the bar the given chord resides in"""

        for idx, _bar in enumerate(self.score):
            if chord in _bar.chords:
                return idx

        return 0

    def paste_clipboard(
        self, clipboard: list[Chord], current_bar: int, current_chord: Chord
    ) -> int:
        """Paste the given list of chords over the current chord. Returns the index of the current chord"""
        clipboard = [chord.duplicate_chord() for chord in clipboard]

        total_length = self.length_of_chords(clipboard)

        # All pasted chords are inserted into the current bar
        _bar = self.get_bar(current_bar)
        idx = _bar.chords.index(current_chord)
        _bar.chords[idx:idx] = clipboard

        to_delete_chord = _bar.chords[idx + len(clipboard) - 1]

        # Remove chords from chord_list until the space requirements are satisfied
        self.remove_chords(to_delete_chord, total_length)

        return idx
