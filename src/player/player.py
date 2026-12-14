from src.renderer.loader import (NORTH, SOUTH, EAST, WEST, LevelData,
                                 Direction)

DIRS = (NORTH, SOUTH, EAST, WEST)
# One tile in each direction, as (x, y). y grows downwards.
STEP = {NORTH: (0, -1), SOUTH: (0, 1), EAST: (1, 0), WEST: (-1, 0)}

# Each direction: (arrow, lowercase letter, uppercase letter)
K_UP = (65362, 119, 87)
K_LEFT = (65361, 97, 65)
K_DOWN = (65364, 115, 83)
K_RIGHT = (65363, 100, 68)
TICK = 0.2      # seconds per tile: 5 tiles a second (ghosts: see game.py)


class Player:
    """Pac-Man: position, direction and lives."""

    def __init__(self, level_data: LevelData, lives: int,
                 free_turns: bool = False) -> None:
        """Place Pac-Man at the level's start."""
        # True (--free-turns): he may turn back anywhere, not only in a
        # dead end. Makes testing easier.
        self.free_turns: bool = free_turns
        self.wanted: Direction = 0
        self.direction: Direction = 0
        self.timer: float = 0.0
        self.tick: float = TICK     # seconds per tile (cheats can lower it)
        self.level_data = level_data
        self.coords: tuple[int, int] = level_data.player_start
        # The tile it was on before its last move (see position)
        self.prev_coords: tuple[int, int] = self.coords
        self.lives: int = lives

    def on_key(self, code: int) -> None:
        """Remember the direction asked for."""
        if code in K_UP:
            self.wanted = NORTH
        elif code in K_LEFT:
            self.wanted = WEST
        elif code in K_DOWN:
            self.wanted = SOUTH
        elif code in K_RIGHT:
            self.wanted = EAST

    @property
    def position(self) -> tuple[float, float]:
        """Where to DRAW it: between prev_coords and coords (smooth walk).

        It moves one whole tile per tick (that's what the game logic uses),
        but on screen it slides there: timer / tick goes from 0 (just left
        prev_coords) to 1 (arrived at coords). Clamped, so a timer outside
        0..tick never draws it past either tile.
        """
        progress = min(max(self.timer / self.tick, 0.0), 1.0)
        return (self.prev_coords[0]
                + (self.coords[0] - self.prev_coords[0]) * progress,
                self.prev_coords[1]
                + (self.coords[1] - self.prev_coords[1]) * progress)

    @staticmethod
    def opposite(d: Direction) -> Direction:
        """The reverse of d, or 0 if it has none."""
        if d == NORTH:
            return SOUTH
        elif d == SOUTH:
            return NORTH
        elif d == EAST:
            return WEST
        elif d == WEST:
            return EAST
        return 0  # no direction yet: nothing is "back"

    def update(self, dt: float) -> None:
        """Move one tile each time a tick has passed."""
        self.timer += dt

        if self.timer >= self.tick:
            self.timer -= self.tick
            self.prev_coords = self.coords
            walls = self.level_data.get_walls(self.coords)
            options = tuple(d for d in DIRS if d not in walls)
            # Like the ghosts: never back the way he came, unless it's the
            # only way out (a dead end). At the start (no direction yet)
            # nothing is "back", so every open way is allowed.
            back = self.opposite(self.direction)
            if self.free_turns:
                allowed = options
            else:
                allowed = tuple(d for d in options if d != back) or options
            if self.wanted == back and back not in allowed:
                # Turning back isn't allowed here (only in a dead end), so
                # forget that key: kept, it would turn him at some later,
                # unrelated junction (after a turn, "back" is a side way).
                self.wanted = 0
            if self.wanted in allowed:
                # The key pressed (possibly a few tiles early). It counts
                # once: forgotten after this turn, so he doesn't keep turning
                # that way at every junction after.
                self.direction = self.wanted
                self.wanted = 0
            elif self.direction not in allowed:
                # Straight ahead is a wall (bend, junction or dead end) and
                # no usable key: wait there. He only goes STRAIGHT by
                # himself; every turn needs a key.
                return
            dx, dy = STEP[self.direction]
            self.coords = (self.coords[0] + dx, self.coords[1] + dy)
