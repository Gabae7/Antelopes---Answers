"""
Builds the Windows app: dist/AntelopesAndAnswers/AntelopesAndAnswers.exe
and a zip of it (dist/AntelopesAndAnswers-windows.zip) to share or upload
to GitHub Releases.

On a Mac it builds the Mac app instead: dist/AntelopesAndAnswers.app and
dist/AntelopesAndAnswers-mac-apple-silicon.zip (or -mac-intel.zip on an
Intel Mac). A Mac app can only be built on a Mac; GitHub builds both kinds
for you (Actions > "Build Mac app").

Run it once from the PyCharm terminal (in this project folder):
    pip install -r requirements-build.txt
    python build_exe.py

It takes a minute or two. Nothing in your project changes; the app is made
in the build/ and dist/ folders.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "AntelopesAndAnswers"
DIST = os.path.join(ROOT, "dist")
APP_DIR = os.path.join(DIST, NAME)

USER_README = """ANTELOPES & ANSWERS
===================

START
  Double-click AntelopesAndAnswers.exe.
  A small window opens and the game opens in your browser.
  Keep the window open while you play; close it to stop the game.
  (The first time, Windows may ask whether to allow it on networks:
  choose Allow, or players' phones can't connect.)

PLAYERS
  Players scan the QR code on the host screen with their phones.

YOUR FILES (in this folder)
  data/         your saved quizzes and question pictures - back this up
  name_filter/  blocked / allowed name lists (open them in Notepad to edit)
  tools/        optional: put cloudflared.exe here so players can join
                from any Wi-Fi or phone data (see the note inside)

UPDATING
  Download the new version and copy your data and name_filter folders
  into the new folder.
"""

TOOLS_NOTE = """OPTIONAL: PUBLIC LINK

To let players join from any Wi-Fi or phone data (useful on school Wi-Fi),
download cloudflared for Windows (cloudflared-windows-amd64.exe) from
https://github.com/cloudflare/cloudflared/releases , rename it to
cloudflared.exe and put it in this folder. Then restart the game.

Without it, players must be on the same network as this computer.
"""


MAC_README = """ANTELOPES & ANSWERS (Mac)
========================

START
  1. Drag AntelopesAndAnswers into your Applications folder (optional, but tidy).
  2. Double-click AntelopesAndAnswers.
     The first time, the Mac says it can't check the app for malware
     (the app isn't from the App Store or signed by Apple). Click Done, then open
     System Settings > Privacy & Security, scroll down and click "Open Anyway"
     next to AntelopesAndAnswers, then "Open Anyway" again.
     (Older macOS: right-click the app > Open > Open.)
  3. If it asks to use your Documents folder, click Allow - that's where your
     quizzes are saved.
  4. A small window opens and the host screen opens in your browser
     (http://localhost:5050). Keep the window open while you play;
     close it or click Stop game to end the game.

PLAYERS
  Players scan the QR code on the host screen with their phones.
  They need to be on the same Wi-Fi as this Mac, unless cloudflared is set up
  (see Documents > Antelopes & Answers > tools).

YOUR FILES
  Documents > Antelopes & Answers
    data/         your saved quizzes and question pictures - back this up
    name_filter/  blocked / allowed name lists (open them in TextEdit to edit)
    tools/        optional: cloudflared for a public link (see the note inside)

UPDATING
  Replace the app with the new one. Your quizzes stay in Documents.
"""


def mac_label():
    import platform
    return "mac-apple-silicon" if platform.machine() == "arm64" else "mac-intel"


def build_mac_zip():
    """Mac: zip 'Antelopes & Answers/' (the .app + READ ME FIRST.txt). ditto keeps the app's
    links and signature intact (Python's zip would break them and the Mac would call it damaged)."""
    app = os.path.join(DIST, NAME + ".app")
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)   # ad-hoc signature
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    folder = os.path.join(DIST, "mac", "Antelopes & Answers")
    shutil.rmtree(os.path.join(DIST, "mac"), ignore_errors=True)
    os.makedirs(folder)
    subprocess.run(["ditto", app, os.path.join(folder, NAME + ".app")], check=True)
    with open(os.path.join(folder, "READ ME FIRST.txt"), "w", encoding="utf-8") as f:
        f.write(MAC_README)
    archive = os.path.join(DIST, f"{NAME}-{mac_label()}.zip")
    if os.path.exists(archive):
        os.remove(archive)
    subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", folder, archive], check=True)
    print("\nDone!")
    print("  App:", app)
    print("  Zip to share:", archive)


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller isn't installed. Run:  pip install -r requirements-build.txt")

    mac = sys.platform == "darwin"
    sep = os.pathsep   # ';' on Windows, ':' elsewhere
    add = lambda src, dest: ["--add-data", f"{os.path.join(ROOT, src)}{sep}{dest}"]
    if mac:   # a real .app with its own small window (app/mac_window.py) instead of a console
        style = ["--windowed", "--osx-bundle-identifier", "com.gabeveltri.antelopesandanswers",
                 "--hidden-import", "app.mac_window"]
    else:     # Windows: the console window is the app's window; no need for the Mac window's toolkit
        style = ["--console", "--exclude-module", "tkinter"]
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", *style,
           "--name", NAME,
           "--distpath", DIST, "--workpath", os.path.join(ROOT, "build"), "--specpath", os.path.join(ROOT, "build"),
           *add("app/templates", "app/templates"),
           *add("app/static", "app/static"),
           *add("name_filter", "name_filter"),
           "--hidden-import", "engineio.async_drivers.threading",   # Socket.IO's threading mode
           "--collect-data", "better_profanity",                    # its word list
           "--collect-all", "rapidocr_onnxruntime",                 # OCR models + settings (Kahoot PDF import)
           "--collect-all", "pypdfium2",                            # PDF reader + its pdfium library
           "--collect-all", "pypdfium2_raw",
           "--hidden-import", "app.kahoot_pdf",
           os.path.join(ROOT, "run.py")]
    icon = os.path.join(ROOT, "assets", "icon.icns" if mac else "icon.ico")
    if os.path.isfile(icon):
        cmd[cmd.index("--name"):cmd.index("--name")] = ["--icon", icon]
    print("Building... (this takes a minute or two)")
    subprocess.run(cmd, check=True, cwd=ROOT)

    if mac:
        build_mac_zip()
        return

    # Files people see next to the .exe
    with open(os.path.join(APP_DIR, "README.txt"), "w", encoding="utf-8") as f:
        f.write(USER_README)
    os.makedirs(os.path.join(APP_DIR, "tools"), exist_ok=True)
    with open(os.path.join(APP_DIR, "tools", "PUT cloudflared.exe HERE.txt"), "w", encoding="utf-8") as f:
        f.write(TOOLS_NOTE)

    plat = "windows" if sys.platform.startswith("win") else sys.platform
    zip_base = os.path.join(DIST, f"{NAME}-{plat}")
    archive = shutil.make_archive(zip_base, "zip", DIST, NAME)
    exe = os.path.join(APP_DIR, NAME + (".exe" if sys.platform.startswith("win") else ""))
    print("\nDone!")
    print("  App:", exe)
    print("  Zip to share:", archive)


if __name__ == "__main__":
    main()
