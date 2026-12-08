from flask import Flask
from flask_socketio import SocketIO

# Short ping timings so a phone that drops off (closed tab, dead battery,
# out of range) is noticed within ~15 seconds instead of ~45.
socketio = SocketIO(async_mode="threading", cors_allowed_origins="*", ping_interval=8, ping_timeout=7)


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "antelopes-and-answers-secret-key"

    from . import db, paths
    paths.ensure_user_files()   # packaged app: copy the word lists next to the .exe on first run
    db.init_db()

    from .routes import bp
    app.register_blueprint(bp)

    socketio.init_app(app)

    from . import sockets  # noqa: F401  (registers Socket.IO event handlers)

    return app
