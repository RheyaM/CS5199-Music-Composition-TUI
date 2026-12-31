import curses
import math
from cursesmenu import CursesMenu
from curses.panel import panel
from cursesmenu.items import MenuItem
from .Exceptions import EndOfPad
from .Objects.Bar import Bar
from .Objects.Chord import Chord
from .Objects.Note import Note
from .Objects.Project import Project


class Draw:
    """Class for drawing features onto screen"""

    MIDDLE_C: int = 9

    KEYS: dict[str, list[int]] = {
        "C Major": [],
        "G Major": [6],
        "D Major": [6, 9],
        "A Major": [6, 9, 5],
        "E Major": [6, 9, 5, 8],
        "B Major": [6, 9, 5, 8, 11],
        "F# Major": [6, 9, 5, 8, 11, 7],
        "Db Major": [10, 7, 11, 8, 12],
        "Ab Major": [10, 7, 11, 8],
        "Eb Major": [10, 7, 11],
        "Bb Major": [10, 7],
        "F Major": [10],
    }

    HINTS = {
        "q": "Quit",
        "o": "TUI Guide",
        "k": "Project Settings",
        "h": "Writing Mode",
        "SHIFT-note": "Create Chord",
        "Opt-Up/Down": "Change Pitch",
        "1-8": "Change Length",
        "{ or }": "Insert rests",
        "p": "Play/Pause Score",
        "0": "Clear All",
        "z": "Undo",
        "x": "Copy",
        "v": "Paste",
        "!": "Staccato",
        ">": "Accent",
        "t": "Tie",
        "#": "Sharp",
        "-": "Flat",
        "n": "Natural",
        "CMMD-Left/Right": "Move to Beginning/End",
    }

    @staticmethod
    def draw_treble(pad: curses.window, x: int, y: int) -> None:
        """Draw treble clef"""
        pad.addstr(x, y, "|\\")
        pad.addstr(x + 1, y, "| |")
        pad.addstr(x + 2, y, "|─/")
        pad.addstr(x + 3, y, "|/")
        pad.addstr(x + 4, y - 1, "/|")
        pad.addstr(x + 5, y - 2, "| |▁▁")
        pad.addstr(x + 6, y - 2, "|─/──\\")
        pad.addstr(x + 7, y - 2, "\\ |  |")
        pad.addstr(x + 8, y - 1, "\\|─/")
        pad.addstr(x + 9, y, "|")
        pad.addstr(x + 10, y - 1, "◯|")

    @staticmethod
    def draw_beginning(proj: Project, pad: curses.window) -> None:
        """Draw the beginning of the stave, including treble clef, time & key signatures"""

        length = 16

        pad.addstr(Draw.MIDDLE_C - 3, 0, "┎" + ("─" * length))
        pad.addstr(Draw.MIDDLE_C - 4, 0, " " * length)

        for i in range(Draw.MIDDLE_C - 1, Draw.MIDDLE_C + 4, 2):
            pad.addstr(i, 0, "┠" + ("─" * length))

        for i in range(Draw.MIDDLE_C - 2, Draw.MIDDLE_C + 5, 2):
            pad.addstr(i, 0, "┃" + (" " * length))

        pad.addstr(Draw.MIDDLE_C + 5, 0, "┖" + ("─" * length))
        pad.addstr(Draw.MIDDLE_C - 4, 0, "♩ = " + str(proj.bpm))

        Draw.draw_treble(pad, Draw.MIDDLE_C - 3, 4)
        Draw.draw_time_sig(pad, Draw.MIDDLE_C, 10, str(proj.beats), "4")
        Draw.draw_key_sig(pad, 12, proj.key)

    @staticmethod
    def draw_time_sig(pad: curses.window, x: int, y: int, num: str, dom: str) -> None:
        """Draw the time signature"""
        Draw.empty_stave_region(pad, y)
        pad.addstr(x, y, num)
        pad.addstr(x + 2, y, dom)

    @staticmethod
    def draw_key_sig(pad: curses.window, y: int, key: str) -> None:
        """Draw the key signature starting at the given y coordinate"""
        if key[1] == "b" or key == "F Major":
            char = "♭"
        else:
            char = "#"

        # dir represents which direction the coordinates of the notes must change
        start_y = y
        for sharp in Draw.KEYS[key]:
            pad.addstr(sharp, start_y, char)
            start_y += 1

    @staticmethod
    def draw_rest(pad: curses.window, chord: Chord) -> None:
        """Draw a rest note"""
        y = chord.y
        if chord.length == 1:
            pad.addstr(Draw.MIDDLE_C, y, "╲")
            pad.addstr(Draw.MIDDLE_C + 1, y, "╱")
            pad.addstr(Draw.MIDDLE_C + 2, y, "╲")
            pad.addstr(Draw.MIDDLE_C + 3, y, "C")
            if chord.is_dotted():
                pad.addstr(Draw.MIDDLE_C + 1, y + 1, "•")

        elif chord.length < 1:
            length = 2.0 ** math.floor(math.log2(chord.length))
            subdivision = 1 / length
            lines = math.log(subdivision, 2)
            for i in range(int(lines)):
                pad.addstr(Draw.MIDDLE_C + i, y, "⚈")

            for i in range(4):
                pad.addstr(Draw.MIDDLE_C + i, y + 1, "|")

            if chord.is_dotted():
                pad.addstr(Draw.MIDDLE_C, y + 2, "•")

        elif chord.length == 4:
            pad.addstr(Draw.MIDDLE_C - 1, y, "▃▃")

        elif chord.length == 2:
            pad.addstr(Draw.MIDDLE_C + 1, y, "▀▀")

        elif chord.length == 3:
            pad.addstr(Draw.MIDDLE_C + 1, y, "▀▀•")

    @staticmethod
    def draw_notes(pad: curses.window, chord: Chord) -> list[int]:
        """Draw a note onto the stave"""
        notes = chord.notes
        y = chord.y
        note_coords = []

        for note in notes:
            note.pitch = max(2, note.pitch)

            note_coords.append(note.pitch)
            if chord.length >= 2:
                string = "❨❩"
            else:
                string = "⚪"

            if note.pitch < 6:
                for i in range(4, note.pitch - 1, -2):
                    pad.addstr(i, y - 1, "─", curses.color_pair(2))

            if note.pitch > 15:
                for i in range(16, note.pitch + 1, 2):
                    pad.addstr(i, y - 1, "─", curses.color_pair(2))

            pad.addstr(note.pitch, y, string, curses.color_pair(2))
            Draw.draw_attributes(pad, note, chord)

        return note_coords

    @staticmethod
    def draw_attributes(pad: curses.window, note: Note, chord: Chord) -> None:
        """Draw note attributes (#, b, natural)"""
        x = note.pitch
        y = chord.y

        match note.attribute:
            case "#":
                pad.addstr(x, y - 1, "#")
            case "-":
                pad.addstr(x, y - 1, "♭", curses.A_BOLD)
            case "n":
                pad.addstr(x, y - 1, "♮", curses.A_BOLD)

        # mantissa = abs(math.frexp(chord.length / 1.5)[0])
        if chord.is_dotted():
            pad.addstr(x, y + 2, "•")

    @staticmethod
    def draw_tie(pad: curses.window, chord: Chord | None, cont_x: int | None) -> None:
        """Draw a tie from the current chord to the next"""

        if cont_x is not None:
            y = 0
            x = cont_x
        elif chord is not None:
            y = chord.y
            x = (
                Draw.determine_furthest_dist([note.pitch for note in chord.notes])
                + Draw.MIDDLE_C
                + 1
            )

        linex = x + 1 if x > 10 else x - 1

        chars = ["\\", "_", "/"] if x > 10 else ["/", "▔", "\\"]
        pad.addstr(linex, y + 1, chars[0])
        y += 1

        above = pad.instr(x, y + 1, 3).decode("utf-8")

        max_y = pad.getmaxyx()[1]

        while above not in ["❨", "⚪"]:
            if y >= max_y - 1:
                raise EndOfPad(x)
            pad.addstr(linex, y + 1, chars[1])
            y += 1
            above = pad.instr(x, y + 1, 3).decode("utf-8")

        pad.addstr(linex, y, chars[1] + chars[2])

    @staticmethod
    def empty_stave_region(pad: curses.window, y: int) -> None:
        """Empty the stave at the given y"""
        for x in range(0, pad.getmaxyx()[0]):
            pad.addstr(x, y - 1, "    ")
        for x in range(Draw.MIDDLE_C - 3, Draw.MIDDLE_C + 6, 2):
            pad.addstr(x, y - 1, "────")

    @staticmethod
    def draw_hints(pad: curses.window, width: int) -> None:
        """Draw hints at the bottom of the screen"""
        pad.erase()

        x = 0
        y = 0

        for keypress, expl in Draw.HINTS.items():
            total_len = len(keypress) + 3 + len(expl)
            if y + total_len >= width:
                x += 1
                y = 0

            try:
                pad.addstr(x, y, keypress, curses.A_STANDOUT)
            except curses.error:
                return
            y += len(keypress) + 1
            pad.addstr(x, y, expl)
            y += len(expl) + 3

    @staticmethod
    def draw_chord(pad: curses.window, chord: Chord, stave_height: int) -> None:
        """Draw the given chord"""

        y = chord.y

        Draw.empty_stave_region(pad, y)

        if not chord.rest:
            note_coords = Draw.draw_notes(pad, chord)
            Draw.draw_stem(pad, chord, note_coords, stave_height)

        else:
            Draw.draw_rest(pad, chord)

        if chord.tie:
            furthest_dist = Draw.determine_furthest_dist(
                [note.pitch for note in chord.notes]
            )
            if furthest_dist > 0:
                pad.addstr(chord.notes[-1].pitch + 1, chord.y + 1, "\\_")
            else:
                pad.addstr(chord.notes[0].pitch - 1, chord.y + 1, "/▔")

    @staticmethod
    def draw_stem(
        pad: curses.window, chord: Chord, note_coords: list[int], stave_height: int
    ) -> None:
        """Draw the stem of the chord"""
        y = chord.y
        furthestdist = Draw.determine_furthest_dist(note_coords)

        if furthestdist > 0:  # Stem on the right, going up
            side = y + 1
            start = note_coords[0] - 6

            Draw.draw_chord_attributes(pad, chord, note_coords[-1], 1)
        else:  # Stem on the left, going down
            side = y
            start = note_coords[0]

            Draw.draw_chord_attributes(pad, chord, note_coords[0], -1)

        note_range = abs(note_coords[0] - note_coords[-1])

        if chord.length != 4:
            for i in range(note_range + 5):
                x = start + i + 1
                if x not in note_coords and 0 <= x <= stave_height:
                    pad.addstr(x, side, "│")

        if chord.length < 1:
            length = 2.0 ** math.floor(math.log2(chord.length))
            subdivision = 1 / length
            lines = int(math.log(subdivision, 2))

            if furthestdist > 0:  # on the right, going up (at the top)
                start = start + 1
                char = "⎞"
            else:
                start = note_range + 6 + start - lines
                char = "⎠"

            for i in range(lines):
                pad.addstr(start + i, side + 1, char)

    @staticmethod
    def determine_furthest_dist(note_coords: list[int]) -> int:
        """Returns the furthest distance from the middle line in the chord"""
        furthestdist = 0
        for n in note_coords:
            dist = n - (Draw.MIDDLE_C + 1)
            if abs(dist) > abs(furthestdist):
                furthestdist = dist

        note_coords.sort()

        return furthestdist

    @staticmethod
    def draw_chord_attributes(
        pad: curses.window, chord: Chord, last_note: int, direction: int
    ) -> None:
        """Draw chord attributes (staccato, accent)"""

        current_coord = last_note + direction

        if chord.staccato:
            pad.addstr(current_coord, chord.y, "•")
            current_coord = current_coord + direction
        if chord.accent:
            pad.addstr(current_coord, chord.y, ">")

    @staticmethod
    def draw_bars_from(
        proj: Project, pads: list[curses.window], bar_index: int, stave_height: int
    ) -> None:
        """Alternative to draw_bar, draw all bars starting from score[bar_index]."""
        score = proj.score

        for i in range(bar_index, len(score)):
            Draw.draw_bar(proj, pads, i, stave_height)

        Draw.draw_all_ties(score, pads)

    @staticmethod
    def draw_bar(
        proj: Project, pads: list[curses.window], bar_index: int, stave_height: int
    ) -> None:
        """Draw bar score[bar_index] onto the stave."""

        score = proj.score

        Draw.MIDDLE_C = Draw.MIDDLE_C

        bar = score[bar_index]
        pad = pads[bar.pad]

        start_y = bar.y
        end_y = bar.endy

        length = end_y - start_y - 1

        for i in range(0, stave_height - 1):
            pad.addstr(i, start_y, " " * (length + 2))

        pad.addstr(Draw.MIDDLE_C - 3, start_y, "┰" + ("─" * length) + "┒")
        for i in range(Draw.MIDDLE_C - 2, Draw.MIDDLE_C + 5, 2):
            pad.addstr(i, start_y, "┃" + (" " * length) + "┃")
        for i in range(Draw.MIDDLE_C - 1, Draw.MIDDLE_C + 4, 2):
            pad.addstr(i, start_y, "┠" + ("─" * length) + "┨")
        pad.addstr(Draw.MIDDLE_C + 5, start_y, "┸" + ("─" * length) + "┚")
        pad.addstr(
            Draw.MIDDLE_C - 4,
            start_y,
            str(bar_index + 1) if bar_index > -1 else str(len(score)),
        )

        if start_y == 0:
            pad.addstr(Draw.MIDDLE_C - 3, start_y, "┎")
            pad.addstr(Draw.MIDDLE_C + 5, start_y, "┖")

        for chord in bar.chords:
            Draw.draw_chord(pad, chord, stave_height)

        if bar_index == 0:
            Draw.draw_beginning(proj, pad)

        # If a bar is the last on its pad, or the last in score, remove any further characters
        if (
            bar_index < len(score) - 1
            and score[bar_index + 1].pad > score[bar_index].pad
        ) or bar_index == len(score) - 1:
            [height, width] = pad.getmaxyx()
            for i in range(height):
                pad.move(i, end_y + 1)
                pad.clrtoeol()

    @staticmethod
    def draw_entire_score(
        proj: Project, pads: list[curses.window], stave_height: int
    ) -> None:
        """Redraw entire score"""
        score = proj.score

        for i in range(len(score)):
            Draw.draw_bar(proj, pads, i, stave_height)

        Draw.draw_all_ties(score, pads)

    @staticmethod
    def draw_all_ties(score: list[Bar], pads: list[curses.window]) -> None:
        """Draw ties onto all bars"""
        for _bar in score:
            for chord in _bar.chords:
                if chord.tie and not chord.rest:
                    try:
                        Draw.draw_tie(pads[_bar.pad], chord, None)
                    except EndOfPad as e:
                        Draw.draw_tie(pads[_bar.pad + 1], None, e.x)

    @staticmethod
    def draw_exception(stdscr: curses.window, x: int, message: str) -> curses.window:
        """Draw a rectangle to store the exception"""
        exception_win = curses.newwin(2, 20, x, 1)
        curses.textpad.rectangle(stdscr, x - 1, 0, x + 2, 21)
        stdscr.refresh()

        exception_win.addstr(0, 0, message[0:39])
        exception_win.refresh()

        return exception_win

    @staticmethod
    def remove_exception(exception_win: curses.window) -> None:
        """Remove the exception rectangle"""
        exception_win.erase()

    @staticmethod
    def check_for_width(string: str, width: int) -> str:
        """If a coordinate takes width into account, return the calculated integer"""
        if string[0] == "w":
            return str(width - int(string[1::]))
        return string

    @staticmethod
    def draw_error_panel(stdscr: curses.window, error: str) -> None:
        """Draw an error panel onto the screen until a key is pressed"""
        win1 = curses.newwin(5, 40, stdscr.getmaxyx()[0] - 6, 2)
        pan1 = curses.panel.new_panel(win1)
        text = (
            "File '"
            + error[:55]
            + "' not found. Check the file name and include file path "
            + "if applicable. (Press any key to continue)."
        )
        win1.addstr(text)
        win2 = curses.newwin(7, 42, stdscr.getmaxyx()[0] - 7, 1)
        win2.box()
        pan2 = curses.panel.new_panel(win2)

        pan2.top()
        pan1.top()
        curses.panel.update_panels()
        curses.doupdate()

        stdscr.keypad(True)
        stdscr.getch()

        pan1.hide()
        pan2.hide()
        curses.panel.update_panels()
        curses.doupdate()

    @staticmethod
    def pop_up(stdscr: curses.window) -> None:
        """Draw the pop-up guide onto the screen"""

        wins, panels = Draw.construct_pop_up(stdscr)

        current_page = 0
        wins[current_page].box()
        panels[current_page].top()

        curses.panel.update_panels()
        curses.doupdate()

        ch = stdscr.getch()

        while ch in [10, 46, 62, 261, 260, 60, 32]:
            if ch in [10, 46, 62, 32, 261] and current_page < len(panels) - 1:
                current_page += 1
            elif ch in [260, 60]:
                if current_page > 0:
                    current_page -= 1
            else:
                break

            wins[current_page].box()
            panels[current_page].top()

            curses.panel.update_panels()
            curses.doupdate()

            ch = stdscr.getch()

        for pan in panels:
            pan.hide()
        curses.panel.update_panels()
        curses.doupdate()

    @staticmethod
    def construct_pop_up(
        stdscr: curses.window,
    ) -> tuple[list[curses.window], list[curses.panel.panel]]:
        """Read in pop_up.txt and construct wins and panels lists"""
        width = stdscr.getmaxyx()[1]
        wins = []
        panels = []

        index = -1
        with open("pop_up.txt", "r", encoding="utf-8") as myfile:
            for line in myfile:
                line = line.replace("\n", "")
                if line == "###":
                    index += 1
                    wins.append(curses.newwin(16, width - 2, 1, 1))
                    win = wins[index]
                    panels.append(curses.panel.new_panel(win))
                    continue

                if line[0] == "-":
                    dimensions = line.split("-")[1:]
                    dimensions[3] = Draw.check_for_width(dimensions[3], width)

                    if win.getparyx()[0] != -1:
                        win = wins[-1]
                    win = win.subwin(
                        int(dimensions[0]),
                        int(dimensions[1]),
                        int(dimensions[2]),
                        int(dimensions[3]),
                    )
                    win.box()
                    continue

                split = line.split("_")

                scope = None
                y = split[0]
                if "-" in y:
                    scope = y.split("-")

                x = Draw.check_for_width(split[1], width)

                string = split[2]
                if "*" in string:
                    components = string.split("*")
                    components[1] = Draw.check_for_width(components[1], width)

                    string = components[0] * int(components[1])

                if scope is not None:
                    for i in range(int(scope[0]), int(scope[1])):
                        win.addstr(i, int(x), string)
                    continue
                win.addstr(int(split[0]), int(x), string)

        return wins, panels

    @staticmethod
    def create_menu() -> CursesMenu:
        """Constructing the Project Setting parent menu"""
        curses.nocbreak()

        menu = CursesMenu("Project Settings")

        menu.items.append(MenuItem("Save Project (s)", menu=menu))
        menu.items.append(MenuItem("Save Project As (S)", menu=menu))
        menu.items.append(MenuItem("Load Project", menu=menu))
        menu.items.append(MenuItem("Change Time Signature", menu=menu))
        menu.items.append(MenuItem("Change Key Signature", menu=menu))
        menu.items.append(MenuItem("Change bpm", menu=menu))
        menu.items.append(MenuItem("Transpose entire score", menu=menu))
        menu.items.append(MenuItem("Export to PDF", menu=menu))
        menu.items.append(MenuItem("Export to MusicXML", menu=menu))
        menu.items.append(MenuItem("Export to MIDI", menu=menu))

        return menu
