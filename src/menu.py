"""Main menu: keeps the selected option, the renderer draws it."""
from renderer import Renderer

KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER = 65362, 65364, 65293, 65421
KEY_W, KEY_S = 119, 115


class Menu:
    def __init__(self, renderer: Renderer, highscores) -> None:
        self.renderer = renderer
        self.highscores = highscores
        self.options = ["START GAME", "QUIT"]
        self.selected = 0
        self.choice = None                   # set when the player presses Enter

    def on_frame(self, renderer) -> None:
        renderer.draw_menu(self.options, self.selected, self.highscores)

    def on_key(self, code: int) -> None:
        if code in (KEY_UP, KEY_W):
            self.selected = (self.selected - 1) % len(self.options)
        elif code in (KEY_DOWN, KEY_S):
            self.selected = (self.selected + 1) % len(self.options)
        elif code in (KEY_ENTER, KEY_KP_ENTER):
            self.choice = self.options[self.selected]
            self.renderer.stop()

    def run(self) -> str | None:
        """Show the menu until Enter/ESC. Returns the chosen option, or None."""
        self.renderer.run(self.on_frame, self.on_key)
        return self.choice


if __name__ == "__main__":
    from pseudo_parser import load_level
    scores = [("YORU", 12000), ("RICARDO", 9500), ("BOB", 300)]
    print(Menu(Renderer(load_level()), scores).run())
