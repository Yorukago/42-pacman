# Changes since your last commit (temporary notes for Yoru)

This covers everything changed since your commit `35b0a4f` (Nov 1): what was
changed in **your files** and why, what **Ricardo** built (player and game
loop), and **where the cheats can plug into the game**, however you decide to
make them. Delete this file once you've read it.

**Short version:**
- Your screens still work the same way. Nothing in `menu.py`, `banner.py`,
  `game_over.py`, `highscores.py`, `instructions.py` or `hud.py` changed
  except the import paths.
- `renderer.py` got three fixes: faster frames, the HUD text no longer piles
  up, and a **crash when opening a second window** is gone.
- `loader.py`: the player no longer starts inside the "42", and there's a new
  `LevelData.get_walls()` method.
- The game can now be played: `make run CONFIG=data/config.json` goes through
  every level, with a banner before each one and the game over screen at the
  end. Ghosts and dying aren't done yet.
- `make lint` and `make lint-strict` both pass.

---

## 1. Project structure (commit `d18f008`)

- **Files moved:** your screens and the renderer moved from `src/` into
  `src/renderer/`, so imports are now `from src.renderer.renderer import
  Renderer`, `from src.renderer.loader import load_level`, and so on. The new
  folders `src/renderer/` and `src/player/` have an `__init__.py`.
- **`src/pacman.py` was deleted.** It only had an empty `Pacman` class. The
  game now lives in `src/game.py`.
- **The Makefile uses uv.** `make install` runs `uv sync`, and every other
  rule runs through `uv run`. The test rules (`make menu`, `make demo`...)
  point to the new paths, e.g. `uv run python -m src.renderer.menu`.
- **`pyproject.toml`:** `mlx` and `mazegenerator` are now dependencies,
  installed from the wheels in `vendor/`. This matters because the `mlx` on
  PyPI is an unrelated package (Apple's machine learning library). mypy now
  skips both packages, since they have no type information. Before, `mypy
  --strict` reported an error on each import.

---

## 2. Changes to `src/renderer/renderer.py`

### 2.1 The walls are drawn once, not every frame
**Before:** `draw()` filled everything black and called `_walls()` on every
frame, which is hundreds of `_rect` calls for walls that never change.

**Now:** `__init__` draws the black background and the walls once, then
saves those pixels:
```python
self._rect(0, 0, self.width, self.height, BLACK)
self._walls()
self.background = bytes(self.buffer)
```
Each frame starts by copying them back with one line,
`self.buffer[:] = self.background`. That also erases last frame's Pac-Man,
ghosts and eaten dots, so nothing else changed.

**Results:** the picture is **exactly the same** (the pixels match byte for
byte), but frames are much faster:

| Maze | Before | After |
|---|---|---|
| 10x10 | 3.8 ms | 2.3 ms |
| 21x21 | 13.9 ms | 6.4 ms |
| 30x30 | 32.8 ms | 12.2 ms |

At 30x30 the old version was too slow for 60 frames per second (about
16 ms per frame).

**Watch out:** the saved walls belong to the level given to
`Renderer(level)`. If you ever change `renderer.level` on an existing
renderer, the old walls stay on screen. Creating a new `Renderer` per level,
which the game does, is fine.

### 2.2 The HUD text no longer piles up
**The bug:** the image only covers the maze, and the HUD text is written
directly on the window, in the bar below. Nothing ever erased that bar, so
every frame wrote the new score and time **on top of the old text**, and the
digits became unreadable as they changed. The text was also redrawn every
frame, which made it flicker.

**The fix:**
- **A black image the size of the bar,** `self.hud_img`, made in
  `__init__`. It's filled with opaque black, because an empty image is
  invisible (alpha = 0).
- **`draw()` only redraws the HUD when it changed,** using your
  `last_screen` check from the menus with the state
  `("game", rows, cheats)`. When the text changes, it puts the black image
  over the bar (which erases the old text) and then writes the new text. It
  also redraws when the window was uncovered or after a menu.
- **`run()` destroys `hud_img`** with the other image.

In a test over 60 frames, the HUD was erased and redrawn **once** when
nothing changed, and once each time the score or time changed.

**Watch out:** `draw()` now `return`s early, after the maze but before the
HUD text, when the HUD hasn't changed. If you add something to `draw()`,
put it **before** the HUD part. The old
`self.last_screen = None  # so menus redraw when we return` line is gone: the
menus still redraw, because `("game", ...)` is never equal to a menu's state.

### 2.3 The crash when opening a second window
**The bug:** every `Renderer` called `mlx_init()`, and `run()` ended with
`mlx_release()`. After a release, **any window opened later segfaulted as
soon as it drew text** (in `mlx_string_put`). It's a crash in MLX's C code,
so Python printed no traceback, only `make: *** Error 139`.

It never showed up before because each screen file opens only one window
when run on its own (`make menu`, `make demo`...). The game is the first
code that opens several in a row: banner → level → banner → ... I tested
your last commit and it crashes the same way, so it isn't from these other
changes.

**The fix: one MLX connection for the whole program.**
```python
_shared: tuple[Mlx, object] | None = None

def _connection() -> tuple[Mlx, object]:
    global _shared
    if _shared is None:
        lib = Mlx()
        _shared = (lib, lib.mlx_init())
    return _shared
```
- **`__init__`** uses `self.lib, self.mlx = _connection()` instead of
  creating its own.
- **Each screen still gets its own window and images,** and `run()` still
  destroys them when its loop ends.
- **`mlx_release()` is never called.** The system cleans up the connection
  when the program exits.

**Tested in real windows:** banner → level → banner → level → banner →
level → game over screen, each closing by itself, with no crash. `make run`
now gets past the first banner.

### 2.4 Small things
- `self.last_screen` is typed `tuple[object, ...] | None` (`--strict` wants
  to know what the tuple contains).
- The `src.renderer.loader` import is split over two lines (line length).

---

## 3. Changes to `src/renderer/loader.py`

### 3.1 The player started inside the "42"
**The bug:** `start = (width // 2, height // 2)` didn't check whether that
tile is `SOLID`. In square mazes with an **even size from 14 up**, the
middle is part of the "42", so Pac-Man started inside a block closed on all
four sides and could never move. With the default levels, **14, 16 and 18
were unplayable.** Odd sizes were fine, because the middle is in the gap
between the 4 and the 2.

**The fix:** start on the open tile closest to the middle:
```python
middle_x, middle_y = width // 2, height // 2
start = min(((x, y) for y in range(height) for x in range(width)
             if walls[y][x] != SOLID),
            key=lambda tile: (abs(tile[0] - middle_x)
                              + abs(tile[1] - middle_y)))
```
- **The distance** is steps sideways plus steps up/down. If the middle is
  open, it's 0 away and wins, so **odd sizes start exactly where they did**
  (15x15 is still `(7, 7)`, 21x21 still `(10, 10)`).
- **Even sizes** now start next to the "42": 14x14 at `(6, 7)`, 16x16 at
  `(7, 8)`...
- **On a tie,** `min` keeps the first one it finds, so the start is always
  the same for a given maze.
- **The self-test** (`uv run python -m src.renderer.loader`) now also checks
  84 mazes: every width from 3 to 30, square and with heights 10 and 15.

### 3.2 The generator's warning is hidden
For mazes smaller than **14x10**, the generator prints `MazeGenerator
Warning: maze is too small to add '42' in it` **every time** it makes one.
With the default levels that's 4 lines each time a game starts. `load_level`
now hides it:
```python
with contextlib.redirect_stdout(io.StringIO()):
    walls = MazeGenerator((width, height), perfect=False, seed=seed).maze
```
`io.StringIO()` is a fake file in memory, and `redirect_stdout` sends every
`print()` into it, only inside the `with` block. That's the generator's only
output, so nothing else is lost. The config prints a clearer message instead
(section 4).

### 3.3 New: `LevelData.get_walls()` and `Direction` (by Ricardo)
```python
Direction: TypeAlias = int     # NORTH, EAST, SOUTH or WEST

def get_walls(self, tile: tuple[int, int]) -> tuple[Direction, ...]:
    """Return what directions a wall is at from a tile"""
```
`level.get_walls((3, 5))` returns the directions that have a wall, e.g.
`(1, 8)` for north + west. The player uses it to check moves, and the ghosts
can use it too. It was checked against all 441 tiles of a 21x21 maze.

### 3.4 Also checked: walls are consistent
In 420 generated mazes, every wall is closed from **both** sides, and every
border tile has its outer wall. So a normal wall check is enough to stop
Pac-Man from walking into the "42" or out of the maze.

---

## 4. Config, parser and messages

### 4.1 Seeds (subject VI.1)
The subject says the first level uses a fixed seed and *"each subsequent
level is composed of a maze randomly generated"*. So `Game` uses
`config.seed` for level 1 and a random seed for every other level.

**One catch:** `MazeGenerator` calls `random.seed(...)` on Python's shared
`random` module, which resets it every time a maze is made. With the shared
module, the "random" levels came out **identical every game**. `Game` uses
its own `random.Random()` instead, which the generator can't reset. In a
test, two games had the same level 1 and different levels 2 to 10.

`seed` now has `ge=1`: the generator treats `0` as "pick any random maze",
which would make level 1 random too.

### 4.2 One clear warning for small levels (`config.py`)
A `@model_validator(mode="after")` on `Config` prints one line per level
smaller than **14x10** (`FT_MIN_WIDTH, FT_MIN_HEIGHT`), then continues. The
level is still played, just without the "42":
```
[WARNING] level 2 (11x11) is too small for the '42' (needs at least 14x10), it will have no '42'
```

### 4.3 One bad value no longer resets the whole config (`parser.py`)
**Before:** any invalid value gave you **every** default.

**Now** (the subject says *"clamp to safe defaults, log a clear message, and
continue"*), `parser()` validates, removes **only** what's invalid with one
message each, and validates again until it passes:
- **A bad key** (e.g. `"lives": -5`) uses its own default, and every other
  key is kept.
- **A bad level** is skipped, and the other levels are still played.
- **If no level is left** (or `levels` is empty), it uses the default
  levels. `levels` has `min_length=1` for that, because an empty list would
  have crashed the game.
- **Unknown keys are ignored** (pydantic does that).
- **Invalid JSON, an unreadable file, or a file that isn't a `{...}`
  object** still use all the defaults. JSON errors now say the line and
  column. To keep those right, `remove_comments` leaves an empty line where
  a comment was instead of removing it.

```
[ERROR] lives: Input should be greater than or equal to 1 (got -5), using 3
[ERROR] level 2, width: Input should be a valid integer, ... (got 'big'), this level is skipped
[ERROR] config.json is not valid JSON (Expecting property name ... at line 5, column 1), using all the defaults
```

### 4.4 `src/messages.py` (new)
```python
warning("...")   # yellow [WARNING], then normal text
error("...")     # red [ERROR], then normal text
```
Only the tag is colored now (before, the whole line was yellow), and they
print to stderr. Every message in the project uses them, including
"Interrupted, aborting..." in `pac-man.py`. Run `uv run python -m
src.messages` to see both.

---

## 5. What Ricardo built

### 5.1 `src/player/player.py`: the player
- **`on_key(code)`** only remembers the direction asked for, in
  `self.wanted`. Arrows and WASD (lowercase and uppercase) are supported.
- **`update(dt)`** moves Pac-Man **one tile every `TICK` (0.20 s)**:
  1. adds `dt` to `self.timer`, and does nothing until it reaches `TICK`
     (then subtracts `TICK`, so leftover time isn't lost);
  2. if the wanted direction has no wall, that becomes the current
     direction. That's how pressing a turn early works: he keeps going until
     the turn opens, then takes it;
  3. moves one tile in the current direction if there's no wall there.
- **`self.coords`** is a `(x, y)` tuple of ints, which goes straight into
  `renderer.draw()`. **`self.lives`** is carried from level to level.

**Tested:** every key moves the right way, and with random keys on 20 mazes
(10,000 updates) he never went through a wall.

### 5.2 `src/game.py`: the game
**Each frame (`on_frame`):**
1. `dt` = time since the last frame, from `time.monotonic()`;
2. `player.update(dt)`;
3. **eating:** if Pac-Man's tile is in `pacgums` or `super_pacgums`, the dot
   is removed and the score goes up by `points_per_pacgum` /
   `points_per_super_pacgum`. A super pacgum also sets `self.super = True`
   (for the ghosts later);
4. **level won** when both sets are empty: `self.result` is set to `WIN`
   (or `ENDED` on the last level), then `renderer.stop()`;
5. `renderer.draw(...)` with the player, the ghost starts, the score, lives,
   level number, time left and the cheats flag.

**The whole game (`run`)**, for each level:
1. a new `Player` (same lives as before);
2. `Banner(Renderer(level), "LEVEL n", "READY!").run()`;
3. a new `Renderer` for the level, and the timers are reset;
4. `renderer.run(...)`, then `self.result` says why it ended: `ON_GOING`
   means the user quit (ESC/X), so return without the game over screen;
   `LOST` stops the levels (nothing sets it yet); otherwise the next level.

After the last level: `GameOver(Renderer(level), won, score).run()`, which
returns the name typed (or `None` on ESC). **Saving it to the highscores
file is still a TODO.**

The levels are all generated once, in `Game.__init__`, so nothing slow
happens between two windows.

### 5.3 `pac-man.py`
`main()` reads the config, creates a `Game` and runs it. Before, it only
printed the config.

### 5.4 How screens are created (the rules)
These are also in the docstring of `Game.run`:
- **One `Renderer` = one window = one `run()`.** When the loop ends,
  `run()` destroys the window, so a `Renderer` can never run twice. Every
  screen gets a new one: `Banner(Renderer(level), ...)`.
- **Create each `Renderer` right before running it.** The window opens in
  `__init__`, so creating it early leaves an empty window behind the screen
  that's showing.
- **Pass the level being played,** so all windows have the same size.
- **`run()` blocks** until `stop()`, ESC or the window's X. ESC and X also
  end it, so set `self.result` **before** calling `stop()` to know why it
  ended.

---

## 6. Where the cheats can plug in

The cheats aren't written yet, and **how to make them is up to you**. This
section is only a guide to the places in `Game` where they can connect, so
whatever design you pick, it fits without rewriting the game loop. The
comment in `Game.on_key` points here.

**What exists today:**
- `src/cheats.py` has a `Cheats` class that only toggles `enabled` with the
  C key. Its `on_key` returns `True` when it used the key. Nothing uses it
  yet.
- `Game` has `self.cheats: bool = False`, which nothing changes. It's only
  passed to `renderer.draw()`, which shows "CHEATS ON" when it's `True`.

You can build on `Cheats`, replace it, or do something else entirely.
i recomend replacing the bool with the cheats class instance and inside it have the bool
so it can be passed to draw().

### 6.1 The four places in `Game` a cheat can connect
Every cheat needs some of these, whatever the design:

| What | Where in `Game` | Why there |
|---|---|---|
| **Reading the key** | `on_key(code)` | every key goes through it. Check cheat keys **before** `self.player.on_key(code)`, and `return` when it was a cheat key, so it's never also a move |
| **Remembering it** | an attribute set up in `__init__`, e.g. `self.cheats` | `on_key` and `on_frame` both need it. `self.cheats` is already passed to `draw()`, so it's a natural place |
| **Doing what it changes** | `on_frame` | it runs every frame and has the level, the player, the score and the renderer |
| **Showing it's on** | the last argument of `renderer.draw()` | it only needs a `bool`: `True` shows "CHEATS ON" in the HUD |

So a design that only fits these four places can be added to `Game`
without changing how the levels, the player or the screens work.

For example, if you go with an object, the shape would be:
```python
def on_key(self, code: int) -> None:
    if <your cheats>.handles(code):      # whatever name/design you choose
        return
    self.player.on_key(code)
```
and the `bool` for `draw()` comes from whatever your design stores.

### 6.2 Keys that are already taken
- **Arrows:** `65361` to `65364`
- **WASD:** `119 97 115 100`, and with Shift/Caps Lock `87 65 83 68`
- **C:** `99` and `67` (the current cheat toggle in `src/cheats.py`)
- **ESC** never reaches `on_key`: the renderer closes the window itself.

For any other letter, `ord("n")` gives its code. Accept the uppercase one
too (`ord("N")`) so it works with Caps Lock.

### 6.3 Where each cheat from the subject would act
This is where each suggested cheat (subject VI.5) touches the game, not how
to store it:

| Cheat | What it changes in `Game` | Ready? |
|---|---|---|
| **Level skip** | the same thing as clearing the level in `on_frame`: set `self.result`, call `self.renderer.stop()`, `return`. That code is only in one place now, so it could become a small method that both use | yes |
| **Extra lives** | `self.player.lives` (it carries over to the next level) | yes |
| **Increased speed** | how often the player moves: `TICK` in `player.py` is a constant now, so it needs to become an attribute (e.g. `self.tick`) that `Game` can change | needs that small change |
| **Invincibility** | the ghost collision check: skip losing a life while it's on | not yet: the collision isn't written |
| **Ghost freeze** | the ghosts' `update` calls in `on_frame`: skip them while it's on | not yet: the ghosts aren't written |

### 6.4 Will it break the ghosts?
No, as long as the cheats act in `Game` and not inside the ghosts:
- **The ghosts don't need to know about cheats.** `Game` decides whether to
  call their `update` (freeze) and handles the collision (invincibility),
  so `Ghost` doesn't need to import anything from the cheats.
- **The cheats don't need the ghosts either.** They only change what
  `Game` does.

---

## 7. Still to do / known issues
- **Ghosts:** they're drawn at their starting corners and don't move yet.
  No death, no frightened mode. `self.super` is set but never turned off.
- **`LOST` is never set,** so you can't lose a game yet.
- **Running out of time** isn't handled. The HUD shows the time, but nothing
  happens at 0. The team still needs to decide what should happen (lose a
  life? the game?).
- **Highscores aren't saved.** The name from `GameOver` is ignored (the
  `noqa: F841` in `game.py` is temporary).
- **The window closes and reopens** between screens (one window per
  screen). A single window for the whole game would need one `run()` and a
  window sized for the biggest level, which is a bigger change to all the
  screens.
- **`Banner` closes on any key, including ESC,** and returns nothing, so the
  game can't tell "skip" from "quit".
- **`mlx_key_hook` may fire on key release** (it does in classic minilibx),
  which can make movement feel slightly late. `mlx_hook(win, 2, 1, ...)`
  (KeyPress) would fix it if it does.
- if its not too annoying we can change the window mechanics to one windows that
  fullscreens (might be to hard)
