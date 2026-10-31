from pydantic import BaseModel, Field, field_validator, ValidationError


class Level(BaseModel):
    width: int = Field(g=1)
    height: int = Field(g=1)


class Config(BaseModel):
    highscore_filename: str = Field(default="/data/scores.json")
    levels: list[Level] | None = Field(default=None)
    lives: int = Field(default=3, ge=1)
    points_per_pacgum: int = Field(default=10, g=0),
    points_per_super_pacgum: int = Field(default=50, g=0),
    points_per_ghost: int = Field(default=200, g=0),
    seed: int = Field(default=4242, ge=0),
    level_max_time: int = Field(default=90, g=0)
