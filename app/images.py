"""
Question pictures: storage, validation, and cleanup.

Uploaded pictures are saved in data/images/ (next to quizzes.db) under random
names like 3f9c...e1.jpg. Only real PNG, JPEG, GIF, and WebP files are
accepted - the file's actual bytes are checked, not just its name - and SVG is
never accepted (it can contain scripts).

Pictures no quiz uses any more (after a question's picture is removed or a
quiz is deleted) are removed by cleanup_unused(). Files uploaded in the last
hour are always kept, so a picture added in the editor isn't deleted before
the quiz is saved.
"""
import os
import re
import secrets
import time

from .paths import IMAGE_DIR  # data/images (next to the .exe in the packaged app)
MAX_IMAGE_BYTES = 8 * 1024 * 1024          # after the browser shrinks it, photos are usually < 1 MB
_NAME_RE = re.compile(r"^[0-9a-f]{24}\.(png|jpg|gif|webp)$")
MIMETYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def _sniff(raw):
    """Return the file extension for supported image bytes, else None."""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(raw):
    """Save uploaded bytes; returns the new file name. Raises ValueError with a friendly message."""
    if not raw:
        raise ValueError("That file is empty.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("That picture is too large (8 MB max).")
    ext = _sniff(raw)
    if not ext:
        raise ValueError("That isn't a supported picture. Use a JPG, PNG, GIF, or WebP file.")
    os.makedirs(IMAGE_DIR, exist_ok=True)
    name = f"{secrets.token_hex(12)}.{ext}"
    with open(os.path.join(IMAGE_DIR, name), "wb") as f:
        f.write(raw)
    return name


def is_valid_name(name):
    return bool(name) and bool(_NAME_RE.match(name))


def exists(name):
    return is_valid_name(name) and os.path.isfile(os.path.join(IMAGE_DIR, name))


def url_for_image(name):
    return f"/images/{name}" if is_valid_name(name) else None


def cleanup_unused(in_use, min_age_seconds=3600):
    """Delete stored pictures that no question references (older than min_age_seconds)."""
    if not os.path.isdir(IMAGE_DIR):
        return 0
    removed, now = 0, time.time()
    for name in os.listdir(IMAGE_DIR):
        if not is_valid_name(name) or name in in_use:
            continue
        path = os.path.join(IMAGE_DIR, name)
        try:
            if now - os.path.getmtime(path) >= min_age_seconds:
                os.remove(path)
                removed += 1
        except OSError:
            pass
    return removed
