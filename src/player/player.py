from src.renderer.loader import (NORTH, SOUTH, EAST, WEST, LevelData,
                                 Direction)

# Each direction: (arrow, lowercase letter, uppercase letter)
K_UP = (65362, 119, 87)
K_LEFT = (65361, 97, 65)
K_DOWN = (65364, 115, 83)
K_RIGHT = (65363, 100, 68)
TICK = 0.20


class Player:
    def __init__(self, level_data: LevelData, lives: int) -> None:
        self.wanted: Direction = 0
        self.direction: Direction = 0
        self.timer: float = 0.0
        self.level_data = level_data
        self.coords: tuple[int, int] = level_data.player_start
        self.lives: int = lives

    def on_key(self, code: int) -> None:
        if code in K_UP:
            self.wanted = NORTH
        elif code in K_LEFT:
            self.wanted = WEST
        elif code in K_DOWN:
            self.wanted = SOUTH
        elif code in K_RIGHT:
            self.wanted = EAST

    def update(self, dt: float) -> None:
        self.timer += dt

        if self.timer >= TICK:
            self.timer -= TICK
            tile = self.level_data.get_walls(self.coords)
            if self.wanted not in tile:
                self.direction = self.wanted

            if self.direction == NORTH:
                if NORTH not in tile:
                    self.coords = (self.coords[0], self.coords[1] - 1)
            elif self.direction == SOUTH:
                if SOUTH not in tile:
                    self.coords = (self.coords[0], self.coords[1] + 1)
            elif self.direction == EAST:
                if EAST not in tile:
                    self.coords = (self.coords[0] + 1, self.coords[1])
            elif self.direction == WEST:
                if WEST not in tile:
                    self.coords = (self.coords[0] - 1, self.coords[1])
