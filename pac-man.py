import sys
from src.parser.parser import parse_args, parser


def main() -> int:
    p = parse_args()
    config = parser(p.config[0])
    print(f"{config.highscore_filename}\n"
          f"{[(level.width, level.height) for level in config.levels]}\n"
          f"{config.lives}\n"
          f"{config.points_per_pacgum}\n"
          f"{config.points_per_super_pacgum}\n"
          f"{config.points_per_ghost}\n"
          f"{config.seed}\n"
          f"{config.level_max_time}\n")
 

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\033[43mInterrupted, aborting...\033[0m")
        exit(1)