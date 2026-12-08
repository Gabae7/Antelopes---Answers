"""
Blocks inappropriate player names in the lobby.

Two sources:
  1. The better-profanity package (pip install better-profanity): a list of
     ~900 English swear words / slurs, matched as whole words, with leetspeak
     (p0rn, b*tch, sh1t) handled for us. MIT licensed.
     https://github.com/snguyenthanh/better_profanity
  2. Our own editable lists in the name_filter/ folder (next to run.py):
       blocked_words.txt     extra whole words to block
       blocked_anywhere.txt  words blocked even inside a longer name ("xxFUCKxx")
       allowed_words.txt     exceptions (real names that get caught by mistake)
     Edits take effect right away (the files are re-read when they change).

If better-profanity isn't installed the game still works, but only the lists
in name_filter/ are used (a warning is printed once).

Use:  name_filter.is_allowed("Some Name")  ->  True / False
"""
import os
import re
import threading
import unicodedata

try:
    from better_profanity import Profanity
except ImportError:          # game still runs; only our own lists are used
    Profanity = None

from .paths import NAME_FILTER_DIR as FILTER_DIR  # name_filter/ (next to the .exe in the packaged app)
FILES = {
    "words": "blocked_words.txt",
    "anywhere": "blocked_anywhere.txt",
    "allowed": "allowed_words.txt",
}
MESSAGE = "That name isn't allowed. Please choose a different name."

# Leetspeak / look-alike characters, for the "anywhere" check.
LEET = str.maketrans({"0": "o", "1": "i", "!": "i", "|": "i", "3": "e", "4": "a", "@": "a",
                      "5": "s", "$": "s", "7": "t", "+": "t", "8": "b", "9": "g", "6": "g", "2": "z"})

_lock = threading.Lock()
_state = {"mtimes": None, "profanity": None, "anywhere": [], "allowed": set()}
_warned = False


def _read_list(key):
    path = os.path.join(FILTER_DIR, FILES[key])
    try:
        with open(path, encoding="utf-8") as f:
            lines = [ln.strip().lower() for ln in f]
    except FileNotFoundError:
        return []
    return [ln for ln in lines if ln and not ln.startswith("#")]


def _mtimes():
    out = []
    for name in FILES.values():
        try:
            out.append(os.path.getmtime(os.path.join(FILTER_DIR, name)))
        except OSError:
            out.append(None)
    return tuple(out)


def _load():
    """(Re)build the filter whenever one of the text files changes."""
    global _warned
    m = _mtimes()
    if _state["mtimes"] == m:
        return
    allowed = set(_read_list("allowed"))
    extra = _read_list("words")
    prof = None
    if Profanity is not None:
        prof = Profanity()
        prof.load_censor_words(whitelist_words=sorted(allowed))   # the package's built-in list
        if extra:
            prof.add_censor_words(extra)
    elif not _warned:
        _warned = True
        print("[name filter] better-profanity isn't installed, so only the lists in name_filter/ are used. "
              "Run: pip install -r requirements.txt")
    _state.update(mtimes=m, profanity=prof, allowed=allowed, extra=set(extra),
                  anywhere=[_squash(w) for w in _read_list("anywhere") if _squash(w)])


def _plain(text):
    """
    Strip accents and odd Unicode look-alikes ('Ｆúck' -> 'Fuck'), drop
    invisible characters (zero-width spaces etc.) and turn every kind of
    space (tabs, non-breaking spaces...) into a normal space.
    """
    text = unicodedata.normalize("NFKD", text)
    out = []
    for ch in text:
        if unicodedata.combining(ch) or unicodedata.category(ch) == "Cf":
            continue
        out.append(" " if ch.isspace() else ch)
    return "".join(out)


def _split_words(name):
    """'BigJerk_99' -> 'Big Jerk 99'  (camelCase, underscores, dots, dashes)."""
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return re.sub(r"[_\-.]+", " ", name)


def _rejoined(spaced):
    """
    Spaced-out versions of the name, so 'b u t t', 'b  u  t  t' and 'bu tt'
    are checked as 'butt':
      - runs of short pieces glued together ('bu tt' -> 'butt', 'sh it' -> 'shit')
      - all the single letters in a row merged ('big b u t t' -> 'big butt')
    """
    tokens = [t for t in spaced.split(" ") if t]
    out = set()
    for i in range(len(tokens)):
        for j in range(i + 2, len(tokens) + 1):
            # only short pieces (1-2 characters), so real names like "Ana L"
            # aren't glued into a word by accident
            if all(len(t) <= 2 for t in tokens[i:j]):
                out.add("".join(tokens[i:j]))
    merged = re.sub(r"(?<![^ ])(\S) (?=\S(?: |$))", r"\1", " ".join(tokens) + " ")
    out.add(merged.strip())
    return out


def _squash(text):
    """Lowercase, undo leetspeak, keep letters only: 'F_u-C.k' -> 'fuck'."""
    return re.sub(r"[^a-z]", "", text.lower().translate(LEET))


def _collapse(text):
    """'fuuuuck' -> 'fuck' (repeated letters squeezed)."""
    return re.sub(r"(.)\1+", r"\1", text)


def is_allowed(name):
    """False if the name contains a blocked word."""
    if not name:
        return True
    with _lock:
        _load()
        prof, anywhere, allowed, extra = _state["profanity"], _state["anywhere"], _state["allowed"], _state["extra"]

    plain = _plain(name)
    spaced = _split_words(plain)

    # 1) whole words (built-in list + blocked_words.txt), leetspeak included
    if prof is not None:
        for text in (spaced, plain, spaced.translate(LEET)):     # last one: '8utt' -> 'butt'
            if prof.contains_profanity(text):
                return False
    # 1b) letters split up with spaces: 'b u t t', 'f   u c k', 'bu tt'
    for text in _rejoined(spaced):
        if _squash(text) in allowed:
            continue
        if prof is not None and (prof.contains_profanity(text) or prof.contains_profanity(text.translate(LEET))):
            return False
    if prof is None:   # fallback when the package is missing
        words = {_squash(w) for w in spaced.split(" ")} | {_squash(t) for t in _rejoined(spaced)}
        if words & (extra - allowed):
            return False

    # 2) hidden inside a longer name ("xxfuckxx", "sh1tlord", "fuuuck")
    squashed = _squash(plain)
    for w in allowed:          # ignore allowed names so they can't trigger a match
        squashed = squashed.replace(_squash(w), "")
    collapsed = _collapse(squashed)
    for w in anywhere:
        if w in squashed or (_collapse(w) == w and w in collapsed):
            return False
    return True
