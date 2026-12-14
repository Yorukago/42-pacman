"""Models of the config file and of the highscores file."""

from pydantic import BaseModel, Field, model_validator
from pathlib import Path
from typing import Annotated
import sys
from uuid import UUID, uuid4
from src.messages import warning

# Where assets/ and data/ live: next to the code, or unpacked from the
# executable built by `make dist`
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", "."))

# Smallest maze the generator can fit the "42" pattern in (it is 7x5 cells
# and needs twice that much room). Smaller levels are played without it.
FT_MIN_WIDTH, FT_MIN_HEIGHT = 14, 10


MAX_HIGHSCORES = 10   # only the best ones are kept


class Highscores(BaseModel):
    """The best scores, best first: (id, (name, score)) each.

    Saved as {"highscores": [["<uuid>", ["NAME", 1234]], ...]}.
    """
    highscores: list[tuple[UUID, tuple[str, Annotated[int, Field(ge=0)]]]] = []

    def get_uuid(self) -> UUID:
        """A new id, not used by any score yet."""
        used = {uuid for uuid, _ in self.highscores}
        uuid = uuid4()
        while uuid in used:
            uuid = uuid4()
        return uuid

    def add_score(self, name: str, score: int) -> None:
        """Add a score, then keep only the MAX_HIGHSCORES best.

        A new score lower than all of them is added and dropped again.
        """
        self.highscores.append((self.get_uuid(), (name, score)))
        self.highscores.sort(key=lambda entry: entry[1][1], reverse=True)
        del self.highscores[MAX_HIGHSCORES:]


class Level(BaseModel):
    """The maze size of one level."""

    width: int = Field(ge=2)
    height: int = Field(ge=2)


# Used when the config has no (valid) levels: 10 levels, growing mazes
DEFAULT_LEVELS = [Level(width=size, height=size) for size in range(10, 20)]


class Config(BaseModel):
    """The game's settings, with a default for each."""

    highscore_filename: str = Field(default="data/scores.json")
    # min_length=1: an empty list (or one where every level was invalid)
    # falls back to the default levels instead of a game with no levels.
    levels: list[Level] = Field(default=DEFAULT_LEVELS, min_length=1)
    lives: int = Field(default=3, ge=1)
    seed: int = Field(default=4242, ge=1)
    level_max_time: float = Field(default=90.0, ge=1.0)
    points_per_pacgum: int = Field(default=10, ge=0)
    points_per_super_pacgum: int = Field(default=50, ge=0)
    points_per_ghost: int = Field(default=200, ge=0)

    @model_validator(mode="after")
    def warn_small_levels(self) -> "Config":
        """One clear line per level too small for the "42" (still played)."""
        for number, level in enumerate(self.levels, 1):
            if level.width < FT_MIN_WIDTH or level.height < FT_MIN_HEIGHT:
                warning(f"level {number} ({level.width}x{level.height}) is "
                        f"too small for the '42' (needs at least "
                        f"{FT_MIN_WIDTH}x{FT_MIN_HEIGHT}), it will have no "
                        "'42'")
        return self
