*This project has been created as part of the 42 curriculum by jzorreta, rsao-pay.*

# Pac-Man

## Description

A Pac-Man game written in Python with the MiniLibX (`mlx`). The goal is to eat
every pacgum of a maze while avoiding four ghosts, then move on to the next
level. Mazes come from an assigned A-Maze-ing package.

To skip jargon and actually play the game (its restricted <3): https://yorukago.itch.io/42-pacman

Features:

- Multiple levels, with score and lives carried from one to the next
- Four ghosts with different behaviors
- Super pacgums that make the ghosts edible
- Main menu, instructions, pause menu, game over and victory screens
- A time limit per level, and bonus fruits
- Persistent top 10 highscores
- Sound effects and background sounds (with `paplay`)
- Cheat mode for peer review
- PNG sprites and font, with windows that scale to the screen size

## Instructions

Requirements: Python 3.10 or later, [uv](https://docs.astral.sh/uv/), and a
graphical display (X11 or XWayland). Yes, you need a screen to play.
For sound, `paplay` (part of PulseAudio's utilities, also works with
PipeWire); without it the game runs silently.

```sh
make install                      # install the dependencies
make run                          # play with data/config.json
make run CONFIG=path/to/file.json # play with another config
```

From the sources, the program takes the config file as its argument:
`python3 pac-man.py config.json` (inside the virtualenv).

| Command | Effect |
|---|---|
| `make run-free` | Run with `--free-turns`: Pac-Man can turn back anywhere |
| `make run-fps` | Run with `--fps`: print the frame rate once a second |
| `make debug` | Run under `pdb` |
| `make lint` / `make lint-strict` | Run `flake8` and `mypy` |
| `make clean` / `make fclean` | Remove caches / also the virtualenv and build |
| `make dist` | Build a standalone executable, `dist/pac-man` |

### Controls

| Key | Action |
|---|---|
| Arrows or WASD | Move; choose a menu option |
| Enter | Confirm a menu option or a highscore name |
| ESC | Pause the game |

Pac-Man keeps moving in his current direction, and only turns back in a dead
end. When the time runs out, a life is lost and the level restarts.

### Cheat mode

Press `C` during a game to turn cheat mode on or off. While it is on:

| Key | Cheat |
|---|---|
| `I` | Invincibility (on/off) |
| `F` | Freeze the ghosts (on/off) |
| `X` | Double speed (on/off) |
| `N` | Skip the level |
| `L` | Add a life |

## Configuration

The game reads a JSON file. Lines starting with `#` or `//` are comments.

```json
{
    "highscore_filename": "data/scores.json",
    "levels": [
        {"width": 15, "height": 15},
        {"width": 20, "height": 20}
    ],
    "lives": 3,
    "seed": 4242,
    "level_max_time": 90,
    "points_per_pacgum": 10,
    "points_per_super_pacgum": 50
}
```

| Key | Meaning | Default | Minimum |
|---|---|---|---|
| `highscore_filename` | Where highscores are saved | `data/scores.json` | |
| `levels` | Maze size of each level, in order | 10 levels, 10x10 to 19x19 | 1 level, 2x2 |
| `lives` | Lives at the start | `3` | `1` |
| `seed` | Maze seed of the first level | `4242` | `1` |
| `level_max_time` | Time per level, in seconds | `90` | `1` |
| `points_per_pacgum` | Points for a pacgum | `10` | `0` |
| `points_per_super_pacgum` | Points for a super pacgum | `50` | `0` |

Ghost points are not configurable: they are always 200, 400, 800 and 1600,
like the original, since each value has its own score sprite.

Errors never stop the game:

- An invalid value falls back to its default, with a message.
- An invalid level is skipped.
- A missing file or invalid JSON uses every default.
- Unknown keys are ignored.

Mazes smaller than 14x10 are played without the "42" pattern.

## Highscore

The 10 best scores are kept with the player's name (up to 10 letters, digits or
spaces), entered on the game over or victory screen. They are loaded at start
and written after each game and on quit.

JSON was chosen because it is readable, needs no extra service, and can be
validated with pydantic, which the project already uses for the configuration.
A missing or broken file only produces a message: the game starts with an empty
list. Each entry has a UUID, so identical names and scores stay distinct.

The standalone executable saves to `$XDG_DATA_HOME/pacman/scores.json`
(`~/.local/share/pacman/scores.json` by default).

## Sound

`src/sound.py` plays each sound with `paplay`, so the game needs no audio
library. `play_sound("name")` starts `paplay assets/sounds/name.wav` and
returns at once; a background thread waits for it to end, so the game loop
never waits for a sound.

| File | When |
|---|---|
| `level_start.wav` | Start of a level; nothing moves until it ends |
| `pacman_wa.wav`, `pacman_ka.wav` | Pac-Man's steps, one per cell, in turn |
| `ghost_walk.wav` | Ghosts chasing (looped) |
| `ghost_scatter.wav` | Ghosts going to their corners (looped) |
| `ghost_frightened.wav` | Ghosts frightened (looped) |
| `eat_ghost.wav` | A ghost is eaten |
| `eat_fruit.wav` | A fruit is eaten |
| `death.wav` | Death animation |
| `cheat.wav` | Cheat mode turned on, or a cheat used |

- Only one ghost sound plays at a time, chosen by the ghosts' mode. It is
  started again when it ends, so it loops.
- Moving sounds stop whenever the game freezes (death, ghost eaten, level
  cleared, pause), and every sound stops when the program quits.
- Without `paplay`, or with a sound file missing, the game prints one
  warning and goes on without that sound.

## Maze Generation

`src/renderer/loader.py` calls the assigned package once per level:

```python
MazeGenerator((width, height), perfect=False, seed=seed).maze
```

- `perfect=False` gives loops, which Pac-Man needs to escape the ghosts.
- Each cell is a bit mask of its walls (1 north, 2 east, 4 south, 8 west).
- Level 1 uses the configured seed; the following levels use random seeds.
- A maze is generated only when its level is reached.

The loader then places the four ghosts and super pacgums in the corners,
Pac-Man on the open cell closest to the middle, and pacgums everywhere else.
The package is used unmodified, from `vendor/`. If it fails, the program
stops with an error message.

## Implementation

- **Game loop:** `Game.on_frame` moves Pac-Man and the ghosts, handles eating
  and collisions, then draws. Level start, death, ghost eaten and level
  cleared are short frozen phases. Everything is timed with the real time
  between frames, so the speed doesn't depend on the frame rate. The level's
  clock stops during the frozen phases and the pause screen.
- **Movement:** the logic works on whole cells, one per tick (Pac-Man 5 cells
  a second, ghosts 85% of that); the sprites slide between them for smooth
  animation. Pac-Man goes straight by himself, a turn pressed early is kept
  until it is possible, and he only turns back in a dead end.
- **Collisions:** Pac-Man and a ghost (or fruit) touch when the places they
  are drawn are less than 0.65 cell apart, not when they share a cell.
- **Ghosts:** they alternate between chase and scatter on one timer shared by
  all four (chase 7 s, scatter 2 s, chase 7, scatter 2, chase 5, scatter 2,
  then chase), and use a breadth-first search to measure walking distance
  around walls. They never turn back, except in a dead end or right after
  their mode changes. Frightened ghosts move at random; eaten ones go home
  as eyes, three times faster, and come back after 5 seconds.

| Ghost | Chase behavior |
|---|---|
| Blinky | Heads for Pac-Man. With 20% of the pacgums left he gets angry: as fast as Pac-Man, and he stops scattering |
| Pinky | Aims four cells ahead of Pac-Man |
| Inky | Aims using both Pac-Man's and Blinky's positions |
| Clyde | Chases when far, returns to his corner when close |

- **Scoring:** by default 10 points per pacgum and 50 per super pacgum. Ghosts
  give 200, doubling for each ghost eaten during the same frightened time
  (up to 1600). Fruits give 100 to 5000 points.
- **Fruits:** one appears about every 15 seconds, at least 6 cells (walking)
  away from Pac-Man, and stays for 9 to 11 seconds. Each one is worth more
  than the last.
- **Rendering:** each frame is drawn into one image. Walls and pacgums are
  cached, and sprites are scaled by whole numbers to stay sharp.

## General Software Architecture

| Module | Content |
|---|---|
| `pac-man.py` | Entry point, main menu loop, highscore file |
| `src/parser.py` | Command line and config file reading |
| `src/config.py` | `Config`, `Level` and `Highscores` models |
| `src/game.py` | `Game` (rules and game loop) and `Levels` (maze cache) |
| `src/player/` | `Player` |
| `src/ghost/` | `Ghost` base class, `ModeCycle`, the four ghosts |
| `src/fruits.py` | `Fruit` |
| `src/cheats.py` | `Cheats` toggles |
| `src/sound.py` | `play_sound`, `stop_sound` (with `paplay`) |
| `src/messages.py` | Warning and error messages |
| `src/renderer/` | `Renderer`, maze loader, sprites, HUD and screens |

```
pac-man.py -> parser -> Config
     |
     +-> menus (Menu, Instructions, HighscoresMenu)
     +-> Game -> Levels -> loader -> MazeGenerator
              -> Player, Ghost x4, Fruit, Cheats
              -> sound -> paplay
              -> Renderer -> sprites
```

`Game` owns the game objects and passes them to `Renderer`, which only reads
and draws them. Each screen uses its own `Renderer` window, and all windows
share one MLX connection.

## Project Management

The work was split by area at the start: jzorreta on rendering and art,
rsao-pay on game logic and ghost AI. Both researched the original game to stay
faithful to it.

Team organization, timeline and the problems found along the way are in
[project_management/](project_management/README.md).

## Resources

- [The Pac-Man Dossier](https://pacman.holenet.info/), game rules and ghost
  behavior
- [MiniLibX documentation](https://harm-smits.github.io/42docs/libs/minilibx)
- [Python documentation](https://docs.python.org/3/)
- [pydantic documentation](https://docs.pydantic.dev/)
- [PyInstaller documentation](https://pyinstaller.org/en/stable/)

### Use of AI

AI was used to help with the documentation, to understand how to use the MLX
library, which has little documentation of its own, and to write some of the
rendering code (`src/renderer/`).
