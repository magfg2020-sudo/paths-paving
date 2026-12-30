# SPDX-License-Identifier: GPL-3.0-or-later
"""Patterns: where the stones lie. Flat convex polygons, counterclockwise. Rows run along x and follow each other along y."""
import math

HALF = math.radians(40)  # half the opening of an arc of cobbles


def rnd(*key):
    """The same number from 0 to 1 for the same key."""
    h = 2166136261
    for k in key:
        h = ((h ^ (k & 0xffffffff)) * 2654435761) & 0xffffffff
        h ^= h >> 15
    h = (h * 2246822519) & 0xffffffff
    return (h ^ (h >> 13)) / 4294967296


def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def centre(p):
    return sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)


def clip(p, nx, ny, d):
    """The part of p where nx * x + ny * y <= d."""
    s = [nx * q[0] + ny * q[1] - d for q in p]
    if max(s) <= 1e-9:
        return p
    out = []
    for i, a in enumerate(p):
        j = (i + 1) % len(p)
        b = p[j]
        if s[i] <= 0:
            out.append(a)
        if (s[i] < 0 < s[j]) or (s[j] < 0 < s[i]):
            t = s[i] / (s[i] - s[j])
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out if len(out) > 2 else []


def tidy(p, near=.003):
    """Without points that almost touch."""
    out = []
    for q in p:
        if not out or math.dist(q, out[-1]) > near:
            out.append(q)
    while len(out) > 1 and math.dist(out[0], out[-1]) <= near:
        out.pop()
    return out if len(out) > 2 else []


def inset(p, d):
    """Smaller on all sides by d. Sides may vanish."""
    for a, b in zip(p, p[1:] + p[:1]):
        l = math.dist(a, b)
        if l < 1e-7:
            continue
        nx, ny = (b[1] - a[1]) / l, (a[0] - b[0]) / l
        q = clip(p, nx, ny, nx * a[0] + ny * a[1] - d)
        if not q:
            return []
        p = q
    return p


def blunt(p, r, steps=1):
    """Cuts the corners off. With steps = 2 they become rounder."""
    out = []
    n = len(p)
    for i, q in enumerate(p):
        a, b = p[i - 1], p[(i + 1) % n]
        la, lb = math.dist(a, q), math.dist(b, q)
        c = min(r, la * .38, lb * .38)
        u = (q[0] + (a[0] - q[0]) * c / la, q[1] + (a[1] - q[1]) * c / la)
        v = (q[0] + (b[0] - q[0]) * c / lb, q[1] + (b[1] - q[1]) * c / lb)
        out.append(u)
        if steps > 1:
            out.append((u[0] * .25 + q[0] * .5 + v[0] * .25, u[1] * .25 + q[1] * .5 + v[1] * .25))
        out.append(v)
    return out


def _steps(a, b, size):
    return range(math.floor(a / size) - 2, math.ceil(b / size) + 2)


def rows(box, L, W, mess, seed, bond=.5, across=None):
    """Rows of stones, every second one moved. across = (x0, x1): whole or half stones fill it exactly."""
    x0, x1, y0, y1 = box
    if across:
        n = max(1, round((across[1] - across[0]) / L))
        L = (across[1] - across[0]) / n
    for j in _steps(y0, y1, W):
        push = bond * (j % 2)
        if across:
            at = [across[0] + L * (i + push) for i in range(0 if push else 1, n)]
            at = [across[0]] + [x + (rnd(seed, i, j) - .5) * mess * L for i, x in enumerate(at)] + [across[1]]
        else:
            at = [L * (i + push + (rnd(seed, i, j) - .5) * mess) for i in _steps(x0, x1, L)]
        for a, b in zip(at, at[1:]):
            yield [(a, j * W), (b, j * W), (b, j * W + W), (a, j * W + W)]


def herringbone(box, L, W):
    k = max(2, round(L / W))
    x0, x1, y0, y1 = box
    for y in range(math.floor(y0 / W) - k, math.ceil(y1 / W) + 1):
        for j in range(math.floor((x0 / W - y) / (2 * k)) - 1, math.ceil((x1 / W - y) / (2 * k)) + 1):
            x = y + 2 * k * j
            yield [(x * W, y * W), ((x + k) * W, y * W), ((x + k) * W, (y + 1) * W), (x * W, (y + 1) * W)]
            x += 2 * k - 1  # the upright one that begins in this row
            yield [(x * W, y * W), ((x + 1) * W, y * W), ((x + 1) * W, (y + k) * W), (x * W, (y + k) * W)]


def hexagons(box, L, across=None):
    x0, x1, y0, y1 = box
    zero = 0
    if across:
        n = max(1, round((across[1] - across[0]) / L))
        L = (across[1] - across[0]) / n
        zero = across[0] + L / 2
    r = L / math.sqrt(3)
    for j in _steps(y0, y1, r * 1.5):
        for i in _steps(x0 - zero, x1 - zero, L):
            cx, cy = zero + (i + .5 * (j % 2)) * L, j * r * 1.5
            yield [(cx + r * math.sin(math.pi / 3 * k), cy - r * math.cos(math.pi / 3 * k)) for k in range(6)]


def broken(box, L, mess, seed):
    """Irregular flagstones: every place belongs to the nearest of some scattered points."""
    x0, x1, y0, y1 = box
    memo = {}

    def at(i, j):
        if (i, j) not in memo:
            memo[i, j] = (i + .5 + (rnd(seed, i, j) - .5) * mess) * L, (j + .5 + (rnd(seed, i, j, 7) - .5) * mess) * L
        return memo[i, j]
    ring = sorted(((a, b) for a in range(-2, 3) for b in range(-2, 3) if a or b), key=lambda t: t[0] ** 2 + t[1] ** 2)
    for i in _steps(x0, x1, L):
        for j in _steps(y0, y1, L):
            x, y = at(i, j)
            p = [(x - 2 * L, y - 2 * L), (x + 2 * L, y - 2 * L), (x + 2 * L, y + 2 * L), (x - 2 * L, y + 2 * L)]
            for a, b in ring:
                u, v = at(i + a, j + b)
                p = clip(p, u - x, v - y, (u * u + v * v - x * x - y * y) / 2)
            yield p


def arcs(box, L, W, wide, across=None):
    """Cobbles in fans: arcs side by side, one behind the other."""
    x0, x1, y0, y1 = box
    zero = 0
    if across:
        n = max(1, round((across[1] - across[0]) / wide))
        wide, zero = (across[1] - across[0]) / n, across[0]
    R = wide / 2 / math.sin(HALF)
    n = max(2, round(2 * HALF * R / L))
    low = R * math.cos(HALF)

    def up(t):
        """From the place t of an arc straight on to the next arc."""
        if abs(t) > HALF - 1e-6:
            return math.copysign(wide / 2, t), W + low
        s = W * math.cos(t) + math.sqrt(R * R - (W * math.sin(t)) ** 2)
        x, y = s * math.sin(t), s * math.cos(t)
        return (x, y) if abs(x) < wide / 2 else (math.copysign(wide / 2, t), W + low)
    kinds = []
    for push in (0, 1):
        cut = [HALF * (2 * (i + .5 * push) / n - 1) for i in range(n + 1 - push)]
        cut = [-HALF] + cut[(0 if push else 1):] + ([HALF] if push else [])
        kinds.append([[(R * math.sin(a), R * math.cos(a)), (R * math.sin(b), R * math.cos(b)), up(b), up(a)] for a, b in zip(cut, cut[1:])])
    for j in _steps(y0 - R, y1 - low, W):
        for i in _steps(x0 - zero, x1 - zero, wide):
            cx = zero + (i + .5) * wide
            for p in kinds[j % 2]:
                yield [(cx + x, j * W + y) for x, y in p]


def stepping(box, L, gap, seed, across=None):
    """Single round stones to step on."""
    x0, x1, y0, y1 = box
    step = L + gap
    if across:
        n = max(1, int((across[1] - across[0] + gap) / step))
        xs = [(across[0] + across[1]) / 2 + (i - (n - 1) / 2) * step for i in range(n)]
    else:
        xs = [i * step for i in _steps(x0, x1, step)]
    for j in _steps(y0, y1, step):
        for i, x in enumerate(xs):
            cx = x + (rnd(seed, i, j, 1) - .5) * gap * .5
            cy = (j + .5 + (.5 if len(xs) > 1 and i % 2 else 0)) * step + (rnd(seed, i, j, 2) - .5) * gap * .5
            t = rnd(seed, i, j, 3) * 6
            p = [(cx + math.cos(t + a * math.tau / 9) * r, cy + math.sin(t + a * math.tau / 9) * r) for a in range(9) for r in [L / 2 * (1 - .24 * rnd(seed, i, j, 4, a))]]
            yield hull(p)


def hull(p):
    p = sorted(p)

    def half(q):
        o = []
        for c in q:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (c[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (c[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(c)
        return o[:-1]
    return half(p) + half(p[::-1])


def make(s, box, across=None):
    """The stones of the chosen pattern in the box, not cut yet."""
    L, W = s.length, min(s.breadth, s.length)
    if s.pattern == "ARCS":
        return arcs(box, L, W, max(s.arc, L * 3), across)
    if s.pattern == "HERRINGBONE":
        return herringbone(box, L, W)
    if s.pattern == "HEX":
        return hexagons(box, L, across)
    if s.pattern == "BROKEN":
        return broken(box, L, .85, s.seed)
    if s.pattern == "STEPPING":
        return stepping(box, L, s.gap, s.seed, across)
    return rows(box, L, W, {"COBBLES": .35, "SLABS": .55}.get(s.pattern, 0), s.seed, across=across)


def inside(q, ring):
    x, y = q
    hit = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def _crosses(p, a, b):
    """Does the line from a to b run through the inside of p?"""
    t0, t1 = 0., 1.
    dx, dy = b[0] - a[0], b[1] - a[1]
    for u, v in zip(p, p[1:] + p[:1]):
        l = math.dist(u, v)
        if l < 1e-9:
            continue
        nx, ny = (v[1] - u[1]) / l, (u[0] - v[0]) / l
        s = nx * (a[0] - u[0]) + ny * (a[1] - u[1]) + 1e-5  # a hair inside
        d = nx * dx + ny * dy
        if abs(d) < 1e-12:
            if s > 0:
                return False
        elif d > 0:
            t1 = min(t1, -s / d)
        else:
            t0 = max(t0, -s / d)
        if t0 >= t1:
            return False
    return (t1 - t0) * math.hypot(dx, dy) > 1e-4


class Region:
    """An outline that cuts stones. Every piece stays convex: a stone at an inner corner becomes two."""

    def __init__(self, ring):
        self.ring = ring if area(ring) > 0 else ring[::-1]
        self.edges = [(a, b, min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])) for a, b in zip(self.ring, self.ring[1:] + self.ring[:1])]

    def near(self, p):
        x0, x1, y0, y1 = min(q[0] for q in p), max(q[0] for q in p), min(q[1] for q in p), max(q[1] for q in p)
        return [(a, b) for a, b, u0, u1, v0, v1 in self.edges if u0 < x1 and u1 > x0 and v0 < y1 and v1 > y0]

    def cut(self, p):
        return self._cut(p, self.near(p))

    def _cut(self, p, edges):
        for i, (a, b) in enumerate(edges):
            if _crosses(p, a, b):
                l = math.dist(a, b)
                nx, ny = (b[1] - a[1]) / l, (a[0] - b[0]) / l
                d = nx * a[0] + ny * a[1]
                return [r for q in (clip(p, nx, ny, d), clip(p, -nx, -ny, -d)) if q and area(q) > 1e-7 for r in self._cut(q, edges[i + 1:])]
        return [p] if inside(centre(p), self.ring) else []
