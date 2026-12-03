#!/usr/bin/env python3
"""Draw 'The World in One Day - Thursday 3 December 2026' as a 1024x1024
six-panel newspaper front page, using only the Python standard library.

No network, no fonts on disk, no third-party packages: every glyph is a
5x7 bitmap defined below, and the PNG is encoded by hand (zlib + struct).
The output is fully deterministic: same bytes on every run.
"""

import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- font
# Each glyph is 7 rows of 5 pixels, '#' = ink, '.' = empty.
FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".....", ".....", ".....", ".##..", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    "%": ("##..#", "##.#.", "....#", "...#.", "..#..", ".#.##", "#..##"),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
}

CHAR_W = 6  # 5 px glyph + 1 px gap, before scaling


def text_width(text, scale):
    return len(text) * CHAR_W * scale - scale


def wrap_text(text, max_width, scale):
    """Greedy word wrap; returns a list of lines that fit max_width px."""
    lines, cur = [], ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = color

    def rect(self, x, y, w, h, color):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:(y1 - y0) * 0 + i + (x1 - x0) * 3] = color * (x1 - x0)

    def frame(self, x, y, w, h, color, t=2):
        self.rect(x, y, w, t, color)
        self.rect(x, y + h - t, w, t, color)
        self.rect(x, y, t, h, color)
        self.rect(x + w - t, y, t, h, color)

    def disc(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) ** 2) ** 0.5)
            self.rect(cx - dx, yy, 2 * dx + 1, 1, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for s in range(steps + 1):
            x = round(x0 + (x1 - x0) * s / steps)
            y = round(y0 + (y1 - y0) * s / steps)
            self.rect(x - t // 2, y - t // 2, t, t, color)

    def glyph(self, ch, x, y, scale, color):
        rows = FONT.get(ch.upper(), FONT["?"])
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "#":
                    self.rect(x + c * scale, y + r * scale, scale, scale, color)

    def text(self, s, x, y, scale, color):
        cx = x
        for ch in s:
            self.glyph(ch, cx, y, scale, color)
            cx += CHAR_W * scale
        return cx

    def text_center(self, s, cx, y, scale, color):
        self.text(s, cx - text_width(s, scale) // 2, y, scale, color)


# ---------------------------------------------------------------- palette
PAPER = bytes((247, 243, 234))
INK = bytes((20, 24, 34))
NAVY = bytes((18, 33, 61))
WHITE = bytes((255, 255, 255))
GREY = bytes((90, 96, 110))
LIGHT = bytes((232, 226, 214))
RED = bytes((178, 34, 34))
ORANGE = bytes((204, 85, 0))
BLUE = bytes((31, 90, 160))
TEAL = bytes((0, 110, 110))
AMBER = bytes((176, 124, 0))
PURPLE = bytes((96, 58, 150))
SMOKE = bytes((150, 150, 155))

# ---------------------------------------------------------------- pictures
# Each pictogram is drawn in a 300x150 strip at the top of its cell,
# simple flat shapes on a pale background: a skyline, a map, a dome,
# a document, a pump, a phone. No photographs, no copied art.


def pic_riyadh(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((224, 232, 240)))
    cv.disc(x + 210, y + 34, 20, bytes((240, 200, 110)))  # low sun
    for bx, bw, bh in ((10, 42, 96), (62, 34, 70), (106, 46, 118),
                       (162, 36, 82), (208, 40, 104), (258, 30, 62)):
        cv.rect(x + bx, y + h - bh, bw, bh, NAVY)
    cv.rect(x + 122, y + h - 132, 14, 14, bytes((255, 210, 90)))  # lit window
    cv.rect(x + 40, y + h - 60, 10, 10, bytes((255, 210, 90)))
    cv.rect(x + 220, y + h - 70, 10, 10, bytes((255, 210, 90)))
    # smoke column over the tower
    for i, r in enumerate((7, 10, 13, 16)):
        cv.disc(x + 128 + i * 4, y + 26 - i * 6, r, SMOKE)
    cv.line(x + 60, y + 18, x + 128, y + 58, RED, 3)


def pic_papua(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((226, 238, 226)))
    cv.rect(x + 18, y + 62, 120, 44, bytes((52, 130, 84)))   # island
    cv.rect(x + 150, y + 40, 90, 34, bytes((52, 130, 84)))
    cv.rect(x + 246, y + 88, 40, 26, bytes((52, 130, 84)))
    cv.line(x + 20, y + 110, x + 280, y + 110, BLUE, 3)      # sea line
    for dx in (30, 70, 110, 190, 230):
        cv.disc(x + dx, y + 34, 5, RED)                      # unrest markers
    cv.rect(x + 96, y + 96, 8, 8, WHITE)
    cv.rect(x + 170, y + 52, 8, 8, WHITE)


def pic_senate(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((224, 232, 240)))
    cv.rect(x + 96, y + 96, 108, 40, WHITE)                  # capitol base
    for cx in (112, 140, 168, 188):
        cv.rect(x + cx, y + 66, 10, 32, WHITE)               # columns
    cv.disc(x + 150, y + 66, 34, WHITE)                      # dome
    cv.rect(x + 146, y + 24, 8, 12, WHITE)
    cv.rect(x + 228, y + 96, 44, 44, bytes((24, 24, 28)))    # chip
    for i in range(4):
        cv.rect(x + 236 + i * 8, y + 110, 4, 16, bytes((0, 200, 170)))
    cv.rect(x + 30, y + 96, 44, 44, bytes((24, 24, 28)))
    for i in range(4):
        cv.rect(x + 38 + i * 8, y + 110, 4, 16, bytes((0, 200, 170)))


def pic_budget(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((226, 234, 228)))
    cv.rect(x + 88, y + 22, 124, 110, WHITE)                 # budget paper
    cv.frame(x + 88, y + 22, 124, 110, NAVY, 3)
    cv.rect(x + 102, y + 38, 96, 10, TEAL)
    for i, ln in enumerate((64, 48, 72, 40)):
        cv.rect(x + 102, y + 62 + i * 16, ln, 7, GREY)
    # falling bars beside it
    for i, bh in enumerate((84, 62, 40, 22)):
        cv.rect(x + 226 + i * 16, y + 132 - bh, 11, bh, RED)
    cv.line(x + 222, y + 40, x + 286, y + 108, RED, 3)


def pic_petrol(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((240, 234, 214)))
    cv.rect(x + 40, y + 30, 84, 104, bytes((30, 90, 60)))    # pump
    cv.rect(x + 56, y + 46, 52, 30, WHITE)
    cv.text("16P", x + 60, y + 52, 2, RED)
    cv.rect(x + 124, y + 30, 10, 60, bytes((30, 90, 60)))
    cv.rect(x + 124, y + 86, 46, 10, bytes((30, 90, 60)))
    cv.rect(x + 160, y + 92, 14, 42, bytes((30, 90, 60)))
    # big down arrow = record fall
    cv.rect(x + 216, y + 30, 26, 62, AMBER)
    cv.line(x + 196, y + 92, x + 229, y + 128, AMBER, 1)
    cv.line(x + 262, y + 92, x + 229, y + 128, AMBER, 1)
    cv.rect(x + 196, y + 88, 66, 8, AMBER)


def pic_social(cv, x, y, w, h):
    cv.rect(x, y, w, h, bytes((232, 228, 244)))
    cv.rect(x + 118, y + 14, 64, 122, bytes((24, 24, 28)))   # phone
    cv.rect(x + 124, y + 22, 52, 106, WHITE)
    for i, col in enumerate((PURPLE, BLUE, RED)):
        cv.rect(x + 132, y + 32 + i * 30, 36, 18, col)
    cv.disc(x + 52, y + 44, 26, PURPLE)                     # speech bubbles
    cv.disc(x + 248, y + 100, 26, BLUE)
    cv.text("!", x + 48, y + 34, 3, WHITE)
    cv.text("?", x + 244, y + 90, 3, WHITE)


PICS = (pic_riyadh, pic_papua, pic_senate, pic_budget, pic_petrol, pic_social)

# ---------------------------------------------------------------- stories
# Facts verified against the research report (6 stories, dual-sourced).
# Stories 3 and 4 were re-checked on 3 Dec: the Senate hearing starts
# 10:00 ET (23:00 Beijing) and the Budget statement follows 14:00 UK
# (22:00 Beijing), so neither outcome exists yet -- both cells say
# "today" and quote only the pre-released testimony / known figures.
STORIES = [
    ("MIDDLE EAST", RED, "MISSILE DEBRIS HITS RIYADH TOWER",
     "FOUR HURT AS A HOUTHI MISSILE IS INTERCEPTED OVER THE SAUDI CAPITAL.",
     "2 SAUDIS, 2 EGYPTIANS INJURED. NO DEATHS REPORTED.", "RIYADH"),
    ("ASIA", ORANGE, "PAPUA RIOTS DEATH TOLL RISES TO 10",
     "SIX DEAD IN JAYAPURA, FOUR IN NDUGA AFTER A RUMOUR SPARKED UNREST.",
     "DOZENS OF BUILDINGS TORCHED. POLICE SAY MOST AREAS UNDER CONTROL.",
     "INDONESIA"),
    ("UNITED STATES", BLUE, "NVIDIA CHIEF HUANG TESTIFIES TODAY",
     "JENSEN HUANG FACES THE SENATE PANEL OVER AI CHIP EXPORT CONTROLS.",
     "WRITTEN TESTIMONY DENIES ANY DIVERSION OF CHIPS TO CHINA.",
     "WASHINGTON"),
    ("UNITED KINGDOM", TEAL, "SCOTLAND UNVEILS ITS BUDGET TODAY",
     "GILRUTH PRESENTS HER FIRST BUDGET AS FUNDING FALLS IN REAL TERMS.",
     "REAL-TERMS CUT OF GBP 650M FOR 2027-28. GILRUTH VOWS TO PRIORITISE NHS AND SCHOOLS.",
     "HOLYROOD"),
    ("UNITED KINGDOM", AMBER, "UK PETROL FALLS BY A RECORD 16P",
     "BIGGEST MONTHLY DROP SINCE 2000. A LITRE DOWN TO 155.69P.",
     "A 55-LITRE FILL NOW COSTS GBP 8.91 LESS THAN A MONTH AGO.",
     "LONDON"),
    ("EUROPE", PURPLE, "EUROPE WARNS OVER US SOCIAL MEDIA",
     "LEADERS SAY ALGORITHMS SPREAD FALSEHOODS AND CALL FOR TIGHTER RULES.",
     "FINLAND'S PRESIDENT: PLATFORMS ARE MEDIA AND MUST ANSWER FOR IT.",
     "EUROPE"),
]


def draw_cell(cv, x, y, w, h, story, pic):
    kicker, accent, title, body1, body2, place = story
    cv.rect(x, y, w, h, WHITE)
    cv.frame(x, y, w, h, LIGHT, 2)
    cv.rect(x, y, w, 8, accent)
    pic(cv, x + 10, y + 18, w - 20, 128)
    ty = y + 158
    cv.text(kicker, x + 12, ty, 2, accent)
    ty += 24
    for line in wrap_text(title, w - 24, 3):
        cv.text(line, x + 12, ty, 3, INK)
        ty += 26
    ty += 6
    for para in (body1, body2):
        for line in wrap_text(para, w - 24, 2):
            cv.text(line, x + 12, ty, 2, GREY)
            ty += 18
        ty += 4
    cv.text("3 DEC 2026 - " + place, x + 12, y + h - 26, 2, GREY)


def build():
    cv = Canvas(W, H, PAPER)
    # header
    cv.rect(0, 0, W, 118, NAVY)
    cv.text_center("THE WORLD IN ONE DAY", W // 2, 16, 5, WHITE)
    cv.text_center("THURSDAY 3 DECEMBER 2026", W // 2, 62, 3, bytes((255, 210, 90)))
    cv.text_center("SIX STORIES FROM AROUND THE WORLD", W // 2, 92, 2,
                   bytes((200, 208, 224)))
    # 3 x 2 grid
    gx, gy = 12, 130
    cw, ch = 322, 434
    gap = 11
    for i, story in enumerate(STORIES):
        cx = gx + (i % 3) * (cw + gap)
        cy = gy + (i // 3) * (ch + gap)
        draw_cell(cv, cx, cy, cw, ch, story, PICS[i])
    return cv


# ---------------------------------------------------------------- png out
def chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(cv, path):
    raw = bytearray()
    for yy in range(cv.h):
        raw.append(0)
        raw += cv.px[yy * cv.w * 3:(yy + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(build(), path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
