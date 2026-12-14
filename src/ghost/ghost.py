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
# Eaten ghosts (just eyes) rush home this many times faster
EATEN_SPEEDUP = 3.0
# Seconds an eaten ghost waits in its corner before it comes back (subject:
# "respawn to their corner after a while"). It also never comes back while
# Pac-Man is standing on its corner, so it can't kill him the moment it does.
RESPAWN_DELAY = 5.0


class ModeCycle:
    """
    The CHASE/SCATTER cycle, shared by every ghost of a level.

    Game owns ONE of these per level and calls update(dt) every frame, then
    passes .mode to each ghost. One timer means the ghosts can never get out
    of sync, and pausing it (e.g. while ghosts are frightened) is one place.
    """

    def __init__(self) -> None:
        """Start the cycle at CHASE."""
        self.mode: MODE = CHASE
        self.phase: int = 0        # index in CYCLES of the current phase
        self.elapsed: float = 0.0  # seconds spent in the current phase

    def update(self, dt: float) -> None:
        """Advance the timer, switching mode when due."""
        if self.phase >= len(CYCLES):
            return                 # every phase is over: CHASE forever
        self.elapsed += dt
        if self.elapsed > CYCLES[self.phase]:
            # Even phases are CHASE, so when one ends it's time to SCATTER.
            self.mode = SCATTER if self.phase % 2 == 0 else CHASE
            self.elapsed -= CYCLES[self.phase]
            self.phase += 1


class Ghost(ABC):
    """What every ghost shares: movement, modes and respawn."""

    def __init__(self, level_data: LevelData, corner: tuple[int, int],
                 tick: float, rng: Random) -> None:
        """Place the ghost in its corner."""
        self.rng: Random = rng
        self.corner: tuple[int, int] = corner
        self.coords: tuple[int, int] = corner
        # The tile it was on before its last move (see position)
        self.prev_coords: tuple[int, int] = corner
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
        # Seconds spent waiting in its corner after being eaten
        self.home_wait: float = 0.0
        # How far from its corner a scattering ghost wanders (see scatter):
        # a fifth of the maze's smaller side, at least 2 tiles. 21x21 -> 4.
        self.scatter_radius: int = max(2, min(level_data.width,
                                              level_data.height) // 5)
        # Walking distance (through the maze, around walls) from every tile
        # to this ghost's corner. Computed once: the maze never changes.
        self.home_distance: dict[tuple[int, int], int] = self.walk_distances(
            level_data, corner)
        # The same, from each tile towards() has aimed at so far (see there)
        self.target_distance: dict[tuple[int, int],
                                   dict[tuple[int, int], int]] = {}

    @staticmethod
    def get_tile(tile: tuple[int, int],
                 direction: Direction) -> tuple[int, int]:
        """The tile next to tile, in the given direction."""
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
        """The reverse of dir, or 0 if it has none."""
        if dir == NORTH:
            return SOUTH
        elif dir == SOUTH:
            return NORTH
        elif dir == EAST:
            return WEST
        elif dir == WEST:
            return EAST
        return 0  # no direction yet: nothing is "back"

    @property
    def move_time(self) -> float:
        """Seconds per tile right now: much shorter when eaten (eyes)."""
        if self.mode == EATEN:
            return self.tick / EATEN_SPEEDUP
        return self.tick

    @property
    def position(self) -> tuple[float, float]:
        """Where to DRAW it: between prev_coords and coords (smooth walk).

        It moves one whole tile per tick (that's what the game logic uses),
        but on screen it slides there: timer / tick goes from 0 (just left
        prev_coords) to 1 (arrived at coords). Clamped, so a timer outside
        0..tick never draws it past either tile.
        """
        progress = min(max(self.timer / self.move_time, 0.0), 1.0)
        return (self.prev_coords[0]
                + (self.coords[0] - self.prev_coords[0]) * progress,
                self.prev_coords[1]
                + (self.coords[1] - self.prev_coords[1]) * progress)

    def update(self, dt: float, player_pos: tuple[int, int],
               player_dir: Direction, cycle_mode: MODE) -> None:
        """cycle_mode: CHASE or SCATTER, from Game's ModeCycle."""
        dirs: tuple[Direction, ...] = (NORTH, SOUTH, EAST, WEST)
        self.timer += dt

        # Follow the shared cycle, unless this ghost is frightened or eaten.
        if self.mode not in (FRIGHTENED, EATEN):
            self.mode = cycle_mode
        if self.mode == EATEN and self.coords == self.corner:
            # Home: wait there (not moving) for RESPAWN_DELAY seconds, and
            # until Pac-Man isn't on this tile, then come back as normal.
            self.home_wait += dt
            self.prev_coords, self.timer = self.coords, 0.0
            if self.home_wait < RESPAWN_DELAY or player_pos == self.corner:
                return
            self.home_wait = 0.0
            self.mode = cycle_mode

        # Noticed here, once, whoever changed the mode (the cycle, Game
        # making it FRIGHTENED, or getting home after being EATEN).
        if self.mode != self.last_mode and self.mode != EATEN:
            self.may_reverse = True
        self.last_mode = self.mode

        if self.timer >= self.move_time:
            self.timer -= self.move_time
            self.prev_coords = self.coords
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
            elif self.mode == SCATTER and self.follows_scatter():
                # The same for every ghost, so choose() never sees SCATTER.
                self.direction = self.scatter(candidates)
            elif self.mode == EATEN:
                # Shortest walk home; the check at the top of update() makes
                # it a normal ghost again once it gets there.
                self.direction = self.towards_home(candidates)
            else:
                self.direction = self.choose(
                    candidates, player_pos, player_dir)
            self.coords = self.get_tile(self.coords, self.direction)

    @staticmethod
    def distance(a: tuple[int, int], b: tuple[int, int]) -> int:
        """Steps between two tiles on the grid (sideways + up/down)."""
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def towards(self, dirs: tuple[Direction, ...],
                target: tuple[int, int]) -> Direction:
        """The direction in dirs whose next tile walks closest to target.

        Walking distance, around walls: measuring in a straight line made
        ghosts circle a wall between them and Pac-Man forever, since they
        can't turn back to take the longer way round. The target can be any
        tile, even a wall or outside the maze (Pinky, Inky): then they head
        for the walkable tile nearest to it in a straight line. On a tie,
        the first one in dirs wins.
        """
        goal = min(self.home_distance,
                   key=lambda tile: self.distance(tile, target))
        if goal not in self.target_distance:
            # Once per goal tile: the maze never changes
            self.target_distance[goal] = self.walk_distances(
                self.level_data, goal)
        steps = self.target_distance[goal]
        far = len(steps)                       # more than any real distance
        return min(dirs, key=lambda d: steps.get(
            self.get_tile(self.coords, d), far))

    @classmethod
    def walk_distances(cls, level: LevelData, start: tuple[int, int]
                       ) -> dict[tuple[int, int], int]:
        """Walking distance from start to every reachable tile.

        Breadth-first search: start is 0 steps away, its open neighbours 1,
        their open neighbours 2, and so on, like a wave spreading out
        through the corridors. Walls are respected, unlike distance().
        """
        steps = {start: 0}
        wave = [start]
        while wave:
            next_wave = []
            for tile in wave:
                walls = level.get_walls(tile)
                for d in (NORTH, SOUTH, EAST, WEST):
                    neighbour = cls.get_tile(tile, d)
                    if d not in walls and neighbour not in steps:
                        steps[neighbour] = steps[tile] + 1
                        next_wave.append(neighbour)
            wave = next_wave
        return steps

    def towards_home(self, dirs: tuple[Direction, ...]) -> Direction:
        """The direction in dirs that walks closest to this ghost's corner.

        Uses the real walking distance, so walls can't trap it in a loop.
        Also useful for EATEN ghosts going home.
        """
        far = len(self.home_distance)          # more than any real distance
        return min(dirs, key=lambda d: self.home_distance.get(
            self.get_tile(self.coords, d), far))

    def follows_scatter(self) -> bool:
        """Whether this ghost scatters in SCATTER mode."""
        return True

    def scatter(self, dirs: tuple[Direction, ...]) -> Direction:
        """Go back to this ghost's corner, then wander around near it.

        More than scatter_radius steps (walking) from the corner: head home.
        Within it: pick a random direction that stays within the radius, or
        head home if none does. update() uses it in SCATTER mode; choose()
        can also call it to scatter in other modes.
        """
        if self.home_distance[self.coords] > self.scatter_radius:
            return self.towards_home(dirs)
        nearby = tuple(d for d in dirs if self.home_distance.get(
            self.get_tile(self.coords, d), self.scatter_radius + 1)
            <= self.scatter_radius)
        if nearby:
            return self.rng.choice(nearby)
        return self.towards_home(dirs)

    def frightened(self, dirs: tuple[Direction, ...]) -> Direction:
        """Pick a random direction among dirs."""
        order = [NORTH, WEST, SOUTH, EAST]
        n = self.rng.randint(0, 3)
        dir = order[n]
        while dir not in dirs:
            n = (n + 1) % 4
            dir = order[n]
        return dir

    @abstractmethod
    def choose(self, dirs: tuple[Direction, ...],
               player_pos: tuple[int, int],
               player_dir: Direction) -> Direction:
        """Pick the direction, among dirs, to take while chasing."""
        pass
