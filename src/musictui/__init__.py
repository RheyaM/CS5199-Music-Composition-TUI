import curses
import sys
from curses import wrapper
from cursesmenu import CursesMenu
from .Objects.Bar import Bar
from .Representation import Representation
from .Objects.Chord import Chord
from .Objects.Note import Note
from .Draw import Draw
from .Objects.Project import Project
from .Playback import Playback
from .File import File
from .Exceptions import (
    InvalidCharException,
    ExitTextBoxException,
    NoLengthGivenException,
    InvalidStringFormat,
    MissingStringFormat,
    InvalidLengthFormat
)

# MIDDLE_C determines the x-coordinates of most features (rests, notes, treble clef, etc.)
MIDDLE_C: int = 9

ALL_NOTES: list[str] = ["c", "d", "e", "f", "g", "a", "b"]

pads: list[curses.window] = []
visible: list[int] = []  # Indexes of pads which are currently fully visible in pads

current_bar: int  # Index of current bar object in score[]
current_chord: Chord  # Chord object
current_note: Note  # Note object

# For each change to the score, store the string representation
# and the current bar, chord and note
prev_stack: list[tuple[str, int, int, int]] = [
    ("BPM:120 B:4 K:C Major |r1rrr|rrrr|", 0, 0, 0)
]

# stave_height - to determine how many octaves we can use
STAVE_HEIGHT: int = 26

stdscr_width: int
stdscr_height: int

selected: list[tuple[int, Chord]] = []  # Will include current_chord


def main_program(stdscr: curses.window) -> None:
    """Main program including main match-case while loop"""
    global stdscr_width
    global stdscr_height
    global current_bar
    global current_note

    stdscr_height, stdscr_width = stdscr.getmaxyx()

    # Exit if the screen size is too small
    if stdscr_height < 20 or stdscr_width < 112:
        sys.exit("Terminal size is too small. Minimum: 112 x 20")

    proj = Project()
    file: str = ""
    clipboard = []

    set_currents(proj, 0, 0, 0)
    set_up_tui(proj, stdscr)

    textbox: curses.window = set_up_textbox(proj)
    hints: curses.window = set_up_hints()
    stave_pad: curses.window = get_current_pad(proj)
    visible.append(0)
    navigate_to_note(get_current_pad(proj))

    # Draw.pop_up(stdscr)
    player = None

    textbox.refresh(0, 0, stdscr_height - 6, 0, stdscr_height - 4, stdscr_width - 2)
    hints.refresh(0, 0, stdscr_height - 3, 0, stdscr_height - 1, stdscr_width - 2)
    stave_pad.refresh(3, 0, 1, 0, 14, stdscr_width - 2)

    open("keylog.txt", "a", encoding="utf-8").write(
        "\n#####################################"
    )

    while True:
        stdscr.keypad(True)

        char: str = stdscr.getkey()

        open("keylog.txt", "a", encoding="utf-8").write("\n" + char)
        change_made: bool = True

        match char:
            case "q":
                break

            case "\x7f":
                remove_note(proj, stave_pad)

            case "KEY_UP" | "KEY_DOWN":
                next_note = vertical_navigation(char)
                if next_note is None:
                    jump_to_next_pad(proj, char)
                else:
                    current_note = next_note
                    Draw.draw_chord(stave_pad, current_chord, STAVE_HEIGHT)
                change_made = False

            case "KEY_RIGHT" | "KEY_LEFT":
                horizontal_navigation(proj, char)
                change_made = False

            case "KEY_SRIGHT":
                shift(proj, "right")
                change_made = False

            case "KEY_SLEFT":
                shift(proj, "left")
                change_made = False

            case "kDN5" | "(":
                transpose(proj, 1)

            case "kUP5" | ")":
                transpose(proj, -1)

            case "KEY_SR" | "+":
                transpose(proj, -7)

            case "KEY_SF" | "=":
                transpose(proj, 7)

            case "#" | "-" | "n" | "!" | ">":
                toggle_note_attribute(proj, char)

            case ".":
                make_dotted(proj)

            case "l":
                proj, file = load(file, proj, stdscr)
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "t" | "T":
                add_tie(proj)

            case "j":
                new_proj = transpose_entire_score(proj, stdscr)
                if new_proj is not None:
                    proj = new_proj

            case "[" | "]":
                current_bar = increment_lengths(proj, "dec" if char == "[" else "inc")
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "{" | "}":
                current_bar = proj.insert_rests(
                    current_chord, current_chord.length, 0 if char == "{" else 1
                )
                if char == "}":
                    current_chord.tie = False
                redo_all_pads(proj.score)
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "p" | "P":
                change_made = False
                if Playback.stop_audio(player):
                    player = None
                else:
                    player = Playback.play_audio(proj, current_bar)
                continue

            case "z" | "Z":
                proj = undo(proj)
                change_made = False
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "s":
                file = File.save(file, stdscr, textbox, stdscr_height)
                change_made = False

            case "S":
                file = File.save_as(file, stdscr, textbox, stdscr_height)
                change_made = False

            case "k" | "K":
                [proj, file] = create_menu(proj, stdscr, file, textbox)
                set_curses_modes(stdscr)
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

            case "x" | "X":
                clipboard = copy()
                change_made = False

            case "v":
                paste(proj, clipboard)

            case "h" | "H":
                navigate_away_from(stave_pad)
                refresh_visible_pads(proj.score, stdscr)
                proj = string_mode(proj, stdscr)

            case "0":
                clear_all(proj)

            case "o" | "O":
                Draw.pop_up(stdscr)
                change_made = False

            case "KEY_RESIZE":
                stdscr_height, stdscr_width = stdscr.getmaxyx()

                # Provided the terminal size is large enough:
                if stdscr_width >= 113 and stdscr_height >= 20:
                    Draw.draw_hints(hints, stdscr_width)
                    redo_all_pads(proj.score)
                    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

                change_made = False

            case _:
                if char.lower() in ALL_NOTES:
                    parse_note(proj, char)

                elif char.isdigit() and 0 < int(char) <= 8:
                    current_bar = change_lengths(proj, int(char))

                elif len(char) > 1:
                    open("log.txt", "a").write("\nUnknown char input: " + str(char))
                    change_made = False
                    continue

                # CMMD - Left: return to the beginning of the score
                elif ord(char) == 1 or char == "|":
                    navigate_away_from(stave_pad)
                    set_currents(proj, 0, 0, 0)
                    shift_visible(proj.score, 0)

                # CMMD - Right: move to the end of the score
                elif ord(char) == 5 or char == "\\":
                    navigate_away_from(stave_pad)
                    set_currents(proj, len(proj.score) - 1, -1, 0)
                    shift_visible(proj.score, len(pads) - 1)

                else:
                    open("log.txt", "a").write("\nUnknown char input: " + str(char))
                    change_made = False
                    continue

        highlight_selected(proj)
        navigate_to_note(get_current_pad(proj))

        if check_terminal_size(stdscr):
            continue

        # if a change was made to the score, the prev_stack should be updated
        if change_made:
            current_chords = proj.get_bar(current_bar).chords
            change_to_score(current_chords, Representation.score_to_string(proj))

        textbox.clear()
        textbox.addstr(
            1, 0, Representation.score_to_string(proj)[0 : (stdscr_width - 2) * 2]
        )
        textbox.refresh(0, 0, stdscr_height - 6, 0, stdscr_height - 4, stdscr_width - 2)

        hints.refresh(0, 0, stdscr_height - 3, 0, stdscr_height - 1, stdscr_width - 2)
        stdscr.addstr(
            0, 0, file.replace(".txt", "") if file != "" else "Untitled Project"
        )
        stdscr.refresh()

        refresh_visible_pads(proj.score, stdscr)

        stave_pad = get_current_pad(proj)


def make_dotted(proj: Project) -> None:
    """Make all selected chords dotted. Rests do not get dotted"""

    if selected:
        to_dot = selected
    else:
        to_dot = [(current_bar, current_chord)]

    total_length = 0.0
    for _bar, chord in to_dot:
        if chord.rest or chord.tie or chord.length == 0.0625:
            continue
        total_length += chord.dot()

    new_bar = proj.remove_chords(to_dot[-1][1], total_length)
    set_currents(proj, new_bar)
    proj.redo_all_ys()
    redo_all_pads(proj.score)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

    # TODO: fix score to string
    # TODO: fix string to score
    # TODO: add dotted to lilypond representation


def change_bpm(proj: Project, stdscr: curses.window) -> None:
    """Create a textbox for new bpm input"""
    stdscr.clear()

    text = File.get_input("Input the bpm", stdscr, stdscr_height)

    if text.isdigit():
        proj.bpm = min(350, max(20, int(text)))
        Draw.draw_beginning(proj, pads[0])


def load(file: str, proj: Project, stdscr: curses.window) -> tuple[Project, str]:
    """Load a project and redraw the score"""
    stdscr.clear()
    reset_selected(proj)

    for pad in pads:
        pad.clear()

    try:
        new_proj, file = File.load(file, stdscr, stdscr_height)
        if new_proj is not None:
            proj = new_proj
        del prev_stack[:]

    except FileNotFoundError as e:
        with open("log.txt", "a", encoding="utf8") as myfile:
            myfile.write("\n" + str(e))
        Draw.draw_error_panel(stdscr, str(e))
        return proj, file

    except InvalidStringFormat:
        with open("log.txt", "a", encoding="utf8") as myfile:
            myfile.write(f"\nInvalid String Format: {file}")
        return proj, file

    set_currents(proj, 0, 0, 0)
    redo_all_pads(proj.score)
    shift_visible(proj.score, 0)

    return proj, file


def check_terminal_size(stdscr) -> bool:
    """Check the terminal size, displaying 'Terminal size too small' if not large enough. Returns
    true if terminal was too small, false otherwise"""
    if stdscr_height < 20 or stdscr_width < 112:
        stdscr.clear()
        stdscr.refresh()
        too_small = curses.newpad(stdscr_height, stdscr_width)
        too_small.addstr(
            stdscr_height // 2,
            (stdscr_width // 2) - 24,
            "Terminal size too small. Minimum: 112 x 20",
        )
        too_small.refresh(0, 0, 0, 0, stdscr_height, stdscr_width)
        return True
    return False


def set_currents(
    proj: Project, _bar: int, chord: int | None = None, note: int | None = None
) -> None:
    """Set current_bar, current_chord and current_note to the given values"""
    global current_bar
    global current_chord
    global current_note

    current_bar = _bar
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
    shift_visible(proj.score, 0)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def string_mode(proj: Project, stdscr: curses.window) -> Project:
    """Switching to string mode"""

    exception_win = None
    writing_box = curses.newwin(2, stdscr_width - 3, stdscr_height - 5, 0)
    writing_box.addstr(Representation.score_to_string(proj)[0 : (stdscr_width - 4) * 2])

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
            proj.redo_bar_lengths(proj.beats)

            valid = True
        except InvalidCharException as err:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, "Invalid character\ndetected: " + str(err.ch)
            )
        except NoLengthGivenException:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, "No length given"
            )
        except MissingStringFormat as err:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, str(err.string)
            )
        except InvalidLengthFormat as err:
            exception_win = Draw.draw_exception(
                stdscr, stdscr_height - 8, str(err.string)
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


def string_mode_key_inputs(x: int) -> int:
    """Alternative integer returns for string_mode"""
    if x in (104, 113):
        raise ExitTextBoxException
    # if x == 410: terminal resizing code

    return File.input_box_key_inputs(x)


def set_curses_modes(stdscr: curses.window) -> None:
    """Set up curses"""
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_WHITE, curses.COLOR_CYAN)
    curses.init_pair(2, curses.COLOR_WHITE, -1)
    curses.init_pair(3, curses.COLOR_WHITE, curses.COLOR_MAGENTA)

    curses.curs_set(0)  # Setting the cursor to invisible
    curses.noecho()  # User input will not be printed onto the screen
    curses.cbreak()  # Each keystroke will be read without 'Enter' being pressed

    stdscr.keypad(True)


def create_menu(
    proj: Project, stdscr: curses.window, file: str, textbox: curses.window
) -> tuple[Project, str]:
    """Creating and displaying time or key signature menus. Returns the user's choice"""

    curses.nocbreak()

    key_list = [
        "C Major (Am)",
        "G Major (Em)",
        "D Major (Bm)",
        "A Major (F#m)",
        "E Major (C#m)",
        "B Major (G#m)",
        "F# Major (D#m)",
        "Db Major (Bbm)",
        "Ab Major (Fm)",
        "Eb Major (Cm)",
        "Bb Major (Gm)",
        "F Major (Dm)",
        "Cancel (q)",
    ]
    time_sig_list = ["2 / 4", "3 / 4", "4 / 4", "Cancel"]

    menu = Draw.create_menu()
    time_selection = -1
    key_selection = -1

    menu.start()
    menu.wait_for_start()

    while menu.is_running():
        match menu.selected_option:
            case 0:
                menu.pause()
                file = File.save(file, stdscr, textbox, stdscr_height)

            case 1:
                menu.pause()
                file = File.save_as(file, stdscr, textbox, stdscr_height)

            case 2:
                menu.pause()
                proj, file = load(file, proj, stdscr)

            case 3:
                menu.pause()
                time_selection = CursesMenu.get_selection(
                    time_sig_list, "Select a time signature"
                )

            case 4:
                menu.pause()
                key_selection = CursesMenu.get_selection(
                    key_list, "Select a key signature"
                )

            case 5:
                menu.pause()
                change_bpm(proj, stdscr)

            case 6:
                menu.pause()
                new_proj = transpose_entire_score(proj, stdscr)
                if new_proj is not None:
                    proj = new_proj

            case 7:
                menu.pause()
                File.export_to_lilypond(proj, file)

            case 8:
                menu.pause()
                Representation.score_to_xml_or_midi(proj, file, "musicxml")

            case 9:
                menu.pause()
                Representation.score_to_xml_or_midi(proj, file, "midi")

    new_beats = (
        None if time_selection in [-1, 3] else int(time_sig_list[time_selection][0])
    )

    if new_beats is not None:
        change_time_sig(proj, new_beats)

    new_key = None if key_selection in [-1, 12] else key_list[key_selection]
    if new_key is not None:
        change_key(proj, " ".join(new_key.split(" ")[0:2]))

    menu.resume()
    menu.exit()

    return proj, file


def transpose_entire_score(proj: Project, stdscr: curses.window) -> Project | None:
    """Get the desired steps and transpose the entire score"""

    stdscr.clear()
    text = File.get_input(
        "Input the steps to transpose the score by (-12 to 12)", stdscr, stdscr_height
    )

    try:
        text = int(text)
        s = Representation.score_to_stream(proj, "musicxml")
        s.transpose(min(max(text, -12), 12), inPlace=True)
        proj = Representation.stream_to_proj(s)
        set_currents(proj, current_bar, 0, 0)
        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

        return proj
    except ValueError:
        return None


def change_score_time_sig(proj: Project, time: int) -> list[Bar]:
    """Format the project into the given time signature"""

    proj.redo_bar_lengths(time)
    new_score = proj.score

    for _bar in new_score:
        _bar.redo_y()

        # Preserving the current_chord
        if current_chord in _bar.chords:
            set_currents(proj, new_score.index(_bar))

    return new_score


def change_time_sig(proj: Project, time: int) -> None:
    """Update the project's time signature"""
    proj.score = change_score_time_sig(proj, time)
    proj.beats = time

    redo_all_pads(proj.score)
    set_currents(proj, 0, 0, 0)
    shift_visible(proj.score, 0)

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def change_key(proj: Project, new_key: str) -> None:
    """Update the project's key signature"""
    proj.key = new_key
    Draw.draw_beginning(proj, pads[0])


def undo(proj: Project) -> Project:
    """Revert to the previous state, including current bar, chord and note"""
    reset_selected(proj)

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

    current_chord_index: int = current_chords.index(current_chord)
    chord: Chord = current_chords[current_chord_index]
    current_note_index: int = chord.notes.index(current_note)

    prev_stack.append(
        (new_string, current_bar, current_chord_index, current_note_index)
    )

    # Keeping the last 20 edits
    del prev_stack[0:-21]


def set_up_tui(proj: Project, stdscr: curses.window) -> None:
    """Set up curses, stdscr, and the stave pads"""
    set_curses_modes(stdscr)

    stdscr.clear()
    stdscr.addstr(0, 0, "Untitled Project")

    # Creating and adding the first stave pad to the screen
    stave_pad: curses.window = curses.newpad(26, 300)
    stdscr.refresh()
    pads.append(stave_pad)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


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

        while total_length > stdscr_height - 6 and len(visible) > 1:
            visible.pop(to_remove)
            total_length = sum([get_pad_height(score, i) for i in visible])


def get_pad_height(score: list[Bar], pad_index: int) -> int:
    """Calculate and return the height of the pad"""
    [top, bottom] = get_pad_min_max(score, pad_index)
    return bottom - top


def refresh_visible_pads(score: list[Bar], stdscr: curses.window) -> None:
    """Refreshing pads based on visible pads"""
    x: int = 1

    if len(visible) > len(pads):
        del visible[len(pads) :]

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
                for attribute in [chord.staccato, chord.accent, chord.tie]:
                    additional += attribute

                if not chord.rest and notes[0].pitch - additional < top:
                    top = notes[0].pitch - additional

                bottom = max(bottom, notes[-1].pitch + additional)

        if _bar.pad > pad_index:
            return [top, bottom + 1]

    return [top, bottom + 1]


def paste(proj: Project, clipboard: list[Chord]) -> None:
    """Paste the contents of the clipboard onto the current_chord"""
    if not clipboard:
        return

    idx = proj.paste_clipboard(clipboard, current_bar, current_chord)
    set_currents(proj, current_bar, idx, 0)

    proj.redo_all_ys()
    redo_all_pads(proj.score)
    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def copy() -> list[Chord]:
    """Generating a list of chords to sit in the clipboard"""
    if not selected:
        return [current_chord]

    return [sel[1] for sel in selected]


def shift(proj: Project, direction: str) -> None:
    """Select multiple chords"""

    # Determine if the direction given is the same as the current direction
    chord_list = [sel[1] for sel in selected]
    if not chord_list:
        current_dir = direction
    elif chord_list.index(current_chord) == 0:
        current_dir = "right"
    else:
        current_dir = "left"

    # If selected was empty or it's moving in the same direction
    if current_dir == direction:
        if not selected:
            selected.append((current_bar, current_chord))
        if direction == "right":
            bar_index, chord = proj.move_right(selected[-1][0], selected[-1][1])
            if bar_index is None or chord is None:
                return
            selected.append((bar_index, chord))
        else:
            bar_index, chord = proj.move_left(selected[0][0], selected[0][-1])
            if bar_index is None or chord is None:
                return
            selected.insert(0, (bar_index, chord))
        shift_visible(proj.score, proj.get_pad_index(bar_index))

        return

    # Moving in the opposite direction
    if direction == "right":
        to_revert = selected.pop(0)
    else:
        to_revert = selected.pop(-1)

    pad = pads[proj.get_pad_index(to_revert[0])]
    chord = to_revert[1]
    if chord.rest:
        navigate_away_from(pad, -1, chord.y)
    for note in chord.notes:
        navigate_away_from(pad, note.pitch, chord.y)

    idx = -1 if current_dir == "right" else 0
    bar_index = selected[idx][0]
    shift_visible(proj.score, proj.get_pad_index(bar_index))

    # If only the current chord remains, clear selected
    if len(selected) == 1:
        selected.clear()
        shift_visible(proj.score, proj.get_pad_index(current_bar))


def redo_all_pads(score: list[Bar]) -> None:
    """Iterate through the score and re-assign pads"""

    end_y = 15
    current_pad = 0

    for _bar in score:
        # If the bar doesn't start where the previous ended, shift it left/right
        _bar.pad = current_pad
        if _bar.y != end_y:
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

    # If a visible pad is outside the new range of pads
    if visible[-1] > current_pad:
        shift_visible(score, current_pad)

    del pads[current_pad + 1 :]


# If [ or ] used
def increment_lengths(proj: Project, change: str) -> int:
    """Change the length of all selected notes. Returns the index of the new current bar"""

    if not selected:
        to_change = [(current_bar, current_chord)]
    else:
        to_change = selected.copy()

    length = 0.0

    if change == "dec":
        length = 0.0
        for _bar, chord in to_change:
            if chord.tie or chord.length <= 0.0625:
                continue
            new_length = chord.half_chord()
            length += new_length

        proj.insert_rests(chord, length, 1)
        proj.redo_bar_lengths(proj.beats)

    else:
        for _bar, chord in to_change:
            length += chord.double_length()

        proj.remove_chords(to_change[-1][1], length)

    proj.redo_all_ys()
    redo_all_pads(proj.score)

    reset_selected(proj)

    return proj.find_chord_bar(current_chord)


# If integers used to change length
def change_lengths(proj: Project, inp: int) -> int:
    """Change the current chord to the length corresponding to the integer input.
    Returns the new current bar"""

    if inp == 1:
        new_length = 4.0
    elif inp == 2:
        new_length = 3.0
    else:
        new_length = pow(2, (4 - inp))

    if selected:
        to_change = selected
    else:
        to_change = [(current_bar, current_chord)]

    total_length = 0.0
    for _bar, chord in to_change:
        if chord.tie:
            continue
        total_length += new_length - chord.length
        chord.length = new_length

    last_chord = to_change[-1][1]
    next_chord = proj.move_right(to_change[-1][0], last_chord)[1]
    if next_chord is None:
        next_chord = proj.create_new_bar().chords[0]

    if total_length > 0:
        proj.remove_chords(last_chord, total_length)
    else:
        proj.insert_rests(last_chord, total_length * -1, 1)
    proj.redo_all_ys()
    redo_all_pads(proj.score)
    reset_selected(proj)

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

    return proj.find_chord_bar(current_chord)


def get_current_pad(proj: Project) -> curses.window:
    """Return the pad of the current bar"""
    return pads[proj.get_pad_index(current_bar)]


def add_tie(proj: Project) -> None:
    """Tie the current chord to the next, providing they have the same pitches"""
    if selected:
        to_tie = selected
    else:
        to_tie = [(current_bar, current_chord)]

    for [_bar, chord] in to_tie:
        [prev_bar, prev_chord] = proj.move_right(_bar, chord)
        if prev_chord is not None and not prev_chord.rest:
            if chord.identical(prev_chord):
                chord.toggle_tie()
                if prev_bar is not None:
                    Draw.draw_bars_from(proj, pads, prev_bar, STAVE_HEIGHT)


def toggle_note_attribute(proj: Project, attr: str) -> None:
    """Toggle the note attributes"""
    chords_to_toggle = {current_chord}
    notes_to_toggle = {current_note}

    if selected:
        for c in [s[1] for s in selected]:
            if not c.rest:
                notes_to_toggle.update(c.notes)
                chords_to_toggle.add(c)

    match attr:
        case "#" | "-" | "n":
            for note in notes_to_toggle:
                note.toggle_attribute(attr)
        case ">":
            for chord in chords_to_toggle:
                chord.toggle_accent()
        case "!":
            for chord in chords_to_toggle:
                chord.toggle_staccato()

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def navigate_away_from(
    pad: curses.window, x: int | None = None, y: int | None = None
) -> None:
    """Remove highlight from current note"""
    if y is None or x is None:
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


def navigate_to_note(
    pad: curses.window, x: int | None = None, y: int | None = None, colour: int = 1
) -> None:
    """Highlight the current note"""

    if x is None or y is None:
        [x, y] = get_current_coords()

    if x != -1:
        if current_chord.length >= 2:
            pad.chgat(x, y, 2, curses.color_pair(colour))
        else:
            pad.chgat(x, y, 1, curses.color_pair(colour))
    else:
        if current_chord.length < 2:
            for i in range(MIDDLE_C, MIDDLE_C + 4):
                pad.chgat(i, y, 1, curses.color_pair(colour))
        else:
            pad.chgat(MIDDLE_C, y, 2, curses.color_pair(colour))


def highlight_selected(proj: Project) -> None:
    """Highlight selected chords"""

    for bar_index, chord in selected:
        pad = pads[proj.get_pad_index(bar_index)]
        if chord.rest:
            navigate_to_note(pad, -1, chord.y, 3)
        else:
            for note in chord.notes:
                navigate_to_note(pad, note.pitch, chord.y, 3)


def reset_selected(proj: Project) -> None:
    """Clear selected and remove highlighting"""

    for bar_index, chord in selected:
        pad = pads[proj.get_pad_index(bar_index)]
        if chord.rest:
            navigate_away_from(pad, -1, chord.y)
        else:
            for note in chord.notes:
                navigate_away_from(pad, note.pitch, chord.y)
    shift_visible(proj.score, proj.get_pad_index(current_bar))
    selected.clear()


def horizontal_navigation(proj: Project, direction: str) -> None:
    """Navigate horizontally: between chords"""

    reset_selected(proj)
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


def vertical_navigation(direction: str) -> Note | None:
    """Cursor navigation vertically (within a chord)"""
    selected.clear()

    if direction == "KEY_UP":
        add = -1
    else:
        add = 1

    if current_chord and current_note:
        note = current_chord.get_other_note(current_note, add)
        if note is not None:
            return note

    return None


def jump_to_next_pad(proj: Project, direction: str) -> None:
    """Jump to the next pad"""
    if direction == "KEY_UP":
        add = -1
    else:
        add = 1

    current_pad = proj.get_pad_index(current_bar)
    new_pad = current_pad + add
    if 0 <= new_pad < len(pads):
        navigate_away_from(pads[current_pad])
        shift_visible(proj.score, new_pad)
        for idx, _bar in enumerate(proj.score):
            if _bar.pad == new_pad:
                set_currents(proj, idx, 0, add if add != 1 else 0)
                return


def transpose_selected_notes(change: int) -> None:
    """Transpose all notes in selected"""
    chord_list = [sel[1] for sel in selected]
    for chord in chord_list:
        for note in chord.notes:
            chord.transpose(change, note, STAVE_HEIGHT)

    for idx, chord in enumerate(chord_list[:-1]):
        if chord.tie and not chord.identical(chord_list[idx + 1]):
            chord.tie = False


def transpose(proj: Project, change: int) -> None:
    """Change the pitch of the current note"""

    if selected:
        transpose_selected_notes(change)
        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)
        return

    current_chord.transpose(change, current_note, STAVE_HEIGHT)

    # if current/previous note was tied, the tie should be deleted
    if proj.delete_prev_tie(current_bar, current_chord) or current_chord.tie:
        current_chord.tie = False
        Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)

    Draw.draw_chord(pads[proj.get_pad_index(current_bar)], current_chord, STAVE_HEIGHT)


def get_current_coords() -> list[int]:
    """Get the coordinates of the currently selected note"""

    y = current_chord.y
    x = current_note.pitch
    return [x, y]


def remove_chords(proj: Project) -> Note:
    """Remove all chords in selected"""
    return_note = current_note
    for bar_index, chord in selected:
        note = chord.replace_chord(-1)
        if chord == current_chord:
            return_note = note
        proj.delete_prev_tie(bar_index, chord)

    Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)
    return return_note


def remove_note(proj: Project, pad: curses.window) -> None:
    """Remove the current note from the current chord"""
    global current_note

    if selected:
        current_note = remove_chords(proj)
        return

    if not current_chord.rest:
        tied = current_chord.tie
        current_note = current_chord.remove_note(current_note)

        Draw.draw_chord(pad, current_chord, STAVE_HEIGHT)

        # If the note was tied to the previous one, it must be un-tied
        if current_chord.rest:
            if proj.delete_prev_tie(current_bar, current_chord) or tied:
                Draw.draw_entire_score(proj, pads, STAVE_HEIGHT)


def parse_note(proj: Project, note: str) -> None:
    """Add the given note to the selected chords"""
    global current_note
    note_code = ord(note)
    lowercase_note = note.lower()

    std_pitch = Representation.NOTE_DICT[lowercase_note]

    if not selected:
        to_add = [(current_bar, current_chord)]
    else:
        to_add = selected

    navigate_away_from(pads[proj.get_pad_index(current_bar)])

    for _bar, chord in to_add:
        x = proj.closest_note(std_pitch, STAVE_HEIGHT, _bar, chord)
        if x is None:
            continue

        tied = chord.tie

        if 97 <= note_code <= 103 or chord.rest:
            note_obj = chord.replace_chord(x)

        else:
            note_obj = chord.add_note(x)

        if proj.delete_prev_tie(_bar, chord) or tied:
            Draw.draw_bars_from(proj, pads, max(0, _bar - 1), STAVE_HEIGHT)

        if chord == current_chord:
            current_note = note_obj

        Draw.draw_chord(pads[proj.get_pad_index(_bar)], chord, STAVE_HEIGHT)


def main() -> None:
    """Main function"""
    wrapper(main_program)
