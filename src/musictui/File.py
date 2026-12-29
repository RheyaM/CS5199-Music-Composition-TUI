import os
import curses
import subprocess
from curses.textpad import Textbox, rectangle
from pathlib import Path
import lilypond
from .Objects.Project import Project
from .Representation import Representation


class File:
    """Class for handling file saving and loading"""

    STAVE_HEIGHT = 26

    @staticmethod
    def load(
        file: str, stdscr: curses.window, stdscr_height: int
    ) -> tuple[Project | None, str]:
        """Loading a new score"""

        text = File.get_input("Input your file name", stdscr, stdscr_height)

        proj = None

        if text == "":
            return proj, file

        path = File.find_file(text)

        if path.suffix == ".txt":
            with open(path, "r", encoding="utf-8") as myfile:
                string = myfile.read().replace("\n", "")
            myfile.close()

            proj = Representation.string_to_proj(string)

        elif path.suffix == ".mxl":
            proj = Representation.xml_to_proj(str(path))

        file = text

        return proj, file

    @staticmethod
    def find_file(file_path: str) -> Path:
        """Search for the given file path in Masterpieces and Exports. Returns a valid Path"""
        attempts = [
            file_path,
            "../Masterpieces/" + file_path,
            "../Masterpieces/" + file_path + ".txt",
            "Masterpieces/" + file_path,
            "Masterpieces/" + file_path + ".txt",
            file_path + ".txt",
            file_path + ".mxl",
            "Exports/" + file_path + ".mxl",
            "Exports/" + file_path,
            "../Exports/" + file_path + ".mxl",
            "../Exports/" + file_path,
        ]

        for attempt in attempts:
            a = Path(attempt)
            if a.exists():
                return a

        raise FileNotFoundError(file_path)

    @staticmethod
    def create_textbox(stdscr_height: int, stdscr: curses.window) -> str:
        """Create a Curses Textbox at the bottom of the terminal screen, return the input"""
        textinput = curses.newwin(2, 41, stdscr_height - 5, 2)
        box = Textbox(textinput)
        rectangle(stdscr, stdscr_height - 6, 1, stdscr_height - 3, 43)
        stdscr.refresh()

        box.edit(File.input_box_key_inputs)
        text = box.gather().replace("\n", "").replace(" ", "")

        stdscr.clear()
        stdscr.refresh()

        return text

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
        """Save the score to the current file name. Calls saveas() if there is no file name"""
        if not os.path.exists("Masterpieces"):
            os.makedirs("Masterpieces")
        if file != "":
            with open("Masterpieces/" + file, "w", encoding="utf-8") as myfile:
                myfile.write(textbox.instr(1, 0).decode("utf-8").rstrip())

            myfile.close()
            return file

        return File.save_as(file, stdscr, textbox, stdscr_height)

    @staticmethod
    def save_as(
        file: str, stdscr: curses.window, textbox: curses.window, stdscr_height: int
    ) -> str:
        """Save the score to a given file name"""

        stdscr.clear()

        text = File.get_input("Input your file name", stdscr, stdscr_height)
        if not os.path.exists("Masterpieces"):
            os.makedirs("Masterpieces")

        if text != "":
            with open("Masterpieces/" + text + ".txt", "w", encoding="utf-8") as myfile:
                myfile.write(textbox.instr(1, 0).decode("utf-8").rstrip())
            myfile.close()
            file = text + ".txt"

        stdscr.clear()
        stdscr.refresh()

        return file

    @staticmethod
    def get_input(input_msg: str, stdscr: curses.window, stdscr_height: int) -> str:
        """Create a textbox for user input"""
        stdscr.addstr(stdscr_height - 7, 1, input_msg)
        stdscr.addstr(stdscr_height - 1, 1, "To cancel, leave empty")

        text = File.create_textbox(stdscr_height, stdscr)
        return text

    @staticmethod
    def export_to_lilypond(proj: Project, file: str) -> None:
        """Create a .ly file and PDF using the lilypond library"""

        if not os.path.exists("Exports"):
            os.makedirs("Exports")

        if file == "":
            lilypond_file = "Exports/Untitled.ly"
        else:
            lilypond_file = "Exports/" + file.replace(".txt", "") + ".ly"

        ly_text = Representation.score_to_lilypond(proj)
        with open(lilypond_file, "w", encoding="utf-8") as myfile:
            myfile.write(ly_text)

        subprocess.call(
            [lilypond.executable(), "-o", "Exports/", "--loglevel=NONE", lilypond_file]
        )
