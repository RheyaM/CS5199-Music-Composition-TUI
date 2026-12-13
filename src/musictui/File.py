import curses
import lilypond
import subprocess
from curses.textpad import Textbox, rectangle
from .Project import Project
from .Draw import Draw
from .Representation import Representation


class File:
    """Class for handling file saving and loading"""

    STAVE_HEIGHT = 26

    @staticmethod
    def load(
        file: str, stdscr: curses.window, stdscr_height: int, pads: list[curses.window]
    ) -> tuple[Project | None, str]:
        """Loading a new score"""

        stdscr.addstr(stdscr_height - 7, 1, "Input your file name")
        stdscr.addstr(stdscr_height - 1, 1, "To cancel, leave empty")

        textinput = curses.newwin(2, 41, stdscr_height - 5, 2)
        box = Textbox(textinput)
        rectangle(stdscr, stdscr_height - 6, 1, stdscr_height - 3, 43)
        stdscr.refresh()

        box.edit(File.input_box_key_inputs)
        text = box.gather().replace("\n", "").replace(" ", "")

        if text == "":
            return None, file

        with open("Masterpieces/" + text, "r", encoding="utf-8") as myfile:
            string = myfile.read().replace("\n", "")
        myfile.close()

        proj = Representation.string_to_proj(string)
        file = text  # Will include .txt

        return proj, file

    @staticmethod
    def input_box_key_inputs(x: int) -> int:
        """Alternative integer returns for textboxes"""
        if x == 10:
            return 7
        if x == 127:
            return 263
        return x

    @staticmethod
    def save(
        file: str, stdscr: curses.window, textbox: curses.window, stdscr_height: int
    ) -> str:
        """Save the current score to the current file name"""
        if file != "":
            with open("Masterpieces/" + file, "w", encoding="utf-8") as myfile:
                myfile.write(textbox.instr(1, 0).decode("utf-8"))

            myfile.close()
            return file
        else:
            return File.save_as(file, stdscr, textbox, stdscr_height)

    @staticmethod
    def save_as(
        file: str, stdscr: curses.window, textbox: curses.window, stdscr_height: int
    ) -> str:
        """Save the score to a given file name"""

        stdscr.clear()

        stdscr.addstr(stdscr_height - 7, 1, "Input your file name")
        stdscr.addstr(stdscr_height - 1, 1, "To cancel, leave empty")

        textinput = curses.newwin(2, 41, stdscr_height - 5, 2)
        box = Textbox(textinput)
        rectangle(stdscr, stdscr_height - 6, 1, stdscr_height - 3, 43)
        stdscr.refresh()

        box.edit(File.input_box_key_inputs)
        text = box.gather().replace("\n", "").replace(" ", "")

        if text != "":
            with open("Masterpieces/" + text + ".txt", "w", encoding="utf-8") as myfile:
                myfile.write(textbox.instr(1, 0).decode("utf-8"))
            myfile.close()
            file = text + ".txt"

        stdscr.clear()
        textinput.erase()

        stdscr.refresh()

        return file

    @staticmethod
    def export_to_lilypond(file: str, string: str) -> None:
        """Calling the makeLilypond shell script to compile a pdf of the current score"""

        if file == "":
            lilypond_file = "Exports/Untitled.ly"
        else:
            lilypond_file = "Exports/" + file.replace(".txt", "") + ".ly"

        with open(lilypond_file, "w", encoding="utf-8") as myfile:
            myfile.write(string)

        subprocess.call(
            [lilypond.executable(), "-o", "Exports/", "--loglevel=NONE", lilypond_file]
        )
