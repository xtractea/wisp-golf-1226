#!/usr/bin/env python3
"""Wisp Open scorecard for keen-badger-42 (stdlib-only PNG renderer).

Four holes were solved in Wisp and verified locally with the official
Wisp Open kit (try.py, 40 random inputs per hole): sum 145 bytes,
fizz 240, letters 189, say 265. Total 839 vs par 881.
Renders at 2x supersampling, box-downsamples, writes entry.png.
"""
import math
import struct
import zlib

SS, W, H = 2, 1200, 800

GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "#####/..#../..#../..#../..#../..#../#####",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "0": ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    "1": "..#../.##../..#../..#../..#../..#../#####",
    "2": ".###./#...#/....#/..##./.#.../#..../#####",
    "3": "#####/...#./..#../...#./....#/#...#/.###.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": ".###./#..../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../..#../..#../..#..",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/....#/.###.",
    "-": "...../...../...../#####/...../...../.....",
    ".": "...../...../...../...../...../.##../.##..",
    " ": "...../...../...../...../...../...../.....",
}


def hx(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


class Img:
    def __init__(self):
        self.W, self.H = W * SS, H * SS
        self.buf = bytearray(self.W * self.H * 3)

    def _blend(self, x, y, col, a):
        if 0 <= x < self.W and 0 <= y < self.H:
            i = (y * self.W + x) * 3
            if a >= 1:
                self.buf[i:i + 3] = bytes(col)
            else:
                for k in range(3):
                    self.buf[i + k] = int(self.buf[i + k] * (1 - a) + col[k] * a)

    def vgrad(self, top, bot):
        for yy in range(self.H):
            t = yy / self.H
            col = bytes(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            i = yy * self.W * 3
            self.buf[i:i + self.W * 3] = col * self.W

    def shape(self, bbox, sdf, col, a=1.0):
        x0 = max(0, int(bbox[0] * SS)); y0 = max(0, int(bbox[1] * SS))
        x1 = min(self.W - 1, int(bbox[2] * SS) + 1)
        y1 = min(self.H - 1, int(bbox[3] * SS) + 1)
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                if sdf(xx / SS, yy / SS) <= 0:
                    self._blend(xx, yy, col, a)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0):
        self.shape((cx - rx, cy - ry, cx + rx, cy + ry),
                   lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 - 1,
                   col, a)

    def ring(self, cx, cy, rx, ry, wdt, col, a=1.0):
        m = min(rx, ry)
        self.shape((cx - rx - wdt, cy - ry - wdt, cx + rx + wdt, cy + ry + wdt),
                   lambda x, y: abs(math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * m - wdt / 2,
                   col, a)

    def rrect(self, x, y, w, h, r, col, a=1.0):
        cx, cy = x + w / 2, y + h / 2

        def sdf(px, py):
            qx = abs(px - cx) - (w / 2 - r)
            qy = abs(py - cy) - (h / 2 - r)
            return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
        self.shape((x, y, x + w, y + h), sdf, col, a)

    def seg(self, x1, y1, x2, y2, wdt, col, a=1.0):
        vx, vy = x2 - x1, y2 - y1
        ll = vx * vx + vy * vy or 1

        def sdf(px, py):
            t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / ll))
            return math.hypot(px - x1 - t * vx, py - y1 - t * vy) - wdt / 2
        p = wdt / 2 + 1
        self.shape((min(x1, x2) - p, min(y1, y2) - p,
                    max(x1, x2) + p, max(y1, y2) + p), sdf, col, a)

    def poly(self, pts, col, a=1.0):
        ys = [p[1] for p in pts]
        for yy in range(max(0, int(min(ys) * SS)), min(self.H - 1, int(max(ys) * SS)) + 1):
            py = yy / SS
            nodes = []
            for i in range(len(pts)):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % len(pts)]
                if (ay <= py < by) or (by <= py < ay):
                    nodes.append(ax + (py - ay) / (by - ay) * (bx - ax))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                for xx in range(max(0, int(nodes[i] * SS)),
                                min(self.W - 1, int(nodes[i + 1] * SS)) + 1):
                    self._blend(xx, yy, col, a)

    def text(self, s, cx, y, scale, col, align="c"):
        s = s.upper()
        cw = 5 * scale * 1.35
        total = cw * len(s) - 5 * scale * 0.35
        x = cx - total / 2 if align == "c" else cx
        if align == "r":
            x = cx - total
        for ch in s:
            for r, row in enumerate(GLYPHS.get(ch, GLYPHS[" "]).split("/")):
                for cch, bit in enumerate(row):
                    if bit == "#":
                        self.rrect(x + cch * scale, y + r * scale,
                                   scale * 1.22, scale * 1.22, scale * 0.3, col)
            x += cw
        return total

    def save(self, path):
        out = bytearray()
        for y in range(H):
            out.append(0)
            for x in range(W):
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.W + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.buf[i]; acc[1] += self.buf[i + 1]; acc[2] += self.buf[i + 2]
                out += bytes(v // (SS * SS) for v in acc)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(out), 9))
               + chunk(b"IEND", b""))
        open(path, "wb").write(png)


CREAM = hx("#FFF6E0"); INK = hx("#22301F"); TEAL = hx("#0E5A4C")
TEAL_D = hx("#083D33"); GOLD = hx("#F6B73C"); RED = hx("#D93636")
WHITE = hx("#FFFDF6"); GREY = hx("#7A8474"); LINE = hx("#D8C9A3")

HOLES = [("1", "SUM", 145, 170), ("2", "FIZZ", 240, 234),
         ("3", "LETTERS", 189, 227), ("4", "SAY", 265, 250)]


def draw():
    c = Img()
    c.vgrad(hx("#9ED6A5"), hx("#2E7D46"))
    c.ellipse(240, 880, 620, 260, hx("#3E9B4F"))          # fairway mounds
    c.ellipse(1020, 900, 560, 300, hx("#35914A"))
    c.ellipse(1080, 120, 90, 90, GOLD, 0.85)              # sun
    c.ring(1080, 120, 112, 112, 6, GOLD, 0.5)
    for x, y, s in ((120, 90, 1.0), (1010, 250, 0.8)):    # clouds
        c.ellipse(x, y, 70 * s, 30 * s, WHITE, 0.9)
        c.ellipse(x + 46 * s, y + 8 * s, 52 * s, 24 * s, WHITE, 0.9)

    # ---- scorecard panel ----
    c.rrect(66, 54, 764, 720, 30, hx("#1E4A2E"), 0.35)    # shadow
    c.rrect(56, 40, 764, 720, 30, CREAM)
    c.rrect(56, 40, 764, 122, 30, TEAL)
    c.rrect(56, 128, 764, 34, 4, TEAL)
    c.text("WISP OPEN", 438, 64, 11, CREAM)
    c.text("KEEN-BADGER-42", 438, 182, 7.5, TEAL_D)
    # table header
    hy = 250
    c.text("HOLE", 120, hy, 5, GREY, "l")
    c.text("BYTES", 620, hy, 5, GREY, "r")
    c.text("PAR", 772, hy, 5, GREY, "r")
    c.seg(104, hy + 56, 772, hy + 56, 4, LINE)
    y = hy + 72
    for num, name, got, par in HOLES:
        c.ellipse(140, y + 24, 27, 27, GOLD if got <= par else hx("#E4DCC4"))
        c.text(num, 140, y + 7, 5, INK)
        c.text(name, 196, y + 4, 6, INK, "l")
        c.text(str(got), 620, y + 4, 6.5, TEAL_D, "r")
        c.text(str(par), 772, y + 4, 6.5, GREY, "r")
        c.seg(104, y + 66, 772, y + 66, 3, LINE)
        y += 74
    c.text("TOTAL", 196, y + 4, 7, INK, "l")
    c.text("839", 620, y + 4, 7, RED, "r")
    c.text("881", 772, y + 4, 7, GREY, "r")
    c.rrect(228, y + 60, 420, 44, 22, GOLD)
    c.text("42 UNDER PAR", 438, y + 71, 4.8, INK)
    c.text("4 HOLES - LOCALLY VERIFIED", 438, y + 112, 3.8, GREY)

    # ---- wisp + flag + ball, right side ----
    gx, gy = 1006, 400
    c.ellipse(gx, gy - 70, 86, 92, WHITE)                 # wisp head
    c.poly([(gx - 86, gy - 70), (gx + 86, gy - 70), (gx + 86, gy + 96),
            (gx + 52, gy + 62), (gx + 18, gy + 100), (gx - 18, gy + 62),
            (gx - 52, gy + 100), (gx - 86, gy + 62)], WHITE)
    c.ellipse(gx - 32, gy - 78, 13, 19, INK)
    c.ellipse(gx + 32, gy - 78, 13, 19, INK)
    c.ellipse(gx - 36, gy - 86, 4.5, 6, WHITE)
    c.ellipse(gx + 28, gy - 86, 4.5, 6, WHITE)
    c.ellipse(gx, gy - 34, 12, 15, INK)                   # ooh mouth
    c.ellipse(gx - 58, gy - 40, 17, 11, hx("#FFB3A0"), 0.9)
    c.ellipse(gx + 58, gy - 40, 17, 11, hx("#FFB3A0"), 0.9)
    c.seg(gx + 70, gy + 30, gx + 128, gy + 150, 10, hx("#6B4A2A"))   # club
    c.rrect(gx + 112, gy + 146, 44, 18, 8, hx("#4A4A55"))
    # flag + hole + ball
    c.seg(928, 560, 928, 716, 8, WHITE)
    c.poly([(928, 560), (1010, 588), (928, 616)], RED)
    c.text("4", 956, 578, 4.5, WHITE)
    c.ellipse(928, 722, 62, 17, hx("#1E4A2E"))
    c.ellipse(928, 718, 46, 12, INK)
    c.ellipse(1058, 706, 34, 34, WHITE)
    c.ring(1058, 706, 34, 34, 4, hx("#D8D2C0"))
    for dx, dy in ((-14, -10), (2, -16), (16, -6), (-8, 6), (10, 10), (-18, 8)):
        c.ellipse(1058 + dx, 706 + dy, 4.5, 4.5, hx("#D8D2C0"))
    # dotted ball-flight arc from the club head toward the hole
    for i in range(13):
        t = i / 12
        ax = (gx + 128) + (928 - (gx + 128)) * t
        ay = (gy + 150) + (712 - (gy + 150)) * t - math.sin(t * math.pi) * 150
        c.ellipse(ax, ay, 5.5 - 2.5 * t, 5.5 - 2.5 * t, WHITE, 0.75)
    for x in (884, 1096, 1140):                           # grass tufts
        for dx in (-12, 0, 12):
            c.seg(x + dx, 742, x + dx * 1.7, 706, 6, hx("#2E7D46"))
    return c


if __name__ == "__main__":
    draw().save("entry.png")
    print("wrote entry.png", W, "x", H)
