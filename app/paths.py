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
"""
import os
import shutil
import sys

FROZEN = getattr(sys, "frozen", False)   # True inside the packaged app

# The project folder (source) or the folder that holds the .exe (packaged app).
if FROZEN:
    USER_DIR = os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", USER_DIR)   # read-only files packed into the app
else:
    USER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    BUNDLE_DIR = USER_DIR

DATA_DIR = os.path.join(USER_DIR, "data")
IMAGE_DIR = os.path.join(DATA_DIR, "images")
DB_PATH = os.path.join(DATA_DIR, "quizzes.db")
NAME_FILTER_DIR = os.path.join(USER_DIR, "name_filter")
TOOLS_DIR = os.path.join(USER_DIR, "tools")


def ensure_user_files():
    """Packaged app: on first run, put editable copies of the word lists next to the .exe."""
    if not FROZEN:
        return
    src = os.path.join(BUNDLE_DIR, "name_filter")
    if os.path.isdir(src):
        os.makedirs(NAME_FILTER_DIR, exist_ok=True)
        for name in os.listdir(src):
            dest = os.path.join(NAME_FILTER_DIR, name)
            if not os.path.exists(dest):          # never overwrite the user's edits
                shutil.copyfile(os.path.join(src, name), dest)
