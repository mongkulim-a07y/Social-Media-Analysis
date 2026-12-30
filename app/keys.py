"""Read the API keys from the .env file. NEVER share or upload that file."""
from pathlib import Path

FOLDER = Path(__file__).parent.parent   # the main folder, where .env is
OLD_FILES = {"GEMINI_API_KEY": "gemini_key.txt", "YOUTUBE_API_KEY": "youtube_key.txt"}


def read_file(name):
    try:
        return (FOLDER / name).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return ""


def get_key(name):
    """The key from a line such as GEMINI_API_KEY=abc in .env, or an empty string.

    If it is not in .env, the old file (gemini_key.txt or youtube_key.txt) is used.
    """
    for line in read_file(".env").splitlines():
        left, _, right = line.partition("=")
        if left.strip() == name and right.strip():
            return right.strip().strip("\"'")
    return read_file(OLD_FILES[name]).strip()
