from random import Random
from src.renderer.loader import Direction, LevelData, NORTH, EAST, WEST, SOUTH
from src.ghost.ghost import Ghost, FRIGHTENED, EATEN
from src.player.player import TICK

# Blinky gets angry when this part of the level's pacgums (super ones too)
# is left, or less: 0.2 = the last 20%.
ANGRY_LEFT = 0.2
# Angry, he moves as fast as Pac-Man (other ghosts: 85% of that). Not
# faster: he always takes the shortest way, so faster would make him
# impossible to escape. Pac-Man can still outrun him around loops.
ANGRY_TICK = TICK     # seconds per tile


class Blinky(Ghost):
    """
    Blinky (red) is the most straightforward and aggressive.
    He targets Pac-Man's current tile directly.

    When ANGRY_LEFT of the level's pellets or less remain (angry mode, the
    arcade's "Cruise Elroy"):

        Blinky's speed increases.
        He no longer alternates between chase/scatter.
        He directly hunts Pac-Man continuously.

    Frightened or eaten, he behaves like any ghost. Game calls
    update_anger() every frame, so after a death he is angry again at once.

    This design makes the game tenser as you near maze completion
    your main hunter literally speeds up the closer you get to victory.
    """

    def __init__(self, level_data: LevelData, corner: tuple[int, int],
                 tick: float, rng: Random) -> None:
        """Create Blinky, not angry yet."""
        super().__init__(level_data, corner, tick, rng)
        self.angry: bool = False

    def update_anger(self, left: int, total: int) -> None:
        """Angry once left pellets are ANGRY_LEFT of total, or fewer."""
        self.angry = left <= total * ANGRY_LEFT

    @property
    def move_time(self) -> float:
        """Seconds per tile: shorter when angry (not frightened or eaten)."""
        if self.angry and self.mode not in (FRIGHTENED, EATEN):
            return min(self.tick, ANGRY_TICK)
        return super().move_time

    def follows_scatter(self) -> bool:
        """Whether he still scatters (not when angry)."""
        return not self.angry

    def choose(self, dirs: tuple[Direction, ...],
               player_pos: tuple[int, int],
               player_dir: Direction) -> Direction:
        """Pick the direction, among dirs, to take while chasing."""
        return self.towards(dirs, player_pos)


class Pinky(Ghost):
    """
    Pinky (pink) is a little more complex.
    He targets the tile that is four tiles in front of Pac-Man.

    If the target tile calculated by Pinky falls behind Pac-Man,
    Pinky will turn right before he reaches Pac-Man in an attempt to get
    behind him.
    For this reason, when Pinky approaches Pac-man, a player can jiggle the
    control back and forth,
    a technique known as head faking, to make Pinky turn away.
    """

    @staticmethod
    def get_right(dir: Direction) -> Direction:
        """The direction to the right of dir."""
        if dir == NORTH:
            return EAST
        elif dir == EAST:
            return SOUTH
        elif dir == SOUTH:
            return WEST
        elif dir == WEST:
            return NORTH
        else:
            return dir

    def choose(self, dirs: tuple[Direction, ...],
               player_pos: tuple[int, int],
               player_dir: Direction) -> Direction:
        """Pick the direction, among dirs, to take while chasing."""
        target = player_pos
        for _ in range(4):
            target = self.get_tile(target, player_dir)
        if (self.distance(self.coords, target)
                < self.distance(self.coords, player_pos)):
            right = self.get_right(self.direction)
            dir = right if right in dirs else self.towards(dirs, target)
        else:
            dir = self.towards(dirs, target)
        return dir


class Inky(Ghost):
    """
    Inky (cyan) is the most complex - his target tile depends on both Pac-Man
    and Blinky.

    The algorithm:

        Take a point two tiles ahead of Pac-Man's current direction.
        Draw a vector from Blinky's position to that point.
        Double that vector - the end point becomes Inky's target tile.

    This means Inky's behavior depends on Blinky's proximity.
    When Blinky is far, Inky may act timid;
    when Blinky is close, he joins the pursuit from unexpected angles.

    In practice, Inky's unpredictability adds chaos to the maze
    you can't memorize his pattern easily.
    """

    def __init__(self, level_data: LevelData, corner: tuple[int, int],
                 tick: float, rng: Random, blinky: Blinky) -> None:
        """Create Inky, who needs Blinky to pick a target."""
        super().__init__(level_data, corner, tick, rng)
        self.blinky = blinky

    def choose(self, dirs: tuple[Direction, ...],
               player_pos: tuple[int, int],
               player_dir: Direction) -> Direction:
        """Pick the direction, among dirs, to take while chasing."""
        target = player_pos
        for _ in range(2):
            target = self.get_tile(target, player_dir)
        x = (target[0] - self.blinky.coords[0]) * 2
        y = (target[1] - self.blinky.coords[1]) * 2
        target = (self.blinky.coords[0] + x, self.blinky.coords[1] + y)
        return self.towards(dirs, target)


class Clyde(Ghost):
    """
    Clyde (orange) alternates between chasing Pac-Man and wandering.

    His rule:

        If more than 8 tiles away, he behaves like Blinky (targets Pac-Man).
        If within 8 tiles, he retreats to his corner.

    Clyde's back-and-forth pattern can lure players into traps.
    While he seems less aggressive, his unpredictability often ruins "safe
    patterns" during longer games.
    """

    def choose(self, dirs: tuple[Direction, ...],
               player_pos: tuple[int, int],
               player_dir: Direction) -> Direction:
        """Pick the direction, among dirs, to take while chasing."""
        if self.distance(self.coords, player_pos) > 8:
            return self.towards(dirs, player_pos)
        else:
            return self.scatter(dirs)
