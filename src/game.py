from src.ghost.g_personality import Blinky, Pinky, Inky, Clyde
from typing import TypeAlias
import random
import time

from src.player.player import Player, TICK
from src.ghost.ghost import (ModeCycle, Ghost, EATEN, FRIGHTENED, CHASE,
                             SCATTER)
from src.renderer.renderer import Renderer, KEY_ESC
from src.renderer.menu import (KEY_UP, KEY_DOWN, KEY_W, KEY_S, KEY_ENTER,
                               KEY_KP_ENTER)
from src.renderer.loader import LevelData, load_level
from src.renderer.banner import Banner
from src.renderer.game_over import GameOver
from src.renderer.sprites import score_sprites
from src.config import Config, Highscores
from src.cheats import Cheats
from src.fruits import Fruit
from src.sound import Sound, play_sound, stop_sound

FRIGHTENED_TIME = 6.0     # seconds ghosts stay frightened after a super pacgum
GHOST_SPEED = 0.85        # ghosts' speed, as a part of Pac-Man's
GHOST_TICK = TICK / GHOST_SPEED   # seconds per tile for the ghosts
# A ghost touches Pac-Man when their centers, where they are DRAWN, are
# closer than this (in tiles, on both axes). Both sprites are drawn 0.75
# of a tile wide (renderer.CHARACTER_SIZE) and fill most of it.
HIT_DISTANCE = 0.65
# Ghost points: 200 for the first ghost of a frightened time, doubled for
# each next one (200, 400, 800, 1600), like the arcade. A constant, not a
# config value: each of these four has its own score sprite.
GHOST_P = 200

ON_GOING, WIN, LOST, ENDED, DEAD, MENU = 0, 1, 2, 3, 4, 5
GAME_STATUS: TypeAlias = int

# What on_frame is doing. Everything except PLAYING is a short sequence on a
# frozen screen (nothing moves, the level's clock is paused), then the game
# goes on (EATING, STARTING) or the level ends (DYING, CLEARED).
# STARTING: the maze, Pac-Man and the ghosts show, frozen, until the level
# start jingle is over.
PLAYING, DYING, EATING, CLEARED, STARTING = 0, 1, 2, 3, 4
PHASE: TypeAlias = int
DEATH_FREEZE = 1.0        # seconds frozen before the death animation
DEATH_FRAME_TIME = 0.12   # seconds per frame of pacman_death_1 to _11
DEATH_FRAMES = 11
EAT_FREEZE = 1.0          # seconds the eaten ghost's points are shown
CLEAR_FREEZE = 0.5        # level cleared: seconds frozen before the flashing
CLEAR_FLASH = 1.0         # then seconds of walls flashing blue/white
FLASH_TIME = 0.2          # seconds per blue or white step of the flashing

# The ghosts' background sound, looped while the game moves: one at a time,
# by what they do (all ghosts share the mode, see ModeCycle)
GHOST_SOUNDS = {CHASE: "ghost_walk", SCATTER: "ghost_scatter",
                FRIGHTENED: "ghost_frightened"}

# The pause screen (ESC), drawn in the level's own window
PAUSE_OPTIONS = ["RESUME", "MAIN MENU"]


class Levels:
    """The levels' mazes, each generated the first time it is needed.

    Use it like a list: levels[i], len(levels). Generating a big maze takes
    a while (1000x1000: about 12 s), so making them all when the Game is
    created left the screen empty for that long before the menu. The
    seeds are still chosen up front, so the levels don't change.
    """

    def __init__(self, config: Config, rng: random.Random) -> None:
        """Choose every level's size and seed."""
        self.sizes = [(level.width, level.height) for level in config.levels]
        # Level 1 uses the config seed, the others a random one (VI.1)
        self.seeds = [config.seed if index == 0
                      else rng.randrange(1, 2 ** 31)
                      for index in range(len(self.sizes))]
        self.loaded: dict[int, LevelData] = {}

    def __getitem__(self, index: int) -> LevelData:
        """The maze of a level, generated on first use."""
        if index not in self.loaded:
            width, height = self.sizes[index]
            self.loaded[index] = load_level(width, height,
                                            self.seeds[index])
        return self.loaded[index]

    def __len__(self) -> int:
        """The number of levels."""
        return len(self.sizes)


class Game:
    """One game: its rules, state and loop, over every level."""

    def __init__(self, config: Config, highscores: Highscores, *,
                 free_turns: bool = False, fps: bool = False) -> None:
        """Set up a new game at the first level."""
        self.config: Config = config
        # --free-turns: Pac-Man may turn back anywhere (see Player)
        self.free_turns: bool = free_turns
        # --fps: print the frame rate once a second (see count_fps)
        self.fps: bool = fps
        self.fps_start: float = 0.0     # when the current second started
        self.fps_frames: int = 0        # frames drawn in it
        self.fps_worst: float = 0.0     # longest frame in it, in seconds
        self.level: int = 0
        self.score: int = 0
        self.super: bool = False
        self.cheats: Cheats = Cheats()
        self.result: GAME_STATUS = ON_GOING
        self.last: float = 0.0        # time of the last frame
        self.level_time: float = 0.0  # when the level's time runs out
        self.ghosts: dict[str, Ghost] = {}
        # Pacgums (super ones too) the level started with, for Blinky's
        # anger. Kept after a death: the level goes on, it doesn't restart.
        self.total_dots: int = 0
        self.f_time_left: float = 0.0
        self.eats: int = 0
        self.phase: PHASE = PLAYING
        self.phase_time: float = 0.0  # seconds since the phase started
        self.end_result: GAME_STATUS = ON_GOING  # result after CLEARED
        self.eaten_ghost: str = ""    # EATING: hidden while its points show
        # STARTING: the jingle playing (None: not started yet)
        self.start_sound: Sound | None = None
        self.phase_sound: bool = False   # the current phase's sound played
        self.waka: bool = False       # next step: "ka" (True) or "wa"
        self.popup: tuple[list[str], tuple[float, float]] | None = None
        # ESC pauses: nothing moves and the pause screen is drawn instead
        self.paused: bool = False
        self.pause_selected: int = 0  # index in PAUSE_OPTIONS
        # CHASE/SCATTER cycle shared by all ghosts, restarted every level
        self.cycle: ModeCycle = ModeCycle()

        # Own generator: MazeGenerator calls random.seed(), which would make
        # the shared random module give the same "random" seeds every game.
        self.rng = random.Random()
        # Each maze is only generated when its level is reached (see Levels)
        self.levels: Levels = Levels(config, self.rng)
        self.highscores = highscores

        # Created once, here, so its lives carry over between levels and
        # deaths (run() only gives it a new level and puts it at the start).
        self.player: Player = Player(self.levels[self.level], config.lives,
                                     free_turns)

    @property
    def time_left(self) -> float:
        """Seconds left to clear the level."""
        return self.level_time - time.monotonic()

    def on_key(self, code: int) -> None:
        """Handle a key: pause, cheat or move."""
        # Called by the renderer once per key (ESC never gets here: the
        # renderer closes the window itself). Only save what was asked for
        # here; the game reacts to it in on_frame.
        # The pause screen takes every key while it shows.
        if self.paused:
            self.pause_key(code)
            return
        if code == KEY_ESC:
            self.paused, self.pause_selected = True, 0
            self.stop_moving_sounds()
            return
        # Cheat keys come first, so they are never also a move.
        if self.cheats.on_key(code):
            if self.cheats.enabled:      # turned on, or a cheat toggled
                play_sound("cheat")
            return
        if self.cheats.enabled and self.phase == PLAYING:
            if code in (ord("n"), ord("N")):
                # Level skip: with every dot eaten, the next frame sees the
                # level as cleared (flash, then the next level).
                self.levels[self.level].pacgums.clear()
                self.levels[self.level].super_pacgums.clear()
                play_sound("cheat")
                return
            if code in (ord("l"), ord("L")):
                self.player.lives += 1
                play_sound("cheat")
                return
        self.player.on_key(code)

    def pause_key(self, code: int) -> None:
        """A key on the pause screen: up/down choose, Enter picks, ESC
        resumes."""
        if code in (KEY_UP, KEY_W):
            self.pause_selected = ((self.pause_selected - 1)
                                   % len(PAUSE_OPTIONS))
        elif code in (KEY_DOWN, KEY_S):
            self.pause_selected = ((self.pause_selected + 1)
                                   % len(PAUSE_OPTIONS))
        elif code == KEY_ESC:
            self.paused = False
        elif code in (KEY_ENTER, KEY_KP_ENTER):
            self.paused = False
            if PAUSE_OPTIONS[self.pause_selected] == "MAIN MENU":
                self.result = MENU
                self.renderer.stop()

    def count_fps(self, now: float, dt: float) -> None:
        """--fps: once a second, print how many frames were drawn.

        Also the longest frame (a stutter shows there, not in the average)
        and the tile size, which depends on the screen's resolution.
        """
        if self.fps_frames == 0:
            self.fps_start, self.fps_worst = now, 0.0
        else:
            self.fps_worst = max(self.fps_worst, dt)
        self.fps_frames += 1
        if now - self.fps_start >= 1.0:
            fps = (self.fps_frames - 1) / (now - self.fps_start)
            print(f"FPS {fps:5.1f}  worst frame "
                  f"{self.fps_worst * 1000:5.1f} ms  tiles "
                  f"{self.renderer.cell_size} px", flush=True)
            self.fps_frames = 0

    def on_frame(self, renderer: Renderer) -> None:
        """Advance the game by one frame and draw it."""
        now = time.monotonic()
        dt = now - self.last
        self.last = now
        if self.fps:
            self.count_fps(now, dt)
        level = self.levels[self.level]
        if self.paused:
            # Like the frozen phases: the level's clock doesn't run. dt
            # still counts here, so resuming doesn't make everything jump.
            self.level_time += dt
            renderer.draw_pause(PAUSE_OPTIONS, self.pause_selected)
            return
        if self.phase != PLAYING:
            self.phase_time += dt
            self.level_time += dt    # the level's clock doesn't run either
            self.frozen_frame()
            return

        # Time's up costs a life, and the level restarts with a new clock
        if self.time_left <= 0 and not self.cheats.invincible:
            self.start_phase(DYING)
            self.frozen_frame()
            return

        self.player.tick = TICK / 2 if self.cheats.fast else TICK
        before = self.player.coords
        self.player.update(dt)
        if self.player.coords != before:
            # One sound a tile, "wa" and "ka" in turn (each shorter than a
            # step, so it ends with the step)
            play_sound("pacman_ka" if self.waka else "pacman_wa")
            self.waka = not self.waka

        if self.player.coords in level.pacgums:
            level.pacgums.remove(self.player.coords)
            self.score += self.config.points_per_pacgum
        elif self.player.coords in level.super_pacgums:
            level.super_pacgums.remove(self.player.coords)
            self.score += self.config.points_per_super_pacgum
            # (Re)start the frightened time, and the ghost points doubling
            self.super = True
            self.f_time_left = FRIGHTENED_TIME
            self.eats = 0
            for ghost in self.ghosts.values():
                if ghost.mode != EATEN:        # eaten ones keep going home
                    ghost.mode = FRIGHTENED

        if self.super:
            # The CHASE/SCATTER cycle is paused while ghosts are frightened
            self.f_time_left -= dt
            if self.f_time_left <= 0.0:
                self.super = False
                self.eats = 0
                for ghost in self.ghosts.values():
                    if ghost.mode == FRIGHTENED:
                        ghost.mode = self.cycle.mode
        else:
            self.cycle.update(dt)

        self.ghost_sound()

        self.blinky.update_anger(
            len(level.pacgums) + len(level.super_pacgums), self.total_dots)
        for name, ghost in self.ghosts.items():
            if not self.cheats.frozen:
                ghost.update(dt, self.player.coords, self.player.direction,
                             self.cycle.mode)
            if not self.touching(ghost.position) or ghost.mode == EATEN:
                continue
            if ghost.mode == FRIGHTENED:
                # Points double for each ghost eaten during one frightened time
                points = GHOST_P * 2 ** self.eats
                self.score += points
                self.eats += 1
                ghost.mode = EATEN
                play_sound("eat_ghost")
                # Freeze: the ghost and Pac-Man disappear and its points show
                # where it was; then the game goes on and its eyes appear.
                # (One ghost per frame: another one on the same tile is
                # eaten on the first frame after the pause.)
                self.start_phase(EATING)
                self.eaten_ghost = name
                self.popup = (score_sprites(points, "ghost"),
                              ghost.position)
                self.frozen_frame()
                return
            if self.cheats.invincible:
                continue
            # A normal ghost: freeze, then the death animation. The life is
            # lost when it ends. Stop at the first one, so one frame can't
            # cost two lives.
            self.start_phase(DYING)
            self.frozen_frame()
            return

        if len(level.pacgums) == 0 and len(level.super_pacgums) == 0:
            # Cleared: freeze, flash the walls, then end the level
            last_level = self.level == len(self.levels) - 1
            self.end_result = ENDED if last_level else WIN
            self.start_phase(CLEARED)
            self.frozen_frame()
            return

        self.fruit.update(dt, self.player.coords)
        if self.fruit.on_maze and self.touching(self.fruit.coords):
            self.score += self.fruit.points
            self.fruit.on_maze = False
            play_sound("eat_fruit")
        self.draw()

    def ghost_sound(self) -> None:
        """Keep the ghosts' background sound going: the one for their mode.

        Called every frame: the sound is started again as soon as it ends
        (a loop), and the others are stopped when the mode changes.
        Frozen ghosts (cheat) make no sound.
        """
        if self.cheats.frozen:
            name = ""
        else:
            name = GHOST_SOUNDS[FRIGHTENED if self.super else self.cycle.mode]
        for other in GHOST_SOUNDS.values():
            if other != name:
                stop_sound(other)
        if name:
            play_sound(name, overlap=False)

    @staticmethod
    def stop_moving_sounds() -> None:
        """Stop the sounds of things moving (when everything freezes)."""
        stop_sound("pacman_wa")
        stop_sound("pacman_ka")
        for name in GHOST_SOUNDS.values():
            stop_sound(name)

    def touching(self, position: tuple[float, float]) -> bool:
        """Whether a sprite drawn at position touches Pac-Man's on screen.

        Uses where they are drawn (position: sliding between tiles), not
        their tiles: coords already is the NEXT tile as soon as a move
        starts, so comparing tiles caught him up to a tile too early.
        """
        player_x, player_y = self.player.position
        other_x, other_y = position
        return (abs(player_x - other_x) < HIT_DISTANCE
                and abs(player_y - other_y) < HIT_DISTANCE)

    def draw(self, *, show_player: bool = True, show_fruit: bool = True,
             hide_ghosts: bool = False, death_frame: int | None = None,
             white_walls: bool = False, paused: bool = False,
             blink_dots: bool = False) -> None:
        """Draw the current state (the keywords are for the pauses)."""
        hidden = list(self.ghosts) if hide_ghosts else [self.eaten_ghost]
        self.renderer.draw(self.player, self.ghosts, self.fruit, self.score,
                           self.player.lives, self.level + 1, self.time_left,
                           self.cheats.enabled,
                           self.f_time_left if self.super else 0.0,
                           show_player=show_player, show_fruit=show_fruit,
                           hidden_ghosts=hidden, death_frame=death_frame,
                           popup=self.popup, white_walls=white_walls,
                           paused=paused, blink_dots=blink_dots)

    def start_phase(self, phase: PHASE) -> None:
        """Begin one of the pauses (DYING, EATING, CLEARED, STARTING)."""
        self.phase, self.phase_time = phase, 0.0
        self.phase_sound = False
        if phase != PLAYING:
            self.stop_moving_sounds()     # nothing moves now

    def frozen_frame(self) -> None:
        """One frame of the current pause: draw it, end it when it's over.

        Nothing moves during a pause: only the time since it started
        (self.phase_time) decides what is shown.
        """
        t = self.phase_time
        if self.phase == STARTING:
            # Started on the first frame, so it plays with the maze showing
            if self.start_sound is None:
                self.start_sound = play_sound("level_start")
            if not self.start_sound.done:
                # Frozen, but the super dots blink as usual
                self.draw(paused=True, blink_dots=True)
                return
            self.phase, self.start_sound = PLAYING, None
            self.draw()
        elif self.phase == EATING:
            if t < EAT_FREEZE:
                self.draw(show_player=False, show_fruit=False, paused=True)
                return
            # Back to the game: the ghost reappears, as eyes going home
            self.phase, self.eaten_ghost, self.popup = PLAYING, "", None
            self.draw()
        elif self.phase == DYING:
            if t < DEATH_FREEZE:
                self.draw(paused=True)
                return
            if not self.phase_sound:
                self.phase_sound = True
                play_sound("death")      # with the animation, not the freeze
            frame = int((t - DEATH_FREEZE) / DEATH_FRAME_TIME) + 1
            if frame <= DEATH_FRAMES:
                self.draw(show_fruit=False, hide_ghosts=True,
                          death_frame=frame, paused=True)
                return
            self.player.lives -= 1
            self.result = LOST if self.player.lives <= 0 else DEAD
            self.renderer.stop()
        elif self.phase == CLEARED:
            if t < CLEAR_FREEZE + CLEAR_FLASH:
                flashing = t >= CLEAR_FREEZE
                white = (flashing
                         and int((t - CLEAR_FREEZE) / FLASH_TIME) % 2 == 0)
                self.draw(show_player=False, show_fruit=False,
                          hide_ghosts=True, white_walls=white, paused=True)
                return
            self.result = self.end_result
            if self.result == WIN:
                self.level += 1
            self.renderer.stop()

    def run(self) -> bool:
        """Play every level in order, then show the game over screen.

        Returns True if the player closed the window (quit the program),
        False to go back to the main menu (game over, or MAIN MENU on the
        pause screen).

        How screens are created (every screen, not only the game):
        - One Renderer = one window = one run(). When its loop ends, run()
          destroys that window, so a Renderer can never be run twice.
          Every screen gets a NEW Renderer: Banner(Renderer(level), ...).
        - Create each Renderer right before running it: the window opens in
          Renderer.__init__, not in run(), so creating it early leaves an
          empty window open behind the screen that is showing.
        - Pass the level being played, so every window has the same size.
        - run() blocks until renderer.stop(), ESC or the window's X button.
          ESC and X also end it, so self.result says WHY it ended: set it
          before calling stop(). If it is still ON_GOING, the user quit.
          (The game's own window doesn't close on ESC: it pauses.)
        - All Renderers share one MLX connection (see renderer.py), so
          there is nothing else to create or clean up.
        """
        while (self.result != ENDED):
            level = self.levels[self.level]
            # New level (or the first): new Fruit, its count back to the
            # first fruit. After a death (DEAD) the level restarts with the
            # same Fruit, so the count goes on; only the one showing goes.
            new_level = self.result != DEAD
            if new_level:
                self.fruit = Fruit(self.rng, level)
                self.total_dots = (len(level.pacgums)
                                   + len(level.super_pacgums))
            else:
                self.fruit.on_maze = False
            self.result = ON_GOING
            # Same Player (same lives), back at the start of this level
            self.player = Player(level, self.player.lives, self.free_turns)
            # Fresh ghosts, one per corner. DEAD also comes back here, so a
            # death restarts the level with the dots already eaten still gone.
            corners = level.ghost_starts
            self.blinky = Blinky(level, corners[0], GHOST_TICK, self.rng)
            self.ghosts = {
                "blinky": self.blinky,
                "pinky": Pinky(level, corners[1], GHOST_TICK, self.rng),
                "inky": Inky(level, corners[2], GHOST_TICK, self.rng,
                             self.blinky),
                "clyde": Clyde(level, corners[3], GHOST_TICK, self.rng),
            }
            self.super = False
            self.f_time_left = 0.0
            self.eats = 0
            # A new level waits for its jingle (STARTING); after a death the
            # level goes on at once.
            self.start_phase(STARTING if new_level else PLAYING)
            self.start_sound = None
            self.eaten_ghost, self.popup = "", None
            self.paused = False

            Banner(Renderer(self.levels[self.level]),
                   f"LEVEL {self.level + 1}", "READY!").run()
            self.renderer: Renderer = Renderer(self.levels[self.level])
            self.fps_frames = 0              # new window: count from zero
            self.renderer.esc_closes = False     # ESC pauses (see on_key)
            self.cycle = ModeCycle()
            self.last = time.monotonic()
            self.level_time = self.last + self.config.level_max_time

            self.renderer.run(self.on_frame, self.on_key)
            self.stop_moving_sounds()
            stop_sound("level_start")    # MAIN MENU or closed while it played
            if self.result == ON_GOING:
                return True              # the window was closed
            elif self.result == MENU:
                return False
            elif self.result == LOST:
                break
        won = self.result != LOST
        name: str | None = GameOver(
            Renderer(self.levels[self.level]), won, self.score).run()
        if name:
            self.highscores.add_score(name, self.score)
        return False
