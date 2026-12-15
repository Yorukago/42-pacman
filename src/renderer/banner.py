import time

from src.renderer.renderer import Renderer


class Banner:
    """A short message screen: "TIME'S UP!", or "LEVEL 2" / "READY!".

    It closes by itself after `seconds`, or on any key. Keep each line at
    24 characters or fewer so it fits the smallest window.
    """

    def __init__(self, renderer: Renderer, title: str, subtitle: str = "",
                 seconds: float = 2.0) -> None:
        """Prepare the screen, drawn in the given renderer's window."""
        self.renderer = renderer
        self.title, self.subtitle = title, subtitle
        self.seconds = seconds
        self.start = time.monotonic()

    def on_frame(self, renderer: Renderer) -> None:
        """Draw the message, and close it once time is up."""
        renderer.draw_banner(self.title, self.subtitle)
        if time.monotonic() - self.start >= self.seconds:
            renderer.stop()

    def on_key(self, code: int) -> None:
        """Close the screen on any key."""
        self.renderer.stop()             # any key skips it

    def run(self) -> None:
        """Show the message, then return."""
        self.start = time.monotonic()
        self.renderer.run(self.on_frame, self.on_key)


if __name__ == "__main__":
    from src.renderer.loader import load_level
    Banner(Renderer(load_level(10, 10)), "LEVEL 2", "READY!").run()
