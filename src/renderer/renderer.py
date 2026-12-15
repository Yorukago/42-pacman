from src.config import Highscores
from src.fruits import Fruit
import math
import signal
import sys
import time
from ctypes import CDLL, c_void_p
from pathlib import Path
from collections.abc import Callable, Collection, Mapping

from mlx import Mlx
from src.ghost.ghost import EATEN, FRIGHTENED, Ghost
from src.player.player import Player
from src.renderer import sprites
from src.messages import error
from src.renderer.hud import hud_rows
from src.renderer.loader import (LevelData, NORTH, EAST, SOLID, SOUTH,
                                 WEST, Direction)


# Colors are written as 0xRRGGBB (two hex digits each for red, green, blue).
# The image also has a 4th byte, "alpha". With alpha = 0 the image comes out
# invisible, so we always add this value to the color to make it fully opaque.
OPAQUE = 0xFF000000
BLACK, BLUE, PINK = 0x000000, 0x2121DE, 0xFFB8AE
YELLOW, WHITE = 0xFFFF00, 0xFFFFFF
RED = 0xFF0000
GHOST_COLORS = [0xFF0000, 0xFFB8FF, 0x00FFFF, 0xFFB852]
FRIGHTENED_WARNING = 2.0        # last seconds of frightened: blink
BACKGROUND = 0x05051A           # the maze's floor: very dark blue
WALL_OUTLINE = 1 / 16           # walls are hollow: outline, in tiles
DOT_COLOR = 0xFFE8C8            # dots and super dots: white-beige
SUPER_DOT_BLINK = 0.12           # super dots: seconds on, then off
WALK_FRAME_TIME = 0.04         # seconds per frame of the player's walk
GHOST_FRAME_TIME = 0.15         # seconds per frame of a ghost's walk
# Pac-Man and the ghosts: a bit smaller than a tile, so they don't cover
# the walls of the corridor they're in
CHARACTER_SIZE = 0.75    # = the space left between walls (1 - 2 / 8)
FRUIT_SIZE = 0.75               # fruits: this much of a tile, inside walls
EYES_BLINK = 0.1                # eaten ghosts' eyes: seconds on, then off
# Sprite names use these words for the directions
DIRECTION_NAMES: dict[Direction, str] = {
    NORTH: "up", SOUTH: "down", EAST: "right", WEST: "left"}
# Text (see _text). Sizes are in font pixels (1/8 of a character), so they
# grow with the text's scale.
LINE_UNITS = 10       # one line of text: 8 for the letters + 2 of space
HUD_UNITS = 2 + 3 * LINE_UNITS + 2   # HUD bar: 3 lines and a little margin
HUD_CHARS = 22        # widest HUD row: "SCORE 999999" + gap + "LEVEL 10"
TEXT_FILL = 0.9       # screens' text uses at most this much of the window
WALL_THICKNESS = 1 / 8               # wall strips, in tiles (4 px at 32)
# Windows fill at most this much of the screen (the rest is for the title
# bar, panels and gaps); see best_cell_size
SCREEN_FILL = 0.9
KEY_ESC = 65307
KEY_PRESS, KEY_PRESS_MASK = 2, 1     # X11 event and mask for a key press

# One MLX connection for the whole program, shared by every Renderer.
# Each screen still gets its own window, but MLX crashes (segfault, no
# traceback) when text is drawn in a window opened after mlx_release(), so
# the connection is created once and never released. The OS cleans it up
# when the program exits.
_shared: tuple[Mlx, object] | None = None


# A sprite as loaded: rows of pixels, each a 0xRRGGBB color, or None where
# it is transparent.
Pixels = list[list[int | None]]
# Sprites already loaded, by name: shared by every window, loaded only once
_loaded: dict[str, Pixels] = {}


def hud_scale(width: int, cell_size: int) -> int:
    """How many times bigger than the font art the HUD text is drawn.

    The same as the sprites (cell_size / 16), so text grows with the maze,
    but smaller if the HUD's widest row wouldn't fit across the window.
    """
    fit = (width - sprites.FONT_CHAR) // (sprites.FONT_CHAR * HUD_CHARS)
    return max(1, min(cell_size // sprites.REFERENCE_CELL, fit))


def best_cell_size(level: LevelData) -> int:
    """The tile size (pixels) that makes this level's window fill the screen.

    The biggest multiple of sprites.REFERENCE_CELL (16) whose window, maze
    plus HUD bar, fits in SCREEN_FILL of the screen: sprites then stay a
    whole number of times bigger (2x, 3x...), so they stay crisp. For mazes
    too big for that even at 1x, the biggest size that fits (at least 4).
    """
    lib, mlx = _connection()
    _, screen_w, screen_h = lib.mlx_get_screen_size(mlx)
    room_w = float(screen_w * SCREEN_FILL)
    room_h = float(screen_h * SCREEN_FILL)

    def fits(cell: int) -> bool:
        """Whether the level's window fits with this tile size."""
        width = level.width * cell
        hud = HUD_UNITS * hud_scale(width, cell)
        return width <= room_w and level.height * cell + hud <= room_h

    step = sprites.REFERENCE_CELL
    for times in range(int(room_w // (level.width * step)), 0, -1):
        if fits(times * step):
            return times * step
    for cell in range(step - 1, 4, -1):
        if fits(cell):
            return cell
    return 4


def _has_display() -> bool:
    """True if the X server can be reached, asked through libxcb."""
    xcb = CDLL("libxcb.so.1")
    xcb.xcb_connect.restype = c_void_p
    xcb.xcb_connection_has_error.argtypes = [c_void_p]
    xcb.xcb_disconnect.argtypes = [c_void_p]
    connection = xcb.xcb_connect(None, None)
    failed = xcb.xcb_connection_has_error(connection)
    xcb.xcb_disconnect(connection)
    return not failed


def _connection() -> tuple[Mlx, object]:
    """Return (lib, mlx pointer), creating them the first time."""
    global _shared
    if _shared is None:
        # mlx_init segfaults without a display, so check before calling it
        if not _has_display():
            error("can't open a window: no display found (check $DISPLAY)")
            sys.exit(1)
        lib = Mlx()
        _shared = (lib, lib.mlx_init())
    return _shared


def _load_png(path: Path) -> Pixels | None:
    """Load one PNG file as Pixels, or None if MLX can't load it.

    MLX loads it into an image whose pixels are 4 bytes each (blue, green,
    red, alpha), alpha 255 = opaque; it is copied out, then freed.
    """
    lib, mlx = _connection()
    image, width, height = lib.mlx_png_file_to_image(mlx, str(path))
    if not image:
        return None
    data, _, stride, _ = lib.mlx_get_data_addr(image)
    pixels: Pixels = []
    for y in range(height):
        row: list[int | None] = []
        for x in range(width):
            at = y * stride + x * 4
            blue, green, red, alpha = data[at:at + 4]
            row.append(red << 16 | green << 8 | blue if alpha >= 128 else None)
        pixels.append(row)
    lib.mlx_destroy_image(mlx, image)
    return pixels


def load_sprites() -> bool:
    """Load every sprite in sprites.SPRITE_NAMES, before the game starts.

    Each missing or unloadable file gets its own [ERROR], so they can all be
    fixed at once. Returns False if any failed: the game should not start.
    """
    ok = True
    for name in sprites.SPRITE_NAMES:
        if name in _loaded:
            continue
        path = Path(sprites.SPRITE_DIR) / f"{name}.png"
        if not path.is_file():
            error(f"missing sprite file {path}")
            ok = False
            continue
        pixels = _load_png(path)
        if pixels is None:
            error(f"can't load {path}: save it as an RGBA PNG (not "
                  "indexed/palette, not interlaced)")
            ok = False
            continue
        _loaded[name] = pixels
    return ok


class Renderer:
    """An MLX window that draws the game and its screens."""

    def __init__(self, level: LevelData, cell_size: int | None = None
                 ) -> None:
        """cell_size: tile size in pixels; by default, the biggest that fits
        the screen (see best_cell_size)."""
        if cell_size is None:
            cell_size = best_cell_size(level)
        self.level, self.cell_size = level, cell_size
        # Wall strips and their outline grow with the tiles (at least 1 px)
        self.wall_thickness = max(2, round(cell_size * WALL_THICKNESS))
        self.wall_outline = max(1, round(cell_size * WALL_OUTLINE))
        self.width = level.width * cell_size
        self.height = level.height * cell_size        # the maze
        # The HUD bar below the maze, as tall as its text needs
        self.hud_scale = hud_scale(self.width, cell_size)
        self.hud_height = HUD_UNITS * self.hud_scale
        self.window_height = self.height + self.hud_height
        self.lib, self.mlx = _connection()
        self.win = self.lib.mlx_new_window(self.mlx, self.width,
                                           self.window_height, "Pac-Man")
        # One image for the whole window (maze and HUD bar): everything,
        # text included, is drawn into it, then it is shown in one go.
        self.img = self.lib.mlx_new_image(self.mlx, self.width,
                                          self.window_height)
        if not (self.mlx and self.win and self.img):
            raise RuntimeError("MLX init failed (no display?)")
        # The image is a flat block of bytes in memory: 4 bytes per pixel
        # (blue, green, red, alpha), row after row. We write into it directly
        # because that is much faster than calling mlx_pixel_put per pixel.
        # "stride" = how many bytes one row of the image takes.
        self.buffer, _, self.stride, _ = self.lib.mlx_get_data_addr(self.img)
        # Menus redraw only when they change (see _screen). These two
        # remember: what the last screen showed
        self.last_screen: tuple[object, ...] | None = None
        self.exposed = True                  # window uncovered, repaint it
        # ESC closes the window, except where the screen uses it itself
        # (the game: ESC pauses). Then on_key gets it like any other key.
        self.esc_closes = True
        # The walls never change during a level, so they are drawn only
        # once per wall color (blue, or white while flashing), and the
        # pixels kept. draw() starts every frame from a copy of them, which
        # is much faster than redrawing every wall.
        self._wall_mask = self._walls_as_rows()
        self._mazes: dict[int, bytes] = {}
        self.background = self._maze(BLUE)
        # The walls plus the dots: redrawn only when the dots change (one is
        # eaten), see _board(). Every frame starts from a copy of it.
        self._board_pixels = bytearray(self.background)
        self._board_key: tuple[int, frozenset[tuple[int, int]]] | None = None
        # Rotated sprites, so each one is made (and cached) only once
        self._turned: dict[tuple[str, Direction], Pixels] = {}
        # Sprites joined side by side (see _sprite_row)
        self._joined: dict[str, Pixels] = {}
        # The player's walk animation only advances while he moves, so he
        # keeps the frame he last used when he stops at a wall.
        self._walk_time = 0.0
        self._last_draw: float | None = None
        # Clock for the animations (ghosts, blinking): stops while paused
        self._anim_time = 0.0
        # Clock for the super dots' blinking: like _anim_time, but a pause
        # can keep it going (blink_dots, the level's start)
        self._dot_time = 0.0
        # Each sprite at each scale, once converted to runs (_sprite_runs)
        self._runs: dict[tuple[int, float],
                         list[tuple[int, int, int, int]]] = {}

    def _color_bytes(self, color: int) -> bytes:
        """Turn 0xRRGGBB into the 4 bytes of one pixel (little-endian)."""
        return (color | OPAQUE).to_bytes(4, "little")

    def _rect(self, x: int, y: int, width: int, height: int,
              color: int) -> None:
        """Fill a rectangle, clipped to the image."""
        # Clip: keep only the part of the rectangle that is inside the image,
        # so drawing partly outside never writes outside the buffer.
        left, right = max(x, 0), min(x + width, self.width)
        for row in range(max(y, 0), min(y + height, self.window_height)):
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

    def _walls_as_rows(self) -> list[int]:
        """Where the walls are, one int per pixel row: bit x = pixel x.

        The walls are thick strips (wall_thickness pixels on
        each side of a closed edge, whole tiles for the "42"); here they are
        only marked, to be outlined by _draw_walls.
        """
        size, thick = self.cell_size, self.wall_thickness
        rows = [0] * self.height

        def mark(left: int, top: int, width: int, height: int) -> None:
            """Record that a tile must be repainted."""
            bits = ((1 << width) - 1) << left
            for row in range(top, top + height):
                rows[row] |= bits

        for y, row in enumerate(self.level.walls):
            for x, bits in enumerate(row):
                left, top = x * size, y * size
                if bits == SOLID:        # all 4 bits set = solid block ("42")
                    mark(left, top, size, size)
                    continue
                if bits & NORTH:
                    mark(left, top, size, thick)
                if bits & SOUTH:
                    mark(left, top + size - thick, size, thick)
                if bits & WEST:
                    mark(left, top, thick, size)
                if bits & EAST:
                    mark(left + size - thick, top, thick, size)
        return rows

    def _draw_walls(self, color: int) -> None:
        """Draw the walls hollow: only a wall_outline-pixel outline.

        A wall pixel is "inside" when every pixel within wall_outline of it
        (a square around it) is wall too; the rest of the wall is outline.
        Done on whole rows at once with bit shifts: shifting a row's bits
        by i lines each pixel up with its neighbour i pixels away. Outside
        the image counts as wall, so the border isn't outlined twice.
        """
        width, k = self.width, self.wall_outline
        full = (1 << width) - 1
        sideways = []          # rows shrunk left/right
        for row in self._wall_mask:
            inside = row
            for i in range(1, k + 1):
                inside &= (row << i) | ((1 << i) - 1)          # i to the left
                inside &= (row >> i) | (full ^ (full >> i))    # i to the right
            sideways.append(inside & full)
        last = len(sideways) - 1
        for y, row in enumerate(self._wall_mask):
            inside = sideways[y]                               # then up/down
            for i in range(1, k + 1):
                inside &= sideways[y - i] if y - i >= 0 else full
                inside &= sideways[y + i] if y + i <= last else full
            outline = row & ~inside
            while outline:       # draw each run of outline pixels on the row
                start = (outline & -outline).bit_length() - 1
                rest = outline >> start
                length = (~rest & (rest + 1)).bit_length() - 1
                self._rect(start, y, length, 1, color)
                outline &= ~(((1 << length) - 1) << start)

    def _maze(self, wall_color: int) -> bytes:
        """The floor and the walls (in wall_color), as pixels. Cached."""
        if wall_color not in self._mazes:
            self._rect(0, 0, self.width, self.height, BACKGROUND)
            self._rect(0, self.height, self.width, self.hud_height, BLACK)
            self._draw_walls(wall_color)
            self._mazes[wall_color] = bytes(self.buffer)
        return self._mazes[wall_color]

    def _board(self, wall_color: int) -> bytearray:
        """The walls and the small dots that are left, as pixels.

        Drawing hundreds of dots every frame is most of the work, but they
        only change when one is eaten. So they are drawn once into a saved
        copy (like the walls). When dots are eaten, only their tiles are
        repainted; any other change (or another wall color) redraws them
        all. Super dots blink, so draw() adds them every frame instead.
        """
        dots = frozenset(self.level.pacgums)
        key = (wall_color, dots)
        if key == self._board_key:
            return self._board_pixels
        size = self.cell_size
        maze = self._maze(wall_color)
        old = self._board_key
        if old is not None and old[0] == wall_color and dots < old[1]:
            # Only eaten dots (the usual case): copy those tiles back from
            # the walls-only picture, which erases just those dots.
            for x, y in old[1] - dots:
                for row in range(y * size, (y + 1) * size):
                    start = row * self.stride + x * size * 4
                    end = start + size * 4
                    self._board_pixels[start:end] = maze[start:end]
        else:
            self.buffer[:] = maze
            for x, y in dots:
                self._disc((x + .5) * size, (y + .5) * size, size * .08,
                           DOT_COLOR)
            self._board_pixels = bytearray(self.buffer)
        self._board_key = key
        return self._board_pixels

    def _pixels(self, name: str) -> Pixels:
        """The sprite called name, as loaded by load_sprites().

        If it wasn't loaded yet (e.g. a screen run on its own for testing),
        it is loaded now; a missing or broken file is then an error.
        """
        if name not in _loaded and not load_sprites():
            raise RuntimeError("sprite files are missing or broken, "
                               "see the errors above")
        return _loaded[name]

    def _sprite_runs(self, pixels: Pixels, scale: float
                     ) -> list[tuple[int, int, int, int]]:
        """The sprite as runs: (row, column, length, color), scaled.

        Each run is a stretch of same-colored pixels on one row, so drawing
        is one _rect per run instead of one per pixel. Transparent pixels
        make no runs. Every art pixel becomes scale x scale screen pixels
        (picking, for every screen pixel, the nearest art pixel). Computed
        once per sprite and scale, then kept in self._runs.
        """
        key = (id(pixels), scale)
        if key not in self._runs:
            height, width = len(pixels), len(pixels[0])
            out_h, out_w = round(height * scale), round(width * scale)
            runs = []
            for row in range(out_h):
                source = pixels[row * height // out_h]
                line = [source[col * width // out_w] for col in range(out_w)]
                col = 0
                while col < out_w:
                    color, start = line[col], col
                    while col < out_w and line[col] == color:
                        col += 1
                    if color is not None:
                        runs.append((row, start, col - start, color))
            self._runs[key] = runs
        return self._runs[key]

    def _blit(self, pixels: Pixels, left: int, top: int, scale: float,
              recolor: Mapping[int, int] | None = None) -> None:
        """Draw a sprite with its top-left corner at (left, top).

        recolor replaces exact colors: {art color: new color}, e.g.
        {GHOST_BODY_KEY: red} for a ghost's body.
        """
        for row, col, length, color in self._sprite_runs(pixels, scale):
            if recolor is not None:
                color = recolor.get(color, color)
            self._rect(left + col, top + row, length, 1, color)

    def _sprite(self, pixels: Pixels, center_x: float, center_y: float,
                recolor: Mapping[int, int] | None = None,
                size: float = 1.0) -> None:
        """Draw a game sprite centered on a pixel, at the tiles' scale.

        size shrinks (or grows) it: 0.5 is half a tile's scale.
        """
        scale = self.cell_size / sprites.REFERENCE_CELL * size
        self._blit(pixels, round(center_x - len(pixels[0]) * scale / 2),
                   round(center_y - len(pixels) * scale / 2), scale, recolor)

    def _sprite_row(self, names: list[str], center_x: float,
                    center_y: float) -> None:
        """Draw sprites side by side, as one, centered on a pixel.

        Each sprite's empty (fully transparent) columns are cut off first,
        and the parts are joined with one art pixel of space, so e.g.
        score_fruit_1 + score_fruit_000 reads as "1000" whatever the
        padding in each file.
        """
        parts: Pixels = []
        for name in names:
            pixels = self._pixels(name)
            used = [x for x in range(len(pixels[0]))
                    if any(row[x] is not None for row in pixels)]
            if not used:
                continue
            first, last = used[0], used[-1]
            if parts:                  # one transparent column in between
                parts = [row + [None] for row in parts]
            cut = [row[first:last + 1] for row in pixels]
            parts = cut if not parts else [a + b for a, b in zip(parts, cut)]
        if parts:
            key = "+".join(names)      # cache the joined sprite by its parts
            joined = self._joined.setdefault(key, parts)
            self._sprite(joined, center_x, center_y)

    def _turned_sprite(self, name: str, direction: Direction) -> Pixels:
        """A sprite drawn facing right, turned to face direction. Cached."""
        key = (name, direction)
        if key not in self._turned:
            base = self._pixels(name)
            height, width = len(base), len(base[0])
            if direction == WEST:      # half a turn
                turned = [row[::-1] for row in reversed(base)]
            elif direction == NORTH:   # a quarter turn counter-clockwise
                turned = [[base[y][width - 1 - x] for y in range(height)]
                          for x in range(width)]
            elif direction == SOUTH:   # a quarter turn clockwise
                turned = [[base[height - 1 - y][x] for y in range(height)]
                          for x in range(width)]
            else:                      # EAST, or no direction yet: as drawn
                turned = base
            self._turned[key] = turned
        return self._turned[key]

    def _draw_player(self, player: Player, elapsed: float,
                     death_frame: int | None) -> None:
        """The player: walking (turned to face its way) or dying.

        Walking frames play 1, 2, 3, 2, 1... but only advance while he
        moves, so when he stops at a wall he keeps the last one used.
        death_frame (1 to 11) shows pacman_death_N instead, not turned.
        """
        size = self.cell_size
        x, y = player.position
        center = ((x + .5) * size, (y + .5) * size)
        if death_frame is not None:
            self._sprite(self._pixels(f"pacman_death_{death_frame}"),
                         *center, size=CHARACTER_SIZE)
            return
        if player.prev_coords != player.coords:          # moving
            self._walk_time += elapsed
        step = int(self._walk_time / WALK_FRAME_TIME) % 4
        frame = (1, 2, 3, 2)[step]
        self._sprite(self._turned_sprite(f"pacman_walk_{frame}",
                                         player.direction), *center,
                     size=CHARACTER_SIZE)

    def _draw_ghost(self, ghost: Ghost, color: int, now: float,
                    frightened_left: float) -> None:
        """A ghost: its walking sprite for its direction, in its color.

        Frightened: ghost_dead_1/2; during the last FRIGHTENED_WARNING
        seconds it blinks, recolored with sprites.FRIGHTENED_BLINK.
        Eaten: only its eyes, blinking on and off, going home.
        """
        size = self.cell_size
        x, y = ghost.position
        center = ((x + .5) * size, (y + .5) * size)
        facing = DIRECTION_NAMES.get(ghost.direction, "left")
        frame = int(now / GHOST_FRAME_TIME) % 2 + 1
        if ghost.mode == EATEN:
            if int(now / EYES_BLINK) % 2 == 0:
                self._sprite(self._pixels(f"eye_{facing}"), *center,
                             size=CHARACTER_SIZE)
        elif ghost.mode == FRIGHTENED:
            blink = (0 < frightened_left < FRIGHTENED_WARNING
                     and int(frightened_left * 8) % 2 == 0)
            self._sprite(self._pixels(f"ghost_dead_{frame}"), *center,
                         sprites.FRIGHTENED_BLINK if blink else None,
                         size=CHARACTER_SIZE)
        else:
            self._sprite(self._pixels(f"ghost_{facing}_{frame}"), *center,
                         {sprites.GHOST_BODY_KEY: color},
                         size=CHARACTER_SIZE)

    def draw(self, player: Player, ghosts: Mapping[str, Ghost], fruit: Fruit,
             score: int = 0, lives: int = 3, level_number: int = 1,
             time_left: float = 90, cheats: bool = False,
             frightened_left: float = 0.0, *, show_player: bool = True,
             show_fruit: bool = True,
             hidden_ghosts: Collection[str] = (),
             death_frame: int | None = None,
             popup: tuple[list[str], tuple[float, float]] | None = None,
             white_walls: bool = False, paused: bool = False,
             blink_dots: bool = False) -> None:
        """Draw one frame.

        ghosts: Game's dict of ghosts; each gets the next color of
        GHOST_COLORS, in the dict's order. frightened_left: seconds of
        frightened time left (0 when off), for the warning blink.
        For the pauses (dying, eating a ghost, level cleared):
        show_player: False hides the player. hidden_ghosts: names of ghosts
        not to draw. death_frame: 1-11, the player's death animation.
        popup: (sprite names, tile position) drawn on top, side by side
        (see _sprite_row), e.g. the points
        for an eaten ghost. white_walls: the walls in white (level cleared).
        paused: freeze every animation (walking, blinking) on this frame.
        blink_dots: the super dots blink on even if paused.
        """
        clock = time.monotonic()
        elapsed = 0.0 if self._last_draw is None else clock - self._last_draw
        self._last_draw = clock
        if paused:
            if blink_dots:
                self._dot_time += elapsed
            elapsed = 0.0
        else:
            self._dot_time += elapsed
        self._anim_time += elapsed
        now = self._anim_time        # only drives the animations
        size = self.cell_size
        # Everything below is drawn into the image in memory, back to front:
        # walls and dots, then ghosts, then the player. Later ones cover
        # earlier ones. Walls and dots: copy the saved pixels (see _board).
        # This also erases last frame's player and ghosts.
        self.buffer[:] = self._board(WHITE if white_walls else BLUE)
        if int(self._dot_time / SUPER_DOT_BLINK) % 2 == 0:
            for x, y in self.level.super_pacgums:
                self._disc((x + .5) * size, (y + .5) * size, size * .22,
                           DOT_COLOR)
        # The fruit before the ghosts and the player: they pass over it
        if show_fruit and fruit.on_maze:
            self._sprite(self._pixels(fruit.sprite),
                         (fruit.coords[0] + .5) * size,
                         (fruit.coords[1] + .5) * size, size=FRUIT_SIZE)
        for index, (name, ghost) in enumerate(ghosts.items()):
            if name not in hidden_ghosts:
                self._draw_ghost(ghost,
                                 GHOST_COLORS[index % len(GHOST_COLORS)],
                                 now, frightened_left)
        if show_player:
            self._draw_player(player, elapsed, death_frame)
        if popup is not None:
            names, (popup_x, popup_y) = popup
            self._sprite_row(names, (popup_x + .5) * size,
                             (popup_y + .5) * size)
        self._hud(hud_rows(score, lives, level_number, time_left), cheats)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)
        self.last_screen = None          # so menus redraw when we return

    def _text(self, x: int, y: int, color: int, text: str, scale: int
              ) -> None:
        """Draw text in the font, its top-left corner at (x, y).

        Every character is FONT_CHAR x FONT_CHAR font pixels, each drawn as
        scale x scale screen pixels, in capitals, in color (the font is
        drawn white, sprites.TEXT_KEY, which is recolored). Characters
        without a sprite (like spaces) leave a gap.
        """
        step = sprites.FONT_CHAR * scale
        for index, char in enumerate(text):
            name = sprites.font_sprite(char)
            if name is not None:
                self._blit(self._pixels(name), x + index * step, y, scale,
                           {sprites.TEXT_KEY: color})

    def _hud(self, rows: list[tuple[str, str]], cheats: bool) -> None:
        """The HUD bar under the maze: rows of (left text, right text)."""
        scale = self.hud_scale
        char = sprites.FONT_CHAR * scale
        margin = char // 2
        for row, (left, right) in enumerate(rows):
            y = self.height + (2 + row * LINE_UNITS) * scale
            self._text(margin, y, WHITE, left, scale)
            # Right column is right-aligned so a long score can't touch it
            self._text(self.width - margin - len(right) * char, y, WHITE,
                       right, scale)
        if cheats:
            y = self.height + (2 + len(rows) * LINE_UNITS) * scale
            self._text(margin, y, RED, "CHEATS ON", scale)

    def _screen(self, state: tuple[object, ...],
                lines: list[tuple[str, int]]) -> None:
        """A full-window screen: lines of (text, color), centered.

        The text is as big as fits: the widest line across TEXT_FILL of the
        window, all the lines down it. An empty text is a blank line. Only
        redrawn when state (what the screen shows) changed, or the window
        was uncovered.
        """
        if state == self.last_screen and not self.exposed:
            return
        self.last_screen, self.exposed = state, False
        self._rect(0, 0, self.width, self.window_height, BLACK)
        widest = max([len(text) for text, _ in lines] + [1])
        scale = max(1, min(
            int(self.width * TEXT_FILL) // (sprites.FONT_CHAR * widest),
            int(self.window_height * TEXT_FILL)
            // (LINE_UNITS * len(lines))))
        line = LINE_UNITS * scale
        top = (self.window_height - line * len(lines)) // 2
        for index, (text, color) in enumerate(lines):
            x = (self.width - len(text) * sprites.FONT_CHAR * scale) // 2
            self._text(x, top + index * line, color, text, scale)
        self.lib.mlx_put_image_to_window(self.mlx, self.win, self.img, 0, 0)

    @staticmethod
    def _options(options: list[str], selected: int
                 ) -> list[tuple[str, int]]:
        """Menu options as lines: the selected one between > <, yellow.

        The others get two spaces on each side instead, so every option is
        always as wide as it is when selected: the text size (from the
        widest line, see _screen) no longer changes when the selection
        moves.
        """
        return [(f"> {option} <", YELLOW) if index == selected
                else (f"  {option}  ", WHITE)
                for index, option in enumerate(options)]

    @staticmethod
    def _score_lines(highscores: Highscores
                     ) -> list[tuple[str, int]]:
        """The top 10 scores as lines: rank, name, score."""
        return [(f"{rank:2}. {name:<10} {score:>6}", WHITE)
                for rank, (_, (name, score))
                in enumerate(highscores.highscores[:10], 1)]

    def draw_menu(self, options: list[str], selected: int,
                  highscores: Highscores) -> None:
        """Draw the main menu: title, options, then the top highscores.

        highscores: the saved scores, best first (see config.Highscores).
        """
        lines = [("P A C - M A N", YELLOW), ("", 0)]
        lines += self._options(options, selected)
        if highscores.highscores:
            lines += [("", 0), ("HIGHSCORES", PINK)]
            lines += self._score_lines(highscores)
        self._screen(("menu", tuple(options), selected,
                      tuple(highscores.highscores)), lines)

    def draw_highscores(self, highscores: Highscores) -> None:
        """Draw the top 10 scores, best first."""
        lines = [("HIGHSCORES", YELLOW), ("", 0)]
        lines += self._score_lines(highscores) or [("NO SCORES YET", WHITE)]
        lines += [("", 0), ("PRESS ANY KEY", YELLOW)]
        self._screen(("highscores", tuple(highscores.highscores)), lines)

    def draw_game_over(self, won: bool, score: int, name: str) -> None:
        """Draw the win/lose screen with the name being typed."""
        if won:
            lines = [("VICTORY!", YELLOW), ("Congratulations!", WHITE),
                     ("You beat every level!", WHITE)]
        else:
            lines = [("GAME OVER", RED)]
        lines += [("", 0), (f"SCORE: {score}", WHITE), ("", 0),
                  ("ENTER YOUR NAME", PINK),
                  (f"[ {name + '_':<11} ]", YELLOW), ("", 0),
                  ("ENTER to confirm", WHITE)]
        self._screen(("game_over", won, score, name), lines)

    def draw_pause(self, options: list[str], selected: int) -> None:
        """Draw the pause menu (same look as the main menu, without scores)."""
        lines = [("P A U S E D", YELLOW), ("", 0)]
        lines += self._options(options, selected)
        self._screen(("pause", tuple(options), selected), lines)

    def draw_instructions(self, lines: list[str]) -> None:
        """Draw the controls and rules. ALL-CAPS lines are headings."""
        shown = [(line, PINK if line.isupper() else WHITE) for line in lines]
        shown += [("", 0), ("PRESS ANY KEY", YELLOW)]
        self._screen(("instructions", tuple(lines)), shown)

    def draw_banner(self, title: str, subtitle: str = "") -> None:
        """Draw a short centered message, e.g. "LEVEL 2" / "READY!"."""
        lines = [(title, YELLOW)]
        if subtitle:
            lines += [("", 0), (subtitle, WHITE)]
        self._screen(("banner", title, subtitle), lines)

    def stop(self) -> None:
        """Leave the main loop (the window is closed by run())."""
        self.lib.mlx_loop_exit(self.mlx)

    # MLX callbacks: each one receives a "param" argument we don't use.
    def _on_key(self, code: int, _: object) -> None:
        """MLX callback: a key was pressed."""
        if code == KEY_ESC and self.esc_closes:
            self.lib.mlx_loop_exit(self.mlx)
        elif self.on_key:
            self.on_key(code)

    def _on_close(self, _: object) -> None:
        """MLX callback: the window's close button."""
        self.lib.mlx_loop_exit(self.mlx)

    def _on_expose(self, _: object) -> None:
        """MLX callback: the window must be redrawn."""
        self.exposed = True

    def _on_frame(self, _: object) -> None:
        """MLX callback: called once per loop turn."""
        self.on_frame(self)

    def run(self, on_frame: Callable[["Renderer"], None],
            on_key: Callable[[int], None] | None = None) -> None:
        """Start the loop.

        on_frame(renderer) runs every frame, on_key(keycode) once per key.
        """
        self.on_frame, self.on_key = on_frame, on_key
        # Keys are handled when PRESSED (X event 2, mask KeyPressMask = 1).
        # mlx_key_hook would only fire on key RELEASE in this MLX, so a key
        # pressed early (e.g. a turn before a corner) only counted once it
        # was let go, often too late.
        self.lib.mlx_hook(self.win, KEY_PRESS, KEY_PRESS_MASK, self._on_key,
                          None)
        self.lib.mlx_hook(self.win, 33, 0, self._on_close, None)
        self.lib.mlx_expose_hook(self.win, self._on_expose, None)
        self.lib.mlx_loop_hook(self.mlx, self._on_frame, None)
        # A KeyboardInterrupt raised inside an MLX callback is printed and
        # ignored by ctypes, so Ctrl+C stops the loop and is raised after it
        interrupted = False

        def on_interrupt(_signum: int, _frame: object) -> None:
            nonlocal interrupted
            interrupted = True
            self.stop()

        previous = signal.signal(signal.SIGINT, on_interrupt)
        self.lib.mlx_loop(self.mlx)
        signal.signal(signal.SIGINT, previous)
        self.lib.mlx_destroy_image(self.mlx, self.img)
        self.lib.mlx_destroy_window(self.mlx, self.win)
        # No mlx_release here: the connection is shared (see _connection).
        if interrupted:
            raise KeyboardInterrupt


if __name__ == "__main__":
    # Demo: the sprites standing still, animating. "make demo"
    from random import Random
    from src.ghost.g_personality import Blinky, Pinky, Inky, Clyde
    from src.renderer.loader import load_level
    level = load_level()
    corners, rng = level.ghost_starts, Random()
    blinky = Blinky(level, corners[0], .25, rng)
    demo_ghosts: dict[str, Ghost] = {
        "blinky": blinky, "pinky": Pinky(level, corners[1], .25, rng),
        "inky": Inky(level, corners[2], .25, rng, blinky),
        "clyde": Clyde(level, corners[3], .25, rng)}
    demo_player = Player(level, 3)
    demo_fruit = Fruit(rng, level)

    def show(renderer: Renderer) -> None:
        """Draw one frame on every MLX loop turn."""
        renderer.draw(demo_player, demo_ghosts, demo_fruit)

    Renderer(level).run(show)
