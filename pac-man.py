from src.game import Game
import sys
from src.parser import parse_args, parser
from src.messages import error, warning
from src.renderer.renderer import load_sprites


def main() -> int:
    p = parse_args()
    config = parser(p.config[0])
    # Every sprite file must load before any window opens (see sprites.py)
    if not load_sprites():
        error("can't start without every sprite, see the errors above")
        return 1

    game = Game(config)
    game.run()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        warning("Interrupted, aborting...")
        exit(1)
