import math
from collections.abc import Callable, Sequence

from mlx import Mlx
from src.renderer.hud import hud_rows
from src.renderer.loader import (LevelData, NORTH, EAST, SOLID, SOUTH,
                                 WEST)


# Colors are written as 0xRRGGBB (two hex digits each for red, green, blue).
# The image also has a 4th byte, "alpha". With alpha = 0 the image comes out
# invisible, so we always add this value to the color to make it fully opaque.
OPAQUE = 0xFF000000
BLACK, BLUE, PINK = 0x000000, 0x2121DE, 0xFFB8AE
YELLOW, WHITE = 0xFFFF00, 0xFFFFFF
RED = 0xFF0000
GHOST_COLORS = [0xFF0000, 0xFFB8FF, 0x00FFFF, 0xFFB852]
HUD_HEIGHT = 76                              # two rows + the cheats line
HUD_ROW_GAP = 20
INSTRUCTIONS_TOP, INSTRUCTIONS_STEP = 20, 16
# Where the HUD text starts below the maze. Whether mlx treats y as the top or
# the baseline of the letters depends on the build, so this value is chosen
# so the text fits inside the bar either way.
HUD_TEXT_Y = 16
WALL_THICKNESS = 3
CHAR_WIDTH = 10
KEY_ESC = 65307

# One MLX connection for the whole program, shared by every Renderer.
# Each screen still gets its own window, but MLX crashes (segfault, no
# traceback) when text is drawn in a window opened after mlx_release(), so
# the connection is created once and never released. The OS cleans it up
# when the program exits.
_shared: tuple[Mlx, object] | None = None


def _connection() -> tuple[Mlx, object]:
    """Return (lib, mlx pointer), creating them the first time."""
    global _shared
    if _shared is None:
        lib = Mlx()
        _shared = (lib, lib.mlx_init())
    return _shared


class Renderer:
    def __init__(self, level: LevelData, cell_size: int = 24) -> None:
        self.level, self.cell_size = level, cell_size
        self.width = level.width * cell_size
        self.height = level.height * cell_size
        self.lib, self.mlx = _connection()
        self.win = self.lib.mlx_new_window(self.mlx, self.width,
                                           self.height + HUD_HEIGHT, "Pac-Man")
        self.img = self.lib.mlx_new_image(self.mlx, self.width, self.height)
        # A black image the size of the HUD bar, used to erase the old HUD
        # text: the maze image doesn't cover the bar, so without it new text
        # would be written on top of the old one.
        self.hud_img = self.lib.mlx_new_image(self.mlx, self.width,
                                              HUD_HEIGHT)
        if not (self.mlx and self.win and self.img and self.hud_img):
            raise RuntimeError("MLX init failed (no display?)")
        # Fill it with opaque black (all zeros would be invisible, alpha = 0).
        hud_buffer = self.lib.mlx_get_data_addr(self.hud_img)[0]
        hud_buffer[:] = self._color_bytes(BLACK) * (len(hud_buffer) // 4)
        # The image is a flat block of bytes in memory: 4 bytes per pixel
        # (blue, green, red, alpha), row after row. We write into it directly
        # because that is much faster than calling mlx_pixel_put per pixel.
        # "stride" = how many bytes one row of the image takes.
        self.buffer, _, self.stride, _ = self.lib.mlx_get_data_addr(self.img)
        # Menus redraw only when needed (see draw_menu). These two remember:
        # what the last screen showed
        self.last_screen: tuple[object, ...] | None = None
        self.exposed = True                  # window uncovered, repaint it
        # The walls never change during a level, so draw them only once,
        # here, and keep a copy of those pixels. draw() starts every frame by
        # copying them back, which is much faster than redrawing every wall.
        self._rect(0, 0, self.width, self.height, BLACK)
        self._walls()
        self.background = bytes(self.buffer)

    def _color_bytes(self, color: int) -> bytes:
        """Turn 0xRRGGBB into the 4 bytes of one pixel (little-endian)."""
        return (color | OPAQUE).to_bytes(4, "little")

    def _rect(self, x: int, y: int, width: int, height: int,
              color: int) -> None:
        """Fill a rectangle, clipped to the image."""
        # Clip: keep only the part of the rectangle that is inside the image,
        # so drawing partly outside never writes outside the buffer.
        left, right = max(x, 0), min(x + width, self.width)
        for row in range(max(y, 0), min(y + height, self.height)):
            # Byte position of pixel (left, row): whole rows above, then
            # "left" pixels of 4 bytes each inside this row.
            start = row * self.stride + left * 4
            # Write the whole row segment at once: one pixel repeated N times.
            self.buffer[start:start + (right - left) * 4] = (
                self._color_bytes(color) * (right - left))

    def _disc(self, center_x: float, center_y: float, radius: float,
              color: int) -> None:
        """Fill a circle, one horizontal line at a time."""
        for row in range(int(center_y - radius), int(center_y + radius) + 1):
            # Pythagoras: a point at distance "radius" from the center, on a
            # line "row - center_y" away vertically, is "half" away sideways.
            # half = sqrt(radius^2 - vertical_distance^2). The max() avoids
            # a negative number under the sqrt from rounding.
            half = math.sqrt(max(radius ** 2 - (row - center_y) ** 2, 0))
            # The line goes from center_x - half to center_x + half, 1px high.
            self._rect(int(center_x - half), row, int(2 * half) + 1, 1, color)

    def _walls(self) -> None:
        """Draw every wall of the maze as thin blue rectangles."""
        size, thick = self.cell_size, WALL_THICKNESS
        for y, row in enumerate(self.level.walls):
            for x, bits in enumerate(row):
                # Top-left corner of this cell, in pixels.
                left, top = x * size, y * size
                if bits == SOLID:        # all 4 bits set = solid block ("42")
                    self._rect(left, top, size, size, BLUE)
                    continue
                # "bits & NORTH" is true when the north bit is set.
                if bits & NORTH:             # strip along the top edge
                    self._rect(left, top, size, thick, BLUE)
                if bits & SOUTH:             # strip along the bottom edge
                    self._rect(left, top + size - thick, size, thick, BLUE)
                if bits & WEST:              # strip along the left edge
                    self._rect(left, top, thick, size, BLUE)
                if bits & EAST:              # strip along the right edge
                    self._rect(left + size - thick, top, thick, size, BLUE)

    def draw(self, player: tuple[float, float],
             ghosts: Sequence[tuple[float, float]], score: int = 0,
             lives: int = 3, level_number: int = 1,
             time_left: float = 90, cheats: bool = False) -> None:
        """Draw one frame. Positions are tile coords (x, y); floats work."""
        size = self.cell_size
        # Everything below is drawn into the image in memory, back to front:
        # background, walls, dots, ghosts, player. Later ones cover earlier.
        # (x + .5) * size = the middle of tile x, in pixels
        # (x * size is its left edge).
        # Background and walls: copy the pixels saved in __init__. This also
        # erases last frame's Pac-Man, ghosts and eaten dots.
        self.buffer[:] = self.background
        for x, y in self.level.pacgums:
            self._disc((x + .5) * size, (y + .5) * size, size * .08, PINK)
        for x, y in self.level.super_pacgums:
            self._disc((x + .5) * size, (y + .5) * size, size * .22, PINK)
        for index, (ghost_x, ghost_y) in enumerate(ghosts):
            color = GHOST_COLORS[index % len(GHOST_COLORS)]
            self._disc((ghost_x + .5) * size, (ghost_y + .5) * size,
                       size * .4, color)
        self._disc((player[0] + .5) * size, (player[1] + .5) * size,
                   size * .4, YELLOW)
        # Now show the finished image in the window. Text can't be drawn into
        # the image, so it is written on the window after, in the bar
        # below the maze.
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        rows = hud_rows(score, lives, level_number, time_left)
        # The maze image doesn't cover the bar, so the text stays on screen
        # between frames. Like the menus, only redraw it when it changed (or
        # the window was uncovered): first erase the old text with the black
        # HUD image, then write the new one. Redrawing every frame flickers.
        state = ("game", tuple(rows), cheats)
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.hud_img,
                                         0, self.height)
        for row, (left, right) in enumerate(rows):
            text_y = self.height + HUD_TEXT_Y + row * HUD_ROW_GAP
            self._text(10, text_y, WHITE, left)
            # Right column is right-aligned so a long score can't touch it.
            right_x = self.width - 10 - len(right) * CHAR_WIDTH
            self._text(right_x, text_y, WHITE, right)
        if cheats:
            cheat_y = self.height + HUD_TEXT_Y + len(rows) * HUD_ROW_GAP
            self._text(10, cheat_y, RED, "CHEATS ON")

    def _text(self, x: int, y: int, color: int, text: str) -> None:
        """Draw text. mlx_string_put wants blue and red swapped."""
        # Split 0xRRGGBB into its three parts: ">> 16" moves red down to the
        # lowest byte, ">> 8" does the same for green,
        # "& 0xFF" keeps only that byte.
        red, green, blue = color >> 16 & 0xFF, color >> 8 & 0xFF, color & 0xFF
        # Put them back together in the opposite order: 0xBBGGRR.
        swapped = blue << 16 | green << 8 | red
        self.lib.mlx_string_put(self.mlx, self.win, x, y, swapped, text)

    def _text_centered(self, y: int, color: int, text: str) -> None:
        """Draw text horizontally centered (letters are all the same width)."""
        x = (self.width - len(text) * CHAR_WIDTH) // 2
        self._text(x, y, color, text)

    def draw_menu(self, options: list[str], selected: int,
                  highscores: list[tuple[str, int]]) -> None:
        """Draw the main menu: title, options, then the top highscores.

        highscores is a list of (name, score), best first.
        """
        # Redrawing erases the text for a moment (flicker), so only redraw
        # when the menu changed or the window was uncovered.
        state = ("menu", tuple(options), selected, tuple(highscores))
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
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
        self._score_rows(y, highscores)

    def _score_rows(self, title_y: int, highscores: list[tuple[str, int]]
                    ) -> None:
        """Draw the top 10 rows, one per line, starting below title_y."""
        # Show only the rows that fit in the window (at most 10).
        room = (self.height + HUD_HEIGHT - title_y - 10) // 20
        y = title_y
        for rank, (name, score) in enumerate(highscores[:min(10, room)], 1):
            y += 20
            self._text_centered(y, WHITE, f"{rank:2}. {name:<10} {score:>6}")

    def _press_any_key(self) -> None:
        """Footer for the screens that close on any key."""
        footer_y = self.height + HUD_HEIGHT - 30
        self._text_centered(footer_y, YELLOW, "PRESS ANY KEY")

    def draw_highscores(self, highscores: list[tuple[str, int]]) -> None:
        """Draw the top 10 scores, best first."""
        state = ("highscores", tuple(highscores))
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        # Like the instructions, this screen reaches into the HUD bar.
        self.lib.mlx_clear_window(self.mlx, self.win)
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        self._text_centered(30, YELLOW, "HIGHSCORES")
        if highscores:
            self._score_rows(30, highscores)
        else:
            self._text_centered(80, WHITE, "NO SCORES YET")
        self._press_any_key()

    def draw_game_over(self, won: bool, score: int, name: str) -> None:
        """Draw the win/lose screen with the name being typed."""
        state = ("game_over", won, score, name)
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        if won:
            self._text_centered(70, YELLOW, "VICTORY!")
            # Two short lines so it fits even the smallest window.
            self._text_centered(95, WHITE, "Congratulations!")
            self._text_centered(112, WHITE, "You beat every level!")
        else:
            self._text_centered(80, RED, "GAME OVER")
        self._text_centered(130, WHITE, f"SCORE: {score}")
        self._text_centered(190, PINK, "ENTER YOUR NAME")
        self._text_centered(220, YELLOW, f"[ {name + '_':<11} ]")
        self._text_centered(280, WHITE, "ENTER to confirm")

    def draw_pause(self, options: list[str], selected: int) -> None:
        """Draw the pause menu (same look as the main menu, without scores)."""
        state = ("pause", tuple(options), selected)
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        self._text_centered(80, YELLOW, "P A U S E D")
        y = 150
        for index, option in enumerate(options):
            if index == selected:
                self._text_centered(y, YELLOW, f"> {option} <")
            else:
                self._text_centered(y, WHITE, option)
            y += 30

    def draw_instructions(self, lines: list[str]) -> None:
        """Draw the controls and rules. ALL-CAPS lines are headings."""
        state = ("instructions", tuple(lines))
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        # This screen uses the HUD bar too, so wipe the whole window first.
        self.lib.mlx_clear_window(self.mlx, self.win)
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        y = INSTRUCTIONS_TOP
        for line in lines:
            color = PINK if line.isupper() else WHITE
            self._text_centered(y, color, line)
            y += INSTRUCTIONS_STEP
        self._press_any_key()

    def draw_banner(self, title: str, subtitle: str = "") -> None:
        """Draw a short centered message, e.g. "LEVEL 2" / "READY!"."""
        state = ("banner", title, subtitle)
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        self.lib.mlx_clear_window(self.mlx, self.win)
        self._rect(0, 0, self.width, self.height, BLACK)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        middle = (self.height + HUD_HEIGHT) // 2
        self._text_centered(middle - 20, YELLOW, title)
        self._text_centered(middle + 10, WHITE, subtitle)

    def stop(self) -> None:
        """Leave the main loop (the window is closed by run())."""
        self.lib.mlx_loop_exit(self.mlx)

    # MLX callbacks: each one receives a "param" argument we don't use.
    def _on_key(self, code: int, _: object) -> None:
        if code == KEY_ESC:
            self.lib.mlx_loop_exit(self.mlx)
        elif self.on_key:
            self.on_key(code)

    def _on_close(self, _: object) -> None:
        self.lib.mlx_loop_exit(self.mlx)

    def _on_expose(self, _: object) -> None:
        self.exposed = True

    def _on_frame(self, _: object) -> None:
        self.on_frame(self)

    def run(self, on_frame: Callable[["Renderer"], None],
            on_key: Callable[[int], None] | None = None) -> None:
        """Start the loop.

        on_frame(renderer) runs every frame, on_key(keycode) once per key.
        """
        self.on_frame, self.on_key = on_frame, on_key
        self.lib.mlx_key_hook(self.win, self._on_key, None)
        self.lib.mlx_hook(self.win, 33, 0, self._on_close, None)
        self.lib.mlx_expose_hook(self.win, self._on_expose, None)
        self.lib.mlx_loop_hook(self.mlx, self._on_frame, None)
        self.lib.mlx_loop(self.mlx)
        self.lib.mlx_destroy_image(self.mlx, self.img)
        self.lib.mlx_destroy_image(self.mlx, self.hud_img)
        self.lib.mlx_destroy_window(self.mlx, self.win)
        # No mlx_release here: the connection is shared (see _connection).


if __name__ == "__main__":
    from src.renderer.loader import load_level
    level = load_level()

    def show(renderer: Renderer) -> None:
        renderer.draw(level.player_start, level.ghost_starts)

    Renderer(level).run(show)
