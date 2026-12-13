import curses
import subprocess
import sys
import math
from curses import wrapper
from curses.textpad import Textbox, rectangle
import lilypond
from cursesmenu import CursesMenu
from cursesmenu.items import ExitItem, SubmenuItem
from .Objects.Bar import Bar
from .Representation import Representation
from .Objects.Chord import Chord
from .Objects.Note import Note
from .Draw import Draw
from .Project import Project
from .Playback import Playback
from .Exceptions import (
    InvalidCharException,
    ExitTextBoxException,
    NoLengthGivenException,
)

# MIDDLE_C determines the x-coordinates of many features (rests, notes, treble clef, etc.)
# This allows easier adjustment of fixed coordinates if the maximum size of the stave is changes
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
ALL_NOTES: list[str] = [
    "c",
    "C",
    "d",
    "D",
    "e",
    "E",
    "f",
    "F",
    "g",
    "G",
    "a",
    "A",
    "b",
    "B",
]

pads: list[curses.window] = []
visible: list[int] = []  # Indexes of pads which are currently fully visible in pads

current_bar: int  # Index of current bar object in score[]
current_chord: Chord  # Chord object
current_note: Note  # Note object

# For each change to the score, store the string representation
# and the current bar, chord and note
# prev_stack: list[[str, int, int, int]] = [["B:4.|r1rrr|rrrr|", current_bar, 0, 0]]
prev_stack: list[tuple[str, int, int, int]] = [("B:4.|r1rrr|rrrr|", 0, 0, 0)]

# stave_height - to determine how many octaves we can use
STAVE_HEIGHT: int = 26

stdscr_width: int
stdscr_height: int


def main_program(stdscr: curses.window) -> None:
    """Main program including main match-case while loop"""
    global stdscr_width
    global stdscr_height

    stdscr_height, stdscr_width = stdscr.getmaxyx()

    # Exit if the screen size is too small
    if stdscr_height < 20 or stdscr_width < 113:
        sys.exit("Terminal size is too small. Minimum: 112 x 20")

    proj = Project()
    file: str = ""

    set_currents(proj, 0, 0, 0)
    set_up_tui(proj, stdscr)

    textbox: curses.window = set_up_textbox(proj)
    hints: curses.window = set_up_hints()
    stave_pad: curses.window = get_current_pad(proj)
    visible.append(0)
    navigate_to_note(get_current_pad(proj))

    textbox.refresh(0, 0, stdscr_height - 6, 0, stdscr_height - 4, stdscr_width - 2)
    hints.refresh(0, 0, stdscr_height - 3, 0, stdscr_height - 1, stdscr_width - 2)
    stave_pad.refresh(3, 0, 0, 0, 14, stdscr_width - 2)

    open("keylog.txt", "a", encoding="utf-8").write(
        "\n#####################################"
    )

    while True:
        char: str = stdscr.getkey()

        open("keylog.txt", "a", encoding="utf-8").write("\n" + char)
        change_made: bool = True

        match char:
            case "q":
                break

            case "\x7f":
                remove_note(proj, stave_pad)

            case "KEY_UP" | "KEY_DOWN":
                vertical_navigation(stave_pad, char)
                change_made = False

            case "KEY_RIGHT" | "KEY_LEFT":
                horizontal_navigation(proj, char)
                change_made = False

            case "KEY_SRIGHT":
                shift(proj, stave_pad, "Right")

            case "KEY_SLEFT":
                shift(proj, stave_pad, "Left")

            case "kDN5" | ",":
                transpose(proj, "down", 1)

            case "kUP5" | ".":
                transpose(proj, "up", 1)

            case "KEY_SR":
                transpose(proj, "up", 7)

            case "KEY_SF":
                transpose(proj, "down", 7)

            case "#":
                toggle_note_attribute(stave_pad, "sharp")

            case "-":
                toggle_note_attribute(stave_pad, "flat")

            case "n":
                toggle_note_attribute(stave_pad, "natural")

            case "!":
                toggle_note_attribute(stave_pad, "staccato")

            case ">":
                toggle_note_attribute(stave_pad, "accent")

            case "t":
                add_tie(proj)

            case "[":
                dec_length(proj.score)
                Draw.draw_bars_from(proj, pads, max(current_bar - 1, 0), STAVE_HEIGHT)

            case "]":
                inc_length(proj)
                Draw.draw_bars_from(proj, pads, current_bar, STAVE_HEIGHT)

            case "s":
                file = save(file, stdscr, textbox)
                change_made = False

            case "S":
                file = save_as(file, stdscr, textbox)
                change_made = False

            case "p":
                play_audio(proj, file)
                change_made = False

            case "v":
                Playback.stop_audio()
                change_made = False

            case "l" | "L":
                [proj, file] = load(file, proj, stdscr)

            case "z":
                proj = undo(proj)
                change_made = False
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "m":
                lilypond_string = Representation.score_to_lilypond(proj)
                export_to_lilypond(file, lilypond_string)
                change_made = False

            case "k":
                [key, time] = create_menu()
                parse_menu_selections(proj, key, time)
                set_curses_modes(stdscr)

            case "h":
                navigate_away_from(stave_pad)
                refresh_visible_pads(proj.score, stdscr)
                proj = string_mode(proj, stdscr)

            case "0":
                clear_all(proj)

            case "j":
                Representation.score_to_xml(proj, file)

            case "KEY_RESIZE":
                stdscr_height, stdscr_width = stdscr.getmaxyx()

                # Provided the terminal size is large enough:
                if stdscr_width >= 113 and stdscr_height >= 20:
                    Draw.draw_hints(hints, stdscr_width)
                    redo_all_pads(proj.score)
                    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

                change_made = False

            case _:
                if char in ALL_NOTES:
                    parse_note(proj, proj.get_bar(current_bar), stave_pad, char)

                elif len(char) > 1:
                    continue

                # CMMD - Left: return to the beginning of the score
                elif ord(char) == 1:
                    navigate_away_from(stave_pad)
                    set_currents(proj, 0, 0, 0)
                    shift_visible(proj.score, 0)

                # CMMD - Right: move to the end of the score
                elif ord(char) == 5:
                    navigate_away_from(stave_pad)
                    set_currents(proj, len(proj.score) - 1, -1, 0)
                    shift_visible(proj.score, len(pads) - 1)

                else:
                    open("log.txt", "a").write("\nunknown char input: " + str(char))

        navigate_to_note(get_current_pad(proj))

        if check_terminal_size():
            continue

        # if a change was made to the score, the prev_stack should be updated
        if change_made:
            current_chords = proj.get_bar(current_bar).chords
            change_to_score(current_chords, Representation.score_to_string(proj))

        textbox.clear()
        textbox.addstr(1, 0, Representation.score_to_string(proj))
        textbox.refresh(0, 0, stdscr_height - 6, 0, stdscr_height - 4, stdscr_width - 2)

        hints.refresh(0, 0, stdscr_height - 3, 0, stdscr_height - 1, stdscr_width - 2)

        refresh_visible_pads(proj.score, stdscr)
        stave_pad = get_current_pad(proj)


def check_terminal_size() -> bool:
    """Check the terminal size, displaying 'Terminal size too small' if not large enough. Returns
    true if terminal was too small, false otherwise"""
    if stdscr_height < 20 or stdscr_width < 112:
        too_small = curses.newpad(stdscr_height, stdscr_width)
        too_small.addstr(
            stdscr_height // 2,
            (stdscr_width // 2) - 12,
            "Terminal size too small. Minimum: 112 x 20",
        )
        too_small.refresh(0, 0, 0, 0, stdscr_height, stdscr_width)
        return True
    return False


def set_currents(
    proj: Project, bar: int, chord: int | None = None, note: int | None = None
) -> None:
    """Set current_bar, current_chord and current_note to the given values"""
    global current_bar
    global current_chord
    global current_note

    current_bar = bar
    if chord is not None:
        current_chord = proj.get_bar(current_bar).chords[chord]

    if note is not None:
        current_note = current_chord.notes[note]


def clear_all(proj: Project) -> None:
    """Clear the entire stave"""

    for pad in pads:
        pad.clear()

    proj.clear_project()
    set_currents(proj, 0, 0, 0)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def string_mode(proj: Project, stdscr: curses.window) -> Project:
    """Switching to string mode"""

    exception_win = None
    writing_box = curses.newwin(2, stdscr_width - 3, stdscr_height - 5, 0)
    writing_box.addstr(Representation.score_to_string(proj))

    curses.curs_set(1)

    writing_box.scrollok(True)
    tb = curses.textpad.Textbox(writing_box)
    tb.insert_mode = True
    tb.stripspaces = True

    writing_box.refresh()

    valid = False
    while not valid:
        try:
            tb.edit(string_mode_key_inputs)
        except ExitTextBoxException:
            curses.curs_set(0)
            return proj

        text = tb.gather().strip().replace("\n", "")
        if exception_win is not None:
            Draw.remove_exception(exception_win)
            exception_win = None

        try:
            proj = Representation.string_to_proj(text)

            proj.score = redo_bar_lengths(proj.score, proj.beats)

            valid = True
        except InvalidCharException as err:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, "Invalid character\ndetected: " + str(err.ch)
            )
        except NoLengthGivenException:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, "No length given"
            )

    for _bar in proj.score:
        _bar.redo_y()

    redo_all_pads(proj.score)

    # If the current bar no longer exists, jump to the beginning
    if current_bar > len(proj.score) - 1:
        set_currents(proj, 0, 0, 0)
    else:
        set_currents(proj, current_bar, 0, 0)

    shift_visible(proj.score, proj.get_bar(current_bar).pad)

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)
    refresh_visible_pads(proj.score, stdscr)

    curses.curs_set(0)

    return proj


def input_box_key_inputs(x: int) -> int:
    """Alternative integer returns for textboxes"""
    if x == 10:
        return 7
    if x == 127:
        return 263
    return x


def string_mode_key_inputs(x: int) -> int:
    """Alternative integer returns for string_mode"""
    if x == 104 or x == 113:
        raise ExitTextBoxException
    # if x == 410: This is terminal resizing code

    # open("log.txt", "a").write("\nx: " + str(x))
    return input_box_key_inputs(x)


def set_curses_modes(stdscr: curses.window) -> None:
    """Set up curses"""
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_CYAN)
    curses.init_pair(2, curses.COLOR_WHITE, -1)

    # Setting the cursor to invisible
    curses.curs_set(0)

    # User input will not be printed onto the screen
    curses.noecho()

    # Each keystroke will be read without 'Enter' being pressed
    curses.cbreak()

    stdscr.keypad(True)

def create_menu() -> tuple[str | None, int | None]:
    """Creating and displaying time or key signature menus. Returns the user's choice"""

    curses.nocbreak()

    key_list = [
        "C Major",
        "G Major",
        "D Major",
        "A Major",
        "E Major",
        "B Major",
        "F# Major",
        "Db Major",
        "Ab Major",
        "Eb Major",
        "Bb Major",
        "F Major",
    ]
    time_signature_list = ["2 / 4", "3 / 4", "4 / 4"]

    menu = CursesMenu("Project Settings")

    time_submenu = CursesMenu.make_selection_menu(
        time_signature_list, "Select a time signature"
    )
    key_submenu = CursesMenu.make_selection_menu(key_list, "Select a key signature")
    time_submenu_item = SubmenuItem("Time Signature", time_submenu, menu=menu)
    key_submenu_item = SubmenuItem("Key Signature", key_submenu, menu=menu)
    quit_item = ExitItem(menu=menu)
    time_submenu.items.append(quit_item)
    key_submenu.items.append(quit_item)

    menu.items.append(time_submenu_item)
    menu.items.append(key_submenu_item)

    menu.show()
    menu.join()
    time_selection = time_submenu.selected_option
    key_selection = key_submenu.selected_option

    new_key = None if key_selection == -1 else key_list[key_selection]
    new_beats = (
        None if time_selection == -1 else int(time_signature_list[time_selection][0])
    )

    # set_curses_modes(stdscr)

    return new_key, new_beats


def parse_menu_selections(proj: Project, key: str | None, time: int | None) -> None:
    """Take menu selections and update proj as needed"""

    if time is not None:
        proj.score = change_time_signature(proj, time)
        proj.beats = time

        redo_all_pads(proj.score)
        shift_visible(proj.score, 0)

        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

    if key is not None:
        proj.key = key
        Draw.draw_beginning(proj, pads[0])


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
            chords_to_add = split_chord(new_chord)

            for c in chords_to_add[:-2]:
                c.tie = True

            # TODO: is it possible for chord.length to be invalid? i.e. 1.5 length
            chord.length -= remainder
            chord.tie = True
            chord_list = chord_list[:1] + chords_to_add + chord_list[1:]

        # A bar that exceeded length will have the correct length by this point
        if _bar.total_length() == new_beats:
            bar_index += 1

        chord_list.pop(0)

    return new_score


def redo_bar_lengths(score: list[Bar], length: int) -> list[Bar]:
    """Given a score, return a copy of new score with bars of the given length
    and appropriately added rests"""

    # All chords appended to one list and resorted into bars
    chord_list = []
    for _bar in score:
        for chord in _bar.chords:
            chord_list.append(chord)

    new_score = resort_chord_list(chord_list, length)

    # If the last bar needs to be lengthened with rests
    last_bar = new_score[-1]
    if last_bar.total_length() < length:
        new_chord = Chord(-1, length - last_bar.total_length(), 0)
        rests_to_add = split_chord(new_chord)
        last_bar.chords = last_bar.chords + rests_to_add

    return new_score


def change_time_signature(proj: Project, new_beats: int) -> list[Bar]:
    """Format the project into the new, given time signature"""

    score = proj.score
    new_score = redo_bar_lengths(score, new_beats)

    for _bar in new_score:
        _bar.redo_y()

        # Preserving the current_chord
        if current_chord in _bar.chords:
            set_currents(proj, new_score.index(_bar))

    return new_score


def export_to_lilypond(file: str, string: str) -> None:
    """Calling the makeLilypond shell script to compile a pdf of the current score"""

    if file == "":
        lilypond_file = "Untitled.ly"
    else:
        lilypond_file = file.replace(".txt", "") + ".ly"

    with open(lilypond_file, "w", encoding="utf-8") as myfile:
        myfile.write(string)

    subprocess.call(
        [lilypond.executable(), "-o", "Exports/", "--loglevel=NONE", lilypond_file]
    )


def undo(proj: Project) -> Project:
    """Revert to the previous state, including current bar, chord and note"""

    if len(prev_stack) == 1:
        return proj

    [string, bar_index, chord_index, note_index] = prev_stack[-2]

    proj = Representation.string_to_proj(string)

    set_currents(proj, bar_index, chord_index, note_index)

    redo_all_pads(proj.score)
    shift_visible(proj.score, proj.get_bar(current_bar).pad)

    prev_stack.pop(-1)

    return proj


def change_to_score(current_chords: list[Chord], new_string: str) -> None:
    """Update the string textbox and the stack of previous strings"""

    # update prev_stack, keep the latest 10 changes
    current_chord_index: int = current_chords.index(current_chord)
    chord: Chord = current_chords[current_chord_index]
    current_note_index: int = chord.notes.index(current_note)

    prev_stack.append(
        (new_string, current_bar, current_chord_index, current_note_index)
    )

    # Keeping the last 20 edits
    del prev_stack[0:-21]


def play_audio(proj: Project, file: str) -> curses.window:
    """Extract the sublist of score to play, then pass to Playback class"""

    play_pad: curses.window = curses.newpad(4, 20)
    play_pad.addstr(1, 1, "Playing... 'v' to Pause")

    subscore: list[Bar] = proj.score[current_bar::]
    Playback.create_audio(subscore, file, proj.key)

    return play_pad


def set_up_tui(proj: Project, stdscr: curses.window) -> None:
    """Set up curses, stdscr, and the stave pads"""

    set_curses_modes(stdscr)

    stdscr.clear()

    # Creating and adding the first stave pad to the screen
    stave_pad: curses.window = curses.newpad(26, 300)

    stdscr.refresh()
    pads.append(stave_pad)

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)
    # navigate_to_note()


def set_up_textbox(proj: Project) -> curses.window:
    """Set up the textbox for the string representation of the score"""
    textbox: curses.window = curses.newpad(3, stdscr_width)
    textbox.addstr(1, 0, Representation.score_to_string(proj))

    return textbox


def set_up_hints() -> curses.window:
    """Set up the pad for hints at the bottom of the TUI"""
    hints: curses.window = curses.newpad(3, 300)
    Draw.draw_hints(hints, stdscr_width)

    return hints


def shift_visible(score: list[Bar], current_pad_index: int) -> None:
    """Shifting the visible pads so the current pad is visible"""

    # If the current pad is already visible
    if current_pad_index in visible:
        return

    if current_pad_index < visible[0]:
        to_remove = -1
        direction = -1
    else:
        to_remove = 0
        direction = 1

    while current_pad_index not in visible:
        to_compare: int = visible[0 if to_remove == -1 else -1]

        # Add the new pad to the visible pads
        visible.append(to_compare + direction)
        visible.sort()

        total_length = sum([get_pad_height(score, i) for i in range(len(visible))])
        while total_length > stdscr_height - 6:
            visible.pop(to_remove)
            total_length = sum([get_pad_height(score, i) for i in range(len(visible))])


def get_pad_height(score: list[Bar], pad_index: int) -> int:
    """Calculate and return the height of the pad"""
    [top, bottom] = get_pad_min_max(score, pad_index)
    return bottom - top


def refresh_visible_pads(score: list[Bar], stdscr: curses.window) -> None:
    """Refreshing pads based on visible pads"""

    x: int = 0

    # Refresh all visible staves
    for index in visible:
        pad: curses.window = pads[index]
        [top, bottom] = get_pad_min_max(score, index)

        pad.refresh(
            top,
            0,
            x,
            0,
            min(x + (bottom - top) + 1, stdscr_height - 6),
            stdscr_width - 2,
        )
        x += bottom - top

    # If there is space for a partly visible stave
    if x < stdscr_height - 6 and visible[-1] <= len(pads) - 2:
        pad = pads[visible[-1] + 1]
        [top, bottom] = get_pad_min_max(score, visible[-1] + 1)

        pad.refresh(
            top,
            0,
            x,
            0,
            min(x + (bottom - top) + 1, stdscr_height - 7),
            stdscr_width - 2,
        )

    else:
        for i in range(x, stdscr_height - 6):
            stdscr.move(i, 0)
            stdscr.clrtoeol()


def get_pad_min_max(score: list[Bar], pad_index: int) -> list[int]:
    """Calculating the minimum and maximum note coordinates in a pad"""
    top = MIDDLE_C - 6
    bottom = MIDDLE_C + 7
    for _bar in score:
        if _bar.pad == pad_index:
            for chord in _bar.chords:
                notes = chord.notes
                additional = 0
                if chord.staccato:
                    additional += 1
                if chord.accent:
                    additional += 1
                if chord.tie:
                    additional += 1

                if not chord.rest and notes[0].pitch - additional < top:
                    top = notes[0].pitch - additional

                bottom = max(bottom, notes[-1].pitch + additional)

        if _bar.pad > pad_index:
            return [top, bottom + 1]

    return [top, bottom + 1]


def load(file: str, proj: Project, stdscr: curses.window) -> tuple[Project, str]:
    """Loading a new score"""

    stdscr.clear()
    for pad in pads:
        pad.clear()

    stdscr.addstr(stdscr_height - 7, 1, "Input your file name")
    stdscr.addstr(stdscr_height - 1, 1, "To cancel, leave empty")

    textinput = curses.newwin(2, 41, stdscr_height - 5, 2)
    box = Textbox(textinput)
    rectangle(stdscr, stdscr_height - 6, 1, stdscr_height - 3, 43)
    stdscr.refresh()

    box.edit(input_box_key_inputs)
    text = box.gather().replace("\n", "").replace(" ", "")

    if text == "":
        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)
        return proj, file

    try:
        with open(text, "r", encoding="utf-8") as myfile:
            string = myfile.read().replace("\n", "").replace(" ", "")
        myfile.close()

        file = text  # Will include .txt

        proj = Representation.string_to_proj(string)
        del prev_stack[:]

    except FileNotFoundError as e:
        with open("log.txt", "a", encoding="utf8") as myfile:
            myfile.write("\n" + str(e))

    set_currents(proj, 0, 0, 0)

    redo_all_pads(proj.score)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

    shift_visible(proj.score, 0)

    return proj, file


def save(file: str, stdscr: curses.window, textbox: curses.window) -> str:
    """Save the current score to the current file name"""
    if file != "":
        with open(file, "w", encoding="utf-8") as myfile:
            myfile.write(textbox.instr(1, 0).decode("utf-8"))

        myfile.close()
        return file
    else:
        return save_as(file, stdscr, textbox)


def save_as(file: str, stdscr: curses.window, textbox: curses.window) -> str:
    """Save the score to a given file name"""

    stdscr.clear()

    stdscr.addstr(stdscr_height - 7, 1, "Input your file name")
    stdscr.addstr(stdscr_height - 1, 1, "To cancel, leave empty")

    textinput = curses.newwin(2, 41, stdscr_height - 5, 2)
    box = Textbox(textinput)
    rectangle(stdscr, stdscr_height - 6, 1, stdscr_height - 3, 43)
    stdscr.refresh()

    box.edit(input_box_key_inputs)
    text = box.gather().replace("\n", "").replace(" ", "")

    if text != "":
        with open(text + ".txt", "w", encoding="utf-8") as myfile:
            myfile.write(textbox.instr(1, 0).decode("utf-8"))
        myfile.close()
        file = text + ".txt"

    stdscr.clear()
    textinput.erase()

    stdscr.refresh()

    return file


def shift(proj: Project, pad: curses.window, direction: str) -> None:
    """Swapping two chords in the direction given"""

    _bar: Bar = proj.get_bar(current_bar)

    index: int = _bar.chords.index(current_chord)

    if direction == "Right":
        [new_bar, to_switch] = proj.move_right(current_bar, current_chord)
    else:
        [new_bar, to_switch] = proj.move_left(current_bar, current_chord)

    # If there is a next/previous chord (regardless of bar)
    if to_switch and new_bar:
        # They must be the same length
        if to_switch.length != current_chord.length:
            return

        new_index: int = proj.get_bar(new_bar).chords.index(to_switch)

        proj.get_bar(current_bar).chords[index] = to_switch
        proj.get_bar(new_bar).chords[new_index] = current_chord

        # Updating the y coordinates of the relevant chords
        temp = current_chord.y
        current_chord.y = to_switch.y
        to_switch.y = temp

        set_currents(proj, new_bar)

        Draw.draw_chord(pad, to_switch, STAVE_HEIGHT)
        Draw.draw_chord(pad, current_chord, STAVE_HEIGHT)


def redo_all_pads(score: list[Bar]) -> None:
    """Redo all y values of every bar, beat and chord to get true y values."""

    end_y = 15
    current_pad = 0

    for _bar in score:
        # If the bar doesn't start where the previous ended, shift it left/right
        if _bar.y != end_y and _bar.pad == current_pad:
            _bar.shift_bar(end_y - _bar.y)

        # If the bar is overflowing, update its pad, y, and endy values
        if _bar.endy >= stdscr_width - 3:
            _bar.pad += 1
            _bar.shift_bar(_bar.y * -1)

            if _bar.pad >= len(pads):
                pads.append(curses.newpad(26, 300))

            # Update pad value of all bars in that same pad
            index = score.index(_bar)
            for b in score[index + 1 : :]:
                if b.pad == _bar.pad - 1:
                    b.pad += 1
                else:
                    break

        current_pad = _bar.pad
        end_y = _bar.endy

    del pads[current_pad + 1 :]


def dec_length(score: list[Bar]) -> None:
    """Decrease the length of the current chords"""

    # Do not decrease the length of a tied chord
    if current_chord.tie:
        return

    # Minimum chord length
    if current_chord.length <= 0.0625:
        return

    _bar = score[current_bar]

    # current_chord remains halved chord, rather than newly created chord
    created_chord = _bar.half_chord(current_chord)

    # get the next chord in the bar
    next_chord = score[current_bar].get_next_chord(created_chord)

    # If the next chord is not far enough from the newly created chord, shift it along
    if next_chord and (next_chord.y < created_chord.y + 4):
        score[current_bar].redo_y()

    # If its the last chord and overtook the end of the bar
    if created_chord.y + 5 > score[current_bar].endy:
        score[current_bar].redo_y()

    redo_all_pads(score)
    shift_visible(score, score[current_bar].pad)


def inc_length(proj: Project) -> None:
    """Increase the length of the current chord"""
    score = proj.score

    # If it will form a tie, the length shouldn't change
    index = score[current_bar].chords.index(current_chord)

    # When chords are tied, any change to length should be done to the last chord
    if current_chord.tie:
        return

    # Rests do not form ties
    if index == len(score[current_bar].chords) - 1 and current_chord.rest:
        return

    if current_chord.length in (2, 3, 4):
        if index != len(score[current_bar].chords) - 1:
            current_chord.length += 1
        override_chords(proj, current_bar, current_chord, 1)

    else:
        length = current_chord.length
        # If it's not the last chord in the bar, increase the length
        if index != len(score[current_bar].chords) - 1:
            current_chord.length *= 2

        override_chords(proj, current_bar, current_chord, length)

    redo_all_pads(score)


# Note: the space to override will always be <= 1
def override_chords(proj: Project, bar_index: int, chord: Chord, space: float) -> None:
    """Given a chord and the space (length) to override, remove
    the appropriate number of following chords."""

    score = proj.score

    while space > 0:
        [next_bar, next_chord] = proj.move_right(bar_index, chord)
        index = score[bar_index].chords.index(chord)

        # If there is no next chord to override, create a new_bar
        if next_chord is None or next_bar is None:
            new_bar = proj.create_new_bar()

            new_chord = chord.duplicate_chord()
            new_chord.length = space
            new_chord.y = new_bar.chords[0].y

            new_bar.chords.insert(0, new_chord)

            override_chords(proj, len(score) - 1, new_chord, new_chord.length)

            chord.tie = True
            space = 0

        # There is another chord to override, within the bar or in the next one
        else:
            if bar_index != next_bar:
                new_chord = chord.duplicate_chord()
                new_chord.length = space
                new_chord.y = score[next_bar].chords[0].y

                score[next_bar].chords.insert(0, new_chord)

                chord.tie = True

            score[next_bar].chords.remove(next_chord)
            space -= next_chord.length

            # Chord overriden, and it needs a remainder
            if space < 0:
                remainder_chord = next_chord.duplicate_chord()
                remainder_chord.length = abs(space)

                chords_to_add = split_chord(remainder_chord)
                for c in chords_to_add:
                    score[next_bar].chords.insert(index + 1, c)

                score[next_bar].redo_y()


def split_chord(chord: Chord) -> list[Chord]:
    """Split a chord into valid note lengths"""
    chords = []
    length = chord.length

    if length in (1, 2, 3, 4):
        return [chord]

    while length > 0:
        new_chord = chord.duplicate_chord()
        new_length = float(math.floor(length))
        if new_length == 0.0:
            power = math.log(length, 2)
            if power.is_integer():
                new_length = length
            else:
                new_length = 2.0 ** math.floor(power)

        new_chord.length = new_length
        length -= new_length

        chords.append(new_chord)

    return chords


def get_current_pad(proj: Project) -> curses.window:
    """Return the pad of the current bar"""
    return pads[proj.get_pad_index(current_bar)]


def add_tie(proj: Project) -> None:
    """Tie the current chord to the next, providing they have the same pitches"""

    [prev_bar, prev_chord] = proj.move_right(current_bar, current_chord)
    if prev_chord is not None and not prev_chord.rest:
        if current_chord.identical(prev_chord):
            current_chord.toggle_tie()
            Draw.draw_bars_from(proj, pads, prev_bar, STAVE_HEIGHT)


def toggle_note_attribute(pad: curses.window, attr: str) -> None:
    """Toggle the note attributes"""
    match attr:
        case "sharp" | "flat" | "natural":
            current_note.toggle_attribute(attr)
        case "accent":
            current_chord.toggle_accent()
        case "staccato":
            current_chord.toggle_staccato()

    Draw.draw_chord(pad, current_chord, STAVE_HEIGHT)


def navigate_away_from(pad: curses.window) -> None:
    """Remove highlight from current note"""

    [x, y] = get_current_coords()

    if x == -1 or x is None:
        for i in range(MIDDLE_C, MIDDLE_C + 4):
            pad.chgat(i, y, 1, curses.color_pair(2))
            pad.chgat(i, y + 1, 1, curses.color_pair(2))
    else:
        if current_chord.length >= 2:
            pad.chgat(x, y, 2, curses.color_pair(2))
        else:
            pad.chgat(x, y, 2, curses.color_pair(2))


def navigate_to_note(pad: curses.window) -> None:
    """Highlight the current note"""

    [x, y] = get_current_coords()

    if x is not None:
        if x != -1:
            if current_chord.length >= 2:
                pad.chgat(x, y, 2, curses.color_pair(1))
            else:
                pad.chgat(x, y, 1, curses.color_pair(1))
        else:
            if current_chord.length < 2:
                for i in range(MIDDLE_C, MIDDLE_C + 4):
                    pad.chgat(i, y, 1, curses.color_pair(1))
            else:
                pad.chgat(MIDDLE_C, y, 2, curses.color_pair(1))


def horizontal_navigation(proj: Project, direction: str) -> None:
    """Navigate horizontally: between chords"""

    score = proj.score
    navigate_away_from(get_current_pad(proj))

    if direction == "KEY_RIGHT":
        [next_bar, next_chord] = proj.move_right(current_bar, current_chord)

    else:
        [next_bar, next_chord] = proj.move_left(current_bar, current_chord)

    if next_chord and next_bar is not None:
        chord_index = score[next_bar].chords.index(next_chord)
        set_currents(proj, next_bar, chord_index, 0)

    # A new Bar must be created
    elif direction == "KEY_RIGHT":
        pad_index = score[current_bar].pad
        proj.create_new_bar()
        set_currents(proj, len(score) - 1, 0, 0)

        score[current_bar].pad = pad_index

        # If the current bar overflows off the screen
        if score[current_bar].endy >= stdscr_width - 3:
            redo_all_pads(proj.score)
            Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

        else:
            Draw.draw_bar(proj, pads, -1, STAVE_HEIGHT)

        current_chords = proj.get_bar(current_bar).chords
        change_to_score(current_chords, Representation.score_to_string(proj))

    shift_visible(score, score[current_bar].pad)


def vertical_navigation(pad: curses.window, direction: str) -> None:
    """Cursor navigation vertically (within a chord)"""
    global current_note

    if direction == "KEY_UP":
        add = -1
    else:
        add = 1

    if current_chord and current_note:
        note = current_chord.get_other_note(current_note, add)
        if note is not None:
            current_note = note

    Draw.draw_chord(pad, current_chord, STAVE_HEIGHT)


# TODO: deal with a note already being in that position
def transpose(proj: Project, direction: str, change: int) -> None:
    """Change the pitch of the current note"""

    # current_chord and current_note are not None
    if current_note.pitch != -1:
        if direction == "up":
            new_pitch = current_note.pitch - change
        else:
            new_pitch = current_note.pitch + change

        # If new pitch is outside valid stave height
        if new_pitch < 2 or new_pitch >= STAVE_HEIGHT - 2:
            return

        current_note.pitch = new_pitch
        current_chord.notes = sorted(current_chord.notes, key=lambda x: x.pitch)

        # if previous note was tied, the tie should be deleted
        delete_prev_tie(proj)

    Draw.draw_chord(pads[proj.score[current_bar].pad], current_chord, STAVE_HEIGHT)


def get_current_coords() -> list[int]:
    """Get the coordinates of the currently selected note"""

    y = current_chord.y
    x = current_note.pitch
    return [x, y]


def remove_note(proj: Project, pad: curses.window) -> None:
    """Remove the current note from the current chord"""
    global current_note

    if not current_chord.rest:
        current_note = current_chord.remove_note(current_note)

        Draw.draw_chord(pad, current_chord, STAVE_HEIGHT)

        # If the note was tied to the previous one, it must be un-tied
        if current_chord.rest:
            delete_prev_tie(proj)


def delete_prev_tie(proj: Project) -> None:
    """Remove a tie from the previous chord"""
    [prev_bar, prev_chord] = proj.move_left(current_bar, current_chord)
    if prev_bar is not None and prev_chord is not None:
        prev_chord.tie = False
        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

def closest_note(proj: Project, note: str) -> int | None:
    """Given a note, determines the smartest pitch considering existing or previous notes"""
    current = NOTE_DICT[note]

    # Determine the comparison note
    if not current_chord.rest:
        high = current_chord.notes[0].pitch
    else:
        [prev_bar, prev_chord] = proj.move_left(current_bar, current_chord)
        high = 16 if prev_bar is None else prev_chord.notes[0].pitch

    # Which direction to shift the note in
    direction = -1 if current > high else 1

    while abs(current - high) > 3:
        current += 7 * direction

    note_pitches = [note.pitch for note in current_chord.notes]

    # If the ideal pitch is not already on the stave
    if current not in note_pitches and 2 <= current <= STAVE_HEIGHT - 2:
        return current

    # Otherwise, determine the next best pitch
    upper, lower = current, current
    while upper >= 2 or lower <= STAVE_HEIGHT - 2:

        upper += -7
        lower += 7

        if upper >= 2 and upper not in note_pitches:
            return upper

        if lower <= STAVE_HEIGHT - 2 and lower not in note_pitches:
            return lower
    return None

def parse_note(proj: Project, _bar: Bar, stave_pad: curses.window, note: str) -> None:
    """Add the given note to the current chord"""
    global current_note

    note_code = ord(note)
    lowercase_note = note.lower()

    x = closest_note(proj, lowercase_note)
    if x is None:
        return

    navigate_away_from(stave_pad)

    if not current_chord.rest:
        # If regular note (Replace entire chord)
        if 97 <= note_code <= 103:
            current_note = current_chord.replace_chord(x)

        # If SHIFT + note
        elif 65 <= note_code <= 71:
            current_note = current_chord.add_note(x)
    else:
        # Current chord is a rest
        new_chord = Chord(x, current_chord.length, current_chord.y)

        index = _bar.chords.index(current_chord)
        _bar.chords[index] = new_chord

        set_currents(proj, current_bar, index, 0)

    Draw.draw_chord(stave_pad, current_chord, STAVE_HEIGHT)


def main() -> None:
    """Main function"""
    wrapper(main_program)
