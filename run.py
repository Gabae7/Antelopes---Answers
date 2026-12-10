"""
Entry point. Run this file (right-click > Run in PyCharm, or `python run.py`)
to start the Antelopes & Answers server.

Then open http://localhost:5000 in a browser on the host computer. The host
screen shows a QR code / link for players. If cloudflared is installed, that
is a public link (works on any Wi-Fi or phone data); otherwise it's this
computer's local network address.

The Windows app (AntelopesAndAnswers.exe, built with build_exe.py) runs this
same file: it also opens the browser and keeps saved quizzes next to the .exe.
The Mac app (AntelopesAndAnswers.app) runs it too, with a small window instead
of the console (app/mac_window.py) and quizzes in Documents/Antelopes & Answers.

On a Mac the game uses port 5050 instead of 5000, because macOS's AirPlay
Receiver already uses port 5000 (so open http://localhost:5050 there).

Settings (environment variables, e.g. in PyCharm: Run > Edit Configurations >
Environment variables):
    TUNNEL=off      don't create the public Cloudflare link
    AAA_PORT=5001   use another port (default 5000; 5050 on a Mac)
    AAA_DEBUG=1     developer mode: auto-reload on code changes + Flask's error
                    debugger. For safety this turns the public link OFF, since
                    the debugger must never be reachable from the internet.
"""
import os
import socket
import sys
import threading
import traceback
import webbrowser

from app import create_app, paths, socketio, tunnel

# 5000 normally; 5050 on a Mac, where AirPlay Receiver already uses 5000.
PORT = int(os.environ.get("AAA_PORT") or (5050 if sys.platform == "darwin" else 5000))
HOST_URL = f"http://localhost:{PORT}"

app = create_app()


def pause(message):
    """Wait for Enter so the window doesn't vanish before it can be read."""
    try:
        input(message)
    except (EOFError, KeyboardInterrupt):
        pass


def port_in_use(port):
    """True if something (usually another copy of the game) is already listening on the port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main():
    debug = os.environ.get("AAA_DEBUG", "").strip().lower() in ("1", "true", "on", "yes")
    if paths.MAC_APP:
        # The Mac app: a small window instead of a console (app/mac_window.py).
        from app import mac_window
        mac_window.run(app, socketio, tunnel, PORT, HOST_URL, paths.USER_DIR)
        return
    if paths.FROZEN:
        # The Windows app: a small console window plus the game in the browser.
        try:
            sys.stdout.reconfigure(line_buffering=True)   # show messages right away
        except Exception:
            pass
        print("=" * 60)
        print("  Antelopes & Answers")
        print("=" * 60)
        if port_in_use(PORT):
            print(f"\nThe game is already running (port {PORT} is in use).")
            print(f"Opening {HOST_URL} in your browser.")
            webbrowser.open(HOST_URL)
            pause("\nPress Enter to close this window.")
            return
        print(f"\n  Host screen:  {HOST_URL}  (opening in your browser...)")
        print("  Quizzes are saved in:", paths.DATA_DIR)
        print("\n  Keep this window open while you play.")
        print("  Close this window to stop the game.\n")
        threading.Timer(1.5, lambda: webbrowser.open(HOST_URL)).start()
        debug = False   # never run the developer debugger in the packaged app
        # keep the window readable: no web-server banner or request logs
        import logging
        import flask.cli
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        flask.cli.show_server_banner = lambda *a, **k: None
    if debug:
        tunnel.disable("Developer mode (AAA_DEBUG) is on, so the public link is off for safety.")
        print("[public link] off: developer mode (AAA_DEBUG) is on.")
    else:
        tunnel.start(PORT)
    socketio.run(app, host="0.0.0.0", port=PORT, debug=debug, allow_unsafe_werkzeug=True)


if __name__ == "__main__":
    if paths.FROZEN and not paths.MAC_APP:
        try:
            main()
        except Exception:   # keep the window open so the error can be read
            traceback.print_exc()
            pause("\nSomething went wrong (details above). Press Enter to close this window.")
            sys.exit(1)
    else:
        main()
