"""Warning and error messages: only the [WARNING]/[ERROR] tag is colored."""
import sys

# "\033[...m" are terminal color codes: 43 = yellow background,
# 41 = red background, 0 = back to normal.
YELLOW_TAG, RED_TAG, RESET = "\033[43m", "\033[41m", "\033[0m"


def warning(message: str) -> None:
    """Something is off, but the game continues normally."""
    print(f"{YELLOW_TAG}[WARNING]{RESET} {message}", file=sys.stderr)


def error(message: str) -> None:
    """Something is wrong; a default is used instead (or the game stops)."""
    print(f"{RED_TAG}[ERROR]{RESET} {message}", file=sys.stderr)


if __name__ == "__main__":
    warning("this is a warning")
    error("this is an error")
