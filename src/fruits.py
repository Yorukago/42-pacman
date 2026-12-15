from src.ghost.ghost import Ghost
from src.renderer.loader import LevelData
from src.renderer.sprites import FRUIT_POINTS
from random import Random

# Average seconds between one fruit leaving and the next one appearing.
# Each frame the chance is dt / FRUIT_WAIT, so it doesn't depend on the FPS:
# at 60 FPS that is 1/900 per frame, at 30 FPS 1/450, both ~1 fruit per 15 s.
FRUIT_WAIT = 15.0
# Seconds a fruit stays on the maze: random, between these two
FRUIT_STAY = (9.0, 11.0)
# Fruits spawn at least this many steps (walking, not through walls) away
# from Pac-Man, so one doesn't pop up right in front of him.
FRUIT_MIN_STEPS = 6


class Fruit:
    """The bonus fruit of a level: when and where it shows."""

    def __init__(self, rng: Random, level_data: LevelData) -> None:
        """Start with no fruit on the maze."""
        self.rng: Random = rng
        self.on_maze: bool = False
        self.coords: tuple[int, int] = (-1, -1)
        self.time: float = 0.0
        self.points: int = 0
        self.count: int = 0
        self.level_data: LevelData = level_data

    def spawn(self, tiles: list[tuple[int, int]]) -> None:
        """Put the next fruit on one of the tiles."""
        i = min(self.count, len(FRUIT_POINTS) - 1)
        self.sprite = f"fruit_{i + 1}"
        self.points = FRUIT_POINTS[i]
        self.count += 1
        self.coords = self.rng.choice(tiles)
        self.time = self.rng.uniform(*FRUIT_STAY)
        self.on_maze = True

    def far_tiles(self, player_pos: tuple[int, int]
                  ) -> list[tuple[int, int]]:
        """The tiles at least FRUIT_MIN_STEPS steps away from Pac-Man.

        Only tiles he can walk to count (never the "42"). In a maze too
        small to have any, the farthest tiles are used instead.
        """
        steps = Ghost.walk_distances(self.level_data, player_pos)
        far = [tile for tile, n in steps.items() if n >= FRUIT_MIN_STEPS]
        if not far:
            most = max(steps.values())
            far = [tile for tile, n in steps.items() if n == most]
        return far

    def update(self, dt: float, player_pos: tuple[int, int]) -> None:
        """Make the fruit appear or disappear over time."""
        if self.on_maze is False:
            # After the last fruit (5000) no more spawn this level
            if self.points == FRUIT_POINTS[-1]:
                return
            if self.rng.random() < dt / FRUIT_WAIT:
                self.spawn(self.far_tiles(player_pos))
        else:
            if self.time <= dt:
                self.coords = (-1, -1)
                self.time = 0.0
                self.on_maze = False
            else:
                self.time -= dt
