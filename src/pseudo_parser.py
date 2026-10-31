"""Stand-in for the real parser/loader, so rendering can be built now.

Contract the renderer relies on (keep this shape when the real parser lands):
  Level.walls[y][x] -> int bitmask, 1=N 2=E 4=S 8=W (15 = solid block, the "42")
  Level.pacgums / super_pacgums -> set of (x, y)
  Level.ghost_starts -> 4 (x, y); Level.player_start -> (x, y)
"""
from dataclasses import dataclass

from mazegenerator.mazegenerator import MazeGenerator


@dataclass
class Level:
    width: int
    height: int
    walls: list[list[int]]
    pacgums: set[tuple[int, int]]
    super_pacgums: set[tuple[int, int]]
    ghost_starts: list[tuple[int, int]]
    player_start: tuple[int, int]


def load_level(width: int = 21, height: int = 21, seed: int = 42) -> Level:
    walls = MazeGenerator((width, height), perfect=False, seed=seed).maze
    corners = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]
    start = (width // 2, height // 2)
    taken = set(corners) | {start}
    gums = {(x, y) for y in range(height) for x in range(width)
            if walls[y][x] != 15 and (x, y) not in taken}
    return Level(width, height, walls, gums, set(corners), corners, start)


if __name__ == "__main__":
    lvl = load_level()
    assert len(lvl.walls) == lvl.height and len(lvl.walls[0]) == lvl.width
    assert lvl.walls[lvl.player_start[1]][lvl.player_start[0]] != 15
    print(f"ok: {len(lvl.pacgums)} pacgums, start {lvl.player_start}")
