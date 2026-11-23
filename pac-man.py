from src.game import Game
import sys
from src.parser import parse_args, parser
from src.messages import warning


def main() -> int:
    p = parse_args()
    config = parser(p.config[0])

    game = Game(config)
    game.run()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        warning("Interrupted, aborting...")
        exit(1)
