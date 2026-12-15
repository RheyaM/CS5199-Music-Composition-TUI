from .Objects.Bar import Bar
from .Objects.Chord import Chord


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

    def chords(self) -> list[Chord]:
        """Returns a list of all chords in the score without bars"""
        chord_list = []
        for _bar in self.score:
            chord_list.extend(_bar.chords)

        return chord_list
