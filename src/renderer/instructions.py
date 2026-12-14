from src.renderer.renderer import Renderer

# Lines are at most 24 characters so they fit even the smallest window
# (10 tiles * 24 pixels = 240 pixels = 24 letters). ALL-CAPS lines are
# drawn as headings, an empty string is a blank line.
LINES = [
    "HOW TO PLAY",
    "",
    "CONTROLS",
    "ARROWS or WASD: move",
    "ESC: pause",
    "",
    "RULES",
    "Eat all pacgums to",
    "clear the level",
    "Big pacgums make the",
    "ghosts edible",
    "Ghosts cost you a life",
    "Beat the clock!",
    "Clear all levels to win!",
    "Fruits give bonus points",
    "",
    "CHEATS",
    "C: cheat mode on or off",
    "I F X: safe, freeze, fast",
    "N: skip level  L: +1 life",
    "",
    "CONFIG",
    "pac-man config.json",
]


class Instructions:
    """Screen with the controls, rules and options."""

    def __init__(self, renderer: Renderer) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        self.renderer = renderer

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the screen."""
        renderer.draw_instructions(LINES)

    def on_key(self, code: int) -> None:
        """Close the screen on any key."""
        self.renderer.stop()

    def run(self) -> None:
        """Show the screen until a key is pressed."""
        self.renderer.run(self.on_frame, self.on_key)


if __name__ == "__main__":
    from src.renderer.loader import load_level
    Instructions(Renderer(load_level())).run()
