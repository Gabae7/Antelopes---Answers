import json
import os
from datetime import datetime
from urllib.parse import quote

import segno
from flask import (Blueprint, Response, abort, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)

from . import csv_io, db, images, kahoot_pdf, name_filter, tunnel
from .game import (AVATAR_FILES, BUFFER_SECONDS, MAX_POINTS, QUESTION_SECONDS, TIME_BONUS_POINTS,
                   game_manager, score_answer, valid_avatar)
from .network import is_host_device, public_base_url

bp = Blueprint("main", __name__)



# ---------- Title / Settings ----------

# Pages only the host's own computer may use. Players (via the public link or
# the same Wi-Fi) can only join and play. See network.is_host_device().
HOST_ONLY_ENDPOINTS = {
    "main.create_menu", "main.create_new", "main.edit_select", "main.edit_quiz",
    "main.import_quiz", "main.import_quiz_confirm", "main.duplicate_quiz", "main.upload_image", "main.export_quiz",
    "main.delete_quiz_route", "main.host_select", "main.host_start", "main.host_game",
    "main.host_results_csv", "main.host_join_info",
}


@bp.before_app_request
def _host_only_guard():
    if request.endpoint in HOST_ONLY_ENDPOINTS and not is_host_device(request):
        if request.method != "GET" or request.is_json:
            return jsonify({"ok": False, "message": "This only works on the host's computer."}), 403
        return render_template("host_only.html"), 403


@bp.app_context_processor
def _inject_host_flag():
    # lets templates hide Create / Host buttons from players
    return {"is_host_device": is_host_device(request)}


@bp.route("/")
def title():
    return render_template("title.html")


@bp.route("/how-to-play")
def how_to_play():
    """Player guide. Numbers come from game.py so the guide matches the real rules."""
    code = "".join(ch for ch in request.args.get("code", "") if ch.isdigit())[:5]
    from_join = request.args.get("from") == "join"
    back_url = url_for("main.join_page", code=code or None) if from_join else url_for("main.title")
    mc = {"type": "mc", "correct_index": 0}
    fast, slow = 2, QUESTION_SECONDS - 2
    ms3 = {"type": "ms", "correct_indices": [0, 1, 2]}
    return render_template(
        "how_to_play.html",
        back_url=back_url,
        back_label="Back to Join" if from_join else "Back",
        read_seconds=BUFFER_SECONDS,
        answer_seconds=QUESTION_SECONDS,
        max_points=MAX_POINTS + TIME_BONUS_POINTS,
        base_points=MAX_POINTS,
        fast_seconds=fast, fast_points=score_answer(mc, 0, fast),
        slow_seconds=slow, slow_points=score_answer(mc, 0, slow),
        ms_example_points=score_answer(ms3, [0, 1, 3], 0),   # 2 right + 1 wrong, answered instantly
        avatar_count=len(AVATAR_FILES),
        public_link=tunnel.public_url() is not None,
        sample_avatars=[a for a in AVATAR_FILES if a.split("_", 2)[1] in ("01", "07", "22", "21", "26")],
    )


@bp.route("/settings")
def settings():
    return render_template("settings.html")


# ---------- Play ----------

@bp.route("/play")
def play_menu():
    return render_template("play_menu.html")


@bp.route("/play/host")
def host_select():
    return render_template("host_select.html", quizzes=db.list_quizzes_for_search())


@bp.route("/play/host/start/<int:quiz_id>")
def host_start(quiz_id):
    quiz = db.get_quiz(quiz_id)
    if not quiz or not quiz["questions"]:
        return redirect(url_for("main.host_select"))
    room = game_manager.create_room(quiz)
    # Remember (in this browser's signed session cookie) that it hosts this room.
    session["hosted_rooms"] = (session.get("hosted_rooms", []) + [room.code])[-20:]
    return redirect(url_for("main.host_game", code=room.code))


@bp.route("/host/<code>")
def host_game(code):
    room = game_manager.get_room(code)
    if not room:
        return redirect(url_for("main.host_select"))
    if not _is_host(code):
        # Someone other than the host opened the host link: send them to Join instead.
        return redirect(url_for("main.join_page", code=code))
    return render_template("host_game.html", code=code, quiz_name=room.quiz["name"], **_join_info(code))


def _join_info(code):
    """Join link + QR code for the host lobby, and whether the public link is up."""
    # The Cloudflare public link if it's ready, otherwise this computer's network address.
    base = public_base_url(request)
    join_url = f"{base}{url_for('main.join_page')}"
    # The QR code links straight to the Join page with the room code filled in.
    qr_url = f"{base}{url_for('main.join_page', code=code)}"
    qr_svg = segno.make(qr_url, error="m").svg_data_uri(scale=8, border=2, dark="#000000", light="#ffffff")
    link = tunnel.status()
    return {"join_url": join_url, "qr_url": qr_url, "qr_svg": qr_svg,
            "link_status": link["status"], "link_message": link["message"]}


@bp.route("/host/<code>/join-info")
def host_join_info(code):
    """Polled by the host lobby while the public link is starting up."""
    if not game_manager.get_room(code) or not _is_host(code):
        return jsonify({"ok": False}), 404
    return jsonify({"ok": True, **_join_info(code)})


def _is_host(code):
    return code in session.get("hosted_rooms", [])


@bp.route("/host/<code>/results.csv")
def host_results_csv(code):
    """Full game report - host only, and only once the quiz is over."""
    room = game_manager.get_room(code)
    if not room or not _is_host(code):
        return "Not found.", 404
    if room.state != "finished":
        return "Results can be downloaded once the quiz is over.", 409
    filename = csv_io.csv_filename(f"{room.quiz['name']} results {datetime.now():%Y-%m-%d}")
    return Response(
        csv_io.results_to_csv(room),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@bp.route("/play/check-name")
def check_name():
    """The join page asks this before entering a game (the server checks again on join)."""
    name = (request.args.get("name") or "").strip()[:20]
    ok = name_filter.is_allowed(name)
    return jsonify({"ok": ok, "message": "" if ok else name_filter.MESSAGE})


@bp.route("/play/join")
def join_page():
    prefill_code = "".join(ch for ch in request.args.get("code", "") if ch.isdigit())[:5]
    return render_template("join.html", avatars=AVATAR_FILES, prefill_code=prefill_code)


@bp.route("/game/player/<code>")
def player_game(code):
    name = request.args.get("name", "Player")
    avatar = valid_avatar(request.args.get("avatar", ""))
    return render_template("player_game.html", code=code, name=name, avatar=avatar)


# ---------- Create / Edit ----------

@bp.route("/create")
def create_menu():
    return render_template("create_menu.html")


@bp.route("/create/new", methods=["GET", "POST"])
def create_new():
    if request.method == "POST":
        data = request.get_json(force=True)
        name = (data.get("name") or "").strip()
        questions = data.get("questions") or []
        error = _validate_questions(questions)
        if not name or not questions or error:
            return jsonify({"ok": False, "message": error or "Name and at least one question are required."}), 400
        quiz_id = db.create_quiz(name, questions)
        return jsonify({"ok": True, "id": quiz_id})
    return render_template("create_quiz.html", quiz=None)


@bp.route("/create/edit")
def edit_select():
    return render_template("edit_select.html", quizzes=db.list_quizzes_for_search())


@bp.route("/create/edit/<int:quiz_id>", methods=["GET", "POST"])
def edit_quiz(quiz_id):
    if request.method == "POST":
        data = request.get_json(force=True)
        name = (data.get("name") or "").strip()
        questions = data.get("questions") or []
        error = _validate_questions(questions)
        if not name or not questions or error:
            return jsonify({"ok": False, "message": error or "Name and at least one question are required."}), 400
        db.update_quiz(quiz_id, name, questions)
        images.cleanup_unused(db.images_in_use())   # drop pictures that were removed
        return jsonify({"ok": True})
    quiz = db.get_quiz(quiz_id)
    if not quiz:
        return redirect(url_for("main.edit_select"))
    imported = request.args.get("imported", type=int)
    duplicated = request.args.get("duplicated") == "1"
    return render_template("create_quiz.html", quiz=quiz, imported=imported, duplicated=duplicated)


# ---------- Import (CSV, or a Kahoot details page saved as PDF) / export ----------

MAX_CSV_BYTES = 1024 * 1024        # 1 MB is thousands of questions
MAX_PDF_BYTES = 40 * 1024 * 1024   # printed Kahoot pages with pictures are usually 1-5 MB


@bp.route("/create/import", methods=["GET", "POST"])
def import_quiz():
    if request.method == "GET":
        return render_template("import_quiz.html", errors=None, name="")

    upload = request.files.get("file")
    name = (request.form.get("name") or "").strip()
    if not upload or not upload.filename:
        return render_template("import_quiz.html", errors=["Choose a CSV or Kahoot PDF file to import."], name=name)
    fname = upload.filename.lower()
    if fname.endswith(".pdf"):
        return _import_kahoot_pdf(upload, name)
    if not fname.endswith(".csv"):
        return render_template("import_quiz.html", name=name, errors=[
            "That isn't a .csv or .pdf file. In Excel or Google Sheets, use File > Save As / Download > CSV. "
            "For Kahoot, print the kahoot's details page to PDF."])
    raw = upload.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        return render_template("import_quiz.html", errors=["That file is too large (1 MB max)."], name=name)

    questions, errors = csv_io.parse_csv(csv_io.decode_upload(raw))
    if errors:
        return render_template("import_quiz.html", errors=errors, name=name)

    if not name:
        name = os.path.splitext(os.path.basename(upload.filename))[0].strip() or "Imported quiz"
    quiz_id = db.create_quiz(db.unique_quiz_name(name[:100]), questions)
    return redirect(url_for("main.edit_quiz", quiz_id=quiz_id, imported=len(questions)))


def _import_kahoot_pdf(upload, name):
    raw = upload.read(MAX_PDF_BYTES + 1)
    if len(raw) > MAX_PDF_BYTES:
        return render_template("import_quiz.html", errors=["That PDF is too large (40 MB max)."], name=name)
    pdf_name, questions, warnings, errors = kahoot_pdf.parse_pdf(raw, images.save_image)
    if errors:
        return render_template("import_quiz.html", errors=errors, name=name)
    if not questions:
        return render_template("import_quiz.html", name=name, errors=[
            "None of the questions in this PDF can be imported."] + warnings)
    name = (name or pdf_name or os.path.splitext(os.path.basename(upload.filename))[0].strip()
            or "Imported quiz")[:100]
    if warnings:
        # Ask first. The questions (pictures already saved) ride along in the form; pictures
        # of an import that's cancelled are removed later by images.cleanup_unused().
        return render_template("import_quiz.html", errors=None, name=name, confirm={
            "warnings": warnings, "count": len(questions), "questions": json.dumps(questions)})
    quiz_id = db.create_quiz(db.unique_quiz_name(name), questions)
    return redirect(url_for("main.edit_quiz", quiz_id=quiz_id, imported=len(questions)))


@bp.route("/create/import/confirm", methods=["POST"])
def import_quiz_confirm():
    name = (request.form.get("name") or "").strip()[:100] or "Imported quiz"
    try:
        questions = json.loads(request.form.get("questions") or "[]")
        if not isinstance(questions, list) or not all(isinstance(q, dict) for q in questions):
            raise ValueError
    except ValueError:
        questions = None
    try:
        problem = "Nothing to import." if not questions else _validate_questions(questions)
    except (TypeError, AttributeError):
        problem = "That import couldn't be read. Please import the PDF again."
    if problem:
        return render_template("import_quiz.html", name=name, errors=[problem])
    keep = ("type", "text", "options", "correct_index", "correct_indices", "image")
    questions = [{k: q[k] for k in keep if k in q} for q in questions]
    quiz_id = db.create_quiz(db.unique_quiz_name(name), questions)
    return redirect(url_for("main.edit_quiz", quiz_id=quiz_id, imported=len(questions)))


@bp.route("/create/duplicate/<int:quiz_id>", methods=["POST"])
def duplicate_quiz(quiz_id):
    new_id = db.duplicate_quiz(quiz_id)
    if new_id is None:
        return redirect(url_for("main.edit_select"))
    return redirect(url_for("main.edit_quiz", quiz_id=new_id, duplicated=1))


# ---------- Question pictures ----------

@bp.route("/create/upload-image", methods=["POST"])
def upload_image():
    upload = request.files.get("image")
    if not upload:
        return jsonify({"ok": False, "message": "No picture was sent."}), 400
    try:
        name = images.save_image(upload.read(images.MAX_IMAGE_BYTES + 1))
    except ValueError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    return jsonify({"ok": True, "image": name, "url": images.url_for_image(name)})


@bp.route("/images/<name>")
def question_image(name):
    if not images.exists(name):
        abort(404)
    ext = name.rsplit(".", 1)[1]
    resp = send_from_directory(images.IMAGE_DIR, name, mimetype=images.MIMETYPES[ext], max_age=31536000)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.route("/create/export/<int:quiz_id>")
def export_quiz(quiz_id):
    quiz = db.get_quiz(quiz_id)
    if not quiz:
        return redirect(url_for("main.edit_select"))
    filename = csv_io.csv_filename(quiz["name"])
    return Response(
        csv_io.quiz_to_csv(quiz),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )



@bp.route("/create/delete/<int:quiz_id>", methods=["POST"])
def delete_quiz_route(quiz_id):
    db.delete_quiz(quiz_id)
    images.cleanup_unused(db.images_in_use())
    return jsonify({"ok": True})


def _validate_questions(questions):
    """Server-side sanity check, mirrors the validation done in the browser."""
    for i, q in enumerate(questions, start=1):
        qtype = q.get("type", "mc")
        options = q.get("options") or []
        if not q.get("text", "").strip():
            return f"Question {i} is missing its text."
        if q.get("image") and not images.exists(q["image"]):
            return f"Question {i}'s picture couldn't be found. Please add it again."
        if any(not str(o).strip() for o in options):
            return f"Question {i} has a blank answer option."
        if qtype == "mc" and not (2 <= len(options) <= 4):
            return f"Question {i} (multiple choice) needs 2 to 4 answers."
        if qtype == "tf" and len(options) != 2:
            return f"Question {i} (true/false) needs exactly 2 answers."
        if qtype == "ms" and not (3 <= len(options) <= 6):
            return f"Question {i} (multi-select) needs 3 to 6 answers."
        if qtype in ("mc", "tf"):
            ci = q.get("correct_index")
            if not isinstance(ci, int) or not (0 <= ci < len(options)):
                return f"Question {i} needs a correct answer selected."
        elif qtype == "ms":
            indices = q.get("correct_indices") or []
            if not (2 <= len(indices) <= 4):
                return f"Question {i} (multi-select) needs 2-4 correct answers selected."
            if any(not isinstance(ci, int) or not (0 <= ci < len(options)) for ci in indices):
                return f"Question {i} has an invalid correct answer."
        else:
            return f"Question {i} has an unknown question type."
    return None
