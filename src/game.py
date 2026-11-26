from src.ghost.g_personality import Blinky, Pinky, Inky, Clyde
from typing import TypeAlias
import random
import time

from src.player.player import Player, TICK
from src.ghost.ghost import ModeCycle, Ghost, EATEN, FRIGHTENED
from src.renderer.renderer import Renderer
from src.renderer.loader import LevelData, load_level
from src.renderer.banner import Banner
from src.renderer.game_over import GameOver
from src.renderer.sprites import score_sprites
from src.config import Config

FRIGHTENED_TIME = 6.0     # seconds ghosts stay frightened after a super pacgum
GHOST_TICK = TICK * 80 / 75   # ghosts move at 75/80 of Pac-Man's speed
PACGUM_P = 10
S_PACGUM_P = 50
GHOST_P = 200   # first ghost of a frightened time; doubles for each next

ON_GOING, WIN, LOST, ENDED, DEAD = 0, 1, 2, 3, 4
GAME_STATUS: TypeAlias = int

# What on_frame is doing. Everything except PLAYING is a short sequence on a
# frozen screen (nothing moves, the level's clock is paused), then the game
# goes on (EATING) or the level ends (DYING, CLEARED).
PLAYING, DYING, EATING, CLEARED = 0, 1, 2, 3
PHASE: TypeAlias = int
DEATH_FREEZE = 1.0        # seconds frozen before the death animation
DEATH_FRAME_TIME = 0.12   # seconds per frame of pacman_death_1 to _11
DEATH_FRAMES = 11
EAT_FREEZE = 1.0          # seconds the eaten ghost's points are shown
CLEAR_FREEZE = 0.5        # level cleared: seconds frozen before the flashing
CLEAR_FLASH = 1.0         # then seconds of walls flashing blue/white
FLASH_TIME = 0.2          # seconds per blue or white step of the flashing


class Game:
    def __init__(self, config: Config) -> None:
        self.config: Config = config
        self.levels: list[LevelData] = []
        self.level: int = 0
        self.score: int = 0
        self.super: bool = False
        self.cheats: bool = False
        self.result: GAME_STATUS = ON_GOING
        self.last: float = 0.0        # time of the last frame
        self.level_time: float = 0.0  # when the level's time runs out
        self.ghosts: dict[str, Ghost] = {}
        self.f_time_left: float = 0.0
        self.eats: int = 0
        self.phase: PHASE = PLAYING
        self.phase_time: float = 0.0  # seconds since the phase started
        self.end_result: GAME_STATUS = ON_GOING  # result after CLEARED
        self.eaten_ghost: str = ""    # EATING: hidden while its points show
        self.popup: tuple[list[str], tuple[float, float]] | None = None
        # CHASE/SCATTER cycle shared by all ghosts, restarted every level
        self.cycle: ModeCycle = ModeCycle()

        # Level 1 uses the config seed, the others a random one (subject VI.1).
        # Own generator: MazeGenerator calls random.seed(), which would make
        # the shared random module give the same "random" seeds every game.
        self.rng = random.Random()
        for index, level in enumerate(config.levels):
            seed = config.seed if index == 0 else self.rng.randrange(1, 2 ** 31)
            self.levels.append(load_level(level.width, level.height, seed))

        # Created once, here, so its lives carry over between levels and
        # deaths (run() only gives it a new level and puts it at the start).
        self.player: Player = Player(self.levels[self.level], config.lives)

    @property
    def time_left(self) -> float:
        return self.level_time - time.monotonic()

    def on_key(self, code: int) -> None:
        # Called by the renderer once per key (ESC never gets here: the
        # renderer closes the window itself). Only save what was asked for
        # here; the game reacts to it in on_frame.
        #
        # CHEATS: not written yet, the design is up to you. Whatever it is,
        # see CHANGES.md, "Where the cheats can plug in". In short:
        # - Check the cheat keys HERE, BEFORE self.player.on_key(code), and
        #   return when it was a cheat key, so it's never also a move.
        # - Keys already taken: arrows, WASD (and uppercase), C.
        # - Remember the cheat in an attribute (self.cheats is already
        #   passed to renderer.draw(), which needs a bool for "CHEATS ON").
        # - What a cheat changes (skip the level, add a life...) goes in
        #   on_frame, which has the level, the player and the renderer.
        # TEMPORARY (testing): N skips the level. Eating every dot makes the
        # next frame see the level as cleared (flash, then next level).
        if code in (ord("n"), ord("N")):
            if self.phase == PLAYING:
                self.levels[self.level].pacgums.clear()
                self.levels[self.level].super_pacgums.clear()
            return
        self.player.on_key(code)

    def on_frame(self, renderer: Renderer) -> None:
        now = time.monotonic()
        dt = now - self.last
        self.last = now
        level = self.levels[self.level]
        if self.phase != PLAYING:
            self.phase_time += dt
            self.level_time += dt    # the level's clock doesn't run either
            self.frozen_frame()
            return

        # Where Pac-Man was before moving, to catch a ghost passing through him
        player_before = self.player.coords
        self.player.update(dt)

        if self.player.coords in level.pacgums:
            level.pacgums.remove(self.player.coords)
            self.score += PACGUM_P
        elif self.player.coords in level.super_pacgums:
            level.super_pacgums.remove(self.player.coords)
            self.score += S_PACGUM_P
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

        for name, ghost in self.ghosts.items():
            ghost_before = ghost.coords
            ghost.update(dt, self.player.coords, self.player.direction,
                         self.cycle.mode)
            same_tile = ghost.coords == self.player.coords
            # Swapped tiles in the same tick: they passed through each other
            swapped = (ghost.coords == player_before
                       and ghost_before == self.player.coords)
            if not (same_tile or swapped) or ghost.mode == EATEN:
                continue
            if ghost.mode == FRIGHTENED:
                # Points double for each ghost eaten during one frightened time
                points = GHOST_P * 2 ** self.eats
                self.score += points
                self.eats += 1
                ghost.mode = EATEN
                # Freeze: the ghost and Pac-Man disappear and its points show
                # where it was; then the game goes on and its eyes appear.
                # (One ghost per frame: another one on the same tile is
                # eaten on the first frame after the pause.)
                self.start_phase(EATING)
                self.eaten_ghost = name
                self.popup = (score_sprites(min(points, 1600), "ghost"),
                              ghost.position)
                self.frozen_frame()
                return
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

        self.draw()

    def draw(self, *, show_player: bool = True, hide_ghosts: bool = False,
             death_frame: int | None = None, white_walls: bool = False,
             paused: bool = False) -> None:
        """Draw the current state (the keywords are for the pauses)."""
        hidden = list(self.ghosts) if hide_ghosts else [self.eaten_ghost]
        self.renderer.draw(self.player, self.ghosts, self.score,
                           self.player.lives, self.level + 1, self.time_left,
                           self.cheats,
                           self.f_time_left if self.super else 0.0,
                           show_player=show_player, hidden_ghosts=hidden,
                           death_frame=death_frame, popup=self.popup,
                           white_walls=white_walls, paused=paused)

    def start_phase(self, phase: PHASE) -> None:
        """Begin one of the pauses (DYING, EATING, CLEARED)."""
        self.phase, self.phase_time = phase, 0.0

    def frozen_frame(self) -> None:
        """One frame of the current pause: draw it, end it when it's over.

        Nothing moves during a pause: only the time since it started
        (self.phase_time) decides what is shown.
        """
        t = self.phase_time
        if self.phase == EATING:
            if t < EAT_FREEZE:
                self.draw(show_player=False, paused=True)
                return
            # Back to the game: the ghost reappears, as eyes going home
            self.phase, self.eaten_ghost, self.popup = PLAYING, "", None
            self.draw()
        elif self.phase == DYING:
            if t < DEATH_FREEZE:
                self.draw(paused=True)
                return
            frame = int((t - DEATH_FREEZE) / DEATH_FRAME_TIME) + 1
            if frame <= DEATH_FRAMES:
                self.draw(hide_ghosts=True, death_frame=frame, paused=True)
                return
            self.player.lives -= 1
            self.result = LOST if self.player.lives <= 0 else DEAD
            self.renderer.stop()
        elif self.phase == CLEARED:
            if t < CLEAR_FREEZE + CLEAR_FLASH:
                flashing = t >= CLEAR_FREEZE
                white = (flashing
                         and int((t - CLEAR_FREEZE) / FLASH_TIME) % 2 == 0)
                self.draw(show_player=False, hide_ghosts=True,
                          white_walls=white, paused=True)
                return
            self.result = self.end_result
            if self.result == WIN:
                self.level += 1
            self.renderer.stop()

    def run(self) -> None:
        """Play every level in order, then show the game over screen.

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
        - All Renderers share one MLX connection (see renderer.py), so
          there is nothing else to create or clean up.
        """
        while (self.result != ENDED):
            self.result = ON_GOING
            level = self.levels[self.level]
            # Same Player (same lives), back at the start of this level
            self.player = Player(level, self.player.lives)
            # Fresh ghosts, one per corner. DEAD also comes back here, so a
            # death restarts the level with the dots already eaten still gone.
            corners = level.ghost_starts
            blinky = Blinky(level, corners[0], GHOST_TICK, self.rng)
            self.ghosts = {
                "blinky": blinky,
                "pinky": Pinky(level, corners[1], GHOST_TICK, self.rng),
                "inky": Inky(level, corners[2], GHOST_TICK, self.rng, blinky),
                "clyde": Clyde(level, corners[3], GHOST_TICK, self.rng),
            }
            self.super = False
            self.f_time_left = 0.0
            self.eats = 0
            self.phase, self.phase_time = PLAYING, 0.0
            self.eaten_ghost, self.popup = "", None

            Banner(Renderer(self.levels[self.level]),
                   f"LEVEL {self.level + 1}", "READY!").run()
            self.renderer: Renderer = Renderer(self.levels[self.level])
            self.cycle = ModeCycle()
            self.last = time.monotonic()
            self.level_time = self.last + self.config.level_max_time

            self.renderer.run(self.on_frame, self.on_key)
            if self.result == ON_GOING:
                return
            elif self.result == LOST:
                break
        won = self.result != LOST
        # TODO: put name in high scores (None means ESC was pressed)
        name: str | None = GameOver(  # noqa: F841 (used once saved)
            Renderer(self.levels[self.level]), won, self.score).run()
