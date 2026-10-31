"""MLX renderer: draws a Level and the moving entities. No game logic here."""
import math

from mlx import Mlx
from pseudo_parser import Level

NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8        # wall bits of a cell
OPAQUE = 0xFF000000                          # alpha byte, else the image is invisible
BLACK, BLUE, PINK, YELLOW, WHITE = 0x000000, 0x2121DE, 0xFFB8AE, 0xFFFF00, 0xFFFFFF
GHOST_COLORS = [0xFF0000, 0xFFB8FF, 0x00FFFF, 0xFFB852]
HUD_HEIGHT = 30                              # height of the text bar under the maze
WALL_THICKNESS = 3                           # in pixels
CHAR_WIDTH = 6                               # approx width of an mlx_string_put letter
KEY_ESC = 65307


class Renderer:
    def __init__(self, level: Level, cell_size: int = 24) -> None:
        self.level, self.cell_size = level, cell_size
        self.width = level.width * cell_size
        self.height = level.height * cell_size
        self.lib = Mlx()
        self.mlx = self.lib.mlx_init()
        self.win = self.lib.mlx_new_window(self.mlx, self.width,
                                           self.height + HUD_HEIGHT, "Pac-Man")
        self.img = self.lib.mlx_new_image(self.mlx, self.width, self.height)
        if not (self.mlx and self.win and self.img):
            raise RuntimeError("MLX init failed (no display?)")
        # buffer is the raw pixel memory of the image, 4 bytes per pixel
        self.buffer, _, self.stride, _ = self.lib.mlx_get_data_addr(self.img)
        self.last_menu = None                # what the menu showed last time
        self.exposed = True                  # window needs a repaint

    def _color_bytes(self, color: int) -> bytes:
        return (color | OPAQUE).to_bytes(4, "little")

    def _rect(self, x: int, y: int, width: int, height: int, color: int) -> None:
        """Fill a rectangle, clipped to the image."""
        left, right = max(x, 0), min(x + width, self.width)
        for row in range(max(y, 0), min(y + height, self.height)):
            start = row * self.stride + left * 4
            self.buffer[start:start + (right - left) * 4] = (
                self._color_bytes(color) * (right - left))

    def _disc(self, center_x: float, center_y: float, radius: float,
              color: int) -> None:
        """Fill a circle, one horizontal line at a time."""
        for row in range(int(center_y - radius), int(center_y + radius) + 1):
            half = math.sqrt(max(radius ** 2 - (row - center_y) ** 2, 0))
            self._rect(int(center_x - half), row, int(2 * half) + 1, 1, color)

    def _walls(self) -> None:
        size, thick = self.cell_size, WALL_THICKNESS
        for y, row in enumerate(self.level.walls):
            for x, bits in enumerate(row):
                left, top = x * size, y * size
                if bits == 15:               # fully walled cell = the "42" block
                    self._rect(left, top, size, size, BLUE)
                    continue
                if bits & NORTH:
                    self._rect(left, top, size, thick, BLUE)
                if bits & SOUTH:
                    self._rect(left, top + size - thick, size, thick, BLUE)
                if bits & WEST:
                    self._rect(left, top, thick, size, BLUE)
                if bits & EAST:
                    self._rect(left + size - thick, top, thick, size, BLUE)

    def draw(self, player, ghosts, score: int = 0, lives: int = 3) -> None:
        """Draw one frame. Positions are tile coords (x, y); floats are fine."""
        size = self.cell_size
        self._rect(0, 0, self.width, self.height, BLACK)
        self._walls()
        for x, y in self.level.pacgums:
            self._disc((x + .5) * size, (y + .5) * size, size * .08, PINK)
        for x, y in self.level.super_pacgums:
            self._disc((x + .5) * size, (y + .5) * size, size * .22, PINK)
        for index, (x, y) in enumerate(ghosts):
            color = GHOST_COLORS[index % len(GHOST_COLORS)]
            self._disc((x + .5) * size, (y + .5) * size, size * .4, color)
        self._disc((player[0] + .5) * size, (player[1] + .5) * size,
                   size * .4, YELLOW)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        self._text(10, self.height + 20, WHITE, f"SCORE {score}   LIVES {lives}")
        self.last_menu = None                # so the menu redraws when we return to it

    def _text(self, x: int, y: int, color: int, text: str) -> None:
        """Draw text. mlx_string_put wants blue and red swapped vs. the image."""
        red, green, blue = color >> 16 & 0xFF, color >> 8 & 0xFF, color & 0xFF
        swapped = blue << 16 | green << 8 | red
        self.lib.mlx_string_put(self.mlx, self.win, x, y, swapped, text)

    def _text_centered(self, y: int, color: int, text: str) -> None:
        x = (self.width - len(text) * CHAR_WIDTH) // 2
        self._text(x, y, color, text)

    def draw_menu(self, options, selected: int, highscores) -> None:
        """Draw the main menu: title, options, then the top highscores.

        highscores is a list of (name, score), best first.
        """
        # Redrawing erases the text for a moment (flicker), so only redraw
        # when the menu changed or the window was uncovered.
        state = (tuple(options), selected, tuple(highscores))
        if state == self.last_menu and not self.exposed:
            return
        self.last_menu, self.exposed = state, False
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        self._text_centered(60, YELLOW, "P A C - M A N")
        y = 120
        for index, option in enumerate(options):
            if index == selected:
                self._text_centered(y, YELLOW, f"> {option} <")
            else:
                self._text_centered(y, WHITE, option)
            y += 30
        y += 30
        self._text_centered(y, PINK, "HIGHSCORES")
        for rank, (name, score) in enumerate(highscores[:10], 1):
            y += 20
            self._text_centered(y, WHITE, f"{rank:2}. {name:<10} {score:>6}")

    def stop(self) -> None:
        """Leave the main loop (the window is closed by run())."""
        self.lib.mlx_loop_exit(self.mlx)

    # MLX callbacks: each one receives a "param" argument we don't use.
    def _on_key(self, code, _):
        if code == KEY_ESC:
            self.lib.mlx_loop_exit(self.mlx)
        elif self.on_key:
            self.on_key(code)

    def _on_close(self, _):
        self.lib.mlx_loop_exit(self.mlx)

    def _on_expose(self, _):
        self.exposed = True

    def _on_frame(self, _):
        self.on_frame(self)

    def run(self, on_frame, on_key=None) -> None:
        """Start the loop: on_frame(renderer) every frame, on_key(keycode) per key."""
        self.on_frame, self.on_key = on_frame, on_key
        self.lib.mlx_key_hook(self.win, self._on_key, None)
        self.lib.mlx_hook(self.win, 33, 0, self._on_close, None)  # 33 = window closed
        self.lib.mlx_expose_hook(self.win, self._on_expose, None)
        self.lib.mlx_loop_hook(self.mlx, self._on_frame, None)
        self.lib.mlx_loop(self.mlx)
        self.lib.mlx_destroy_image(self.mlx, self.img)
        self.lib.mlx_destroy_window(self.mlx, self.win)
        self.lib.mlx_release(self.mlx)


if __name__ == "__main__":
    from pseudo_parser import load_level
    level = load_level()

    def show(renderer):
        renderer.draw(level.player_start, level.ghost_starts)

    Renderer(level).run(show)
