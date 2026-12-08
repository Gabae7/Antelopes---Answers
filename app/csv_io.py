"""
Import / export quizzes as CSV files (one quiz per file, one row per question).

Layout (the header row is optional on import):

    Question, Type, Answer 1, Answer 2, Answer 3, Answer 4, Answer 5, Answer 6, Correct

  Type     MC = multiple choice (2-4 answers, 1 correct)
           TF = true/false (answers are always True/False)
           MS = multi-select (3-6 answers, 2-4 correct)
  Correct  the answer number(s), e.g. 2  or  1, 3, 5
           (True/False also accepts the words True or False)

The quiz name comes from the file name (and can be changed on import).
Files are written as UTF-8 with a byte-order mark so Excel shows accented
characters correctly; on import, Excel's Windows encoding is accepted too.
"""
import csv
import io
import re

HEADER = ["Question", "Type", "Answer 1", "Answer 2", "Answer 3",
          "Answer 4", "Answer 5", "Answer 6", "Correct"]
MAX_ANSWERS = 6

_TYPE_NAMES = {
    "mc": "mc", "multiple choice": "mc", "multiple-choice": "mc", "multiplechoice": "mc",
    "tf": "tf", "true/false": "tf", "true false": "tf", "true or false": "tf", "truefalse": "tf",
    "ms": "ms", "multi-select": "ms", "multi select": "ms", "multiselect": "ms", "select all": "ms",
}
_TYPE_LABELS = {"mc": "MC", "tf": "TF", "ms": "MS"}

# Cells starting with these could run as formulas when the CSV is opened in a
# spreadsheet, so exports prefix them with an apostrophe (removed on import).
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


# ---------------------------------------------------------------- export

def _safe_cell(value):
    value = str(value)
    return "'" + value if value.startswith(_FORMULA_START) else value


def quiz_to_csv(quiz):
    """Return the quiz as CSV text (with a BOM so Excel reads it as UTF-8)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(HEADER)
    for q in quiz["questions"]:
        options = list(q["options"])[:MAX_ANSWERS]
        options += [""] * (MAX_ANSWERS - len(options))
        if q["type"] == "ms":
            correct = ", ".join(str(i + 1) for i in sorted(q["correct_indices"] or []))
        else:
            correct = str((q["correct_index"] or 0) + 1)
        writer.writerow([_safe_cell(q["text"]), _TYPE_LABELS.get(q["type"], "MC")]
                        + [_safe_cell(o) for o in options] + [correct])
    return "﻿" + out.getvalue()


def csv_filename(quiz_name):
    """A file-system-safe file name for a quiz export."""
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", quiz_name)
    name = re.sub(r"\s+", " ", name).strip(" .") or "quiz"
    return name[:80] + ".csv"


# ---------------------------------------------------------------- import

def decode_upload(raw_bytes):
    """Bytes from an uploaded file -> text (UTF-8, falling back to Excel's Windows-1252)."""
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _clean(cell):
    cell = (cell or "").strip()
    if cell.startswith("'") and cell[1:2] in _FORMULA_START:
        cell = cell[1:]                      # undo the export's formula guard
    return cell


def _parse_numbers(text):
    parts = [p for p in re.split(r"[,;/&\s]+|\band\b", text, flags=re.I) if p]
    nums = []
    for p in parts:
        if not p.isdigit():
            return None
        nums.append(int(p))
    return nums


def parse_csv(text):
    """
    Parse CSV text into a list of question dicts in the app's format.

    Returns (questions, errors). If errors is non-empty, nothing should be
    saved. Row numbers in error messages match the spreadsheet's row numbers.
    """
    questions, errors = [], []
    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error as e:
        return [], [f"The file couldn't be read as a CSV ({e})."]

    for row_num, row in enumerate(rows, start=1):
        cells = [_clean(c) for c in row]
        if not any(cells):
            continue                                        # blank line
        if row_num == 1 and cells[0].lower() == "question":
            continue                                        # header row
        cells += [""] * (2 + MAX_ANSWERS + 1 - len(cells))
        text_cell, type_cell = cells[0], cells[1]
        answers = cells[2:2 + MAX_ANSWERS]
        correct_cell = cells[2 + MAX_ANSWERS]
        extra = [c for c in cells[3 + MAX_ANSWERS:] if c]
        where = f"Row {row_num}"

        problems = []
        if extra:
            problems.append(f"has more than {MAX_ANSWERS} answers or extra columns")
        if not text_cell:
            problems.append("is missing the question text")
        qtype = _TYPE_NAMES.get(re.sub(r"\s+", " ", type_cell.lower()))
        if not qtype:
            problems.append(f"has an unknown type '{type_cell}' (use MC, TF, or MS)"
                            if type_cell else "is missing the type (MC, TF, or MS)")

        if qtype == "tf":
            options = ["True", "False"]
            low = correct_cell.lower()
            if low in ("1", "true", "t"):
                correct_index = 0
            elif low in ("2", "false", "f"):
                correct_index = 1
            else:
                correct_index = None
                problems.append("needs Correct set to 1/True or 2/False")
            q = {"text": text_cell, "type": "tf", "options": options, "correct_index": correct_index}

        elif qtype in ("mc", "ms"):
            # answers must be filled in from Answer 1 with no gaps
            last = max((i for i, a in enumerate(answers) if a), default=-1)
            options = answers[:last + 1]
            if any(not a for a in options):
                gap = next(i for i, a in enumerate(options) if not a) + 1
                problems.append(f"has a blank Answer {gap} between other answers")
            nums = _parse_numbers(correct_cell) if correct_cell else None
            if not correct_cell:
                problems.append("is missing the correct answer number(s)")
            elif nums is None:
                problems.append(f"has Correct '{correct_cell}' - use answer numbers like 2 or 1, 3")
            elif any(n < 1 or n > len(options) for n in nums):
                problems.append(f"has Correct '{correct_cell}' pointing at an answer that doesn't exist")

            if qtype == "mc":
                if not 2 <= len(options) <= 4:
                    problems.append(f"is multiple choice, which needs 2 to 4 answers (found {len(options)})")
                if nums is not None and len(nums) != 1:
                    problems.append("is multiple choice, which needs exactly 1 correct answer "
                                    "(use MS for more than one)")
                q = {"text": text_cell, "type": "mc", "options": options,
                     "correct_index": (nums[0] - 1) if nums else None}
            else:
                if not 3 <= len(options) <= MAX_ANSWERS:
                    problems.append(f"is multi-select, which needs 3 to 6 answers (found {len(options)})")
                if nums is not None and not 2 <= len(set(nums)) <= 4:
                    problems.append("is multi-select, which needs 2 to 4 correct answers")
                q = {"text": text_cell, "type": "ms", "options": options,
                     "correct_indices": sorted({n - 1 for n in nums}) if nums else []}
        else:
            q = None

        if problems:
            errors.append(f"{where} " + "; ".join(problems) + ".")
        elif q:
            questions.append(q)

    if not questions and not errors:
        errors.append("The file doesn't contain any questions.")
    return questions, errors


# ---------------------------------------------------------------- game results report

_RESULT_LABELS = {"correct": "Correct", "partial": "Partial", "wrong": "Wrong", "none": "No answer"}


def _answer_text(record, answer):
    if answer is None or answer == []:
        return ""
    picks = answer if isinstance(answer, list) else [answer]
    opts = record["options"]
    return "; ".join(opts[i] if isinstance(i, int) and 0 <= i < len(opts) else "?" for i in picks)


def results_to_csv(room):
    """
    One row per player (everyone who joined, including anyone who left), with
    rank, final score, totals, and each question's answer + result.
    """
    history = sorted(room.history, key=lambda h: h["index"])
    players = sorted(room.ranked_players(), key=lambda p: (-p.score, p.name.lower()))

    header = ["Rank", "Player", "Score", "Correct", "Partial", "Wrong", "No answer"]
    for h in history:
        n = h["index"] + 1
        short = h["text"] if len(h["text"]) <= 60 else h["text"][:57] + "..."
        header += [f"Q{n} Answer ({short})", f"Q{n} Result"]

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow([_safe_cell(c) for c in header])

    rank, prev_score = 0, None
    for pos, p in enumerate(players, start=1):
        if p.score != prev_score:          # ties share a rank
            rank, prev_score = pos, p.score
        totals = {"correct": 0, "partial": 0, "wrong": 0, "none": 0}
        cells = []
        for h in history:
            entry = next((e for e in h["entries"] if e["pid"] == p.pid), None)
            if entry is None:
                cells += ["", "Left game"]
                continue
            totals[entry["result"]] += 1
            cells += [_safe_cell(_answer_text(h, entry["answer"])), _RESULT_LABELS[entry["result"]]]
        name = p.name + ("" if p.sid in room.players else " (left)")
        writer.writerow([rank, _safe_cell(name), p.score, totals["correct"], totals["partial"],
                         totals["wrong"], totals["none"]] + cells)
    return "﻿" + out.getvalue()
