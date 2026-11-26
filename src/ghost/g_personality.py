from random import Random
from src.renderer.loader import Direction, LevelData, NORTH, EAST, WEST, SOUTH
from src.ghost.ghost import Ghost, FRIGHTENED, EATEN, SCATTER

class Blinky(Ghost):
    """
    Follows Pac-Man directly during Chase mode,
    and heads to the upper-right corner during Scatter mode.
    He also has an "angry" mode that is triggered
    when there are a certain number of dots left in the maze.
    """
    def __init__(self, level_data: LevelData, corner: tuple[int, int], tick: float, rng: Random) -> None:
        super().__init__(level_data, corner, tick, rng)
        self.angry: bool = False

    def choose(self, dirs: tuple[Direction, ...], player_pos: tuple[int, int]) -> Direction:
        if self.mode == FRIGHTENED:

        elif self.mode == EATEN:

        elif self.angry is True and (self.mode == CHASE or self.mode == SCATTER):

        elif self.angry is False and self.mode == CHASE:

        elif self.angry is False and self.mode == SCATTER:


        return dir

class Pinky(Ghost):
    def choose(self, dirs: tuple[Direction, ...], player_pos: tuple[int, int]) -> Direction:
        pass

class Inky(Ghost):
    def choose(self, dirs: tuple[Direction, ...], player_pos: tuple[int, int]) -> Direction:
        pass

class Clyde(Ghost):
    def choose(self, dirs: tuple[Direction, ...], player_pos: tuple[int, int]) -> Direction:
        pass
