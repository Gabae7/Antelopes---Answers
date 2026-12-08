"""
In-memory game state for live rooms.

A quiz loaded from the database is "hosted", which creates a GameRoom with
a short join code. Players connect over Socket.IO using that code. All of
this lives in memory only - if the server restarts, live games are lost
(saved quizzes in the database are not affected).

Scoring:
  - "mc" / "tf": full points (scaled by how fast they answered) if the
    chosen index matches correct_index, otherwise 0.
  - "ms": partial credit. Each correct option picked adds credit, each
    wrong option picked subtracts credit, scaled by how many correct
    options the question has, then floored at 0 and scaled by speed.
"""
import itertools
import os
import random
import string
import threading
import time

QUESTION_SECONDS = 20
BUFFER_SECONDS = 5  # time players get to read the question before answers appear
AWAY_GRACE_SECONDS = 5  # a player whose game page is off screen this long is out until they come back
ANNOUNCE_SECONDS = 2  # first part of BUFFER_SECONDS: the mascot announces the question type
MAX_POINTS = 500
TIME_BONUS_POINTS = 500

# Every avatar_*.png in static/avatars, in file-name order. To add an avatar,
# drop a new PNG named like avatar_31_my_name.png into that folder and restart.
_AVATAR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "avatars")
AVATAR_FILES = sorted(
    f[:-4] for f in os.listdir(_AVATAR_DIR) if f.startswith("avatar_") and f.endswith(".png")
)
DEFAULT_AVATAR = "avatar_01_classic_tan" if "avatar_01_classic_tan" in AVATAR_FILES else AVATAR_FILES[0]


# Player reactions (static/js/reactions.js draws them). Keep these ids in sync.
REACTION_IDS = ("love", "cool", "sad", "trophy", "sleepy", "thinking")


def valid_avatar(name):
    """Only accept real avatar names (they end up in image URLs on other screens)."""
    return name if name in AVATAR_FILES else DEFAULT_AVATAR


class Player:
    def __init__(self, sid, name, avatar=DEFAULT_AVATAR):
        self.sid = sid
        self.name = name
        self.avatar = avatar
        self.score = 0
        self.answer = None  # int for mc/tf, list[int] for ms
        self.answered_at = None
        self.last_points = 0  # points earned on the current question
        self.pid = 0          # short public id (set by the room), stable for the whole game
        self.token = None     # secret from the player's browser, so they can rejoin after leaving
        self.played = False   # was in the game when a question started (shows in standings/results)
        self.sit_out = None   # question index they came back during; they can answer from the next one


def score_answer(question, answer, elapsed, question_seconds=QUESTION_SECONDS):
    """
    Returns the points earned for a single answer. Pure function so it can
    be unit tested without spinning up a server.
    """
    time_bonus = max(0.0, (question_seconds - elapsed) / question_seconds)
    base = MAX_POINTS + TIME_BONUS_POINTS * time_bonus

    if question["type"] == "ms":
        correct_set = set(question["correct_indices"])
        selected = set(answer) if isinstance(answer, (list, set, tuple)) else set()
        if not correct_set:
            return 0
        true_positives = len(selected & correct_set)
        false_positives = len(selected - correct_set)
        accuracy = (true_positives - false_positives) / len(correct_set)
        accuracy = max(0.0, min(1.0, accuracy))
        return int(round(accuracy * base))

    # mc / tf
    if answer == question["correct_index"]:
        return int(round(base))
    return 0


def classify_answer(question, answer):
    """
    'correct', 'partial', 'wrong' or 'none' - matches what the player's own
    screen says ('Correct!', 'Partially correct!', 'Not quite!', "Time's up!").
    Multi-select is 'partial' when some correct options were picked and no
    wrong ones.
    """
    if answer is None or (isinstance(answer, (list, tuple)) and len(answer) == 0):
        return "none"
    if question["type"] == "ms":
        correct_set = set(question["correct_indices"] or [])
        picked = set(answer) if isinstance(answer, (list, tuple, set)) else set()
        if picked == correct_set:
            return "correct"
        if picked & correct_set and not (picked - correct_set):
            return "partial"
        return "wrong"
    return "correct" if answer == question["correct_index"] else "wrong"


class GameRoom:
    def __init__(self, code, quiz, host_sid=None):
        self.code = code
        self.quiz = quiz
        self.host_sid = host_sid
        self.players = {}  # sid -> Player (currently connected)
        self.roster = {}   # sid -> Player (everyone who ever joined, for the results report)
        self.history = []  # one entry per finished question, see record_results()
        self.last_ranks = {}  # pid -> rank at the previous reveal (for the ▲/▼ on the leaderboard)
        self._pids = itertools.count(1)
        self.state = "lobby"  # lobby, intro, question, reveal, finished
        self.current_index = -1
        self.question_started_at = None
        self.lock = threading.Lock()
        self.reactions_enabled = True   # host can switch this off in the lobby
        self._reacted = set()           # (pid, screen) pairs: one reaction per player per screen
        self.away_pending = {}          # sid -> ticket while a "left the game" timer is running

    def add_player(self, sid, name, avatar=DEFAULT_AVATAR, token=None):
        with self.lock:
            player = Player(sid, name, avatar)
            player.pid = next(self._pids)
            player.token = token
            self.players[sid] = player
            self.roster[sid] = player
            return player

    def remove_player(self, sid):
        """Player left (closed the page, switched apps...). They stay on the
        roster with their score, so they can rejoin and still show in results."""
        with self.lock:
            self.players.pop(sid, None)

    def player_for_token(self, token):
        """The roster player who joined from this browser, if any."""
        if not token:
            return None
        for p in self.roster.values():
            if p.token == token:
                return p
        return None

    def rejoin(self, player, sid):
        """
        Put a player who left back into the game on connection `sid`. If a
        question is already under way they sit it out and play from the next
        one. Returns True if they were away (False if already active).
        """
        with self.lock:
            was_away = player.sid not in self.players or player.sid != sid
            self.players.pop(player.sid, None)
            self.roster.pop(player.sid, None)
            player.sid = sid
            self.players[sid] = player
            self.roster[sid] = player
            if was_away and self.state in ("intro", "question") and player.answer is None:
                player.sit_out = self.current_index
            if self.state != "lobby":
                player.played = True
            return was_away

    def is_active(self, sid):
        return sid in self.players

    def player_list(self):
        return [{"pid": p.pid, "name": p.name, "avatar": p.avatar, "score": p.score} for p in self.players.values()]

    def kick_player(self, pid):
        """
        Remove a player before the game starts. Returns their connection id
        (so they can be told), or None if there's no such player or the game
        has already started. Kicked players may join again.
        """
        with self.lock:
            if self.state != "lobby":
                return None
            for sid, p in list(self.players.items()):
                if p.pid == pid:
                    self.players.pop(sid, None)
                    self.roster.pop(sid, None)     # never played, so leave them out of the results
                    return sid
            return None

    def reaction_screen(self):
        """
        Which screen reactions belong to right now: the question number while
        its results are showing, "final" on the results screen, or None when
        players can't react (lobby, questions, or reactions switched off).
        """
        if not self.reactions_enabled:
            return None
        if self.state == "reveal":
            return self.current_index
        if self.state == "finished":
            return "final"
        return None

    def add_reaction(self, sid, reaction):
        """True if this player's reaction should go to the host's screen."""
        with self.lock:
            screen = self.reaction_screen()
            if screen is None or sid not in self.players or reaction not in REACTION_IDS:
                return False
            key = (self.players[sid].pid, screen)       # pid, so rejoining doesn't give a 2nd reaction
            if key in self._reacted:
                return False
            self._reacted.add(key)
            return True

    def current_question(self):
        if 0 <= self.current_index < len(self.quiz["questions"]):
            return self.quiz["questions"][self.current_index]
        return None

    def next_question(self):
        with self.lock:
            self.current_index += 1
            for p in self.players.values():
                p.played = True
            for p in self.roster.values():        # away players too, so nothing stale is left
                p.answer = None
                p.answered_at = None
                p.last_points = 0
            self.state = "intro"  # reading period: question shown, no answers yet
            self.question_started_at = None
            return self.current_question()

    def begin_answering(self):
        with self.lock:
            if self.state != "intro":
                return
            self.state = "question"
            self.question_started_at = time.time()

    def submit_answer(self, sid, answer):
        with self.lock:
            player = self.players.get(sid)
            if not player or player.answer is not None or self.state != "question":
                return False
            if player.sit_out == self.current_index:     # came back mid-question
                return False
            player.answer = answer
            player.answered_at = time.time()
            q = self.current_question()
            if q is not None:
                elapsed = max(0.0, player.answered_at - self.question_started_at)
                player.last_points = score_answer(q, answer, elapsed)
                player.score += player.last_points
            return True

    def all_answered(self):
        with self.lock:
            if not self.players:
                return False
            return all(p.answer is not None or p.sit_out == self.current_index for p in self.players.values())

    def answer_counts(self):
        """(answered, total) among players who can answer this question."""
        with self.lock:
            playing = [p for p in self.players.values() if p.sit_out != self.current_index]
            return sum(1 for p in playing if p.answer is not None), len(playing)

    def record_results(self):
        """
        Snapshot who answered what for the current question (called once, when
        the question is revealed). Returns the host's answer-details payload.
        """
        _ORDER = {"correct": 0, "partial": 1, "wrong": 2, "none": 3}
        with self.lock:
            q = self.current_question()
            if q is None:
                return None
            entries = []
            for sid, p in self.players.items():
                if p.sit_out == self.current_index:      # came back mid-question: not part of it
                    continue
                answer = p.answer
                if isinstance(answer, (list, tuple)):
                    answer = sorted(int(i) for i in answer if isinstance(i, int))
                entries.append({
                    "pid": p.pid,
                    "name": p.name,
                    "avatar": p.avatar,
                    "answer": answer,
                    "result": classify_answer(q, answer),
                    "points": p.last_points,
                })
            entries.sort(key=lambda e: (_ORDER[e["result"]], e["name"].lower()))
            record = {
                "index": self.current_index,
                "text": q["text"],
                "type": q["type"],
                "options": list(q["options"]),
                "correct_index": q.get("correct_index"),
                "correct_indices": q.get("correct_indices"),
                "entries": entries,
            }
            # replace if this question was somehow recorded already
            self.history = [h for h in self.history if h["index"] != self.current_index] + [record]

        counts = {k: 0 for k in _ORDER}
        option_counts = [0] * len(record["options"])   # how many players picked each answer
        for e in entries:
            counts[e["result"]] += 1
            picks = e["answer"] if isinstance(e["answer"], list) else ([] if e["answer"] is None else [e["answer"]])
            for i in picks:
                if isinstance(i, int) and 0 <= i < len(option_counts):
                    option_counts[i] += 1
        correct = record["correct_indices"] if record["type"] == "ms" else [record["correct_index"]]
        return {
            "index": record["index"],
            "type": record["type"],
            "options": record["options"],
            "counts": counts,
            "option_counts": option_counts,
            "correct": list(correct or []),
            "players": [{k: e[k] for k in ("name", "avatar", "answer", "result")} for e in entries],
        }

    def ranked_players(self):
        """Everyone in the game, including players who left (they keep their points)."""
        return [p for p in self.roster.values() if p.played or p.sid in self.players]

    def leaderboard(self):
        players = sorted(self.ranked_players(), key=lambda p: (-p.score, p.name.lower(), p.pid))
        return [{"pid": p.pid, "name": p.name, "avatar": p.avatar, "score": p.score,
                 "prev_score": p.score - p.last_points} for p in players]

    def standings(self):
        """
        Leaderboard for the reveal after a question, with each player's rank and
        their rank at the previous reveal (None on the first question, or for
        anyone who wasn't ranked then). Call once per question.
        """
        with self.lock:
            board = self.leaderboard()
            for rank, entry in enumerate(board, start=1):
                entry["rank"] = rank
                entry["prev_rank"] = self.last_ranks.get(entry["pid"])
            self.last_ranks = {e["pid"]: e["rank"] for e in board}
            return board

    def has_more_questions(self):
        return self.current_index + 1 < len(self.quiz["questions"])


class GameManager:
    def __init__(self):
        self.rooms = {}
        self.lock = threading.Lock()

    def create_room(self, quiz, host_sid=None):
        with self.lock:
            while True:
                code = "".join(random.choices(string.digits, k=5))
                if code not in self.rooms:
                    break
            room = GameRoom(code, quiz, host_sid)
            self.rooms[code] = room
            return room

    def get_room(self, code):
        return self.rooms.get(code)

    def remove_room(self, code):
        with self.lock:
            self.rooms.pop(code, None)


game_manager = GameManager()
