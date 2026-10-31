"""Game-over screen: the player types a name for the highscore list."""
from renderer import Renderer

KEY_ENTER, KEY_KP_ENTER, KEY_BACKSPACE = 65293, 65421, 65288
KEY_SPACE = 32
MAX_NAME = 10                                # subject: 10 chars max


class GameOver:
    def __init__(self, renderer: Renderer, won: bool, score: int) -> None:
        self.renderer = renderer
        self.won, self.score = won, score
        self.name = ""
        self.done = False                    # True once Enter was pressed

    def on_frame(self, renderer) -> None:
        renderer.draw_game_over(self.won, self.score, self.name)

    def on_key(self, code: int) -> None:
        if code in (KEY_ENTER, KEY_KP_ENTER) and self.name.strip():
            self.done = True
            self.renderer.stop()
        elif code == KEY_BACKSPACE:
            self.name = self.name[:-1]
        elif len(self.name) < MAX_NAME and 0 < code < 128:
            letter = chr(code)
            # subject: only letters, digits and spaces
            if letter.isalnum() or code == KEY_SPACE:
                self.name += letter.upper()

    def run(self) -> str | None:
        """Show the screen until a name is confirmed. Returns it, or None on ESC."""
        self.renderer.run(self.on_frame, self.on_key)
        return self.name.strip() if self.done else None


if __name__ == "__main__":
    from pseudo_parser import load_level
    print(GameOver(Renderer(load_level()), won=False, score=1230).run())
