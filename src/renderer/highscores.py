from src.renderer.renderer import Renderer


class Highscores:
    """Full-screen top 10: a list of (name, score), best first."""

    def __init__(self, renderer: Renderer,
                 highscores: list[tuple[str, int]]) -> None:
        self.renderer = renderer
        self.highscores = highscores

    def on_frame(self, renderer: Renderer) -> None:
        renderer.draw_highscores(self.highscores)

    def on_key(self, code: int) -> None:
        self.renderer.stop()

    def run(self) -> None:
        """Show the screen until a key is pressed."""
        self.renderer.run(self.on_frame, self.on_key)


if __name__ == "__main__":
    import sys
    from src.renderer.loader import load_level
    # "python -m src.highscores empty" shows the no-scores version
    scores = [("YORU", 12000), ("RICARDO", 9500), ("BOB", 300)]
    Highscores(Renderer(load_level(10, 10)),
               [] if "empty" in sys.argv else scores).run()
