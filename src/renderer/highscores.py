from src.config import Highscores
from src.renderer.renderer import Renderer


class HighscoresMenu:
    """Full-screen top 10: a list of (name, score), best first."""

    def __init__(self, renderer: Renderer,
                 highscores: Highscores) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        self.renderer = renderer
        self.highscores = highscores

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the screen."""
        renderer.draw_highscores(self.highscores)

    def on_key(self, code: int) -> None:
        """Close the screen on any key."""
        self.renderer.stop()

    def run(self) -> None:
        """Show the screen until a key is pressed."""
        self.renderer.run(self.on_frame, self.on_key)


if __name__ == "__main__":
    import sys
    from src.renderer.loader import load_level
    # "python -m src.highscores empty" shows the no-scores version
    scores = Highscores()
    if "empty" not in sys.argv:
        for name, score in (("YORU", 12000), ("RICARDO", 9500), ("BOB", 300)):
            scores.add_score(name, score)
    HighscoresMenu(Renderer(load_level(10, 10)), scores).run()
