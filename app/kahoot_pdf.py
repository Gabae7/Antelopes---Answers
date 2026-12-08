"""
Import a quiz from a Kahoot "Details" page saved or printed as a PDF.

On create.kahoot.it, open a kahoot's details page, show the answers, and
print it to PDF. Each question in that PDF looks like:

    3 - Quiz                      <- number and Kahoot question type
    [picture]  Quiz
               Question text ...
    [red ▲]    Answer 1                                   ✓ / ✗
    [blue ◆]   Answer 2                                   ✓ / ✗
    ...

How it's read:
  * Every page is drawn as a picture (pypdfium2). The words come from the
    PDF's own text when it has any (exact), otherwise from OCR (RapidOCR,
    loaded only when needed; "Microsoft Print to PDF" often saves pages as
    pictures only).
  * A line is an answer when a Kahoot answer color (red/blue/yellow/green)
    sits just to its left. The answer is correct when a green check (not a
    red X) is at the right end of its row.
  * The question's picture is the thumbnail to the left of the question; it
    is redrawn at high resolution and saved like an uploaded picture.

parse_pdf() returns (quiz_name, questions, warnings, errors). Questions use
the same dicts as the editor / db.create_quiz. Kahoot question types the game
can't play (Puzzle, Poll, Type answer, Slider, ...) are skipped and listed in
warnings so the host can decide whether to continue.
"""
import io
import re

TOP_BOTTOM_MARGIN = 0.035   # browser print header/footer (date, page title, URL) live here
RENDER_SCALE = 3            # 216 dpi: enough for OCR and for finding colors
IMAGE_SCALE = 8             # 576 dpi when cutting out a question's picture

# Kahoot answer colors (red ▲, blue ◆, yellow ●, green ■)
ANSWER_COLORS = [(226, 27, 60), (19, 104, 206), (216, 158, 0), (38, 137, 12)]
SUPPORTED_TYPES = {"quiz": "Quiz", "true or false": "True or false"}
HEADER_RE = re.compile(r"^(\d{1,3})\s*[-–—]\s*([A-Za-z][A-Za-z \-]*)$")
QUESTIONS_RE = re.compile(r"^Questions\s*\(\s*(\d+)\s*\)$", re.I)
END_LINES = {"details", "media credits"}
MAX_PDF_PAGES = 60

_ocr_engine = None


class Line:
    """A line of text on the stacked pages, in pixels at RENDER_SCALE."""
    __slots__ = ("text", "x0", "y0", "x1", "y1", "page")

    def __init__(self, text, x0, y0, x1, y1, page):
        self.text, self.x0, self.y0, self.x1, self.y1, self.page = text, x0, y0, x1, y1, page

    @property
    def ym(self):
        return (self.y0 + self.y1) / 2

    @property
    def h(self):
        return self.y1 - self.y0


# ---------------------------------------------------------------- reading text

def _text_lines(page, height, pageno):
    """Lines from the PDF's own text layer (empty if the page is only a picture)."""
    tp = page.get_textpage()
    n = tp.count_chars()
    chars = []
    for i in range(n):
        ch = tp.get_text_range(i, 1)
        if not ch or ch in "\r\n":
            continue
        left, bottom, right, top = tp.get_charbox(i)
        if ch.isspace():
            chars.append((" ", left, height - top, right, height - bottom))
        elif right > left and top > bottom:
            chars.append((ch, left, height - top, right, height - bottom))
    tp.close()
    if sum(1 for c in chars if not c[0].isspace()) < 20:
        return []
    # group characters into lines (same baseline band), split on big horizontal gaps
    lines, cur = [], None
    for ch, x0, y0, x1, y1 in chars:
        if ch == " " and cur is None:
            continue
        if cur is not None:
            hgt = max(y1 - y0, cur["y1"] - cur["y0"], 1)       # a dash is very short; use the line's height
            same_row = abs((y0 + y1) / 2 - (cur["y0"] + cur["y1"]) / 2) < 0.6 * hgt
            gap = x0 - cur["x1"]
            if ch == " ":
                if same_row:
                    cur["text"] += " "
                continue
            if same_row and -2 * hgt < gap < 2.2 * hgt:
                cur["text"] += ch
                cur["x1"] = max(cur["x1"], x1)
                cur["y0"], cur["y1"] = min(cur["y0"], y0), max(cur["y1"], y1)
                continue
            lines.append(cur)
        cur = {"text": ch, "x0": x0, "y0": y0, "x1": x1, "y1": y1}
    if cur:
        lines.append(cur)
    s = RENDER_SCALE
    return [Line(_clean(l["text"]), l["x0"] * s, l["y0"] * s, l["x1"] * s, l["y1"] * s, pageno)
            for l in lines if _clean(l["text"])]


def _ocr_lines(img, pageno):
    global _ocr_engine
    import numpy as np
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR   # big; only loaded for picture-only PDFs
        _ocr_engine = RapidOCR()
    result, _ = _ocr_engine(np.asarray(img.convert("RGB"))[:, :, ::-1])   # BGR, like OpenCV
    out = []
    for box, text, _conf in result or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        text = _clean(text)
        if text:
            out.append(Line(text, min(xs), min(ys), max(xs), max(ys), pageno))
    return out


def _clean(s):
    s = re.sub(r"\s+", " ", (s or "").replace(" ", " ")).strip()
    return s.strip("^⌃˄ˆ ").strip()


# ---------------------------------------------------------------- reading colors

def _near(c, ref, tol):
    return abs(c[0] - ref[0]) + abs(c[1] - ref[1]) + abs(c[2] - ref[2]) < tol


def _count(px, box, test, step=2):
    x0, y0, x1, y1 = (int(v) for v in box)
    n = 0
    for y in range(max(y0, 0), y1, step):
        for x in range(max(x0, 0), x1, step):
            if test(px[x, y]):
                n += 1
    return n


def _is_answer_color(c):
    return any(_near(c, ref, 90) for ref in ANSWER_COLORS)


def _is_green(c):
    r, g, b = c[:3]
    return g > 110 and g - r > 45 and g - b > 45


def _is_red(c):
    r, g, b = c[:3]
    return r > 170 and r - g > 80 and r - b > 40


# ---------------------------------------------------------------- the parser

def _render_pages(pdf):
    """Draw every page; returns [(PIL image, lines, used_ocr)] with lines on that page."""
    pages = []
    for i in range(min(len(pdf), MAX_PDF_PAGES)):
        page = pdf[i]
        w, h = page.get_size()
        img = page.render(scale=RENDER_SCALE).to_pil().convert("RGB")
        lines = _text_lines(page, h, i)
        used_ocr = not lines
        if used_ocr:
            lines = _ocr_lines(img, i)
        # drop the browser's print header/footer
        lo, hi = img.height * TOP_BOTTOM_MARGIN, img.height * (1 - TOP_BOTTOM_MARGIN)
        lines = [l for l in lines if l.y0 >= lo and l.y1 <= hi]
        pages.append((img, lines, used_ocr, (w, h)))
    return pages


def parse_pdf(raw, save_image=None):
    """
    Read a Kahoot details-page PDF.
    save_image(jpeg_bytes) -> file name is called for each question picture
    (pictures are skipped when it is None).
    Returns (quiz_name, questions, warnings, errors).
    """
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return None, [], [], ["PDF import isn't available (the pypdfium2 package is missing). "
                              "Run: pip install -r requirements.txt"]
    try:
        pdf = pdfium.PdfDocument(io.BytesIO(raw))
    except Exception:
        return None, [], [], ["That file couldn't be opened as a PDF."]
    try:
        try:
            pages = _render_pages(pdf)
        except ImportError:
            return None, [], [], ["This PDF is pictures only and needs text recognition (OCR), which isn't "
                                  "installed. Run: pip install -r requirements.txt"]
        return _parse_pages(pdf, pages, save_image)
    finally:
        pdf.close()


def _parse_pages(pdf, pages, save_image):
    # Stack the pages top to bottom so a question can continue onto the next page.
    offsets, y = [], 0
    for img, _lines, _o, _s in pages:
        offsets.append(y)
        y += img.height
    lines = []
    for (img, plines, _o, _s), off in zip(pages, offsets):
        for l in plines:
            lines.append(Line(l.text, l.x0, l.y0 + off, l.x1, l.y1 + off, l.page))
    lines.sort(key=lambda l: (round(l.ym / 12), l.x0))
    pw = pages[0][0].width if pages else 1

    def page_px(l):
        """(page image, offset) a stacked line belongs to."""
        return pages[l.page][0].load(), offsets[l.page]

    # quiz name and question count
    name, expected = None, None
    for i, l in enumerate(lines):
        m = QUESTIONS_RE.match(l.text)
        if m:
            expected = int(m.group(1))
            before = [b for b in lines[:i] if b.page == l.page]
            for j, b in enumerate(before):
                if b.text.lower() == "kahoot" and j + 1 < len(before):
                    name = before[j + 1].text
            break

    headers = [l for l in lines if l.x0 < pw * 0.14 and HEADER_RE.match(l.text)]
    if not headers:
        return name, [], [], ["This doesn't look like a Kahoot details page. On create.kahoot.it, open the "
                              "kahoot, then print the details page (with the questions listed) to PDF."]
    if any(h.x0 > pw * 0.4 for h in lines if HEADER_RE.match(h.text)):
        return name, [], [], ["This PDF shows the questions as cards side by side. On the Kahoot details "
                              "page, switch to the list view (one answer per row) and print it again."]
    end_y = min([l.y0 for l in lines if l.text.lower() in END_LINES and l.y0 > headers[-1].y0] or [y])

    questions, warnings, skipped = [], [], 0
    for k, hdr in enumerate(headers):
        num, ktype = HEADER_RE.match(hdr.text).groups()
        ktype = ktype.strip()
        block_end = headers[k + 1].y0 if k + 1 < len(headers) else end_y
        block = [l for l in lines if hdr.y1 <= l.ym < block_end and l is not hdr]

        # The small "Quiz" / "True or false" label sits above the question text and marks the
        # question's column. Text left of it and above it is inside the picture (meme captions);
        # answers are the rows below it that start further left, with an answer color beside them.
        label_line = next((l for l in block if l.text.lower() == ktype.lower()), None)
        col = (label_line.x0 if label_line else pw * 0.22) - pw * 0.012
        below = [l for l in block if label_line is None or l.y0 > label_line.y0]

        def marked_answer(l):
            px, off = page_px(l)
            img = pages[l.page][0]
            pad = max(l.h * 0.3, 3)
            box = (max(l.x0 - pw * 0.075, 0), max(l.y0 - off - pad, 0), max(l.x0 - pw * 0.004, 1),
                   min(l.y1 - off + pad, img.height))
            return _count(px, box, _is_answer_color) >= 6

        def check_mark(l):
            px, off = page_px(l)
            img = pages[l.page][0]
            pad = max(l.h * 0.6, 6)
            box = (pw * 0.84, max(l.y0 - off - pad, 0), pw * 0.97, min(l.y1 - off + pad, img.height))
            return _count(px, box, _is_green, 1), _count(px, box, _is_red, 1)

        answers = []
        for l in below:
            if l.x0 >= col:
                continue
            if marked_answer(l):
                g, r = check_mark(l)
                answers.append({"line": l, "text": l.text, "correct": g > r and g >= 4})
            elif answers and l.y0 - answers[-1]["line"].y1 < l.h * 0.8:
                answers[-1]["text"] += " " + l.text          # an answer that wrapped onto two lines
                answers[-1]["line"] = l
        first_ans = min((a["line"].y0 for a in answers), default=block_end)
        qlines = [l for l in below if l is not label_line and l.x0 >= col and l.y1 <= first_ans + 2]
        qtext = " ".join(l.text for l in qlines).strip()
        options = [a["text"] for a in answers]
        correct = [i for i, a in enumerate(answers) if a["correct"]]
        label = f"Q{num} ({ktype})" + (f": {qtext[:70]}{'…' if len(qtext) > 70 else ''}" if qtext else "")

        kt = ktype.lower()
        if kt not in SUPPORTED_TYPES:
            warnings.append(f"{label} - {ktype} questions aren't supported, so it will be skipped.")
            skipped += 1
            continue
        if not qtext:
            warnings.append(f"{label} - the question text couldn't be read, so it will be skipped.")
            skipped += 1
            continue
        q = None
        if kt == "true or false":
            tf = {o.strip().lower(): i for i, o in enumerate(options)}
            if "true" in tf and "false" in tf and len(correct) == 1:
                q = {"type": "tf", "text": qtext, "options": ["True", "False"],
                     "correct_index": 0 if correct[0] == tf["true"] else 1}
            else:
                warnings.append(f"{label} - the True/False answer couldn't be read, so it will be skipped.")
        else:
            if not correct:
                warnings.append(f"{label} - no correct answer was marked, so it will be skipped.")
            elif len(correct) == 1 and 2 <= len(options) <= 4:
                q = {"type": "mc", "text": qtext, "options": options, "correct_index": correct[0]}
            elif len(correct) == 1:
                warnings.append(f"{label} - it has {len(options)} answers (multiple choice allows 2-4), "
                                "so it will be skipped.")
            elif 3 <= len(options) <= 6 and 2 <= len(correct) <= 4:
                q = {"type": "ms", "text": qtext, "options": options, "correct_indices": correct}
                warnings.append(f"{label} - it has {len(correct)} correct answers, so it becomes a "
                                "Select All That Apply question.")
            else:
                warnings.append(f"{label} - it has {len(correct)} correct answers out of {len(options)}, "
                                "which Select All That Apply can't hold (3-6 answers, 2-4 correct), "
                                "so it will be skipped.")
        if q is None:
            skipped += 1
            continue
        if save_image:
            ans_h = answers[0]["line"].h if answers else 0
            name_ = _cut_picture(pdf, pages, offsets, hdr, first_ans - ans_h * 0.9, block_end,
                                 col + pw * 0.008, save_image)
            if name_:
                q["image"] = name_
        questions.append(q)

    found = len(headers)
    if expected and found != expected:
        warnings.insert(0, f"The PDF says it has {expected} questions but {found} were found. "
                           "Part of the page may be missing from the PDF.")
    return name, questions, warnings, []


def _longest_run(values, gap=14):
    """The longest stretch of nearly consecutive numbers (drops thin card edges and stray dots)."""
    best, start, prev = (0, 0), None, None
    for v in values:
        if prev is None or v - prev > gap:
            start = v
        if v - start > best[1] - best[0]:
            best = (start, v)
        prev = v
    return best


def _cut_picture(pdf, pages, offsets, hdr, bottom_y, block_end, right_x, save_image):
    """Find the thumbnail left of the question text and save it at high resolution."""
    page_i = hdr.page
    img, _l, _o, (pw_pt, ph_pt) = pages[page_i]
    off = offsets[page_i]
    top = int(hdr.y1 - off + 4)
    bottom = int(min(bottom_y, block_end, off + img.height) - off - 2)
    x0, x1 = int(img.width * 0.05), int(right_x)
    if bottom - top < 30 or x1 - x0 < 30:
        return None
    px = img.load()

    def ink(c):
        return min(c) < 215 or max(c) - min(c) > 40     # not white / light grey
    need_r, need_c = max(3, (x1 - x0) // 3 // 10), max(3, (bottom - top) // 3 // 10)
    rows = [y for y in range(top, bottom) if sum(1 for x in range(x0, x1, 3) if ink(px[x, y])) >= need_r]
    cols = [x for x in range(x0, x1) if sum(1 for y in range(top, bottom, 3) if ink(px[x, y])) >= need_c]
    by0, by1 = _longest_run(rows)
    bx0, bx1 = _longest_run(cols)
    by1, bx1 = by1 + 1, bx1 + 1
    if by1 - by0 < 30 or bx1 - bx0 < 30:
        return None
    # redraw just that area at high resolution (PDF points, origin bottom-left)
    s = RENDER_SCALE
    crop = (bx0 / s, ph_pt - by1 / s, pw_pt - bx1 / s, by0 / s)   # left, bottom, right, top margins
    try:
        pic = pdf[page_i].render(scale=IMAGE_SCALE, crop=crop).to_pil().convert("RGB")
    except Exception:
        pic = img.crop((bx0, by0, bx1, by1))
    buf = io.BytesIO()
    pic.save(buf, "JPEG", quality=88)
    try:
        return save_image(buf.getvalue())
    except ValueError:
        return None
