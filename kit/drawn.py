#!/usr/bin/env python3
"""What the app drew on its terminal, line by line (fifteenth pass, A3).

Claude Code 2.1.337 redraws its screen by sending only the letters that changed: where a letter stands in
the same place as in the frame before, it moves the cursor past it instead of sending it again. The stream
then holds "five-move:optons chaged" where the screen shows "five-moves: options changed". This keeps a
small terminal (the size the kit gives the app: 45 lines of 140), plays the stream onto it, and after each
piece of the stream notes every line that piece changed, as it then stands. What the kit reads as "what was
on the screen" is then every line that was drawn, as a person would have seen it.

Only what the app uses is followed: printing, line ends, cursor moves and places, erasing, a scroll region,
inserting and deleting lines and letters, the second screen, and saving the cursor. Colours and the rest are
passed over. Letters drawn two columns wide (East Asian wide, most emoji) take two columns.
"""
import re
import unicodedata

ROWS, COLS = 45, 140
_CSI = re.compile(r"\x1b\[([0-9;?<>=!]*)([ -/]*)([@-~])")
_OSC = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def _wide(ch):
    return unicodedata.east_asian_width(ch) in ("W", "F")


class Drawn:
    def __init__(self, rows=ROWS, cols=COLS):
        self.rows, self.cols = rows, cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.r = self.c = 0
        self.saved = (0, 0)
        self.top, self.bottom = 0, rows - 1
        self.pending = ""  # an escape sequence cut in two by the stream's pieces
        self.dirty = set()
        self.last = {}  # row -> the text last noted for it
        self.lines = []  # every line noted, in order

    # ---- the grid ----
    def _blank(self):
        return [" "] * self.cols

    def _scroll_up(self, n=1):
        for _ in range(n):
            del self.grid[self.top]
            self.grid.insert(self.bottom, self._blank())
        self.dirty.update(range(self.top, self.bottom + 1))

    def _scroll_down(self, n=1):
        for _ in range(n):
            del self.grid[self.bottom]
            self.grid.insert(self.top, self._blank())
        self.dirty.update(range(self.top, self.bottom + 1))

    def _linefeed(self):
        if self.r == self.bottom:
            self.note()  # what is about to scroll away is noted first
            self._scroll_up()
        elif self.r < self.rows - 1:
            self.r += 1

    def _put(self, ch):
        w = 2 if _wide(ch) else 1
        if self.c + w > self.cols:
            self.c = 0
            self._linefeed()
        row = self.grid[self.r]
        row[self.c] = ch
        if w == 2 and self.c + 1 < self.cols:
            row[self.c + 1] = ""
        self.dirty.add(self.r)
        self.c += w

    def _clip(self):
        self.r = max(0, min(self.rows - 1, self.r))
        self.c = max(0, min(self.cols - 1, self.c))

    # ---- sequences ----
    def _csi(self, params, inter, final):
        private = params.startswith("?")
        nums = [int(x) if x.isdigit() else 0 for x in params.lstrip("?<>=!").split(";")] if params.lstrip("?<>=!") else []

        def n(i=0, default=1):
            v = nums[i] if len(nums) > i else 0
            return v if v else default
        if inter:
            return
        if private:
            if final in "hl" and any(x in (47, 1047, 1049) for x in nums):
                self.note()
                self.grid = [self._blank() for _ in range(self.rows)]
                self.r = self.c = 0
                self.dirty.update(range(self.rows))
            return
        if final == "A":
            self.r -= n()
        elif final == "B" or final == "e":
            self.r += n()
        elif final == "C" or final == "a":
            self.c += n()
        elif final == "D":
            self.c -= n()
        elif final == "E":
            self.r, self.c = self.r + n(), 0
        elif final == "F":
            self.r, self.c = self.r - n(), 0
        elif final == "G" or final == "`":
            self.c = n() - 1
        elif final in "Hf":
            self.r, self.c = n(0) - 1, n(1) - 1
        elif final == "d":
            self.r = n() - 1
        elif final == "K":
            row, mode = self.grid[self.r], (nums[0] if nums else 0)
            span = range(self.c, self.cols) if mode == 0 else range(0, self.c + 1) if mode == 1 else range(self.cols)
            for i in span:
                row[i] = " "
            self.dirty.add(self.r)
        elif final == "J":
            mode = nums[0] if nums else 0
            if mode in (2, 3):
                self.note()
                self.grid = [self._blank() for _ in range(self.rows)]
                self.dirty.update(range(self.rows))
            elif mode == 0:
                self._csi("", "", "K")
                for i in range(self.r + 1, self.rows):
                    self.grid[i] = self._blank()
                    self.dirty.add(i)
            elif mode == 1:
                self._csi("1", "", "K")
                for i in range(0, self.r):
                    self.grid[i] = self._blank()
                    self.dirty.add(i)
        elif final == "X":
            row = self.grid[self.r]
            for i in range(self.c, min(self.cols, self.c + n())):
                row[i] = " "
            self.dirty.add(self.r)
        elif final == "P":
            row = self.grid[self.r]
            k = min(n(), self.cols - self.c)
            del row[self.c:self.c + k]
            row.extend([" "] * k)
            self.dirty.add(self.r)
        elif final == "@":
            row = self.grid[self.r]
            k = min(n(), self.cols - self.c)
            for _ in range(k):
                row.insert(self.c, " ")
            del row[self.cols:]
            self.dirty.add(self.r)
        elif final == "L" and self.top <= self.r <= self.bottom:
            for _ in range(n()):
                del self.grid[self.bottom]
                self.grid.insert(self.r, self._blank())
            self.dirty.update(range(self.r, self.bottom + 1))
        elif final == "M" and self.top <= self.r <= self.bottom:
            for _ in range(n()):
                del self.grid[self.r]
                self.grid.insert(self.bottom, self._blank())
            self.dirty.update(range(self.r, self.bottom + 1))
        elif final == "S":
            self._scroll_up(n())
        elif final == "T":
            self._scroll_down(n())
        elif final == "r":
            self.top, self.bottom = n(0) - 1, n(1, self.rows) - 1
            if not (0 <= self.top < self.bottom < self.rows):
                self.top, self.bottom = 0, self.rows - 1
            self.r = self.c = 0
        self._clip()

    def feed(self, data):
        """Plays a piece of the stream onto the screen and notes the lines it changed."""
        s, i = self.pending + data, 0
        self.pending = ""
        while i < len(s):
            ch = s[i]
            if ch == "\x1b":
                if i + 1 >= len(s):
                    self.pending = s[i:]
                    break
                nxt = s[i + 1]
                if nxt == "[":
                    m = _CSI.match(s, i)
                    if not m:
                        if len(s) - i < 64 and re.fullmatch(r"\x1b\[[0-9;?<>=! -/]*", s[i:]):
                            self.pending = s[i:]
                            break
                        i += 2
                        continue
                    self._csi(*m.groups())
                    i = m.end()
                    continue
                if nxt == "]":
                    m = _OSC.match(s, i)
                    if not m:
                        if len(s) - i < 4096:
                            self.pending = s[i:]
                            break
                        i += 2
                        continue
                    i = m.end()
                    continue
                if nxt == "7":
                    self.saved = (self.r, self.c)
                elif nxt == "8":
                    self.r, self.c = self.saved
                elif nxt == "M":
                    if self.r == self.top:
                        self._scroll_down()
                    else:
                        self.r = max(0, self.r - 1)
                elif nxt == "D":
                    self._linefeed()
                elif nxt == "E":
                    self.c = 0
                    self._linefeed()
                elif nxt in "()*+":
                    i += 3
                    continue
                i += 2
                continue
            if ch == "\r":
                self.c = 0
            elif ch == "\n" or ch == "\x0b" or ch == "\x0c":
                self._linefeed()
            elif ch == "\b":
                self.c = max(0, self.c - 1)
            elif ch == "\t":
                self.c = min(self.cols - 1, (self.c // 8 + 1) * 8)
            elif ch >= " " and ch != "\x7f":
                if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
                    pass  # joining marks and format letters take no column of their own
                else:
                    self._put(ch)
            i += 1
        self.note()

    def note(self):
        """Every line changed since the last note, as it now stands, unless it is blank or as last noted."""
        for row in sorted(self.dirty):
            text = "".join(self.grid[row]).rstrip()
            if text and self.last.get(row) != text:
                self.lines.append(text)
            self.last[row] = text
        self.dirty.clear()

    def text(self, start=0):
        return "\n".join(self.lines[start:])


def drawn_from(stream, pieces=None):
    """The lines drawn by a whole saved stream (for reading a screen file afterwards)."""
    d = Drawn()
    for piece in (pieces if pieces is not None else [stream]):
        d.feed(piece)
    return d


# For work on the kit itself (fifteenth pass, A3): with FM_WORD_LOG set to a file, every look for a word in
# what a terminal showed is written there as one line: the case, the word, whether it was found (sent or
# drawn), and whether it was found in what was sent alone (the kit's reading up to the fourteenth pass).
WORD_LOG = None


class Shown(str):
    """What a terminal showed (Tui.text): sent and drawn, with what was sent alone beside it."""

    def __new__(cls, both, sent, case):
        s = super().__new__(cls, both)
        s.sent, s.case = sent, case
        return s

    def __contains__(self, word):
        found = str.__contains__(self, word)
        if WORD_LOG and isinstance(word, str):
            import json
            try:
                with open(WORD_LOG, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"case": self.case, "word": word, "found": found, "in_sent": word in self.sent}) + "\n")
            except OSError:
                pass
        return found

    def lower(self):
        return Shown(str.lower(self), self.sent.lower(), self.case)
