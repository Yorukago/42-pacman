"""Sprites: the names of the sprite files, and how they are drawn.

Every sprite is a PNG file in SPRITE_DIR named after it, e.g.
assets/sprites/pacman_walk_1.png. The game checks when it starts that every
name in SPRITE_NAMES has a file it can load (see renderer.load_sprites), and
stops with a clear error if not.

PNG files must be RGBA (8 or 16 bit, "32-bit" / "true color"), NOT indexed
or palette, and not interlaced: MLX can't load the other kinds. Transparent
pixels (alpha below 128) aren't drawn.

Sprites are drawn so that REFERENCE_CELL pixels of art fill one tile: with
16x16 art and the renderer's 32 px tiles, exactly 2x (every art pixel a
crisp 2x2 block).

Recoloring (exact colors only, 0xRRGGBB):
  - Ghost sprites: every GHOST_BODY_KEY pixel takes each ghost's own color.
  - Frightened ghosts blinking: each color in FRIGHTENED_BLINK is replaced
    by the color it maps to.
"""
from src.config import BUNDLE_DIR

SPRITE_DIR = BUNDLE_DIR / "assets/sprites"
REFERENCE_CELL = 16   # art pixels that fill one tile (see above)

GHOST_BODY_KEY = 0x696A6A     # grey: replaced by each ghost's color
# During the frightened warning blink: art color -> blink color. ghost_dead
# is drawn blue with beige eyes and mouth; blinking, it turns white with red
# eyes and mouth. Put the EXACT colors used in the ghost_dead PNGs as keys.
FRIGHTENED_BLINK: dict[int, int] = {
    0x1E2CFF: 0xFFFFFF,   # blue body            -> white
    0xF5F5DC: 0xFF0000,   # beige eyes and mouth -> red
}

# The font: one 8x8 sprite per character (font_A, font_0, font_colon...),
# drawn in white (TEXT_KEY), which is recolored to each text's color. Text
# is drawn in capitals; characters without a sprite are drawn as spaces.
FONT_CHAR = 8                  # every character is FONT_CHAR x FONT_CHAR
TEXT_KEY = 0xFFFFFF
FONT_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
FONT_SYMBOLS: dict[str, str] = {
    "!": "exclamation", ":": "colon", ".": "period", "-": "dash",
    "_": "underscore", "'": "apostrophe", ">": "greater", "<": "less",
    "[": "lbracket", "]": "rbracket",
}

DIRECTIONS = ("left", "right", "up", "down")
# Every sprite file the game uses (without ".png")
SPRITE_NAMES: tuple[str, ...] = (
    # Pac-Man walking, facing right (turned for the other directions),
    # played 1, 2, 3, 2, 1... while he moves; then his death, in order
    *(f"pacman_walk_{n}" for n in range(1, 4)),
    *(f"pacman_death_{n}" for n in range(1, 12)),
    # Ghosts: 2 walking frames per direction, frightened, and eaten (eyes)
    *(f"ghost_{d}_{n}" for d in DIRECTIONS for n in (1, 2)),
    "ghost_dead_1", "ghost_dead_2",
    *(f"eye_{d}" for d in DIRECTIONS),
    # Fruits, and the points shown when a ghost or a fruit is eaten
    *(f"fruit_{n}" for n in range(1, 9)),
    *(f"score_ghost_{n}" for n in (200, 400, 800, 1600)),
    *(f"score_fruit_{n}" for n in ("100", "300", "500", "700",
                                   "1", "2", "3", "5", "000")),
    # The font
    *(f"font_{c}" for c in FONT_LETTERS),
    *(f"font_{name}" for name in FONT_SYMBOLS.values()),
)

FRUIT_POINTS = (100, 300, 500, 700, 1000, 2000, 3000, 5000)


def score_sprites(points: int, kind: str) -> list[str]:
    """The sprite names that show points, in order, left to right.

    kind is "ghost" or "fruit". Fruit points of 1000 and more don't fit in
    one sprite, so they are a digit sprite then score_fruit_000, e.g.
    2000 -> ["score_fruit_2", "score_fruit_000"].
    """
    if kind == "fruit" and points >= 1000:
        return [f"score_fruit_{points // 1000}", "score_fruit_000"]
    if kind == "ghost" and points not in (200, 400, 800, 1600):
        return [f"font_{digit}" for digit in str(points)]
    return [f"score_{kind}_{points}"]


def font_sprite(char: str) -> str | None:
    """The font sprite for a character (any case), or None (a space)."""
    char = char.upper()
    if char in FONT_LETTERS:
        return f"font_{char}"
    if char in FONT_SYMBOLS:
        return f"font_{FONT_SYMBOLS[char]}"
    return None
