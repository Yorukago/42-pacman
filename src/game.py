from typing import TypeAlias
import random
import time

from src.player.player import Player
from src.renderer.renderer import Renderer
from src.renderer.loader import LevelData, load_level
from src.renderer.banner import Banner
from src.renderer.game_over import GameOver
from src.config import Config


ON_GOING, WIN, LOST, ENDED = 0, 1, 2, 3
GAME_STATUS: TypeAlias = int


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

        # Level 1 uses the config seed, the others a random one (subject VI.1).
        # Own generator: MazeGenerator calls random.seed(), which would make
        # the shared random module give the same "random" seeds every game.
        rng = random.Random()
        for index, level in enumerate(config.levels):
            seed = config.seed if index == 0 else rng.randrange(1, 2 ** 31)
            self.levels.append(load_level(level.width, level.height, seed))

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
        self.player.on_key(code)

    def on_frame(self, renderer: Renderer) -> None:
        now = time.monotonic()
        dt = now - self.last
        self.last = now
        self.player.update(dt)

        if self.player.coords in self.levels[self.level].pacgums:
            self.levels[self.level].pacgums.remove(self.player.coords)
            self.score += self.config.points_per_pacgum
        elif self.player.coords in self.levels[self.level].super_pacgums:
            self.levels[self.level].super_pacgums.remove(self.player.coords)
            self.super = True
            self.score += self.config.points_per_super_pacgum

        level = self.levels[self.level]
        if len(level.pacgums) == 0 and len(level.super_pacgums) == 0:
            if self.level == len(self.levels) - 1:
                self.result = ENDED
                self.renderer.stop()
                return
            else:
                self.result = WIN
                self.level += 1
                self.renderer.stop()
                return

        self.renderer.draw(self.player.coords, level.ghost_starts,
                           self.score, self.player.lives, self.level + 1,
                           self.time_left, self.cheats)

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
            if self.level == 0:
                self.player = Player(self.levels[self.level],
                                     self.config.lives)
            else:
                self.player = Player(self.levels[self.level],
                                     self.player.lives)
            Banner(Renderer(self.levels[self.level]),
                   f"LEVEL {self.level + 1}", "READY!").run()
            self.renderer: Renderer = Renderer(self.levels[self.level])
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
