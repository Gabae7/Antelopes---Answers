"""
The Mac app's small window (AntelopesAndAnswers.app, built with build_exe.py).

On Windows the game shows a black console window; a Mac app has no console,
so this small window does that job instead:
  - says whether the game is running and where the host screen is
  - Open host screen / Open quizzes folder / Stop game buttons
  - closing the window (or Cmd+Q, or Quit in the Dock) stops the game

The game server itself runs in a background thread; the window must run on
the main thread (a macOS rule).

Settings (environment variables, mostly for testing):
    AAA_NO_BROWSER=1   don't open the browser automatically
"""
import logging
import os
import socket
import subprocess
import sys
import threading
import traceback
import webbrowser

PURPLE = "#522398"   # GCU purple
SAND = "#f6ead2"
INK = "#2b1a3d"


def _port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _open_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        subprocess.Popen(["open", path])
    except Exception:
        pass


def run(app, socketio, tunnel, port, host_url, user_dir):
    auto_browser = os.environ.get("AAA_NO_BROWSER", "").strip().lower() not in ("1", "true", "yes", "on")
    open_host = lambda: webbrowser.open(host_url)

    if _port_in_use(port):
        # Already running (the window is open somewhere): just show the host screen.
        print(f"The game is already running on port {port}; opening {host_url}.")
        open_host()
        return

    # quiet server: no banner or request log
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    try:
        import flask.cli
        flask.cli.show_server_banner = lambda *a, **k: None
    except Exception:
        pass

    problem = {}

    def serve():
        try:
            tunnel.start(port)
            socketio.run(app, host="0.0.0.0", port=port, debug=False,
                         use_reloader=False, log_output=False, allow_unsafe_werkzeug=True)
        except BaseException:
            problem["text"] = traceback.format_exc()

    threading.Thread(target=serve, name="game-server", daemon=True).start()

    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
    except Exception:
        # No window toolkit: keep the game running without the window.
        print("Window unavailable; the game runs until the app is quit.")
        if auto_browser:
            threading.Timer(1.5, open_host).start()
        threading.Event().wait()
        return

    def stop_now():
        try:
            tunnel.stop()
        finally:
            os._exit(0)

    root.title("Antelopes & Answers")
    root.configure(bg=SAND, padx=26, pady=20)
    root.resizable(False, False)

    tk.Label(root, text="Antelopes & Answers", bg=SAND, fg=PURPLE,
             font=("Helvetica", 24, "bold")).pack(anchor="w")
    status = tk.Label(root, text="Starting the game…", bg=SAND, fg=INK, font=("Helvetica", 16, "bold"))
    status.pack(anchor="w", pady=(10, 2))
    tk.Label(root, text=f"Host screen:  {host_url}", bg=SAND, fg=INK,
             font=("Helvetica", 13)).pack(anchor="w")
    shown_dir = user_dir.replace(os.path.expanduser("~") + os.sep, "").replace(os.sep, " › ")
    tk.Label(root, text=f"Quizzes are saved in:  {shown_dir}", bg=SAND, fg=INK,
             font=("Helvetica", 12), wraplength=470, justify="left").pack(anchor="w", pady=(2, 0))
    tk.Label(root, text="Keep this window open while you play.\nClose it (or press Stop game) to end the game.",
             bg=SAND, fg=INK, font=("Helvetica", 12), justify="left").pack(anchor="w", pady=(10, 12))

    buttons = tk.Frame(root, bg=SAND)
    buttons.pack(anchor="w", fill="x")

    def ask_stop(*_):
        if messagebox.askokcancel("Stop the game?",
                                  "Stop Antelopes & Answers? Players in a game will be disconnected.",
                                  parent=root):
            stop_now()

    tk.Button(buttons, text="Open host screen", command=open_host, highlightbackground=SAND).pack(side="left")
    tk.Button(buttons, text="Open quizzes folder", command=lambda: _open_folder(user_dir),
              highlightbackground=SAND).pack(side="left", padx=8)
    tk.Button(buttons, text="Stop game", command=ask_stop, highlightbackground=SAND).pack(side="right")

    details = tk.Text(root, height=8, width=62, font=("Menlo", 10), wrap="word")

    root.protocol("WM_DELETE_WINDOW", ask_stop)
    try:
        root.createcommand("::tk::mac::Quit", ask_stop)                    # Cmd+Q / Dock > Quit
        root.createcommand("::tk::mac::ReopenApplication", root.deiconify)  # Dock icon clicked
    except tk.TclError:
        pass

    state = {"ready": False, "tries": 0}

    def check():
        if problem:
            status.config(text="Something went wrong. The game stopped.", fg="#b3261e")
            details.delete("1.0", "end")
            details.insert("end", problem["text"])
            details.pack(anchor="w", pady=(12, 0))
            return
        if not state["ready"]:
            state["tries"] += 1
            if _port_in_use(port):
                state["ready"] = True
                status.config(text="● The game is running", fg="#1d7a34")
                if auto_browser:
                    open_host()
            elif state["tries"] == 60:
                status.config(text="Still starting… (this can take a moment the first time)")
        root.after(500, check)

    root.after(300, check)
    root.lift()
    root.attributes("-topmost", True)
    root.after(800, lambda: root.attributes("-topmost", False))
    root.mainloop()
    stop_now()
