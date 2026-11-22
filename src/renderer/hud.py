"""HUD: the text shown in the bar under the maze during gameplay."""


def format_time(seconds: float) -> str:
    """90 -> '1:30'. Never negative."""
    minutes, seconds_left = divmod(max(int(seconds), 0), 60)
    return f"{minutes}:{seconds_left:02}"


def hud_rows(score: int, lives: int, level_number: int,
             time_left: float) -> list[tuple[str, str]]:
    """The HUD as rows of (left text, right text)."""
    return [(f"SCORE {score}", f"LEVEL {level_number}"),
            (f"LIVES {lives}", f"TIME {format_time(time_left)}")]


if __name__ == "__main__":
    assert format_time(90) == "1:30"
    assert format_time(5.9) == "0:05"
    assert format_time(-3) == "0:00"
    assert hud_rows(120, 3, 2, 88)[1] == ("LIVES 3", "TIME 1:28")
    print("hud ok")
