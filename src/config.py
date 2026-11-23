"""importei isto do teu branch"""

from pydantic import BaseModel, Field, model_validator

from src.messages import warning

# Smallest maze the generator can fit the "42" pattern in (it is 7x5 cells
# and needs twice that much room). Smaller levels are played without it.
FT_MIN_WIDTH, FT_MIN_HEIGHT = 14, 10


class Level(BaseModel):
    width: int = Field(ge=1)
    height: int = Field(ge=1)


# Used when the config has no (valid) levels: 10 levels, growing mazes
DEFAULT_LEVELS = [Level(width=size, height=size) for size in range(10, 20)]


class Config(BaseModel):
    highscore_filename: str = Field(default="data/scores.json")
    # min_length=1: an empty list (or one where every level was invalid)
    # falls back to the default levels instead of a game with no levels.
    levels: list[Level] = Field(default=DEFAULT_LEVELS, min_length=1)
    lives: int = Field(default=3, ge=1)
    points_per_pacgum: int = Field(default=10, ge=0)
    points_per_super_pacgum: int = Field(default=50, ge=0)
    points_per_ghost: int = Field(default=200, ge=0)
    seed: int = Field(default=4242, ge=1)
    level_max_time: float = Field(default=90.0, ge=1.0)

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
