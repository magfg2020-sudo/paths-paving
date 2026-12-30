# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the mesh of a path or a paved area from its settings and its line."""
import math
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from . import layout as L
from . import path as P

STONE, KERB, BED = 0, 1, 2
LIMIT = 40000
Z = Vector((0, 0, 1))

STYLES = {
    "COBBLES": dict(length=.12, breadth=.10, gap=.012, raised=.03, round=.022, uneven=.35, turn=0, colour="GRANITE"),
    "ARCS": dict(length=.10, breadth=.10, gap=.012, raised=.03, round=.020, uneven=.35, turn=0, colour="GRANITE"),
    "BRICKS": dict(length=.20, breadth=.10, gap=.005, raised=.03, round=.004, uneven=.12, turn=0, colour="BRICK"),
    "HERRINGBONE": dict(length=.20, breadth=.10, gap=.005, raised=.03, round=.004, uneven=.12, turn=math.radians(45), colour="BRICK"),
    "SLABS": dict(length=.60, breadth=.40, gap=.008, raised=.03, round=.006, uneven=.08, turn=0, colour="CONCRETE"),
    "BROKEN": dict(length=.45, breadth=.45, gap=.022, raised=.03, round=.012, uneven=.20, turn=0, colour="SANDSTONE"),
    "HEX": dict(length=.25, breadth=.25, gap=.006, raised=.03, round=.005, uneven=.08, turn=0, colour="CONCRETE"),
    "STEPPING": dict(length=.48, breadth=.48, gap=.16, raised=.03, round=.030, uneven=.25, turn=0, colour="SANDSTONE"),
}
DEEP = .06  # stones and kerbs reach this far below the line


class Pieces:
    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth, self.tone = [], [], [], [], []

    def add(self, verts, faces, mat, tone=0., smooth=False):
        n = len(self.verts)
        self.verts += verts
        self.faces += [tuple(i + n for i in f) for f in faces]
        self.mats += [mat] * len(faces)
        self.tone += [tone] * len(faces)
        self.smooth += [smooth] * len(faces)


def shrink(p, d):
    """Same number of points, all sides moved inwards by d. p is convex."""
    out = []
    n = len(p)
    for i, q in enumerate(p):
        a, b = p[i - 1], p[(i + 1) % n]
        la, lb = math.dist(a, q) or 1, math.dist(b, q) or 1
        ax, ay, bx, by = (a[1] - q[1]) / la, (q[0] - a[0]) / la, (q[1] - b[1]) / lb, (b[0] - q[0]) / lb  # inwards
        k = d / max(1 + ax * bx + ay * by, .25)
        out.append((q[0] + (ax + bx) * k, q[1] + (ay + by) * k))
    return out


def stone(out, p, s, top, key):
    """One stone on the flat outline p. top(x, y) is the height of the ground there."""
    size = L.area(p)
    r1, r2, r3 = (L.rnd(s.seed, key, i) for i in (11, 12, 13))
    p = L.tidy(L.inset(p, (0 if s.pattern == "STEPPING" else s.gap / 2) * (1 + s.uneven * r1)))
    if not p or L.area(p) < max(size * .25, .0004):
        return 0
    slim = 2 * L.area(p) / sum(math.dist(a, b) for a, b in zip(p, p[1:] + p[:1]))  # radius of a circle that fits
    old = s.pattern in {"COBBLES", "ARCS", "STEPPING"}
    if old or s.pattern == "BROKEN":
        p = L.blunt(p, min(s.round * (.75 if s.pattern in {"COBBLES", "ARCS"} else 1.6) + .003, slim * .8), 2 if s.pattern == "STEPPING" else 1)
    b = min(s.round, slim * .45)
    cx, cy = L.centre(p)
    wild = s.uneven * min(slim, .1)
    lift = (r2 - .5) * wild * .22
    gx, gy = (r3 - .5) * s.uneven * .06, (L.rnd(s.seed, key, 14) - .5) * s.uneven * .06

    def ring(q, up):
        return [Vector((x, y, top(x, y) + up + (lift + gx * (x - cx) + gy * (y - cy) if up > -DEEP else 0))) for x, y in q]
    h = s.raised
    if old:
        levels = [(p, -DEEP), (p, h - b), (shrink(p, b * .4), h - b * .32), (shrink(p, b * 1.15), h)]
    elif b > .0005:
        levels = [(p, -DEEP), (p, h - b), (shrink(p, b), h)]
    else:
        levels = [(p, -DEEP), (p, h)]
    n = len(p)
    verts = [v for q, up in levels for v in ring(q, up)]
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(levels) - 1) for j in range(n)]
    faces += [tuple(range((len(levels) - 1) * n, len(levels) * n)), tuple(range(n - 1, -1, -1))]
    out.add(verts, faces, STONE, L.rnd(s.seed, key, 15), old)
    return 1


def solid(out, top, faces, depth):
    """Closed body under a sheet of faces, for the ground between the stones."""
    n = len(top)
    seen = set()
    for f in faces:
        seen.update(zip(f, f[1:] + f[:1]))
    rim = [(a, b) for a, b in seen if (b, a) not in seen]
    out.add(top + [v - Z * depth for v in top], [tuple(f) for f in faces] + [tuple(i + n for i in reversed(f)) for f in faces] + [(b, a, a + n, b + n) for a, b in rim], BED)


def kerbs(out, pts, closed, s, height_at, key):
    """A row of kerb stones along a line."""
    if len(pts) < 2:
        return
    if closed:  # begins in the middle of the longest side, so that every corner has a stone round it
        i = max(range(len(pts)), key=lambda i: (pts[(i + 1) % len(pts)] - pts[i]).length)
        mid = pts[i].lerp(pts[(i + 1) % len(pts)], .5)
        pts = [mid] + pts[i + 1:] + pts[:i + 1] + [mid.copy()]
    ln = P.Line(pts, False)
    n = max(1, round(ln.length / s.kerb_length))
    step, g = ln.length / n, min(.004, s.kerb_width * .1)
    w, h, b = s.kerb_width / 2, s.raised + s.kerb_height, min(.012, s.kerb_width * .15)
    shape = [(-w, -DEEP), (w, -DEEP), (w, h - b), (w - b, h), (b - w, h), (-w, h - b)]
    m = len(shape)
    for i in range(n):
        a, e = i * step + g, (i + 1) * step - g
        if height_at:
            k = max(1, math.ceil((e - a) / .3))
            q = P.clean([x for c in range(k) for x in ln.part(a + (e - a) * c / k, a + (e - a) * (c + 1) / k)])
        else:
            q = ln.part(a, e)
        if len(q) < 2:
            continue
        if height_at:
            for x in q:
                z = height_at(x)
                x.z = x.z if z is None else z
        verts = [c + d * x + Z * z for c, d in zip(q, P.sides(q, False)) for x, z in shape]
        faces = [(r * m + j, (r + 1) * m + j, (r + 1) * m + (j + 1) % m, r * m + (j + 1) % m) for r in range(len(q) - 1) for j in range(m)]
        out.add(verts, faces + [tuple(range(m)), tuple(reversed(range(len(verts) - m, len(verts))))], KERB, L.rnd(s.seed, key, i, 21))


class Strip:
    """A piece of path without sharp corners. u runs along it, v to its right."""

    def __init__(self, pts, closed=False):
        self.ln = P.Line(pts, closed)
        self.closed = closed
        side = P.sides(self.ln.pts, closed)
        self.side = side + side[:1] if closed else side
        self.length = self.ln.length

    def map(self, u, v):
        ln = self.ln
        i = ln._seg(u)
        a, b = ln.ring[i], ln.ring[i + 1]
        t = (u - ln.at[i]) / (ln.at[i + 1] - ln.at[i])
        if 0 <= t <= 1:
            c = self.side[i].lerp(self.side[i + 1], t)
        else:  # straight on beyond the ends
            c = self.side[i] if t < 0 else self.side[i + 1]
        return a + (b - a) * t + c * v


def follow(st, p, half):
    """Lays a stone on the path. Its side at the edge of the path takes the curve, if that keeps it convex."""
    w = [st.map(y, x) for x, y in p]
    out = []
    for i, ((x, y), (x2, y2)) in enumerate(zip(p, p[1:] + p[:1])):
        a, b = w[i], w[(i + 1) % len(w)]
        out.append((a.x, a.y))
        if abs(x - x2) < 1e-6 and half - abs(x) < 1e-6 and abs(y2 - y) > .03:
            q = [st.map(y + (y2 - y) * k / 4, x) for k in (1, 2, 3)]
            if (b.x - a.x) * (q[1].y - a.y) - (b.y - a.y) * (q[1].x - a.x) < -1e-5:
                out += [(c.x, c.y) for c in q]
    return out


def flat(st, s, u0, u1):
    """Large turned stones cannot bend with the path: they lie straight and are cut at its edges. [(outline, u, v)]"""
    half, ln = s.width / 2, st.ln
    at = [u for u in ln.at] if st.closed else sorted({u0, u1, *ln.at})
    ring = [st.map(u, half).to_2d() for u in at] + [st.map(u, -half).to_2d() for u in reversed(at)]
    a = ln.pts[0].to_2d()
    d = (ln.ring[1] - ln.ring[0]).to_2d().normalized()
    d = Vector((d.x * math.cos(s.turn) - d.y * math.sin(s.turn), d.x * math.sin(s.turn) + d.y * math.cos(s.turn)))
    e = Vector((d.y, -d.x))
    local = [((q - a).dot(e), (q - a).dot(d)) for q in ring]
    region = L.Region(local)
    box = (min(x for x, _ in local), max(x for x, _ in local), min(y for _, y in local), max(y for _, y in local))
    for p in L.make(s, box):
        for q in region.cut(p):
            w = [tuple(a + e * x + d * y) for x, y in q]
            c = Vector(L.centre(w))
            best = None
            for i, (b, f) in enumerate(zip(ln.ring, ln.ring[1:])):
                run = (f - b).to_2d()
                t = min(max((c - b.to_2d()).dot(run) / run.length_squared, 0), 1)
                far = (c - b.to_2d() - run * t).length
                if best is None or far < best[0]:
                    best = far, ln.at[i] + (ln.at[i + 1] - ln.at[i]) * t, run
            yield w, best[1], 0


def bent(st, s, u0, u1, first, last):
    """The pattern follows the path. [(outline, u, v)]"""
    half = s.width / 2
    fit = abs(s.turn) < 1e-4 or s.pattern == "STEPPING"
    box = (-half, half, u0, u1)
    if not fit:
        c, d = math.cos(s.turn), math.sin(s.turn)
        corners = [(x * c + y * d, y * c - x * d) for x in (-half, half) for y in (u0, u1)]
        box = (min(x for x, _ in corners), max(x for x, _ in corners), min(y for _, y in corners), max(y for _, y in corners))
    for p in turned(L.make(s, box, (-half, half) if fit else None), 0 if fit else s.turn):
        if s.pattern == "STEPPING":
            if first is None and min(q[1] for q in p) < 0 or last is None and max(q[1] for q in p) > st.length:
                continue
        else:
            for nx, d in ((1, half), (-1, half)):
                p = L.clip(p, nx, 0, d) if p else p
            if p and first is None:
                p = L.clip(p, 0, -1, 0)
            if p and last is None:
                p = L.clip(p, 0, 1, st.length)
        if p:
            v, u = L.centre(p)
            if u0 - 1 < u < u1 + 1:
                # x runs to the right and y ahead, so the turning direction stays the same
                yield follow(st, p, half), u, v


def strips(pts, closed):
    """Cuts a line at its sharp corners: [(Strip, cut at the start, cut at the end)]. A cut is (corner, direction)."""
    n = len(pts)
    way = lambda a, b: (pts[b % n] - pts[a % n]).to_2d().normalized()
    sharp = [i for i in range(n) if (closed or 0 < i < n - 1) and way(i - 1, i).angle(way(i, i + 1), 0) > P.CORNER]
    if closed and not sharp:
        return [(Strip(pts, True), None, None)]

    def cut(i):
        d = way(i - 1, i) + way(i, i + 1)
        return (pts[i % n], d.normalized()) if d.length > .3 else None
    if closed:
        ends = sharp + [sharp[0] + n]
        return [(Strip([pts[i % n] for i in range(a, b + 1)]), cut(a % n), cut(b % n)) for a, b in zip(ends, ends[1:])]
    ends = [0] + sharp + [n - 1]
    return [(Strip(pts[a:b + 1]), cut(a) if a else None, cut(b) if b < n - 1 else None) for a, b in zip(ends, ends[1:])]


def rounded(pts, closed, radius, least):
    """Sharp corners become arcs, where there is room for at least the smallest radius."""
    out = []
    n = len(pts)
    for i, p in enumerate(pts):
        if not closed and i in (0, n - 1):
            out.append(p)
            continue
        a, b = pts[i - 1] - p, pts[(i + 1) % n] - p
        turn = math.pi - a.to_2d().angle(b.to_2d(), math.pi)
        room = min(a.to_2d().length, b.to_2d().length) * .499
        r = min(max(radius, least), room / math.tan(min(turn, 3.) / 2)) if turn > 1e-4 else 0
        if radius <= 0 or turn < P.CORNER or r < least:
            out.append(p)
            continue
        back = r * math.tan(turn / 2)
        u, v = p + a * (back / a.to_2d().length), p + b * (back / b.to_2d().length)
        mid = (a.to_2d().normalized() + b.to_2d().normalized()).normalized()
        c = p.to_2d() + mid * (r / math.cos(turn / 2))
        s, e = u.to_2d() - c, v.to_2d() - c
        k = max(2, math.ceil(turn / math.radians(7)))
        swing = math.atan2(s.x * e.y - s.y * e.x, s.dot(e))
        for j in range(k + 1):
            t = j / k
            w = swing * t
            q = c + Vector((s.x * math.cos(w) - s.y * math.sin(w), s.x * math.sin(w) + s.y * math.cos(w)))
            out.append(Vector((q.x, q.y, (u.lerp(p, t).lerp(p.lerp(v, t), t)).z)))
    return P.clean(out, closed)


def surface(height_at, z, slope, w):
    """Height near the stone w as a flat piece: it tilts with the ground but does not bend, and nothing pokes through."""
    cx, cy = L.centre(w)
    size = math.sqrt(max(L.area(w), 0)) / 2
    gx, gy = slope
    if height_at:
        h = height_at(Vector((cx, cy, 0)))
        if h is not None:
            z, d = h, max(size, .02)
            a, b, a2, b2 = (height_at(Vector((cx + x, cy + y, 0))) for x, y in ((d, 0), (0, d), (-d, 0), (0, -d)))
            gx = (a - a2) / (2 * d) if None not in (a, a2) else 0
            gy = (b - b2) / (2 * d) if None not in (b, b2) else 0
            if size > .06:
                spots = [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in w for k in ((.45, .95) if size > .15 else (.9,))]
                z += max([0] + [q - (h + gx * (x - cx) + gy * (y - cy)) for x, y in spots for q in [height_at(Vector((x, y, 0)))] if q is not None])
    return lambda x, y: z + gx * (x - cx) + gy * (y - cy)


def turned(polys, a):
    if abs(a) < 1e-6:
        return polys
    c, s = math.cos(a), math.sin(a)
    return ([(x * c - y * s, x * s + y * c) for x, y in p] for p in polys)


def pave_path(out, pts, closed, s, height_at):
    """Returns (stones, square metres)."""
    wide = s.width
    edge = s.kerb_width if s.kerb else 0
    pts = rounded(pts, closed, s.curve, (wide / 2 + edge) * 1.15)
    if len(pts) < 2:
        return 0, 0
    count = 0
    half = wide / 2
    for number, (st, first, last) in enumerate(strips(pts, closed)):
        u0, u1 = 0 if first is None else -wide, st.length + (0 if last is None else wide)
        whole = s.pattern == "STEPPING"
        stiff = abs(s.turn) > 1e-4 and s.length > .3 and s.pattern in {"SLABS", "BRICKS", "COBBLES", "HERRINGBONE"} and len(st.ln.pts) > 2
        for key, (w, u, v) in enumerate(flat(st, s, u0, u1) if stiff else bent(st, s, u0, u1, first, last)):
            size = L.area(w)
            for end, sign in ((first, -1), (last, 1)):
                if w and end and (u < wide * 2.5 if sign < 0 else u > st.length - wide * 2.5):
                    c, d = end
                    if whole:
                        m = L.centre(w)
                        if sign * ((m[0] - c.x) * d.x + (m[1] - c.y) * d.y) > 0:
                            w = []
                    else:
                        w = L.clip(w, sign * d.x, sign * d.y, sign * (c.x * d.x + c.y * d.y))
            if not w or L.area(w) < max(size * .02, 1e-6):
                continue
            m = st.map(u, v)
            e = min(.05, st.length / 4)
            u = min(max(u, e), st.length - e)
            f, g = st.map(u + e, v), st.map(u - e, v)
            run = (f - g).to_2d()
            grade = (f.z - g.z) / run.length_squared if run.length > 1e-6 else 0
            cx, cy = L.centre(w)
            z = m.z + grade * run.x * (cx - m.x) + grade * run.y * (cy - m.y)
            count += stone(out, w, s, surface(height_at, z, (grade * run.x, grade * run.y), w), key + number * 100003)
    ln = P.Line(pts, closed)
    if s.pattern != "STEPPING":
        # the bed: a sheet with cross lines close enough for the ground
        stops = sorted({round(x, 5) for i in range(max(1, math.ceil(ln.length / .25)) + 1) for x in [ln.length * i / max(1, math.ceil(ln.length / .25))]} | {round(x, 5) for x in ln.at}) if height_at else ln.at
        whole = Strip(ln.pts, closed)
        across = max(1, math.ceil(wide / .3)) if height_at else 1
        low = s.raised - joint(s) - (.008 if height_at else 0)  # hills are not flat between the points of the sheet
        top = []
        for u in stops[:-1] if closed else stops:
            for j in range(across + 1):
                q = whole.map(u, half - wide * j / across)
                h = height_at(q) if height_at else None
                q.z = (q.z if h is None else h) + low
                top.append(q)
        m, n = across + 1, len(stops) - 1
        rows = n if closed else n + 1
        solid(out, top, [(i * m + j, (i + 1) % rows * m + j, (i + 1) % rows * m + j + 1, i * m + j + 1) for i in range(n) for j in range(across)], low + DEEP)
    if s.kerb and s.pattern != "STEPPING":
        for side in (1, -1):
            kerbs(out, P.shift(pts, closed, side * (half + edge / 2)), closed, s, height_at, side + 5)
    return count, ln.length * wide


def joint(s):
    """How far the ground between the stones lies below their top."""
    return min(max(s.round * .8, .004) + min(s.gap, .02) * .3, s.raised + DEEP * .5)


def pave_area(out, pts, s, height_at):
    ring = [(p.x, p.y) for p in pts]
    if L.area(ring) < 0:
        ring, pts = ring[::-1], pts[::-1]
    if L.area(ring) < 1e-4:
        return 0, 0
    # flat surface through the corners
    c = sum(pts, Vector()) / len(pts)
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += (a - c).cross(b - c)
    slope = (-n.x / n.z, -n.y / n.z)
    flat = lambda x, y: c.z + slope[0] * (x - c.x) + slope[1] * (y - c.y)
    a, b = max(zip(pts, pts[1:] + pts[:1]), key=lambda e: (e[1] - e[0]).to_2d().length)
    main = math.atan2(b.y - a.y, b.x - a.x)
    angle = main + s.turn
    cs, sn = math.cos(angle), math.sin(angle)
    local = [((x - a.x) * cs + (y - a.y) * sn, (y - a.y) * cs - (x - a.x) * sn) for x, y in ring]
    box = (min(x for x, _ in local), max(x for x, _ in local), min(y for _, y in local), max(y for _, y in local))
    region = L.Region(local)
    count = 0
    for key, p in enumerate(L.make(s, box)):
        if s.pattern == "STEPPING":
            cut = [p] if L.inside(L.centre(p), local) and not any(L._crosses(p, *e) for e in region.near(p)) else []
        else:
            cut = region.cut(p) if p else []
        for part, q in enumerate(cut):
            w = [(a.x + x * cs - y * sn, a.y + x * sn + y * cs) for x, y in q]
            cx, cy = L.centre(w)
            count += stone(out, w, s, surface(height_at, flat(cx, cy), slope, w), key * 7 + part)
    if s.pattern != "STEPPING":
        k = len(ring)
        dots = [Vector(q) for q in ring]
        lines = [(i, (i + 1) % k) for i in range(k)]
        if height_at:
            big = max(box[1] - box[0], box[3] - box[2])
            step = max(.3, big / 120)
            e = [Vector(q) for q in ring]
            dots, lines = [], []
            for u, v in zip(e, e[1:] + e[:1]):
                for i in range(max(1, math.ceil((v - u).length / step))):
                    dots.append(u.lerp(v, i / max(1, math.ceil((v - u).length / step))))
            k = len(dots)
            lines = [(i, (i + 1) % k) for i in range(k)]
            x0, y0 = min(q[0] for q in ring), min(q[1] for q in ring)
            for i in range(int((max(q[0] for q in ring) - x0) / step) + 1):
                for j in range(int((max(q[1] for q in ring) - y0) / step) + 1):
                    q = (x0 + (i + .5) * step, y0 + (j + .5) * step)
                    if L.inside(q, ring):
                        dots.append(Vector(q))
        v2, _, f2 = delaunay_2d_cdt(dots, lines, [list(range(k))], 1, 1e-5)[:3]
        low = s.raised - joint(s) - (.008 if height_at else 0)  # hills are not flat between the points of the sheet
        top = []
        for q in v2:
            h = height_at(Vector((q.x, q.y, 0))) if height_at else None
            top.append(Vector((q.x, q.y, (flat(q.x, q.y) if h is None else h) + low)))
        solid(out, top, [tuple(f) for f in f2], low + DEEP)
        if s.kerb:
            edge = P.shift([Vector(p) for p in pts], True, s.kerb_width / 2)  # counterclockwise: right is outside
            kerbs(out, edge, True, s, height_at, 5)
    return count, L.area(ring)


def ground_height(context, ob):
    """Function: point -> height of the object's surface there, or None."""
    from mathutils.bvhtree import BVHTree
    deps = context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    if me is None or not me.polygons:
        ev.to_mesh_clear()
        return None
    verts = [ob.matrix_world @ v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(verts, [tuple(p.vertices) for p in me.polygons])
    ev.to_mesh_clear()
    top = max(v.z for v in verts) + 1

    def at(p):
        hit = tree.ray_cast(Vector((p.x, p.y, top)), -Z)[0]
        return hit.z if hit else None
    return at


# Three shades that the stones take by chance
COLOURS = {
    "GRANITE": ("Grey granite", (.105, .108, .115), (.215, .212, .205), (.33, .325, .31)),
    "SANDSTONE": ("Sandstone", (.32, .215, .12), (.47, .35, .215), (.56, .46, .32)),
    "BRICK": ("Red clay", (.17, .045, .025), (.30, .085, .042), (.40, .145, .075)),
    "CONCRETE": ("Concrete", (.33, .325, .31), (.41, .405, .385), (.49, .48, .455)),
    "SLATE": ("Dark slate", (.030, .034, .040), (.060, .066, .075), (.10, .105, .115)),
    "MIXED": ("Mixed", (.13, .125, .125), (.36, .27, .19), (.27, .115, .075)),
}


def material(name):
    """name: a colour of the stones, "KERB" or "BED"."""
    key = "Paving " + {"KERB": "Kerb", "BED": "Joints"}.get(name, COLOURS.get(name, ("",))[0])
    mat = bpy.data.materials.get(key)
    if mat:
        return mat
    mat = bpy.data.materials.new(key)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    shades = COLOURS[name][1:] if name in COLOURS else {"KERB": ((.30, .295, .28), (.36, .355, .34), (.42, .415, .40)), "BED": ((.115, .095, .070), (.15, .125, .095), (.19, .16, .12))}[name]
    mat.diffuse_color = (*shades[1], 1)
    t = mat.node_tree
    sh = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    sh.inputs["Roughness"].default_value = .95 if name == "BED" else .55 if name == "SLATE" else .8

    def node(kind, x, y):
        n = t.nodes.new(kind)
        n.location = x, y
        return n
    co = node("ShaderNodeTexCoord", -1100, -100)
    fine = node("ShaderNodeTexNoise", -880, -200)
    fine.inputs["Scale"].default_value = 160 if name == "BED" else 38
    fine.inputs["Detail"].default_value = 6
    t.links.new(co.outputs["Object"], fine.inputs["Vector"])
    tone = node("ShaderNodeAttribute", -1100, 200)
    tone.attribute_name = "stone"
    mix = node("ShaderNodeMath", -680, 120)  # every stone has its shade, with some spots
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = .55
    t.links.new(fine.outputs[0], mix.inputs[0])
    shift = node("ShaderNodeMath", -880, 160)
    shift.operation = "MULTIPLY_ADD"
    shift.inputs[1].default_value = .75
    shift.inputs[2].default_value = -.15
    t.links.new(tone.outputs["Fac"], shift.inputs[0])
    t.links.new(shift.outputs[0], mix.inputs[2])
    ramp = node("ShaderNodeValToRGB", -480, 160)
    ramp.color_ramp.elements[0].color = (*shades[0], 1)
    ramp.color_ramp.elements[1].color = (*shades[2], 1)
    ramp.color_ramp.elements.new(.5).color = (*shades[1], 1)
    t.links.new(mix.outputs[0], ramp.inputs[0])
    t.links.new(ramp.outputs[0], sh.inputs["Base Color"])
    bump = node("ShaderNodeBump", -480, -200)
    bump.inputs["Strength"].default_value = .5 if name == "BED" else .22
    bump.inputs["Distance"].default_value = .004
    t.links.new(fine.outputs[0], bump.inputs["Height"])
    t.links.new(bump.outputs[0], sh.inputs["Normal"])
    return mat


def guess(s, lines):
    """About how many stones it will take."""
    one = s.length * (s.length if s.pattern in {"HEX", "BROKEN"} else min(s.breadth, s.length))
    if s.pattern == "STEPPING":
        one = (s.length + s.gap) ** 2
    return sum(abs(L.area([(p.x, p.y) for p in pts])) if closed and s.fill else P.Line(pts, closed).length * s.width for pts, closed in lines) / one


def rebuild(context, ob):
    """Makes the mesh of a paving object again. Returns False if its line is gone or too short."""
    s = ob.paving
    if not s.path or s.path.type != "CURVE":
        return False
    lines = P.lines_of(s.path)
    if not lines:
        return False
    many = guess(s, lines)
    ob["too_many"] = int(many) if many > LIMIT else 0
    if many > LIMIT:
        return False
    height_at = ground_height(context, s.ground) if s.ground else None
    origin = lines[0][0][0].copy()
    out = Pieces()
    stones = metres = 0
    for pts, closed in lines:
        pts = [p - origin for p in pts]
        near = (lambda p: None if (h := height_at(p + origin)) is None else h - origin.z) if height_at else None
        a, b = pave_area(out, pts, s, near) if closed and s.fill else pave_path(out, pts, closed, s, near)
        stones += a
        metres += b
    ob["stones"], ob["metres"] = stones, metres
    me = ob.data
    me.clear_geometry()
    me.from_pydata(out.verts, [], out.faces)
    me.polygons.foreach_set("material_index", out.mats)
    me.polygons.foreach_set("use_smooth", out.smooth)
    me.attributes.new("stone", "FLOAT", "FACE").data.foreach_set("value", out.tone)
    uv = me.uv_layers.new(name="UVMap")  # from above, in metres
    data = [0.0] * (2 * len(me.loops))
    at = [0] * len(me.loops)
    me.loops.foreach_get("vertex_index", at)
    for i, v in enumerate(at):
        q = out.verts[v]
        data[2 * i], data[2 * i + 1] = q.x, q.y
    uv.data.foreach_set("uv", data)
    me.update()
    ob.matrix_world.identity()
    ob.location = origin
    ob.rotation_euler = (0, 0, 0)
    ob.scale = (1, 1, 1)
    return True
