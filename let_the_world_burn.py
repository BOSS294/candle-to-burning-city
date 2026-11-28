# =============================================================================
# Project : ASCII FIRE REEL - CANDLE TO BURNING CITY
# Purpose : Render a 10-second, true full-screen terminal animation using only
#           text characters and ANSI true-colour output. A huge candle flickers
#           over a night city, tips over, and its flame ignites a skyline that
#           burns, smokes, collapses and ends as a wall of fire.
#           (No slogan text anywhere on screen - the picture does the talking.)
# Usage   : py let_the_world_burn.py            (tries to go full screen itself)
#           py let_the_world_burn.py --windowed (do not touch window state)
#           Keys: Q / Esc = quit, R = replay.
# Version : 2.0.0
# Developer: Mayank Chawdhari AKA BOSS294
# Changelog:
#   2.0.0 - Removed slogan text. Real full-screen (alt screen, auto F11 /
#           maximize, live resize handling, no scrolling). Candle and flame are
#           now procedural and scale with the terminal. Added a detailed
#           night city that ignites, smokes, shakes and collapses. Per-row
#           sky glow, embers, debris, wax drips. Pure standard library.
#   1.0.0 - Initial all-character terminal animation.
# =============================================================================

from __future__ import annotations

import ctypes
import math
import os
import random
import shutil
import sys
import time

DURATION = 10.0
TARGET_FPS = 30

# -----------------------------------------------------------------------------
# Colour registry: every foreground colour is pre-built once as an SGR string.
# -----------------------------------------------------------------------------
SGR: list[str] = []


def reg(r: float, g: float, b: float) -> int:
    SGR.append(f"\x1b[38;2;{int(r)};{int(g)};{int(b)}m")
    return len(SGR) - 1


def build_ramp(stops, n: int) -> int:
    """Register n colours interpolated across [(pos, (r,g,b)), ...]."""
    start = len(SGR)
    for i in range(n):
        t = i / (n - 1)
        for k in range(len(stops) - 1):
            p0, c0 = stops[k]
            p1, c1 = stops[k + 1]
            if t <= p1 or k == len(stops) - 2:
                u = 0.0 if p1 == p0 else min(1.0, max(0.0, (t - p0) / (p1 - p0)))
                reg(*[c0[j] + (c1[j] - c0[j]) * u for j in range(3)])
                break
    return start


HEAT_N = 48
HEAT = build_ramp([
    (0.00, (8, 0, 0)), (0.12, (60, 4, 0)), (0.30, (150, 20, 0)),
    (0.50, (225, 70, 0)), (0.68, (255, 140, 8)), (0.82, (255, 205, 60)),
    (0.93, (255, 244, 170)), (1.00, (255, 255, 255)),
], HEAT_N)

WAX_N = 20
WAX = build_ramp([(0.0, (52, 34, 30)), (0.5, (170, 140, 112)),
                  (0.85, (250, 232, 196)), (1.0, (255, 248, 226))], WAX_N)
FAR_N = 20
FAR = build_ramp([(0.0, (12, 14, 26)), (0.45, (70, 30, 24)), (1.0, (200, 70, 12))], FAR_N)
NEAR_N = 24
NEAR = build_ramp([(0.0, (22, 25, 40)), (0.4, (90, 36, 24)), (1.0, (235, 90, 16))], NEAR_N)
LEDGE_N = 20
LEDGE = build_ramp([(0.0, (30, 22, 20)), (0.5, (110, 50, 24)), (1.0, (235, 110, 30))], LEDGE_N)
GROUND_N = 16
GROUND = build_ramp([(0.0, (14, 14, 22)), (1.0, (200, 70, 14))], GROUND_N)
SMOKE_N = 14
SMOKE = build_ramp([(0.0, (16, 16, 20)), (0.6, (70, 66, 68)), (1.0, (150, 140, 138))], SMOKE_N)

C_F_CORE = reg(255, 250, 224)
C_F_MID = reg(255, 214, 90)
C_F_OUT = reg(255, 140, 20)
C_F_EDGE = reg(215, 60, 5)
C_F_BLUE = reg(110, 140, 255)
C_WICK = reg(40, 28, 28)
C_POOL = reg(255, 214, 120)
C_WIN = reg(255, 205, 110)
C_WIN_FAR = reg(190, 145, 70)
C_WIN_DARK = reg(10, 12, 20)
C_STAR = reg(150, 155, 190)
C_STAR2 = reg(90, 95, 120)
C_MOON = reg(235, 235, 215)
C_MOON2 = reg(150, 150, 140)
C_BEACON = reg(255, 40, 30)
C_ANT = reg(60, 62, 76)

NOISE = [random.random() for _ in range(4096)]
NMASK = 4095
FIRE_G = ".,:;+=itIfLC0GO8%#@"
FG_LAST = len(FIRE_G) - 1
WAXG = ".,:;+=*#%@"


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def smooth(v: float) -> float:
    v = clamp(v)
    return v * v * (3.0 - 2.0 * v)


# -----------------------------------------------------------------------------
# City building
# -----------------------------------------------------------------------------
class Building:
    __slots__ = ("x0", "w", "colh", "crumble", "walls", "wins", "ignite",
                 "collapse", "seed", "ant", "far")


class Scene:
    def __init__(self, W: int, H: int, seed: int = 1):
        self.W, self.H = W, H
        rng = random.Random(seed)
        self.rng = rng
        self.hy = int(H * 0.80)          # city base row
        self.ly = int(H * 0.88)          # ledge top row (candle stands here)
        if self.ly - self.hy < 2:
            self.ly = self.hy + 2
        # --- candle geometry (world units: 1 unit = 1 row = 2 columns) -------
        self.CH = min(H * 0.42, W * 0.22)
        self.CR = max(2.0, min(H * 0.085, W * 0.04))
        self.FH = min(H * 0.24, self.CH * 0.62)
        bx = max(2 * self.CR + 3, W * 0.5 - self.CH * 0.95)
        self.px = bx + 2 * self.CR       # pivot (bottom-right corner of candle)
        self.xi = int(self.px + 2 * self.CH)   # where the flame lands
        self.drips = [(rng.uniform(0.25, 1.75) * self.CR, rng.uniform(0.10, 0.30) * self.CH)
                      for _ in range(6)]
        # --- fire grid & particles ------------------------------------------
        self.heat = [[0.0] * W for _ in range(H)]
        self.smoke: list[list] = []
        self.hot: list[list] = []
        self.burst = False
        # --- sky ------------------------------------------------------------
        self.stars = [(rng.randrange(W), rng.randrange(max(1, int(self.hy * 0.62))),
                       rng.random() * 6.28, rng.choice(".*+.")) for _ in range(60 + W // 3)]
        # --- ground / ledge static glyph rows -------------------------------
        hy, ly = self.hy, self.ly
        self.gl_rows = {}
        for y in range(hy, H):
            row = []
            for x in range(W):
                if y == hy:
                    ch = "_"
                elif y < ly:
                    if y == (hy + ly) // 2 and (x // 5) % 2 == 0 and x % 5 < 3:
                        ch = "-"
                    else:
                        ch = ":" if (x * 7 + y * 3) % 5 == 0 else "."
                elif y == ly:
                    ch = "="
                else:
                    ch = "|" if (x + 4 * (y & 1)) % 8 == 0 else "_"
                row.append(ch)
            self.gl_rows[y] = row
        self.layers = [self._build_layer(0), self._build_layer(1)]

    # ------------------------------------------------------------------ city
    def _build_layer(self, layer: int) -> list[Building]:
        W, H, hy, rng, xi = self.W, self.H, self.hy, self.rng, self.xi
        far = layer == 0
        out: list[Building] = []
        x = -rng.randint(2, 8)
        bid = 0
        while x < W + 2:
            if far:
                w = rng.randint(max(5, W // 38), max(9, W // 15))
                lo, hi = 0.10, 0.36
            else:
                w = rng.randint(max(7, W // 24), max(13, W // 10))
                lo, hi = 0.14, 0.48
            mid = (x + w / 2) / W
            boost = 1.0 + 0.45 * max(0.0, 1.0 - abs(mid - 0.62) * 2.2)
            h = int(H * (lo + (hi - lo) * rng.random() ** 0.9) * boost)
            cap = hy - 2
            h = max(4, min(h, int(hy * 0.8)))
            colh = [h] * w
            ant = None
            style = rng.random()
            if style < 0.25:
                for i in range(w):
                    if i < w // 4 or i >= w - w // 4:
                        colh[i] = max(3, int(h * 0.82))
            elif style < 0.40:
                for i in range(w):
                    k = max(0.0, 1.0 - abs(i - (w - 1) / 2) / (w * 0.28))
                    colh[i] = h + int(k * h * 0.22)
            elif style < 0.60:
                ant = (w // 2, rng.randint(3, max(4, int(H * 0.12))))
            elif style < 0.70:
                a0 = w // 4
                for i in range(a0, a0 + max(2, w // 4)):
                    colh[i] = h + int(H * 0.05) + 1
            colh = [min(c, cap) for c in colh]

            b = Building()
            b.x0, b.w, b.colh, b.far, b.ant = x, w, colh, far, ant
            b.seed = bid * 37 + layer * 1000 + 11
            b.crumble = [rng.random() for _ in range(w)]
            wall_ch = ":" if far else "%"
            walls, wins = [], []
            for lx in range(w):
                n = colh[lx]
                col = []
                for r in range(n):
                    rfb = n - 1 - r
                    if r == 0:
                        ch = "="
                    elif lx == 0 or lx == w - 1:
                        ch = "|"
                    elif rfb % 6 == 0:
                        ch = "="
                    else:
                        ch = wall_ch
                    col.append(ch)
                walls.append(col)
                if 1 <= lx <= w - 2 and lx % 4 in (1, 2):
                    for rfb in range(2, n - 2):
                        if rfb % 3 == 1 and rfb % 6 != 0:
                            hv = (((lx >> 2) * 977 + (rfb // 3) * 7919 + b.seed * 131)
                                  * 2654435761 >> 5) & 255
                            wins.append((lx, rfb, hv))
            b.walls, b.wins = walls, wins
            cx = x + w / 2
            dist = abs(cx - xi) / max(xi, W - xi, 1)
            b.ignite = 3.5 + dist * 3.5 + rng.random() * 0.7 + (0.45 if far else 0.0)
            chance = 0.45 if far else 0.62
            col_t = b.ignite + 1.7 + rng.random() * 2.2
            b.collapse = col_t if (rng.random() < chance and col_t < DURATION - 0.6) else None
            out.append(b)
            bid += 1
            x += w + (rng.randint(-1, 2) if far else rng.randint(0, 2))
        return out

    # ---------------------------------------------------------------- state
    def candle_state(self, t: float):
        CH, CR = self.CH, self.CR
        if t < 1.2:
            a = 0.0
        elif t < 1.9:
            a = 0.045 * math.sin((t - 1.2) * 9.0) * smooth((t - 1.2) / 0.5)
        elif t < 3.0:
            p = (t - 1.9) / 1.1
            a = 1.5708 * p ** 2.1
        else:
            tb = t - 3.0
            a = 1.5708 - 0.09 * math.exp(-tb * 5.5) * abs(math.sin(tb * 14.0))
        if t < 1.9:
            fs = 1.0 + 0.03 * math.sin(t * 9.0)
        elif t < 3.0:
            fs = 1.0 - 0.3 * (t - 1.9) / 1.1
        else:
            fs = 0.7 * (1.0 - smooth((t - 3.0) / 1.5))
        ca, sa = math.cos(a), math.sin(a)
        tx = self.px + 2.0 * (-CR * ca + CH * sa)
        ty = self.ly + (-CR * sa - CH * ca)
        return a, fs, tx, ty

    def front(self, t: float) -> float:
        return 3.0 + self.W * smooth((t - 3.0) / 4.3)

    # ------------------------------------------------------------------ fire
    def step_fire(self, inf: float, n: int) -> None:
        W, H, heat = self.W, self.H, self.heat
        rnd = random.random
        L = 1.0 / max(4.0, H * (0.16 + 0.5 * inf))
        cmax = 1.7 * L
        for y in range(H - 2, -1, -1):
            b = heat[y + 1]
            if not any(b):
                heat[y] = [0.0] * W
                continue
            left = b[1:] + b[-1:]
            right = b[:1] + b[:-1]
            heat[y] = [v if (v := (m * 0.62 + (a if rnd() < 0.5 else c) * 0.38) * 0.99
                               - rnd() * cmax) > 0.0 else 0.0
                       for a, m, c in zip(left, b, right)]
        heat[H - 1] = [0.0] * W

    def ground_emit(self, t: float, inf: float) -> None:
        if t < 3.0:
            return
        W, hy, ly, heat, xi = self.W, self.hy, self.ly, self.heat, self.xi
        rnd = random.random
        front = self.front(t)
        gs = 0.55 + 0.45 * inf
        lo, hi = max(0, int(xi - front)), min(W, int(xi + front) + 1)
        inv = 1.0 / front
        row1, row2 = heat[ly - 1], heat[hy - 1]
        for x in range(lo, hi):
            e = 1.0 - abs(x - xi) * inv
            ch = min(1.0, 0.2 + 0.8 * e + 0.8 * inf)
            if rnd() < ch:
                v = gs * (0.55 + 0.45 * rnd()) * (0.6 + 0.4 * max(0.0, e))
                if row1[x] < v:
                    row1[x] = v
            if rnd() < ch * 0.55:
                v = (0.5 + 0.5 * rnd()) * (0.7 + 0.3 * max(0.0, e))
                if row2[x] < v:
                    row2[x] = v
        # ground embers
        for _ in range(1 + int(inf * 6)):
            if len(self.hot) < 380:
                x = rnd() * (hi - lo) + lo
                self._ember(x, ly - 2 - rnd() * 3)

    def _ember(self, x: float, y: float) -> None:
        rnd = random.random
        life = 1.0 + rnd() * 2.2
        sc = 0.6 + self.H / 80.0
        self.hot.append([x, y, 4.0 + rnd() * 14.0, -(6.0 + rnd() * 14.0) * sc,
                         life, life, 0, "'.*+`"[int(rnd() * 5)]])

    def composite_fire(self, n: int) -> None:
        W, H, heat, chars, cols = self.W, self.H, self.heat, self.chars, self.cols
        for y in range(H - 1):
            row = heat[y]
            if max(row) < 0.07:
                continue
            base = y * W
            for x, v in enumerate(row):
                if v < 0.07:
                    continue
                nz = NOISE[(x * 31 + y * 17 + n * 13) & NMASK]
                v2 = v + (nz - 0.5) * 0.14
                if v2 < 0.07 or (v2 < 0.2 and nz > 0.6):
                    continue
                if v2 > 1.0:
                    v2 = 1.0
                i = base + x
                chars[i] = FIRE_G[int(v2 * FG_LAST)]
                cols[i] = HEAT + int(v2 * (HEAT_N - 1))

    def draw_building_flames(self, t: float, n: int) -> None:
        """Draw distinct, rising flame tongues along the burning rooftops."""
        W, H, hy = self.W, self.H, self.hy
        chars, cols = self.chars, self.cols
        for layer in self.layers:
            for b in layer:
                age = t - b.ignite
                burn = smooth(age / 1.5) if age > 0.0 else 0.0
                if burn < 0.16:
                    continue
                collapse = (smooth((t - b.collapse) / 1.1)
                            if b.collapse is not None and t > b.collapse else 0.0)
                # Several independent tongues make the roofline ragged. Their
                # positions stay tied to the building while their height and
                # lean flicker from frame to frame.
                count = max(1, b.w // 4)
                for j in range(count):
                    seed = (b.seed * 97 + j * 193) & NMASK
                    active = NOISE[(seed + n * 5) & NMASK]
                    if active > 0.34 + burn * 0.63:
                        continue
                    lx = min(b.w - 1, int((j + 0.5) * b.w / count))
                    hgt = int(b.colh[lx] * (1.0 - collapse * (0.5 + 0.45 * b.crumble[lx])))
                    if hgt <= 0:
                        continue
                    roof = hy - hgt
                    phase = n * 0.31 + b.seed * 0.17 + j * 2.1
                    flicker = 0.72 + 0.28 * math.sin(phase) + 0.18 * NOISE[(seed + n * 11) & NMASK]
                    height = max(2, int(H * (0.035 + 0.095 * burn) * flicker))
                    height = min(height, roof + 1)
                    if height <= 0:
                        continue
                    lean = 0.9 * math.sin(phase * 0.7)
                    base_x = b.x0 + lx
                    for row in range(max(0, roof - height), roof):
                        tt = (roof - row) / height
                        # Rounded at the roof, then taper sharply to a pointed tip.
                        radius = (0.22 + 0.85 * math.sin(min(1.0, tt / 0.48) * math.pi / 2.0))
                        radius *= max(0.0, 1.0 - tt ** 1.25) ** 0.78
                        center = base_x + lean * tt + 0.35 * math.sin(phase + tt * 5.0) * tt
                        for x in range(int(center - radius - 0.5), int(center + radius + 1.5)):
                            if x < 0 or x >= W:
                                continue
                            d = abs((x + 0.5) - center) / max(0.1, radius)
                            if d > 1.0:
                                continue
                            wobble = NOISE[(x * 19 + row * 31 + n * 7 + seed) & NMASK]
                            if tt > 0.80:
                                col, glyph = C_F_MID, "^"
                            elif d < 0.34 and tt < 0.68:
                                col, glyph = C_F_CORE, "#" if wobble > 0.35 else "*"
                            elif d < 0.72:
                                col, glyph = C_F_MID, "%" if wobble > 0.45 else "&"
                            else:
                                col, glyph = C_F_OUT, "*" if wobble > 0.5 else ":"
                            idx = row * W + x
                            chars[idx], cols[idx] = glyph, col

    # ------------------------------------------------------------------- sky
    def draw_sky(self, t: float, n: int, g: float) -> None:
        W, hy, chars, cols = self.W, self.hy, self.chars, self.cols
        if g < 0.8:
            for (x, y, ph, ch) in self.stars:
                if y >= hy:
                    continue
                if NOISE[(x * 3 + y) & NMASK] < g * 1.25:
                    continue
                if math.sin(n * 0.09 + ph) > -0.55:
                    i = y * W + x
                    chars[i] = ch
                    cols[i] = C_STAR if NOISE[(x + y * 5) & NMASK] > 0.5 else C_STAR2
        alpha = 1.0 - g * 1.8
        if alpha > 0.05:
            mx, my = int(W * 0.82), int(hy * 0.2) + 2
            r = max(2.5, self.H * 0.07)
            col = C_MOON if alpha > 0.4 else C_MOON2
            for y in range(int(my - r) - 1, int(my + r) + 2):
                if y < 0 or y >= hy:
                    continue
                for x in range(int(mx - 2 * r) - 2, int(mx + 2 * r) + 3):
                    if x < 0 or x >= W:
                        continue
                    dx, dy = (x - mx) * 0.5, y - my
                    d2 = dx * dx + dy * dy
                    if d2 <= r * r:
                        i = y * W + x
                        nz = NOISE[(x * 5 + y * 9) & NMASK]
                        chars[i] = "o" if nz > 0.86 else ("@" if d2 < r * r * 0.6 else "O")
                        cols[i] = col

    # ------------------------------------------------------------------ city
    def draw_layer(self, layer: int, t: float, n: int, g: float, dt: float) -> None:
        W, H, hy = self.W, self.H, self.hy
        chars, cols, heat = self.chars, self.cols, self.heat
        rnd = random.random
        far = layer == 0
        ramp, rn = (FAR, FAR_N) if far else (NEAR, NEAR_N)
        for b in self.layers[layer]:
            ts = t - b.ignite
            burn = smooth(ts / 1.5) if ts > 0 else 0.0
            c = 0.0
            if b.collapse is not None and t > b.collapse:
                c = smooth((t - b.collapse) / 1.1)
                if 0.0 < c < 0.95:
                    self.shake_hint = max(self.shake_hint, 0.6)
            flick = 0.85 + 0.15 * NOISE[(n * 5 + b.seed) & NMASK]
            lvl = min(0.8, 0.04 + (0.18 if far else 0.24) * g + 0.5 * burn * flick)
            grad = min(0.2, 0.15 * g + 0.15 * burn)
            eh = [0] * b.w
            wl = b.walls
            for lx in range(b.w):
                x = b.x0 + lx
                if x < 0 or x >= W:
                    continue
                hgt = b.colh[lx]
                if c > 0.0:
                    hgt = int(hgt * (1.0 - c * (0.5 + 0.45 * b.crumble[lx])))
                if hgt <= 0:
                    continue
                eh[lx] = hgt
                top = hy - hgt
                i0, i1 = top * W + x, hy * W + x
                col = wl[lx]
                chars[i0:i1:W] = col if hgt == len(col) else col[len(col) - hgt:]
                v0 = lvl * (rn - 1)
                dv = grad * (rn - 1) / hgt
                cols[i0:i1:W] = [ramp + int(v0 + dv * k) for k in range(hgt)]
                if burn > 0.02 and rnd() < burn * 0.75:
                    yy = top + int(rnd() * 3)
                    if yy < hy:
                        v = 0.65 + 0.35 * rnd()
                        if heat[yy][x] < v:
                            heat[yy][x] = v
            # antenna with blinking beacon
            if b.ant and burn < 0.9 and c < 0.2:
                lx, ext = b.ant
                x = b.x0 + lx
                if 0 <= x < W and eh[lx]:
                    top = hy - eh[lx]
                    for k in range(1, ext + 1):
                        y = top - k
                        if y < 0:
                            break
                        i = y * W + x
                        if k == ext:
                            chars[i] = "*"
                            cols[i] = C_BEACON if (n // 8) % 2 == 0 else C_ANT
                        else:
                            chars[i] = "|"
                            cols[i] = C_ANT
            # windows
            for (lx, rfb, hv) in b.wins:
                x = b.x0 + lx
                if x < 0 or x >= W or rfb >= eh[lx] - 1:
                    continue
                y = hy - 1 - rfb
                i = y * W + x
                if burn > 0.18 + hv * 0.0024:
                    v = 0.55 + 0.45 * NOISE[(n * 3 + hv * 7 + x) & NMASK]
                    chars[i] = "#"
                    cols[i] = HEAT + int(v * (HEAT_N - 1))
                    if rnd() < 0.3 and heat[y][x] < v:
                        heat[y][x] = v
                elif hv < 150 and (n // 6 + hv) % 23 != 0:
                    chars[i] = "#"
                    cols[i] = C_WIN_FAR if far else C_WIN
                else:
                    chars[i] = "+"
                    cols[i] = C_WIN_DARK
            # particles from burning buildings
            mh = max(eh) if eh else 0
            if burn > 0.25 and mh:
                tx_ = b.x0 + rnd() * b.w
                ty_ = hy - mh
                if len(self.smoke) < 520 and rnd() < 0.16 * burn * (0.7 if far else 1.0):
                    life = 2.5 + rnd() * 2.0
                    self.smoke.append([tx_, ty_, 3.0 + rnd() * 6.0, -(2.5 + rnd() * 5.0), life, life])
                if len(self.hot) < 380 and rnd() < 0.22 * burn:
                    self._ember(tx_, ty_)
            if b.collapse is not None and 0.0 < t - b.collapse < 1.2 and mh:
                for _ in range(3):
                    if len(self.hot) < 420:
                        life = 0.8 + rnd() * 0.8
                        self.hot.append([b.x0 + rnd() * b.w, hy - mh * (0.4 + 0.6 * rnd()),
                                         (rnd() - 0.5) * 14.0, -rnd() * 8.0, life, life, 2,
                                         "#%&@="[int(rnd() * 5)]])

    # ---------------------------------------------------------- ground/ledge
    def draw_ground(self, t: float, g: float, fs: float, tx: float) -> None:
        W, H, hy, ly = self.W, self.H, self.hy, self.ly
        chars, cols = self.chars, self.cols
        gcov = smooth((t - 3.0) / 0.6)
        xi, front = self.xi, self.front(t)
        reach = self.CH * 2.2
        base = 0.05 + 0.5 * g
        light = []
        for x in range(W):
            lv = base
            if fs > 0.02:
                d = abs(x - tx)
                if d < reach:
                    lv += 0.5 * fs * (1.0 - d / reach)
            if gcov > 0.0:
                d = abs(x - xi)
                if d < front + 6:
                    lv += 0.45 * gcov * (1.0 - d / (front + 6))
            light.append(lv if lv < 1.0 else 1.0)
        for y in range(hy, H):
            s, e = y * W, (y + 1) * W
            chars[s:e] = self.gl_rows[y]
            if y < ly:
                cols[s:e] = [GROUND + int(lv * (GROUND_N - 1)) for lv in light]
            else:
                fac = 1.0 - 0.45 * (y - ly) / (H - ly + 1)
                cols[s:e] = [LEDGE + int(lv * fac * (LEDGE_N - 1)) for lv in light]

    # ---------------------------------------------------------------- candle
    def draw_halo(self, tx: float, ty: float, fs: float, n: int) -> None:
        W, chars, cols = self.W, self.chars, self.cols
        Rh = self.CH * 0.95 * (0.8 + 0.2 * fs)
        cx, cy = tx, ty - self.FH * 0.4 * fs
        i0 = 0.9 * fs * (0.9 + 0.1 * NOISE[(n * 3) & NMASK])
        xa, xb = max(0, int(cx - Rh * 2)), min(W, int(cx + Rh * 2) + 1)
        ya, yb = max(0, int(cy - Rh)), min(self.ly, int(cy + Rh) + 1)
        inv = 1.0 / (Rh * Rh)
        for y in range(ya, yb):
            dy = y + 0.5 - cy
            dy2 = dy * dy
            row = y * W
            for x in range(xa + ((y + n) & 1), xb, 2):
                dx = (x + 0.5 - cx) * 0.5
                r2 = (dx * dx + dy2) * inv
                if r2 >= 1.0:
                    continue
                k = 1.0 - r2
                inten = k * k * i0
                i = row + x
                if chars[i] == " ":
                    if NOISE[(x * 7 + y * 3 + n * 5) & NMASK] < inten * 1.3:
                        chars[i] = "." if inten < 0.35 else ":"
                        cols[i] = HEAT + 4 + int(inten * 8)
                elif inten > 0.2:
                    c = cols[i]
                    if FAR <= c < FAR + FAR_N - 7:
                        cols[i] = c + int(inten * 6)
                    elif NEAR <= c < NEAR + NEAR_N - 7:
                        cols[i] = c + int(inten * 7)

    def draw_candle(self, t: float, n: int, a: float, fs: float, tx: float, ty: float) -> None:
        W, H, chars, cols = self.W, self.H, self.chars, self.cols
        CH, CR, px, py = self.CH, self.CR, self.px, self.ly
        ca, sa = math.cos(a), math.sin(a)
        if fs > 0.05 and t < 4.6:
            self.draw_halo(tx, ty, fs, n)
        xs, ys = [], []
        for dx, dy in ((-2 * CR, 0.0), (0.0, 0.0), (-2 * CR, -CH), (0.0, -CH)):
            xs.append(px + 2.0 * (dx * ca - dy * sa))
            ys.append(py + dx * sa + dy * ca)
        xa, xb = max(0, int(min(xs)) - 2), min(W, int(max(xs)) + 3)
        ya, yb = max(0, int(min(ys)) - 2), min(H, self.ly, int(max(ys)) + 2)
        flame_i = clamp(fs)
        charr = smooth((t - 4.4) / 2.5)
        grow = 0.45 + 0.55 * smooth(t / 6.0)
        drips = [(dl, ml * grow) for dl, ml in self.drips]
        top_zone = 0.35 * CH
        two_r = 2 * CR
        for y in range(ya, yb):
            wy = (y + 0.5) - py
            row = y * W
            for x in range(xa, xb):
                wx = (x + 0.5 - px) * 0.5
                dx = wx * ca + wy * sa
                dy = -wx * sa + wy * ca
                if dy > 0.0 or dy < -CH:
                    continue
                u = dx + two_r
                if u < 0.0 or u > two_r:
                    continue
                s = (u - CR) / CR
                ftop = CH + dy
                nz = math.sqrt(max(0.0, 1.0 - s * s))
                lam = -0.5 * s + 0.83 * nz
                if lam < 0.0:
                    lam = 0.0
                bright = 0.2 + 0.7 * lam
                if flame_i > 0.05:
                    bright += 0.32 * flame_i * max(0.0, 1.0 - ftop / (CH * 0.8)) * (0.5 + 0.5 * nz)
                i = row + x
                if ftop < 0.9:
                    if abs(s) < 0.8 and flame_i > 0.05:
                        chars[i] = "~" if (n + x) & 2 else "="
                        cols[i] = C_POOL
                        continue
                    bright += 0.2
                elif ftop < top_zone:
                    for dl, ml in drips:
                        if abs(u - dl) < 0.34 and ftop < ml:
                            bright += 0.28
                            if ftop > ml - 0.9:
                                bright += 0.1
                            break
                if charr > 0.0:
                    bright *= 1.0 - 0.55 * charr
                bright = clamp(bright, 0.02, 1.0)
                chars[i] = WAXG[int(bright * 9.99)]
                cols[i] = WAX + int(bright * (WAX_N - 1))
        self.draw_flame(t, n, tx, ty, fs, a)

    def draw_flame(self, t: float, n: int, tx: float, ty: float, fs: float, a: float) -> None:
        if fs < 0.04:
            return
        W, H, chars, cols = self.W, self.H, self.chars, self.cols
        CR = self.CR
        ph = t * 13.0
        flick = 1.0 + 0.07 * math.sin(ph * 1.3) + 0.05 * math.sin(ph * 2.9)
        FH = self.FH * fs * flick
        fr = CR * 0.78 * fs
        amp = (0.32 + (0.9 if 1.9 < t < 3.3 else 0.0)) * fr
        xa, xb = max(0, int(tx - fr * 3.4 - 2)), min(W, int(tx + fr * 3.4 + 3))
        ya, yb = max(0, int(ty - FH * 1.05 - 1)), min(H, int(ty) + 1)
        if a < 0.25:
            for k in (0, 1):
                y, x = int(ty) - k, int(tx)
                if 0 <= x < W and 0 <= y < H:
                    chars[y * W + x] = "|"
                    cols[y * W + x] = C_WICK
        for y in range(ya, yb):
            wy = ty - (y + 0.5)
            if wy < 0.0:
                continue
            tt = wy / FH
            if tt > 1.0:
                continue
            # A flame has a broad, rounded foot and a much sharper, leaning tip.
            # Give each side its own small flutter so the outline does not read
            # as a perfectly symmetric candle-shaped oval.
            sway = amp * (0.28 * math.sin(ph * 0.8 + tt * 3.0)
                          + 0.72 * math.sin(ph + tt * 5.0)) * tt ** 1.55
            taper = max(0.0, 1.0 - tt ** 1.35) ** 0.72
            belly = 0.58 + 0.42 * math.sin(min(1.0, tt / 0.62) * math.pi / 2.0)
            hw = fr * taper * belly
            hw *= 1.0 + 0.10 * math.sin(ph * 1.7 + tt * 17.0)
            if hw < 0.10:
                hw = 0.10
            row = y * W
            for x in range(xa, xb):
                wx = (x + 0.5 - tx) * 0.5
                nz = NOISE[(x * 13 + y * 29 + n * 7) & NMASK]
                side_flick = (nz - 0.5) * 0.20 + 0.06 * math.sin(ph * 1.9 + tt * 21.0 + x * 0.7)
                center = sway + 0.045 * fr * math.sin(ph * 0.65 + tt * 8.0)
                left = hw * (1.0 + side_flick)
                right = hw * (1.0 - side_flick)
                offset = wx - center
                d = (-offset / left) if offset < 0.0 else (offset / right)
                if d > 1.0:
                    continue

                # The inner flame is a separate, narrower tongue. Its tip
                # wanders independently, leaving a bright core inside the gold.
                core_center = center - fr * 0.08 * tt + fr * 0.10 * math.sin(ph * 1.3 + tt * 9.0) * tt
                core_width = max(0.08, fr * 0.34 * max(0.0, 1.0 - tt ** 1.1) ** 0.65)
                core_d = abs(wx - core_center) / core_width
                tongue = (0.48 < tt < 0.91
                          and abs(wx - (center + fr * 0.23 * math.sin(ph + tt * 12.0)))
                          < fr * 0.12 * (1.0 - tt))
                if tt < 0.13 and d < 0.48:
                    col, gl = C_F_BLUE, ":"
                elif core_d < 0.62 and tt < 0.78:
                    col, gl = C_F_CORE, "@" if nz > 0.34 else "#"
                elif core_d < 1.0 and tt < 0.72:
                    col, gl = C_F_MID, "%" if nz > 0.42 else "&"
                elif tongue and d < 0.78:
                    col, gl = C_F_CORE, "^" if nz > 0.55 else "*"
                elif d < 0.58:
                    col, gl = C_F_MID, "%" if nz > 0.4 else "&"
                elif d < 0.84:
                    col, gl = C_F_OUT, "*" if nz > 0.5 else ";"
                else:
                    col, gl = C_F_EDGE, ":" if nz > 0.5 else "."
                if tt > 0.84:
                    gl = "'^`"[int(nz * 2.99)]
                chars[row + x] = gl
                cols[row + x] = col

    # ------------------------------------------------------------- particles
    def draw_smoke(self, dt: float) -> None:
        W, H, chars, cols = self.W, self.H, self.chars, self.cols
        rnd = random.random
        alive = []
        for p in self.smoke:
            p[4] -= dt
            if p[4] <= 0.0:
                continue
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            x, y = int(p[0]), int(p[1])
            if x >= W + 4 or y < -2:
                continue
            alive.append(p)
            if 0 <= x < W and 0 <= y < H:
                age = 1.0 - p[4] / p[5]
                if age > 0.65 and rnd() > (1.0 - age) / 0.35:
                    continue
                gl = "%o:."[min(3, int(age * 4))]
                col = (HEAT + 14) if age < 0.18 else SMOKE + int((0.62 - 0.25 * age) * (SMOKE_N - 1))
                i = y * W + x
                chars[i], cols[i] = gl, col
                if age > 0.3 and x + 1 < W:
                    chars[i + 1], cols[i + 1] = gl, col
        self.smoke = alive

    def draw_hot(self, dt: float) -> None:
        W, H, hy, ly = self.W, self.H, self.hy, self.ly
        chars, cols = self.chars, self.cols
        rnd = random.random
        alive = []
        for p in self.hot:
            p[4] -= dt
            if p[4] <= 0.0:
                continue
            k = p[6]
            if k == 0:
                p[3] += 2.0 * dt
                p[2] += (rnd() - 0.5) * 40.0 * dt
            elif k == 2:
                p[3] += 60.0 * dt
            else:
                p[3] += 48.0 * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            x, y = int(p[0]), int(p[1])
            if x >= W + 4 or x < -4 or y < -3:
                continue
            if (k == 3 and y >= ly) or (k == 2 and y >= hy):
                continue
            alive.append(p)
            if 0 <= x < W and 0 <= y < H:
                f = p[4] / p[5]
                i = y * W + x
                if k == 0:
                    cols[i] = HEAT + int((0.2 + 0.75 * f) * (HEAT_N - 1))
                elif k == 2:
                    cols[i] = HEAT + int((0.1 + 0.6 * f) * (HEAT_N - 1))
                else:
                    cols[i] = WAX + WAX_N - 3
                chars[i] = p[7]
        self.hot = alive

    # ----------------------------------------------------------------- frame
    def row_bgs(self, g: float, flash: float, n: int) -> list[str]:
        H, hy, ly = self.H, self.hy, self.ly
        k = 0.94 + 0.06 * NOISE[(n * 11) & NMASK]
        out = []
        for y in range(H):
            if y < hy:
                u = y / hy
                ug = u ** 1.3
                r = 2 + 7 * u + g * (30 + 125 * ug) * k + flash * 100 * (0.3 + 0.7 * u)
                gg = 3 + 9 * u + g * (6 + 40 * ug) * k + flash * 60 * (0.3 + 0.7 * u)
                b = 9 + 20 * u * (1 - 0.8 * g) + g * 2 + flash * 25
            elif y < ly:
                r = 5 + g * 70 * k + flash * 70
                gg = 5 + g * 20 * k + flash * 30
                b = 8 + g * 3
            else:
                r = 9 + g * 45 * k + flash * 40
                gg = 7 + g * 14 * k + flash * 15
                b = 8 + g * 3
            out.append(f"\x1b[48;2;{min(255, int(r))};{min(255, int(gg))};{min(255, int(b))}m")
        return out

    def frame(self, t: float, n: int, dt: float) -> str:
        W, H = self.W, self.H
        rnd = random.random
        self.chars = [" "] * (W * H)
        self.cols = [0] * (W * H)
        self.shake_hint = 0.0
        inf = smooth((t - 3.1) / 5.2)
        flash = max(0.0, 1.0 - (t - 3.0) / 0.5) if t >= 3.0 else 0.0
        g = min(1.0, inf * (0.92 + 0.08 * rnd()) + 0.3 * flash)
        a, fs, tx, ty = self.candle_state(t)

        if t >= 3.0 and not self.burst:
            self.burst = True
            for _ in range(90):
                ang = rnd() * math.pi
                sp = 10.0 + rnd() * 30.0
                life = 0.7 + rnd() * 1.5
                self.hot.append([tx, ty, math.cos(ang) * sp * 1.6, -abs(math.sin(ang)) * sp,
                                 life, life, 0, "'.*+`"[int(rnd() * 5)]])
        if 1.5 < t < 3.0 and rnd() < 0.6 and len(self.hot) < 420:
            life = 1.2
            self.hot.append([tx + (rnd() - 0.5) * 4 * self.CR * 0.5, ty + 1.0,
                             (rnd() - 0.5) * 6.0 + (8.0 if t > 1.9 else 0.0), rnd() * 2.0,
                             life, life, 3, "o."[int(rnd() * 2)]])

        self.step_fire(inf, n)
        self.draw_sky(t, n, g)
        self.draw_layer(0, t, n, g, dt)
        self.draw_layer(1, t, n, g, dt)
        self.draw_ground(t, g, fs, tx)
        self.ground_emit(t, inf)
        self.draw_smoke(dt)
        self.draw_candle(t, n, a, fs, tx, ty)
        self.composite_fire(n)
        self.draw_building_flames(t, n)
        self.draw_hot(dt)

        # screen shake on impact and during collapses
        shake = max(self.shake_hint, 2.0 * max(0.0, 1.0 - (t - 3.0) / 0.6) if t >= 3.0 else 0.0)
        chars, cols = self.chars, self.cols
        if shake > 0.05:
            dy = int(round(shake * math.sin(n * 2.3) * 1.4))
            dx = int(round(shake * math.sin(n * 3.1 + 1.0) * 2.0))
            sft = dy * W + dx
            if sft > 0:
                chars = [" "] * sft + chars[:-sft]
                cols = [0] * sft + cols[:-sft]
            elif sft < 0:
                chars = chars[-sft:] + [" "] * (-sft)
                cols = cols[-sft:] + [0] * (-sft)

        bgs = self.row_bgs(g, flash, n)
        parts = []
        for y in range(H):
            parts.append(f"\x1b[{y + 1};1H{bgs[y]}")
            base = y * W
            last = -1
            for ch, c in zip(chars[base:base + W], cols[base:base + W]):
                if ch == " ":
                    parts.append(" ")
                    continue
                if c != last:
                    parts.append(SGR[c])
                    last = c
                parts.append(ch)
        return "".join(parts)


# -----------------------------------------------------------------------------
# Terminal handling
# -----------------------------------------------------------------------------
def enable_ansi() -> None:
    if os.name != "nt":
        return
    try:
        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = k32.GetStdHandle(-11)
        mode = ctypes.c_uint()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            k32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def go_fullscreen() -> None:
    """Best-effort full screen. Windows Terminal: F11. Legacy console: maximize."""
    try:
        if os.name == "nt":
            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            k32 = ctypes.windll.kernel32   # type: ignore[attr-defined]
            if os.environ.get("WT_SESSION"):
                user32.keybd_event(0x7A, 0, 0, 0)   # F11 down
                user32.keybd_event(0x7A, 0, 2, 0)   # F11 up
            else:
                hwnd = k32.GetConsoleWindow()
                if hwnd and user32.IsWindowVisible(hwnd):
                    user32.ShowWindow(hwnd, 3)      # SW_MAXIMIZE
        else:
            out("\x1b[9;1t")                         # xterm-style maximize
    except Exception:
        pass


_CONSOLE_PREPARED = False


def term_size() -> tuple[int, int]:
    global _CONSOLE_PREPARED
    # A newly opened Windows console can keep the default 24-row buffer even
    # after the window is maximized. Ask it for a taller canvas before reading
    # its dimensions; Windows clamps this to what the display can show.
    if os.name == "nt" and not _CONSOLE_PREPARED:
        _CONSOLE_PREPARED = True
        try:
            os.system("mode con: cols=160 lines=50 >nul 2>&1")
        except Exception:
            pass
    s = shutil.get_terminal_size(fallback=(120, 40))
    return max(60, s.columns), max(22, s.lines)


def out(s: str) -> None:
    sys.stdout.buffer.write(s.encode("ascii", "replace"))
    sys.stdout.buffer.flush()


class InputMode:
    """Non-blocking single-key input on Windows and POSIX."""

    def __enter__(self):
        self.old = None
        if os.name != "nt" and sys.stdin.isatty():
            try:
                import termios
                import tty
                self.fd = sys.stdin.fileno()
                self.old = termios.tcgetattr(self.fd)
                tty.setcbreak(self.fd)
            except Exception:
                self.old = None
        return self

    def __exit__(self, *exc):
        if self.old is not None:
            import termios
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)

    @staticmethod
    def key() -> str | None:
        if os.name == "nt":
            import msvcrt
            if msvcrt.kbhit():
                k = msvcrt.getwch()
                if k in ("\x00", "\xe0"):
                    msvcrt.getwch()
                    return ""
                return k.lower()
            return None
        import select
        r, _, _ = select.select([sys.stdin], [], [], 0)
        return sys.stdin.read(1).lower() if r else None


def run_reel() -> str:
    seed = random.randrange(1 << 30)
    size = term_size()
    scene = Scene(*size, seed=seed)
    out("\x1b[2J")
    start = time.perf_counter()
    prev = start
    n = 0
    title_set = False
    frame_time = 1.0 / TARGET_FPS
    while True:
        now = time.perf_counter()
        t = now - start
        dt = min(0.08, max(0.001, now - prev))
        prev = now
        cur = term_size()
        if cur != size:
            size = cur
            scene = Scene(*size, seed=seed)
            out("\x1b[2J")
        out(scene.frame(min(t, DURATION), n, dt))
        n += 1
        key = InputMode.key()
        if key in ("q", "\x1b"):
            return "q"
        if key == "r":
            return "r"
        if t >= DURATION and not title_set:
            out("\x1b]0;R = replay  |  Q = quit\x07")
            title_set = True
        if t >= DURATION and key in ("\r", "\n"):
            return "q"
        spent = time.perf_counter() - now
        time.sleep(max(0.0, frame_time - spent))


def play(fullscreen: bool) -> None:
    enable_ansi()
    out("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")   # alt screen, hide cursor, no wrap
    if fullscreen:
        go_fullscreen()
        time.sleep(0.8)
    try:
        with InputMode():
            while run_reel() == "r":
                pass
    finally:
        out("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")


def main() -> int:
    if not sys.stdout.isatty():
        print("Run this script in a real terminal (Windows Terminal / PowerShell), not an output pane.")
        return 2
    try:
        play(fullscreen="--windowed" not in sys.argv)
    except KeyboardInterrupt:
        out("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
    except Exception as exc:
        out("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
        print(f"Animation stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
