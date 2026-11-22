"""Loader: builds the LevelData (maze, pacgums, start positions) of a level."""
from mypyc.primitives.str_ops import i
from dataclasses import dataclass
from typing import TypeAlias

from mazegenerator.mazegenerator import MazeGenerator


Direction: TypeAlias = int
# 1 = wall on the north side, 2 = east, 4 = south, 8 = west.
NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8
SOLID = 15  # 42 thingy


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

    def get_walls(self, tile: tuple[int, int]) -> tuple[Direction]:
        """Return what directions a wall is at from a tile"""
        t = self.walls[tile[1]][tile[0]]
        return tuple([p for p in (NORTH, EAST, SOUTH, WEST) if p & t])


def load_level(width: int = 21, height: int = 21, seed: int = 42) -> LevelData:
    """Generate a maze (with loops, as Pac-Man needs) and place everything."""
    walls = MazeGenerator((width, height), perfect=False, seed=seed).maze
    corners = [(0, 0), (width - 1, 0), (0, height - 1),
               (width - 1, height - 1)]
    start = (width // 2, height // 2)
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
    print(f"ok: {len(level.pacgums)} pacgums, start {level.player_start}")
