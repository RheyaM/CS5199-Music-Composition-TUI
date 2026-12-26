"""Module for creating .wav files"""

import os

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
from music21 import midi

from .Representation import Representation
from .Objects.Project import Project


class Playback:
    """Class for creating and playing .midi files"""

    @staticmethod
    def play_audio(proj: Project, current_bar: int) -> midi.realtime.StreamPlayer:
        """Generate a .midi file from the given project"""

        s = Representation.score_to_stream(proj, "midi", current_bar)
        player = midi.realtime.StreamPlayer(s)
        player.play(blocked=False)

        return player

    @staticmethod
    def stop_audio(player: midi.realtime.StreamPlayer | None) -> bool:
        """Pause the currently playing .midi file"""

        if player is None or not player.pygame.mixer.music.get_busy():
            return False

        player.stop()
        return True
