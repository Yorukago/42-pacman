import json
import sys
from argparse import ArgumentParser, Namespace
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from src.config import BUNDLE_DIR, Config
from src.messages import error


def parse_args() -> Namespace:
    """Read the command line arguments."""
    p = ArgumentParser(
        prog="Pacman",
        description=""
    )
    p.add_argument(
        "config",
        type=Path,
        # Only the built executable can run without it
        nargs="?" if hasattr(sys, "_MEIPASS") else None,
        default=BUNDLE_DIR / "data/config.json",
        help="path to the config.json file that contains the configs"
    )
    p.add_argument(
        "--free-turns",
        action="store_true",
        help="let Pac-Man turn back at any time, not only in dead ends "
             "(easier for testing)"
    )
    p.add_argument(
        "--fps",
        action="store_true",
        help="print the frame rate in the terminal once a second while "
             "playing"
    )
    return p.parse_args()


def remove_comments(json: str) -> str:
    """Blank out comment lines (# or //).

    They are replaced by empty lines instead of removed, so the line numbers
    in JSON error messages still match the real file.
    """
    lines = json.split("\n")
    res = []
    for line in lines:
        if line.strip().startswith(("#", "//")):
            res.append("")
        else:
            res.append(line)
    return "\n".join(res)


def _drop_invalid(data: dict[str, Any], problems: list[Any]) -> bool:
    """Remove every invalid value from data, with one message each.

    A bad key is removed, so Config uses its default for it. A bad level is
    removed from the list, so the other levels are still played.
    Returns False if nothing could be removed (to avoid looping forever).
    """
    bad_levels: set[int] = set()
    removed = False
    for problem in problems:
        location, message = problem["loc"], problem["msg"]
        key = location[0] if location else None
        if (key == "levels" and len(location) >= 2
                and isinstance(location[1], int)):
            # A problem inside one level, e.g. ("levels", 2, "width")
            index = location[1]
            field = ".".join(str(part) for part in location[2:]) or "level"
            error(f"level {index + 1}, {field}: {message} "
                  f"(got {problem['input']!r}), this level is skipped")
            bad_levels.add(index)
        elif key in data:
            default = Config.model_fields[str(key)].default
            shown = "the default levels" if key == "levels" else repr(default)
            error(f"{key}: {message} (got {problem['input']!r}), "
                  f"using {shown}")
            del data[str(key)]
            removed = True
    if bad_levels and isinstance(data.get("levels"), list):
        data["levels"] = [level for index, level in enumerate(data["levels"])
                          if index not in bad_levels]
        removed = True
    return removed


def parser(path: Path) -> Config:
    """Read the config file. Bad values fall back to their default."""
    try:
        text = path.read_text()
    except (OSError, UnicodeDecodeError) as e:
        error(f"cannot read {path} ({e}), using all the defaults")
        return Config()
    try:
        data = json.loads(remove_comments(text))
    except json.JSONDecodeError as e:
        error(f"{path} is not valid JSON ({e.msg} at line {e.lineno}, "
              f"column {e.colno}), using all the defaults")
        return Config()
    if not isinstance(data, dict):
        error(f"{path} must contain a JSON object {{...}}, "
              "using all the defaults")
        return Config()
    # Validate, remove whatever is invalid, and try again until it passes.
    # Unknown keys are ignored by pydantic, as the subject asks.
    while True:
        try:
            return Config.model_validate(data)
        except ValidationError as e:
            if not _drop_invalid(data, e.errors()):
                error("the config could not be fixed, using all the defaults")
                return Config()
