from flask import request, session
from flask_socketio import join_room, leave_room

from . import images, name_filter, socketio
from .game import AWAY_GRACE_SECONDS, ANNOUNCE_SECONDS, BUFFER_SECONDS, REACTION_IDS, QUESTION_SECONDS, game_manager, valid_avatar


def _intro_payload(room):
    q = room.current_question()
    return {
        "index": room.current_index,
        "total": len(room.quiz["questions"]),
        "text": q["text"],
        "type": q["type"],
        "image": images.url_for_image(q.get("image")),   # shown on the host screen only
        "buffer_seconds": BUFFER_SECONDS,
        "announce_seconds": ANNOUNCE_SECONDS,   # question text appears after this
    }


def _options_payload(room):
    q = room.current_question()
    return {"options": q["options"], "type": q["type"], "seconds": QUESTION_SECONDS}


def _broadcast_question(room):
    socketio.emit("question_intro", _intro_payload(room), room=room.code)
    socketio.start_background_task(_reveal_options_after_buffer, room.code, room.current_index)


def _reveal_options_after_buffer(code, index):
    socketio.sleep(BUFFER_SECONDS)
    room = game_manager.get_room(code)
    if room and room.current_index == index and room.state == "intro":
        room.begin_answering()
        socketio.emit("question_options", _options_payload(room), room=code)
        socketio.start_background_task(_question_timer, code, index)


def _reveal(room):
    if room.state != "question":
        return
    room.state = "reveal"
    q = room.current_question()
    payload = {
        "leaderboard": room.standings(),
        "has_more": room.has_more_questions(),
        "react": room.reaction_screen() is not None,   # players may send one reaction
    }
    if q["type"] == "ms":
        payload["correct_indices"] = q["correct_indices"]
    else:
        payload["correct_index"] = q["correct_index"]
    socketio.emit("reveal", payload, room=room.code)

    # Who got it right/wrong goes ONLY to the host's connection, never to players.
    details = room.record_results()
    if details and room.host_sid:
        socketio.emit("answer_details", details, room=room.host_sid)


def _question_timer(code, index):
    socketio.sleep(QUESTION_SECONDS)
    room = game_manager.get_room(code)
    if room and room.current_index == index and room.state == "question":
        _reveal(room)


@socketio.on("host_join")
def on_host_join(data):
    code = (data or {}).get("code", "")
    room = game_manager.get_room(code)
    if not room:
        socketio.emit("error", {"message": "Room not found."}, room=request.sid)
        return
    # Only the browser that started this game may control it.
    if code not in session.get("hosted_rooms", []):
        socketio.emit("error", {"message": "Only the host who started this game can control it."}, room=request.sid)
        return
    room.host_sid = request.sid
    join_room(code)
    socketio.emit("lobby_update", {"players": room.player_list()}, room=code)


@socketio.on("player_join")
def on_player_join(data):
    data = data or {}
    code = (data.get("code") or "").strip()
    name = (data.get("name") or "Player").strip()[:20] or "Player"
    avatar = valid_avatar((data.get("avatar") or "").strip())
    token = str(data.get("token") or "")[:64] or None
    room = game_manager.get_room(code)
    if not room:
        socketio.emit("join_result", {"ok": False, "message": "That code doesn't exist."}, room=request.sid)
        return
    # Same browser coming back (reloaded, closed and reopened, phone woke up):
    # put them back in with their score instead of making a new player.
    returning = room.player_for_token(token)
    if returning:
        if room.state == "lobby" and (name, avatar) != (returning.name, returning.avatar):
            # Back on the join page before the start to change their name/avatar.
            if not name_filter.is_allowed(name):
                socketio.emit("join_result", {"ok": False, "message": name_filter.MESSAGE, "bad_name": True}, room=request.sid)
                return
            returning.name, returning.avatar = name, avatar
        _bring_back(room, returning, request.sid)
        return
    if room.state != "lobby":
        socketio.emit("join_result", {"ok": False, "message": "This game has already started."}, room=request.sid)
        return
    if not name_filter.is_allowed(name):
        socketio.emit("join_result", {"ok": False, "message": name_filter.MESSAGE, "bad_name": True}, room=request.sid)
        return
    player = room.add_player(request.sid, name, avatar, token)
    join_room(code)
    socketio.emit("join_result", {"ok": True, "pid": player.pid, "name": player.name}, room=request.sid)
    socketio.emit("lobby_update", {"players": room.player_list()}, room=code)


# ---------- Leaving and coming back ----------
# A player "leaves" when their game page goes off screen (switched apps,
# locked phone, closed tab) or their connection drops. After a short grace
# period they're taken out of the game: they don't count toward
# "x/y answered" and can't answer. They keep their points and still show in
# the standings/results. Opening the game again on the same phone puts them
# back in, starting with the next question.

def _away_rooms(sid):
    return [r for r in list(game_manager.rooms.values()) if sid in r.roster]


def _start_away_timer(sid):
    for room in _away_rooms(sid):
        room.away_pending[sid] = room.away_pending.get(sid, 0) + 1
        socketio.start_background_task(_finish_leaving, room.code, sid, room.away_pending[sid])


def _finish_leaving(code, sid, ticket):
    socketio.sleep(AWAY_GRACE_SECONDS)
    room = game_manager.get_room(code)
    if not room or room.away_pending.get(sid) != ticket:
        return                                    # came back in time
    room.away_pending.pop(sid, None)
    if not room.is_active(sid):
        return
    room.remove_player(sid)
    if room.state == "lobby":
        socketio.emit("lobby_update", {"players": room.player_list()}, room=room.code)
    elif room.state == "question":
        _send_progress(room)
        if room.all_answered():                   # everyone still here has answered
            _reveal(room)


def _send_progress(room):
    if room.host_sid:
        answered, total = room.answer_counts()
        socketio.emit("answer_progress", {"answered": answered, "total": total}, room=room.host_sid)


def _bring_back(room, player, sid):
    room.away_pending.pop(player.sid, None)        # cancel a pending "left"
    room.away_pending.pop(sid, None)
    was_away = room.rejoin(player, sid)
    join_room(room.code, sid=sid)
    status = {
        "ok": True, "pid": player.pid, "name": player.name, "rejoined": was_away,
        "state": room.state, "score": player.score,
        "sit_out": player.sit_out == room.current_index and room.state in ("intro", "question"),
    }
    if room.state == "finished":
        status["game_over"] = {"leaderboard": room.leaderboard(), "react": room.reaction_screen() is not None}
    socketio.emit("join_result", status, room=sid)
    if room.state == "lobby":
        socketio.emit("lobby_update", {"players": room.player_list()}, room=room.code)
    elif room.state == "question" and was_away:
        _send_progress(room)


@socketio.on("player_away")
def on_player_away(data):
    """The player's game page went off screen."""
    _start_away_timer(request.sid)


@socketio.on("player_back")
def on_player_back(data):
    """The player's game page is on screen again."""
    sid = request.sid
    for room in _away_rooms(sid):
        player = room.roster.get(sid)
        if not player:
            continue
        if room.is_active(sid):
            room.away_pending.pop(sid, None)      # back within the grace period: nothing happened
        else:
            _bring_back(room, player, sid)


@socketio.on("start_game")
def on_start_game(data):
    code = (data or {}).get("code", "")
    room = game_manager.get_room(code)
    if not room or request.sid != room.host_sid:
        return
    q = room.next_question()
    if q:
        _broadcast_question(room)


@socketio.on("submit_answer")
def on_submit_answer(data):
    data = data or {}
    code = data.get("code", "")
    room = game_manager.get_room(code)
    if not room:
        return
    # Multi-select sends a list under "answer_indices"; mc/tf send a single
    # int under "answer_index".
    if "answer_indices" in data:
        answer = data.get("answer_indices")
    else:
        answer = data.get("answer_index")
    ok = room.submit_answer(request.sid, answer)
    if not ok:
        if not room.is_active(request.sid) or room.roster.get(request.sid) and room.roster[request.sid].sit_out == room.current_index:
            socketio.emit("answer_refused", {}, room=request.sid)
        return
    _send_progress(room)
    if room.all_answered():
        _reveal(room)


@socketio.on("next_question")
def on_next_question(data):
    code = (data or {}).get("code", "")
    room = game_manager.get_room(code)
    if not room or request.sid != room.host_sid:
        return
    if room.has_more_questions():
        room.next_question()
        _broadcast_question(room)
    else:
        room.state = "finished"
        socketio.emit("game_over", {
            "leaderboard": room.leaderboard(),
            "react": room.reaction_screen() is not None,
        }, room=code)


@socketio.on("kick_player")
def on_kick_player(data):
    """Host removes a player from the lobby (before the game starts)."""
    data = data or {}
    room = game_manager.get_room(data.get("code", ""))
    if not room or request.sid != room.host_sid:
        return
    try:
        pid = int(data.get("pid"))
    except (TypeError, ValueError):
        return
    sid = room.kick_player(pid)
    if not sid:
        return
    socketio.emit("kicked", {"message": "The host removed you from this game."}, room=sid)
    leave_room(room.code, sid=sid)
    socketio.emit("lobby_update", {"players": room.player_list()}, room=room.code)


@socketio.on("set_reactions")
def on_set_reactions(data):
    """Host turns player reactions on/off (lobby only)."""
    data = data or {}
    room = game_manager.get_room(data.get("code", ""))
    if not room or request.sid != room.host_sid or room.state != "lobby":
        return
    room.reactions_enabled = bool(data.get("enabled"))
    socketio.emit("reactions_setting", {"enabled": room.reactions_enabled}, room=room.host_sid)


@socketio.on("send_reaction")
def on_send_reaction(data):
    """
    A player reacts on the results screen of a question or on the final
    results. The server allows one per player per screen and only passes the
    reaction (no name or avatar) to the host's screen.
    """
    data = data or {}
    room = game_manager.get_room(data.get("code", ""))
    reaction = data.get("reaction")
    if not room or reaction not in REACTION_IDS:
        return
    ok = room.add_reaction(request.sid, reaction)
    socketio.emit("reaction_result", {"ok": ok}, room=request.sid)
    if ok and room.host_sid:
        socketio.emit("reaction", {"id": reaction}, room=room.host_sid)


@socketio.on("disconnect")
def on_disconnect():
    # Same as going off screen: out of the game after the grace period
    # unless they reconnect first.
    _start_away_timer(request.sid)
