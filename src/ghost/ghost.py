from random import Random
from abc import ABC, abstractmethod
from typing import TypeAlias
from src.renderer.loader import LevelData
from src.renderer.loader import NORTH, SOUTH, EAST, WEST, Direction

CHASE, SCATTER, FRIGHTENED, EATEN = 0, 1, 2, 3
# How long each phase lasts, in seconds, starting with CHASE:
# CHASE 7, SCATTER 2, CHASE 7, SCATTER 2, CHASE 5, SCATTER 2, then CHASE
# forever.
CYCLES = [7.0, 2.0, 7.0, 2.0, 5.0, 2.0]

MODE: TypeAlias = int


class ModeCycle:
    """
    The CHASE/SCATTER cycle, shared by every ghost of a level.

    Game owns ONE of these per level and calls update(dt) every frame, then
    passes .mode to each ghost. One timer means the ghosts can never get out
    of sync, and pausing it (e.g. while ghosts are frightened) is one place.
    """

    def __init__(self) -> None:
        self.mode: MODE = CHASE
        self.phase: int = 0        # index in CYCLES of the current phase
        self.elapsed: float = 0.0  # seconds spent in the current phase

    def update(self, dt: float) -> None:
        if self.phase >= len(CYCLES):
            return                 # every phase is over: CHASE forever
        self.elapsed += dt
        if self.elapsed > CYCLES[self.phase]:
            # Even phases are CHASE, so when one ends it's time to SCATTER.
            self.mode = SCATTER if self.phase % 2 == 0 else CHASE
            self.elapsed -= CYCLES[self.phase]
            self.phase += 1


class Ghost(ABC):
    def __init__(self, level_data: LevelData, corner: tuple[int, int], tick: float, rng: Random) -> None:
        self.rng: Random = rng
        self.corner: tuple[int, int] = corner
        self.coords: tuple[int, int] = corner
        self.timer: float = 0.0
        self.tick: float = tick
        self.direction: Direction = 0
        self.level_data: LevelData = level_data
        # The ghost's own mode. Normally it copies the cycle's mode from
        # Game (see update); FRIGHTENED and EATEN are its own, so one ghost
        # can be eaten while the others are still frightened.
        self.mode: MODE = CHASE
        # Ghosts never turn back, except in a dead end or on the first move
        # after their mode changed (not when it changes to EATEN): then going
        # back is ALLOWED, and choose() decides whether to take it.
        self.last_mode: MODE = self.mode
        self.may_reverse: bool = False

    @staticmethod
    def get_tile(tile: tuple[int, int], direction: Direction) -> tuple[int, int]:
        if direction == NORTH:
            return (tile[0], tile[1] - 1)
        elif direction == SOUTH:
            return (tile[0], tile[1] + 1)
        elif direction == EAST:
            return (tile[0] + 1, tile[1])
        elif direction == WEST:
            return (tile[0] - 1, tile[1])
        else:
            return tile
    
    @staticmethod
    def get_opposite(dir: Direction) -> Direction:
        if dir == NORTH:
            return SOUTH
        elif dir == SOUTH:
            return NORTH
        elif dir == EAST:
            return WEST
        elif dir == WEST:
            return EAST
        return 0 # no direction yet: nothing is "back"

    def update(self, dt: float, player_pos: tuple[int, int],
               cycle_mode: MODE) -> None:
        """cycle_mode: CHASE or SCATTER, from Game's ModeCycle."""
        dirs: tuple[Direction, ...] = (NORTH, SOUTH, EAST, WEST)
        self.timer += dt

        # Follow the shared cycle, unless this ghost is frightened or eaten.
        if self.mode not in (FRIGHTENED, EATEN):
            self.mode = cycle_mode
        if self.mode == EATEN and self.coords == self.corner:
            self.mode = cycle_mode

        # Noticed here, once, whoever changed the mode (the cycle, Game
        # making it FRIGHTENED, or getting home after being EATEN).
        if self.mode != self.last_mode and self.mode != EATEN:
            self.may_reverse = True
        self.last_mode = self.mode

        if self.timer >= self.tick:
            self.timer -= self.tick
            walls = self.level_data.get_walls(self.coords)
            options = tuple(d for d in dirs if d not in walls)
            back = self.get_opposite(self.direction)
            forward = tuple(d for d in options if d != back)
            if self.may_reverse:
                candidates = options       # going back is allowed this time
                self.may_reverse = False   # only for this one move
            else:
                # Without the way back; in a dead end it's the only way out.
                candidates = forward or options
            if len(candidates) == 1:
                # Straight corridor, bend or dead end: nothing to choose.
                self.direction = candidates[0]
            elif self.mode == FRIGHTENED:
                self.direction = self.frightened(candidates)
            else:
                self.direction = self.choose(candidates, player_pos)
            self.coords = self.get_tile(self.coords, self.direction)

    def frightened(self, dirs: tuple[Direction, ...]) -> Direction:
        order = [NORTH, WEST, SOUTH, EAST]
        n = self.rng.randint(0, 3)
        dir = order[n]
        while dir not in dirs:
            n = (n + 1) % 4
            dir = order[n] 
        return dir

    @abstractmethod
    def choose(self, dirs: tuple[Direction, ...], player_pos: tuple[int, int]) -> Direction:
        pass
