"""
Where the game's files live.

Running from source (PyCharm / `python run.py`): everything is in the project
folder, as before.

Running the Windows app (built with build_exe.py / PyInstaller): the program's
own files (templates, pictures, sounds) are inside the app, and the things
people edit or create are kept in folders next to AntelopesAndAnswers.exe:
    data/         saved quizzes (quizzes.db) and question pictures
    name_filter/  the blocked / allowed word lists (copied there on first run)
    tools/        optional: put cloudflared.exe here for the public link

Running the Mac app (AntelopesAndAnswers.app): the same three folders are kept
in Documents > "Antelopes & Answers", because a Mac app can't store files
inside itself (macOS may run a downloaded app from a read-only copy). If the
Mac says no to Documents, ~/Library/Application Support is used instead.
"""
import os
import shutil
import sys

FROZEN = getattr(sys, "frozen", False)   # True inside the packaged app
MAC_APP = FROZEN and sys.platform == "darwin"   # the Mac app (AntelopesAndAnswers.app)

# A windowed app may have no console to print to; send prints nowhere instead of crashing.
if FROZEN:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")


def _mac_user_dir():
    """Documents/Antelopes & Answers, or Application Support if Documents can't be used."""
    home = os.path.expanduser("~")
    for folder in (os.path.join(home, "Documents", "Antelopes & Answers"),
                   os.path.join(home, "Library", "Application Support", "Antelopes & Answers")):
        try:
            os.makedirs(folder, exist_ok=True)
            test = os.path.join(folder, ".write-test")
            with open(test, "w") as f:
                f.write("ok")
            os.remove(test)
            return folder
        except OSError:
            continue
    return os.path.join(home, "Library", "Application Support", "Antelopes & Answers")


# The project folder (source), the folder that holds the .exe (Windows app),
# or Documents/Antelopes & Answers (Mac app).
if FROZEN:
    USER_DIR = _mac_user_dir() if MAC_APP else os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", USER_DIR)   # read-only files packed into the app
else:
    USER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    BUNDLE_DIR = USER_DIR

DATA_DIR = os.path.join(USER_DIR, "data")
IMAGE_DIR = os.path.join(DATA_DIR, "images")
DB_PATH = os.path.join(DATA_DIR, "quizzes.db")
NAME_FILTER_DIR = os.path.join(USER_DIR, "name_filter")
TOOLS_DIR = os.path.join(USER_DIR, "tools")


MAC_TOOLS_NOTE = """OPTIONAL: PUBLIC LINK

To let players join from any Wi-Fi or phone data (useful on school Wi-Fi),
install cloudflared. Easiest: install Homebrew (https://brew.sh), then in
Terminal run:   brew install cloudflared
Or download cloudflared-darwin-arm64.tgz (Apple Silicon) or
cloudflared-darwin-amd64.tgz (Intel) from
https://github.com/cloudflare/cloudflared/releases , unpack it and put the
file named cloudflared in this folder. Then restart the game.

Without it, players must be on the same Wi-Fi as this Mac.
"""


def ensure_user_files():
    """Packaged app: on first run, put editable copies of the word lists next to the .exe
    (Mac app: in Documents/Antelopes & Answers, plus a note in tools/)."""
    if not FROZEN:
        return
    if MAC_APP:
        try:
            os.makedirs(TOOLS_DIR, exist_ok=True)
            note = os.path.join(TOOLS_DIR, "PUT cloudflared HERE.txt")
            if not os.path.exists(note):
                with open(note, "w", encoding="utf-8") as f:
                    f.write(MAC_TOOLS_NOTE)
        except OSError:
            pass
    src = os.path.join(BUNDLE_DIR, "name_filter")
    if os.path.isdir(src):
        os.makedirs(NAME_FILTER_DIR, exist_ok=True)
        for name in os.listdir(src):
            dest = os.path.join(NAME_FILTER_DIR, name)
            if not os.path.exists(dest):          # never overwrite the user's edits
                shutil.copyfile(os.path.join(src, name), dest)
