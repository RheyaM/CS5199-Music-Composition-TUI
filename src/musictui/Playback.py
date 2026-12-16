"""Module for creating .wav files"""

import music
import pygame
import os
from pygame import mixer
from .Objects.Bar import Bar
from .Objects.Chord import Chord
from .Objects.Project import Project


class Playback:
    """Class for creating and playing .wav files"""

    COORDS_TO_PITCH = {0: 0, 1: -2, 2: -4, 3: -5, 4: -7, 5: -9, 6: -10}

    KEYS: dict[str, list[int]] = {
        "C Major": [],
        "G Major": [6],
        "D Major": [6, 2],
        "A Major": [6, 2, 5],
        "E Major": [6, 2, 5, 1],
        "B Major": [6, 2, 5, 1, 4],
        "F# Major": [6, 2, 5, 1, 4, 0],
        "Db Major": [3, 0, 4, 1, 5],
        "Ab Major": [3, 0, 4, 1],
        "Eb Major": [3, 0, 4],
        "Bb Major": [3, 0],
        "F Major": [3],
    }

    @staticmethod
    def create_audio(proj: Project, current_bar: int, file: str) -> None:
        """Generate a .wav file from the given score and key"""
        if not os.path.exists("Exports"):
            os.makedirs("Exports")
        all_chords = Playback.score_to_playback(proj.bpm, proj.score, proj.key)

        melody = music.horizontal_stack(
            *[music.adsr(sonic_vector=n) for n in all_chords]
        )

        to_write = "Untitled" if file == "" else file.replace(".txt", "")
        music.write_wav_mono(melody, "Exports/" + to_write + ".wav")

        if current_bar != 0:
            sub_chords = Playback.score_to_playback(
                proj.bpm, proj.score[current_bar::], proj.key
            )
            melody = music.horizontal_stack(
                *[music.adsr(sonic_vector=n) for n in sub_chords]
            )

            music.write_wav_mono(
                melody, "Exports/" + to_write + f"_Bar{current_bar + 1}.wav"
            )
            to_write = to_write + f"_Bar{current_bar + 1}"

        Playback.play_audio("Exports/" + to_write + ".wav")

    @staticmethod
    def play_audio(file: str) -> None:
        """Play the .wav file given"""
        pygame.init()
        mixer.init()

        mixer.music.load(file)
        mixer.music.play()

    @staticmethod
    def stop_audio() -> None:
        """Pause the currently playing .wav file"""
        if mixer.get_init():
            mixer.music.stop()

    @staticmethod
    def check_audio() -> bool:
        """Return true if the audio is currently playing"""

        if mixer.get_init():
            if mixer.music.get_busy():
                return True
        return False

    @staticmethod
    def score_to_playback(bpm: int, score: list[Bar], key: str) -> list[object]:
        """Generate sonic vectors for each chord in the score"""

        chord_list = []
        for _bar in score:
            chord_list.extend(_bar.chords)

        chords: list[object] = []

        index = 0
        length: float = 0
        while index < len(chord_list):
            chord = chord_list[index]

            length += chord.length / (bpm / 60)

            # If the current chord is a tie, add its length to the next chord
            if chord.tie:
                index += 1
                continue

            if chord.staccato:
                length = 0.1
            xvalues = Playback.chord_to_pitches(chord, key)

            if xvalues is None:
                chords.append(music.silence(length))

            else:
                freqs = music.pitch_to_freq(start_freq=440, semitones=tuple(xvalues))
                chord_to_add = music.note(freqs[0], length)
                if len(freqs) > 1:
                    for f in freqs[1::]:
                        chord_to_add = music.mix(chord_to_add, music.note(f, length))

                if chord.accent:
                    chord_to_add *= 3

                chords.append(chord_to_add)

                if chord.staccato:
                    chords.append(music.silence((chord.length / (bpm / 60)) - 0.1))

            length = 0
            index += 1

        return chords

    @staticmethod
    def chord_to_pitches(chord: Chord, key: str) -> list[int] | None:
        """Standardise all notes to linear scale including flats and sharps"""

        xvalues = []
        for note in chord.notes:
            if note.pitch == -1:
                return None

            pitch = note.pitch - 11

            to_multiply = pitch // 7
            standardised = pitch - (to_multiply * 7)
            dict_pitch = Playback.COORDS_TO_PITCH[standardised]

            dict_pitch -= 12 * to_multiply
            standardised = note.pitch - (7 * (note.pitch // 7))

            if note.sharp():
                dict_pitch += 1

            elif note.flat():
                dict_pitch -= 1

            elif standardised in Playback.KEYS[key] and not note.natural():
                if key[1] == "b" or key == "F Major":
                    dict_pitch -= 1
                else:
                    dict_pitch += 1

            xvalues.append(dict_pitch)

        return xvalues
