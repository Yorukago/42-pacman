from pathlib import Path
import sys
from pydantic import ValidationError
from src.game import Game
from src.config import Highscores
from src.parser import parse_args, parser
from src.messages import error, warning
from src.renderer.renderer import Renderer, load_sprites
from src.renderer.menu import Menu
from src.renderer.highscores import HighscoresMenu
from src.renderer.instructions import Instructions


def main() -> int:
    p = parse_args()
    config = parser(p.config[0])
    # Every sprite file must load before any window opens (see sprites.py)
    if not load_sprites():
        error("can't start without every sprite, see the errors above")
        return 1
    scores_path = Path(config.highscore_filename)
    highscores = load_highscores(scores_path)
    game = Game(config, highscores, free_turns=p.free_turns, fps=p.fps)

    # Every screen is the size of the first level's window
    level = game.levels[0]
    while True:
        choice = Menu(Renderer(level), highscores).run()
        if choice == "START GAME":
            if game.run():
                break                  # the game window was closed: quit
            # A new Game for the next one: score, lives, levels from zero
            game = Game(config, highscores, free_turns=p.free_turns,
                        fps=p.fps)
            level = game.levels[0]
        elif choice == "VIEW HIGHSCORES":
            HighscoresMenu(Renderer(level), highscores).run()
        elif choice == "INSTRUCTIONS":
            Instructions(Renderer(level)).run()
        else:                          # QUIT, ESC or the window closed
            break
    return 0 if save_highscores(scores_path, highscores) else 1


def load_highscores(path: Path) -> Highscores:
    """The saved highscores, or none if the file is missing or broken.

    A broken file never stops the game: it is reported, and replaced by
    the scores of this run when the game quits.
    """
    if not path.is_file():
        return Highscores()
    try:
        return Highscores.model_validate_json(path.read_text())
    except (OSError, UnicodeDecodeError) as e:
        error(f"cannot read {path} ({e}), starting with no highscores")
    except ValidationError as e:
        error(f"{path} is not a valid highscores file "
              f"({e.errors()[0]['msg']}), starting with no highscores")
    return Highscores()


def save_highscores(path: Path, highscores: Highscores) -> bool:
    """Write the highscores to path. Returns False if it failed."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # model_dump_json: UUIDs as text, in the format load_highscores
        # reads back
        path.write_text(highscores.model_dump_json(indent=2) + "\n",
                        encoding="utf-8")
    except OSError as e:
        error(f"cannot write {path}: {e.strerror}")
        return False
    return True


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        warning("Interrupted, aborting...")
        exit(1)
