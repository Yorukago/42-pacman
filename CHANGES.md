# Changes since commit `35b0a4f` (temporary notes)

Everything that changed since the HUD/screens commit (`35b0a4f`): what
changed in the renderer, loader and screens and why, how the player, game and
ghosts work, and **where cheats plug in** (section 8). Delete this file once
it has been read.

**Short version:**
- The game is playable: levels, dots, super dots, 4 ghosts with their own
  movement, frightened/eaten ghosts, deaths, game over and victory.
- Sprites are **PNG files** in `assets/sprites/`, loaded by name. Text uses a
  **PNG font**, drawn into the image like the sprites.
- Windows **scale to the screen** (1080p and 4K), keeping sprites and text
  crisp.
- Several renderer bugs are fixed: a crash when a second window opened, the
  HUD text piling up, and keys only counting when released.
- Every screen (`menu.py`, `banner.py`, `game_over.py`, `highscores.py`,
  `instructions.py`) works as before; only how they are drawn changed.
- Cheats aren't written yet; section 8 lists exactly where each one goes.

---

## 1. Project structure and tools

- **Folders:** the screens and the renderer are in `src/renderer/`, the
  player in `src/player/`, the ghosts in `src/ghost/`, the game in
  `src/game.py`. Imports are `from src.renderer.renderer import Renderer`,
  `from src.renderer.loader import load_level`, etc.
- **uv:** `make install` runs `uv sync`; every other rule runs through
  `uv run`. `mlx` and `mazegenerator` are installed from the wheels in
  `vendor/` (the `mlx` on PyPI is an unrelated package).
- **mypy** skips `mlx` and `mazegenerator` (they have no type information),
  so `make lint` and `make lint-strict` work.
- **`src/messages.py`:** `warning("...")` and `error("...")` print a colored
  `[WARNING]`/`[ERROR]` tag then normal text, to stderr. Every message in
  the project uses them.
- **`assets/sprites/`:** every sprite and font character, as PNG files.

---

## 2. The renderer (`src/renderer/renderer.py`)

### 2.1 One image for the whole window
The image covers the **whole window**: the maze and the HUD bar under it.
Everything, text included, is drawn into it, then shown with one
`mlx_put_image_to_window` per frame. MLX's own text (`mlx_string_put`) is no
longer used: its font can't be scaled, and text drawn on the window piled up
and flickered.

### 2.2 Fast frames: walls and dots are saved pictures
- **Walls** never change during a level, so they are drawn **once** and the
  pixels kept (`_maze`). There is one saved picture per wall color (blue,
  and white for the level-cleared flash).
- **Dots** are drawn once into a copy of that (`_board`). When a dot is
  eaten, only its tile is repainted; anything else redraws them all.
- Every frame starts by copying that board, then draws the super dots
  (they blink), ghosts, player, points popup and HUD on top.
- A frame takes about 1-2 ms to draw (5-10 ms including showing it).

### 2.3 Looks
- **Walls are hollow:** an outline in blue on the very dark blue floor
  (`BACKGROUND`), the "42" too. They flash white when a level is cleared.
- **Dots** are white-beige (`DOT_COLOR`); **super dots** blink slowly
  (`SUPER_DOT_BLINK`).
- Colors and animation speeds are constants at the top of the file.

### 2.4 Sprites (see also `src/renderer/sprites.py`)
- Every sprite is `assets/sprites/<name>.png`; `sprites.SPRITE_NAMES` lists
  them all. **`load_sprites()`** loads every one when the game starts and
  stops with one `[ERROR]` per missing/broken file, before any window opens.
- PNGs must be **RGBA** (not indexed/palette, not interlaced): MLX can't
  load the other kinds.
- How a sprite is drawn:
  1. `_pixels(name)`: the loaded sprite, a grid of colors (`None` =
     transparent). Loaded once per program, shared by every window.
  2. `_turned_sprite(name, direction)`: Pac-Man's walk is drawn facing right
     and turned for the other directions (cached).
  3. `_sprite_runs(pixels, scale)`: scaled, and grouped into runs of
     same-colored pixels on a row, so drawing is one fill per run (cached).
  4. `_blit` (top-left corner) / `_sprite` (centered on a tile): drawn, with
     optional **recoloring** `{art color: new color}`.
  5. `_sprite_row(names, ...)`: several sprites side by side as one, for
     points like 1000 = `score_fruit_1` + `score_fruit_000`.
- **Recoloring by key color** (exact colors only): every
  `sprites.GHOST_BODY_KEY` pixel in a ghost sprite takes that ghost's color
  (`GHOST_COLORS`, in the order of the game's ghosts dict).
  `sprites.FRIGHTENED_BLINK` recolors the frightened sprite for its warning
  blink.
- **Animations:** Pac-Man's walk plays frames 1, 2, 3, 2... only while he
  moves, so he keeps his last frame against a wall. Ghosts alternate 2
  frames. Eaten ghosts are blinking eyes. Animations stop during the game's
  freezes (`paused=True`).

### 2.5 Text: the PNG font
- One 8x8 PNG per character: `font_A`...`font_Z`, `font_0`...`font_9`, and
  `font_colon`, `font_exclamation`, etc. for symbols (the full list is
  `FONT_SYMBOLS` in `sprites.py`). They are drawn in white
  (`sprites.TEXT_KEY`), which is recolored to each text's color.
- **`_text(x, y, color, text, scale)`** draws a string, in capitals; a
  character with no sprite (like a space) leaves a gap.
- **HUD** (`_hud`): the text scale follows the sprites' scale (smaller if
  the widest row wouldn't fit); the HUD bar is as tall as its text needs.
- **Screens** (`_screen`): each one is a list of `(text, color)` lines,
  centered, as big as fits the window. Every `draw_menu`, `draw_highscores`,
  `draw_game_over`, `draw_pause`, `draw_instructions` and `draw_banner` now
  just builds its lines (same text and colors as before) and calls it. They
  still only redraw when what they show changed.

### 2.6 Scaling to the screen (1080p and 4K)
- `best_cell_size(level)` asks MLX for the screen size and picks the biggest
  tile size that's a **multiple of 16** whose window (maze + HUD) fits in
  90% of the screen (`SCREEN_FILL`). Sprites (16x16 art) are then drawn a
  whole number of times bigger, so they stay crisp. `Renderer(level)` uses
  it by default; `Renderer(level, cell_size=32)` forces a size.
- Walls and the HUD grow with the tiles. Examples: a 21x21 maze gets 32 px
  tiles on 1080p and 80 px on 4K; a 10x10 maze gets 80 px and 160 px.
- MLX has no fullscreen, so this is the closest.

### 2.7 `draw()`: what the game passes
```python
draw(player, ghosts, score, lives, level_number, time_left, cheats,
     frightened_left, *, show_player=True, hidden_ghosts=(),
     death_frame=None, popup=None, white_walls=False, paused=False)
```
- `player` and `ghosts` are the game's objects (the ghosts dict); the
  renderer reads `position`, `prev_coords`, `coords`, `direction`, `mode`.
- `cheats`: `True` shows **CHEATS ON** in the HUD.
- `frightened_left`: seconds of frightened time left, for the blink.
- The keywords are for the freezes: hiding the player/ghosts, a death
  frame, a points popup (`(sprite names, tile)`), white walls, pausing the
  animations.

### 2.8 Fixes
- **Crash when a second window opened:** every `Renderer` used to create and
  release its own MLX connection; after `mlx_release`, the next window
  segfaulted as soon as it drew text (no traceback, only `make: Error 139`).
  Now there is **one connection for the whole program** (`_connection`),
  never released; each screen still gets its own window.
- **Keys only counted when released:** this MLX's `mlx_key_hook` fires on
  key **release**. `run()` now hooks the key **press** event instead
  (`mlx_hook` event 2), so a turn pressed early counts right away.

### 2.9 Rules for creating screens
(Also in the docstring of `Game.run`.)
- One `Renderer` = one window = one `run()`. When its loop ends, `run()`
  destroys that window, so every screen gets a **new** `Renderer`:
  `Banner(Renderer(level), ...)`.
- Create each `Renderer` right before running it: the window opens in
  `__init__`.
- Pass the level being played, so every window has the same size.
- `run()` returns on `stop()`, ESC or the window's X button: set the
  result **before** calling `stop()` to know why it ended.

---

## 3. The loader (`src/renderer/loader.py`)
- **Start tile:** the player starts on the open tile **closest to the
  middle**. Before, in even-sized mazes from 14 up the middle was inside the
  "42" (closed on all sides), so those levels were unplayable. The
  self-test (`uv run python -m src.renderer.loader`) checks 84 sizes.
- **The generator's warning is hidden** (`redirect_stdout`); the config
  prints one clear warning per level too small for the "42" instead.
- **`LevelData.get_walls(tile)`** returns the directions that have a wall,
  e.g. `(NORTH, WEST)`. `Direction` is the type of `NORTH`, `EAST`...
- Checked: every wall is closed from both sides, and every tile outside the
  "42" is reachable, so a normal wall check is enough.

---

## 4. Config and parser
- **Seeds:** level 1 uses `config.seed`; the other levels get a random seed
  each game (the subject asks for random mazes after level 1). The game uses
  its own `random.Random()`, because the maze generator calls `random.seed`
  on Python's shared one.
- **One bad value no longer resets the whole config:** a bad key falls back
  to its own default, a bad level is skipped, with one `[ERROR]` each.
  Invalid JSON or an unreadable file uses all the defaults. JSON errors say
  the line and column.
- `levels` needs at least 1 level, and sizes at least 2x2 (smaller mazes
  break the generator).

---

## 5. The player (`src/player/player.py`)
- `on_key(code)` only remembers the direction asked for (arrows and WASD,
  any case).
- `update(dt)` moves **one tile every `TICK`** seconds (0.16):
  - he goes straight by himself; **every turn needs a key**, pressed
    possibly a few tiles early (kept until it can be taken, then forgotten);
  - he **never turns back**, except in a dead end;
  - at a wall with no usable key, he waits.
- `position` is where to **draw** him: it slides between `prev_coords` and
  `coords` as the tick timer fills, for smooth walking. The game logic only
  uses the whole tiles in `coords`.

---

## 6. The ghosts (`src/ghost/`)

### 6.1 `ghost.py`: what all ghosts share
- `Ghost` is an abstract class: movement, the timer, walls, modes and
  respawning are shared; each ghost class only writes `choose(...)`, which
  picks a direction while chasing.
- **Modes:** `CHASE`, `SCATTER`, `FRIGHTENED`, `EATEN`.
  - **`ModeCycle`:** the CHASE/SCATTER timer (`CYCLES`), **one per level for
    all ghosts**, owned by the game.
  - `FRIGHTENED` and `EATEN` belong to each ghost, so one can be eaten while
    the others are still frightened.
- **Movement rules:** never turn back, except in a dead end or on the first
  move after a mode change (then turning back is *allowed*, not forced).
- **Shared moves:** `scatter()` (back to its corner, then wander near it),
  `frightened()` (random), `towards(dirs, target)`, `towards_home(dirs)`
  (real walking distance, so walls can't trap it).
- **Eaten:** eyes rush home (`EATEN_SPEEDUP` times faster), wait there
  `RESPAWN_DELAY` seconds (and until Pac-Man isn't on that tile), then come
  back normal.
- `follows_scatter()`: a ghost can opt out of scattering (Blinky when
  `angry`).

### 6.2 `g_personality.py`
`Blinky`, `Pinky`, `Inky`, `Clyde`: each one's `choose`.

---

## 7. The game (`src/game.py`)

### 7.1 Each frame (`on_frame`)
1. `dt` = time since the last frame.
2. The player moves; dots and super dots are eaten (points:
   `PACGUM_P`, `S_PACGUM_P`).
3. A super dot makes every non-eaten ghost `FRIGHTENED` for
   `FRIGHTENED_TIME` seconds; the CHASE/SCATTER cycle pauses meanwhile.
4. Each ghost moves; then **collisions**: same tile, or swapped tiles in
   the same tick.
   - frightened ghost: eaten, points double each time (`GHOST_P`);
   - eaten ghost: nothing;
   - normal ghost: death.
5. All dots gone: the level is cleared.
6. `draw()`.

### 7.2 Freezes (`phase`)
Everything except `PLAYING` is a short sequence where nothing moves and the
level clock is paused (`frozen_frame`):

| Phase | What happens |
|---|---|
| `DYING` | 1 s frozen, ghosts disappear, 11 death frames, a life is lost, the level restarts (dots eaten stay eaten) or game over |
| `EATING` | 1 s: the eaten ghost and Pac-Man hidden, its points shown; then the game goes on and its eyes appear |
| `CLEARED` | characters hidden, 0.5 s frozen, walls flash for 1 s, next level |

The timings are constants at the top of `game.py`.

### 7.3 The whole game (`run`)
For each level: a new `Player` (same lives), new ghosts in the corners, a
`LEVEL n / READY!` banner, then the level. After the last level (or the
last life), the game over screen. Its name isn't saved yet.

### 7.4 Temporary: N skips the level
In `Game.on_key`, marked **TEMPORARY**: pressing N removes every dot, so the
next frame sees the level as cleared. It's a stand-in for the level-skip
cheat; replace it when the cheats exist.

---

## 8. Adding the cheats

Nothing is decided about how the cheats are built; this is where they
connect, so any design fits.

### 8.1 What exists today
- `src/cheats.py`: a `Cheats` class that only toggles `enabled` with C. Its
  `on_key` returns `True` when it used the key. **Nothing uses it yet.**
- `Game` has `self.cheats: bool = False`, passed to `renderer.draw()`:
  `True` shows **CHEATS ON** in the HUD.
- The temporary N level skip (7.4).

### 8.2 Keys already taken
| Key | Used by |
|---|---|
| arrows, WASD (both cases) | moving |
| ESC | the renderer: closes the window (never reaches `on_key`) |
| C | `cheats.py` (the toggle, not wired in yet) |
| N | the temporary level skip |

Any other letter: `ord("x")` gives its code. Accept the capital too, for
Caps Lock.

### 8.3 Where each cheat connects

**The key:** in `Game.on_key`, **before** `self.player.on_key(code)`, and
`return` when it was a cheat key (the N skip shows the pattern). Remember
the cheat in an attribute set up in `Game.__init__` (`self.cheats` is
already there). Only act while `self.phase == PLAYING`, so a cheat can't
break a freeze.

| Cheat (subject VI.5) | Where it acts | How |
|---|---|---|
| **Level skip** | `Game.on_key` | what N does now: clear `pacgums` and `super_pacgums`; the clear sequence follows |
| **Extra lives** | anywhere | `self.player.lives += 1` (the HUD shows it) |
| **Invincibility** | `on_frame`, the ghost loop | the last branch ("A normal ghost") starts `DYING`: skip it while invincible (`continue`) |
| **Ghost freeze** | `on_frame`, the ghost loop | don't call `ghost.update(...)` while frozen (collisions still run, so decide if frozen ghosts can still kill) |
| **Increased speed** | `player.py` | `TICK` is a constant used in `update` and `position`; make it an attribute (e.g. `self.tick`) that `Game` can lower. `GHOST_TICK` is computed from `TICK` when the game starts, so the ghosts keep their speed |
| **CHEATS ON** in the HUD | `Game.draw` | pass `True` as `cheats` while cheat mode is on |

### 8.4 Won't it break the ghosts?
No, as long as cheats act in `Game`: `Game` decides whether ghosts move and
handles collisions, so `Ghost` never needs to know about cheats, and the
cheats never need the ghosts' code.

---

## 9. Still to do / known issues
- **Fruits:** the sprites (`fruit_1`-`8`, fruit scores) and
  `sprites.score_sprites` / `FRUIT_POINTS` exist; the mechanics are being
  written.
- **The time limit:** the HUD shows it, but nothing happens at 0.
- **Highscores** aren't saved: the name typed after a game over is ignored
  (the `noqa: F841` in `game.py` is temporary).
- **Blinky's `angry`** is never turned on.
- **Cheats** (section 8).
- **`make lint`:** flake8 reports long lines and blank-line spacing in
  `src/ghost/`, `game.py` and `player.py`.
- **`data/config.json`** has test levels (up to 1000x1000), not real ones.
- **Text:** with one width per character, narrow ones like `:` leave space
  around them.
