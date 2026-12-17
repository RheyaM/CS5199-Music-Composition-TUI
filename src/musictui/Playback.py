"""Module for creating .wav files"""

import music
import pygame
import os
from pygame import mixer
from .Representation import Representation
from .Objects.Bar import Bar
from .Objects.Chord import Chord
from .Objects.Project import Project


class Playback:
    """Class for creating and playing .midi files"""

    @staticmethod
    def create_audio(proj: Project, file: str, current_bar: int) -> None:
        """Generate a .midi file from the given project"""
        if not os.path.exists("Exports"):
            os.makedirs("Exports")

        if current_bar > 0:
            file_path = Representation.score_to_xml_or_midi(
                proj, file, "midi", current_bar
            )
        else:
            file_path = Representation.score_to_xml_or_midi(proj, file, "midi", 0)

        Playback.play_audio(file_path)

    @staticmethod
    def play_audio(file: str) -> None:
        """Play the .midi file given"""
        pygame.init()
        mixer.init()

        mixer.music.load(file)
        mixer.music.play()

    @staticmethod
    def stop_audio() -> None:
        """Pause the currently playing .midi file"""
        if mixer.get_init():
            mixer.music.stop()

    @staticmethod
    def check_audio() -> bool:
        """Return true if the audio is currently playing"""

        if mixer.get_init():
            if mixer.music.get_busy():
                return True
        return False
