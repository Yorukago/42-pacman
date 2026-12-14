from src.config import Highscores
from src.renderer.renderer import Renderer

KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER = 65362, 65364, 65293, 65421
KEY_W, KEY_S = 119, 115


class Menu:
    """The main menu."""

    def __init__(self, renderer: Renderer,
                 highscores: Highscores) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        self.renderer = renderer
        self.highscores = highscores
        self.options = ["START GAME", "VIEW HIGHSCORES", "INSTRUCTIONS",
                        "QUIT"]
        self.selected = 0
        self.choice: str | None = None

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the screen."""
        renderer.draw_menu(self.options, self.selected, self.highscores)

    def on_key(self, code: int) -> None:
        """Move the selection, or pick it with Enter."""
        if code in (KEY_UP, KEY_W):
            self.selected = (self.selected - 1) % len(self.options)
        elif code in (KEY_DOWN, KEY_S):
            self.selected = (self.selected + 1) % len(self.options)
        elif code in (KEY_ENTER, KEY_KP_ENTER):
            self.choice = self.options[self.selected]
            self.renderer.stop()

    def run(self) -> str | None:
        """Run until Enter/ESC. Returns the chosen option, or None."""
        self.renderer.run(self.on_frame, self.on_key)
        return self.choice


class PauseMenu(Menu):
    """Pause menu: same keys as the main menu, different options and screen.

    run() returns "RESUME", "MAIN MENU", or None (ESC, which also means
    resume).
    """

    def __init__(self, renderer: Renderer) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        super().__init__(renderer, Highscores())
        self.options = ["RESUME", "MAIN MENU"]

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the screen."""
        renderer.draw_pause(self.options, self.selected)


if __name__ == "__main__":
    import sys
    from src.renderer.loader import load_level
    if "pause" in sys.argv:
        print(PauseMenu(Renderer(load_level())).run())
    else:
        scores = Highscores()
        for name, score in (("YORU", 12000), ("RICARDO", 9500), ("BOB", 300)):
            scores.add_score(name, score)
        print(Menu(Renderer(load_level()), scores).run())
