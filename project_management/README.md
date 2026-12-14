# Project Management

## Team organization

The work was split by area at the start:

| Member | Initial area |
|---|---|
| jzorreta | Rendering and part of the art |
| rsao-pay | Game logic and ghost AI |

Both members researched how the original game behaves, so that this version
would stay as faithful to it as possible.

The areas overlapped as the project went on, as the timeline shows.

## Timeline

Dates taken from the git history.

| Date (2026) | jzorreta | rsao-pay |
|---|---|---|
| Oct 15 | Repository setup | |
| Oct 31 - Nov 1 | MLX renderer, menus, HUD and end screens | Config parser |
| Nov 22 - 23 | | Reorganization and `uv`, player movement, game loop, renderer fixes |
| Nov 26 | | Sprites, window scaling, animations, config warnings |
| Dec 3 | Cheat mode, style and lint fixes | |
| Dec 4 | | Fruits, collision fix, highscores, pause screen |
| Dec 12 - 13 | Final cleanups and fixes | |
| Dec 14 | Missing display and Ctrl+C fixes, documentation | |

## Problems found and fixed

| Problem | Fix |
|---|---|
| Opening a second window crashed | One MLX connection shared by all windows |
| HUD text piled up and flickered | Everything is drawn into one image per frame |
| In some maze sizes, Pac-Man started inside the "42" | Start on the open cell closest to the middle |
| One invalid config value reset the whole config | Only the invalid value falls back to its default |
| Nothing happened when the time limit ran out | A life is lost and the level restarts |
| Fruits could not be eaten | Touching a fruit adds its points |
| Highscores were only saved on quit | Saved after every game |
| A generator failure ended in a traceback | A clear error message |
| Starting without a display crashed (segmentation fault) | The display is checked first, with a clear error message |
| Ctrl+C printed a traceback and the game kept running | The window loop stops, then the game exits |
