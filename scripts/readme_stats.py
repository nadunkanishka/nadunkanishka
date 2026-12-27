"""Draw the README's GitHub stats and activity graph as dotted, one-ink pictures.

Usage: GITHUB_TOKEN=... python3 scripts/readme_stats.py <github user> <output folder>

Writes stats-light.png, stats-dark.png, activity-light.png and activity-dark.png.
It needs only the standard library. For a preview without a token, set
STATS_SAMPLE to a JSON file that maps dates to contribution counts.
"""
import json
import os
import struct
import sys
import urllib.request
import zlib
from datetime import date, datetime, timedelta, timezone

CELL = 3  # each dot is 3 x 3 px, like the banner and the dino
WIDTH = 600
INK, MUTED = 1, 2
THEMES = {
    "light": {INK: (31, 35, 40), MUTED: (129, 139, 152)},
    "dark": {INK: (230, 237, 243), MUTED: (125, 133, 144)},
}

FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01110",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "111 010 010 010 010 010 111",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "010 110 010 010 010 010 111",
    "2": "01110 10001 00001 00110 01000 10000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    ",": "00 00 00 00 01 01 10",
    ".": "0 0 0 0 0 0 1",
    "-": "000 000 000 111 000 000 000",
    " ": "00 00 00 00 00 00 00",
}


class Canvas:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.px = [bytearray(width) for _ in range(height)]

    def rect(self, x, y, w, h, colour=INK):
        for row in range(max(y, 0), min(y + h, self.h)):
            for col in range(max(x, 0), min(x + w, self.w)):
                self.px[row][col] = colour

    def frame(self, x, y, w, h, t=1):
        self.rect(x, y, w, t)
        self.rect(x, y + h - t, w, t)
        self.rect(x, y, t, h)
        self.rect(x + w - t, y, t, h)

    def text(self, x, y, words, scale=1, colour=INK, align="left"):
        width = text_width(words, scale)
        x -= {"left": 0, "centre": width // 2, "right": width}[align]
        for char in words:
            rows = FONT[char].split()
            for j, row in enumerate(rows):
                for i, bit in enumerate(row):
                    if bit == "1":
                        self.rect(x + i * scale, y + j * scale, scale, scale, colour)
            x += (len(rows[0]) + 1) * scale

    def png(self, path, theme):
        width = self.w * CELL
        raw = bytearray()
        for row in self.px:
            line = bytearray()
            for value in row:
                line += bytes([value]) * CELL
            packed = bytearray((width + 3) // 4)
            for i, value in enumerate(line):
                packed[i // 4] |= value << (6 - 2 * (i % 4))
            raw += (b"\0" + packed) * CELL
        palette = bytes(3) + bytes(theme[INK]) + bytes(theme[MUTED])

        def chunk(kind, data):
            body = kind + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

        with open(path, "wb") as out:
            out.write(b"\x89PNG\r\n\x1a\n")
            out.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, self.h * CELL, 2, 3, 0, 0, 0)))
            out.write(chunk(b"PLTE", palette))
            out.write(chunk(b"tRNS", b"\0"))
            out.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
            out.write(chunk(b"IEND", b""))


def text_width(words, scale):
    return sum(len(FONT[c].split()[0]) + 1 for c in words) * scale - scale


def window(canvas, title):
    """A window like the one behind Spider-Man in the banner."""
    canvas.frame(0, 0, canvas.w, canvas.h, 2)
    canvas.rect(0, 24, canvas.w, 2)
    canvas.text(10, 6, title, 2)
    for i in range(3):
        canvas.frame(canvas.w - 24 - i * 20, 6, 14, 13, 2)


def short(day):
    return f"{day:%b} {day.day}".upper()


def query(token, text, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": text, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "readme-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    if answer.get("errors"):
        raise SystemExit(f"GitHub said: {answer['errors']}")
    return answer["data"]["user"]


def fetch(user, token, today):
    created = query(token, "query($u:String!){user(login:$u){createdAt}}", u=user)["createdAt"]
    days = {}
    for year in range(int(created[:4]), today.year + 1):
        found = query(
            token,
            "query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b)"
            "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}",
            u=user, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z",
        )
        for week in found["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days[date.fromisoformat(day["date"])] = day["contributionCount"]
    return days


def streaks(days, today):
    """Return (length, first day, last day) of the current and the longest streak."""
    none = (0, today, today)
    longest, run = none, none
    for day in sorted(d for d in days if d <= today):
        if days[day]:
            run = (run[0] + 1, run[1] if run[0] else day, day)
            if run[0] > longest[0]:
                longest = run
        elif day != today:  # a quiet today doesn't end the streak yet
            run = none
    return run, longest


def draw_stats(days, today):
    canvas = Canvas(WIDTH, 150)
    window(canvas, "STATS.EXE")
    active = [d for d in sorted(days) if days[d]]
    current, longest = streaks(days, today)
    span = lambda s: f"{short(s[1])} - {short(s[2])}" if s[0] else "NONE YET"
    since = f"SINCE {active[0]:%b %Y}".upper() if active else "NONE YET"
    columns = [
        (f"{sum(days.values()):,}", "CONTRIBUTIONS", since),
        (f"{current[0]:,}", "CURRENT STREAK", span(current)),
        (f"{longest[0]:,}", "LONGEST STREAK", span(longest)),
    ]
    for i, (number, label, dates) in enumerate(columns):
        middle = 100 + i * 200
        scale = 6 if text_width(number, 6) <= 176 else 4
        canvas.text(middle, 44 + (6 - scale) * 3, number, scale, align="centre")
        canvas.text(middle, 99, label, 2, align="centre")
        canvas.text(middle, 122, dates, 2, MUTED, "centre")
        if i:
            for y in range(40, 138, 6):
                canvas.rect(i * 200 - 1, y, 2, 2, MUTED)
    return canvas


def draw_activity(days, today):
    canvas = Canvas(WIDTH, 230)
    window(canvas, "ACTIVITY.EXE")
    last = [today - timedelta(days=30 - i) for i in range(31)]
    counts = [days.get(d, 0) for d in last]
    step = next(s for s in (1, 2, 3, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200, 250, 500, 1000, 10000) if s * 4 >= max(counts))
    left, right, top, bottom = 56, 582, 42, 192
    for i in range(5):
        y = bottom - (bottom - top) * i // 4
        canvas.text(left - 10, y - 7, str(step * i), 2, MUTED, "right")
        for x in range(left, right + 1, 6):
            canvas.rect(x, y, 2, 1, MUTED)
    for i in range(0, 31, 6):
        x = left + (right - left) * i // 30
        align = "left" if i == 0 else "right" if i == 30 else "centre"
        canvas.text(x + (3 if i == 30 else 0), bottom + 13, short(last[i]), 2, MUTED, align)

    level = lambda c: bottom - (bottom - top) * c / (step * 4)
    line = []
    for x in range(left, right + 1):
        place = (x - left) * 30 / (right - left)
        i = min(int(place), 29)
        line.append(level(counts[i] + (counts[i + 1] - counts[i]) * (place - i)))
    # shade under the line, dense at the top and thinner towards the bottom
    error = [[0.0] * (len(line) + 2) for _ in range(canvas.h + 1)]
    for y in range(top, bottom):
        for i, edge in enumerate(line):
            if y <= edge:
                continue
            want = 0.62 - 0.5 * (y - top) / (bottom - top) + error[y][i + 1]
            dot = want >= 0.5
            canvas.px[y][left + i] = INK if dot else 0
            spill = want - dot
            error[y][i + 2] += spill * 7 / 16
            error[y + 1][i] += spill * 3 / 16
            error[y + 1][i + 1] += spill * 5 / 16
            error[y + 1][i + 2] += spill / 16
    before = line[0]
    for i, edge in enumerate(line):
        a, b = sorted((round(before), round(edge)))
        canvas.rect(left + i - 1, a - 1, 2, b - a + 2)
        before = edge
    for i, count in enumerate(counts):
        if count:
            canvas.rect(left + (right - left) * i // 30 - 3, round(level(count)) - 3, 6, 6)
    return canvas


def main():
    user, folder = sys.argv[1:3]
    today = datetime.now(timezone.utc).date()
    sample = os.environ.get("STATS_SAMPLE")
    if sample:
        with open(sample) as source:
            days = {date.fromisoformat(d): n for d, n in json.load(source).items()}
    else:
        days = fetch(user, os.environ["GITHUB_TOKEN"], today)
    days = {d: n for d, n in days.items() if d <= today}
    os.makedirs(folder, exist_ok=True)
    for name, canvas in (("stats", draw_stats(days, today)), ("activity", draw_activity(days, today))):
        for theme, colours in THEMES.items():
            canvas.png(os.path.join(folder, f"{name}-{theme}.png"), colours)


if __name__ == "__main__":
    main()
