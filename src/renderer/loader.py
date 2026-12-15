"""Loader: builds the LevelData (maze, pacgums, start positions) of a level."""
import contextlib
import io
from dataclasses import dataclass
from typing import TypeAlias

from mazegenerator.mazegenerator import MazeGenerator


Direction: TypeAlias = int
# 1 = wall on the north side, 2 = east, 4 = south, 8 = west.
NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8
SOLID = 15  # 42 thingy


class MazeError(Exception):
    """The maze generator package failed."""


@dataclass
class LevelData:
    """Everything that describes one level."""
    width: int
    height: int
    walls: list[list[int]]
    pacgums: set[tuple[int, int]]
    super_pacgums: set[tuple[int, int]]
    ghost_starts: list[tuple[int, int]]
    player_start: tuple[int, int]

    def get_walls(self, tile: tuple[int, int]) -> tuple[Direction, ...]:
        """Return what directions a wall is at from a tile"""
        t = self.walls[tile[1]][tile[0]]
        return tuple([p for p in (NORTH, EAST, SOUTH, WEST) if p & t])


def load_level(width: int = 21, height: int = 21, seed: int = 42) -> LevelData:
    """Generate a maze (with loops, as Pac-Man needs) and place everything."""
    # The generator prints a warning when the maze is too small for the "42".
    # The config already reports that once per level, so hide its output.
    # How: io.StringIO() is a fake file that only exists in memory, and
    # redirect_stdout makes every print() write into it instead of the
    # terminal.
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            walls = MazeGenerator((width, height), perfect=False,
                                  seed=seed).maze
    except Exception as e:     # another group's code: it can raise anything
        raise MazeError(f"cannot generate a {width}x{height} maze "
                        f"({type(e).__name__}: {e})") from e
    corners = [(0, 0), (width - 1, 0), (0, height - 1),
               (width - 1, height - 1)]
    # Start on the open tile closest to the middle: in some sizes the exact
    # middle is part of the "42", which is closed on all four sides.
    middle_x, middle_y = width // 2, height // 2
    start = min(((x, y) for y in range(height) for x in range(width)
                 if walls[y][x] != SOLID),
                key=lambda tile: (abs(tile[0] - middle_x)
                                  + abs(tile[1] - middle_y)))
    # Pacgums go everywhere except solid blocks, the corners and the start.
    taken = set(corners) | {start}
    pacgums = {(x, y) for y in range(height) for x in range(width)
               if walls[y][x] != SOLID and (x, y) not in taken}
    return LevelData(width, height, walls, pacgums, set(corners), corners,
                     start)


if __name__ == "__main__":
    level = load_level()
    assert len(level.walls) == level.height
    assert len(level.walls[0]) == level.width
    start_x, start_y = level.player_start
    assert level.walls[start_y][start_x] != SOLID
    # Even sizes used to start inside the "42": check many sizes and shapes.
    for size_x in range(3, 31):
        for size_y in (size_x, 10, 15):
            other = load_level(size_x, size_y)
            start_x, start_y = other.player_start
            assert other.walls[start_y][start_x] != SOLID, (size_x, size_y)
    print(f"ok: {len(level.pacgums)} pacgums, start {level.player_start}")
