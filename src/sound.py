"""Sound effects: each one plays with paplay, in its own thread.

play_sound("name") plays assets/sounds/name.wav and returns at once; the
game never waits for a sound. It returns a Sound, whose `done` tells when
it has finished (the level start waits on it, see Game).

No paplay, or no file for a sound: a warning (once), then no sound, and the
game goes on normally. Such a Sound is done right away.

Sounds used (put the files in assets/sounds/):
    level_start.wav   jingle at the start of a level, nothing moves meanwhile
    pacman_wa.wav     Pac-Man moving one tile, in turn with pacman_ka
    pacman_ka.wav     (each shorter than a step: 0.2 s)
    eat_ghost.wav     a frightened ghost is eaten
    eat_fruit.wav     a fruit is eaten
    death.wav         the death animation
    cheat.wav         cheat mode turned on, or a cheat used
    ghost_walk.wav        ghosts chasing (looped)
    ghost_scatter.wav     ghosts going to their corners (looped)
    ghost_frightened.wav  ghosts frightened (looped)
"""
import atexit
import shutil
import subprocess
import threading

from src.config import BUNDLE_DIR
from src.messages import warning

# Like the sprites: next to the code, or unpacked from the executable
SOUND_DIR = BUNDLE_DIR / "assets/sounds"
# paplay reads .wav, .ogg and .flac, NOT .mp3
SOUND_EXT = ".wav"

_paplay: str | None = shutil.which("paplay")
_warned: set[str] = set()          # what was already reported, once each
_lock = threading.Lock()           # guards _playing (threads remove from it)
_playing: dict[str, list[subprocess.Popen[bytes]]] = {}


class Sound:
    """One sound being played (or not: missing file, no paplay)."""

    def __init__(self, thread: threading.Thread | None = None) -> None:
        self.thread = thread

    @property
    def done(self) -> bool:
        return self.thread is None or not self.thread.is_alive()


def _warn_once(key: str, message: str) -> None:
    if key not in _warned:
        _warned.add(key)
        warning(message)


def _wait(name: str, process: subprocess.Popen[bytes]) -> None:
    """Thread body: wait for paplay to end, then forget it."""
    process.wait()
    with _lock:
        _playing[name].remove(process)


def is_playing(name: str) -> bool:
    with _lock:
        return bool(_playing.get(name))


def play_sound(name: str, *, overlap: bool = True) -> Sound:
    """Play assets/sounds/<name>.wav in the background.

    overlap=False: do nothing if this same sound is still playing (for
    sounds repeated very often, like Pac-Man's steps).
    """
    if _paplay is None:
        _warn_once("paplay", "paplay not found, playing without sound")
        return Sound()
    path = SOUND_DIR / f"{name}{SOUND_EXT}"
    if not path.is_file():
        _warn_once(name, f"sound {path} not found, not played")
        return Sound()
    if not overlap and is_playing(name):
        return Sound()
    # paplay starts here (starting it is quick), so is_playing sees it at
    # once; the thread only waits for it to end, so the game never does.
    try:
        process = subprocess.Popen([_paplay, str(path)],
                                   stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
    except OSError as e:
        _warn_once("paplay", f"cannot run paplay ({e.strerror}), no sound")
        return Sound()
    with _lock:
        _playing.setdefault(name, []).append(process)
    # daemon: a sound still playing never keeps the program open
    thread = threading.Thread(target=_wait, args=(name, process),
                              daemon=True)
    thread.start()
    return Sound(thread)


def stop_sound(name: str | None = None) -> None:
    """Stop one sound (every copy of it), or every sound if name is None."""
    with _lock:
        processes = [p for key, group in _playing.items()
                     if name is None or key == name for p in group]
    for process in processes:
        process.terminate()


# Quitting the game also stops the sounds (paplay would play on otherwise)
atexit.register(stop_sound)


if __name__ == "__main__":
    import time
    import sys
    sound = play_sound(sys.argv[1] if len(sys.argv) > 1 else "level_start")
    while not sound.done:
        time.sleep(0.1)
    print("sound done")
