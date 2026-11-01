"""Cheat mode: a flag the game loop flips with the C key."""

KEY_C, KEY_SHIFT_C = 99, 67


class Cheats:
    def __init__(self) -> None:
        self.enabled = False

    def on_key(self, code: int) -> bool:
        """Toggle cheat mode on C. Returns True when the key was used."""
        if code in (KEY_C, KEY_SHIFT_C):
            self.enabled = not self.enabled
            return True
        return False


if __name__ == "__main__":
    cheats = Cheats()
    assert not cheats.enabled
    assert cheats.on_key(KEY_C) and cheats.enabled
    assert cheats.on_key(KEY_SHIFT_C) and not cheats.enabled
    assert not cheats.on_key(65307) and not cheats.enabled
    print("cheats ok")
