"""importei isto do teu branch"""

from pydantic import BaseModel, Field, field_validator, ValidationError


class Level(BaseModel):
    width: int = Field(ge=1)
    height: int = Field(ge=1)


# Used when the config has no (valid) levels: 10 levels, growing mazes
DEFAULT_LEVELS = [Level(width=size, height=size) for size in range(10, 20)]


class Config(BaseModel):
    highscore_filename: str = Field(default="data/scores.json")
    levels: list[Level] = Field(default=DEFAULT_LEVELS)
    lives: int = Field(default=3, ge=1)
    points_per_pacgum: int = Field(default=10, ge=0)
    points_per_super_pacgum: int = Field(default=50, ge=0)
    points_per_ghost: int = Field(default=200, ge=0)
    seed: int = Field(default=4242, ge=0)
    level_max_time: int = Field(default=90, ge=1)
