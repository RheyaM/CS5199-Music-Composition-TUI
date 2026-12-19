"""Module for creating .wav files"""

from pygame import mixer
from music21 import midi
from .Representation import Representation
from .Objects.Project import Project


class Playback:
    """Class for creating and playing .midi files"""

    @staticmethod
    def play_audio(proj: Project, current_bar: int) -> None:
        """Generate a .midi file from the given project"""

        s = Representation.score_to_stream(proj, "midi", current_bar)
        player = midi.realtime.StreamPlayer(s)
        player.play(blocked=False)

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
