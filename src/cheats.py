"""Cheat mode: C turns it on, then one key per cheat (subject VI.5).

I invincible, F ghost freeze, X double speed are toggles kept here.
N (level skip) and L (extra life) act on the game, so Game handles them.
"""

KEY_C = (99, 67)
KEY_I = (105, 73)
KEY_F = (102, 70)
KEY_X = (120, 88)


class Cheats:
    """Which cheats are turned on."""

    def __init__(self) -> None:
        """Start with every cheat off."""
        self.enabled = False
        self.invincible = False
        self.frozen = False
        self.fast = False

    def on_key(self, code: int) -> bool:
        """Handle a cheat key. Returns True when the key was used."""
        if code in KEY_C:
            self.enabled = not self.enabled
            if not self.enabled:
                self.invincible = self.frozen = self.fast = False
            return True
        if not self.enabled:
            return False
        if code in KEY_I:
            self.invincible = not self.invincible
        elif code in KEY_F:
            self.frozen = not self.frozen
        elif code in KEY_X:
            self.fast = not self.fast
        else:
            return False
        return True


if __name__ == "__main__":
    cheats = Cheats()
    assert not cheats.on_key(KEY_I[0]) and not cheats.invincible
    assert cheats.on_key(KEY_C[0]) and cheats.enabled
    assert cheats.on_key(KEY_I[0]) and cheats.invincible
    assert cheats.on_key(KEY_F[1]) and cheats.frozen
    assert cheats.on_key(KEY_X[0]) and cheats.fast
    assert not cheats.on_key(65307)
    assert cheats.on_key(KEY_C[1]) and not cheats.enabled
    assert not (cheats.invincible or cheats.frozen or cheats.fast)
    print("cheats ok")
