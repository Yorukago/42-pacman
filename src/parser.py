"""importei isto do teu branch tbm"""

from argparse import ArgumentParser, Namespace
from pathlib import Path
from src.config import Config, ValidationError


def parse_args() -> Namespace:
    p = ArgumentParser(
        prog="Pacman",
        description=""
    )
    p.add_argument(
        "config",
        type=Path,
        nargs=1,
        default="/data/config.json",
        help="path to the config.json file that contains the configs"
    )
    return p.parse_args()


def remove_comments(json: str) -> str:
    lines = json.split("\n")
    res = []
    for line in lines:
        if line.strip().startswith(("#", "//")):
            continue
        res.append(line + "\n")
    return "".join(l for l in res)


def parser(path: Path) -> Config:
    try:
        return Config.model_validate_json(remove_comments(path.read_text()))
    except ValidationError as e:
        print(f"\033[43mError: {e.errors()[0]['loc']}, "
              "falling back to defaults\033[0m")
        return Config()
    except (OSError, UnicodeDecodeError) as e:
        print(f"\033[43mError: cannot read {path} ({e}), "
              "falling back to defaults\033[0m")
        return Config()