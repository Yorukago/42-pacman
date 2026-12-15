from src.renderer.renderer import Renderer

KEY_ENTER, KEY_KP_ENTER, KEY_BACKSPACE = 65293, 65421, 65288
KEY_SPACE = 32
MAX_NAME = 10


class GameOver:
    """Final score screen, where the player types a name."""

    def __init__(self, renderer: Renderer, won: bool, score: int) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        self.renderer = renderer
        self.won, self.score = won, score
        self.name = ""
        self.done = False

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the screen."""
        renderer.draw_game_over(self.won, self.score, self.name)

    def on_key(self, code: int) -> None:
        """Edit the name, or confirm it with Enter."""
        if code in (KEY_ENTER, KEY_KP_ENTER) and self.name.strip():
            self.done = True
            self.renderer.stop()
        elif code == KEY_BACKSPACE:
            self.name = self.name[:-1]
        elif len(self.name) < MAX_NAME and 0 < code < 128:
            letter = chr(code)
            if letter.isalnum() or code == KEY_SPACE:
                self.name += letter.upper()

    def run(self) -> str | None:
        """Run until a name is confirmed. Returns it, or None on ESC."""
        self.renderer.run(self.on_frame, self.on_key)
        return self.name.strip() if self.done else None


if __name__ == "__main__":
    import sys
    from src.renderer.loader import load_level
    # "python -m src.game_over win" shows the victory version
    print(GameOver(Renderer(load_level()), "win" in sys.argv, 1230).run())
