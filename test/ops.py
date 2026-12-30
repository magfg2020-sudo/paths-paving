"""Presses every button and measures the result. blender -b --factory-startup -P ops.py -- file.zip"""
import bpy, sys, math, time, bmesh, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.extensions.package_install_files(filepath=sys.argv[sys.argv.index('--') + 1], repo='user_default', enable_on_install=True, overwrite=True)
import importlib; A = importlib.import_module('bl_ext.user_default.paths_paving'); B, P, L = A.B, A.P, A.B.L
C = bpy.context; sc = C.scene; S = sc.paving
def clean_up():
    for o in list(sc.objects): bpy.data.objects.remove(o)
    C.view_layer.update()
clean_up(); PART = sys.argv[-1]   # shapes, hills, buttons or lines
def world(o): C.view_layer.update(); return [o.matrix_world @ v.co for v in o.data.vertices]
def pieces(o):
    """[(material, faces, vertices)] of every loose part"""
    n = len(o.data.vertices); up = list(range(n))
    def root(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for f in o.data.polygons:
        a = root(f.vertices[0])
        for v in f.vertices[1:]: up[root(v)] = a
    d = {}
    for f in o.data.polygons: d.setdefault(root(f.vertices[0]), []).append(f)
    return [(fs[0].material_index, fs) for fs in d.values()]
most = [0]
def check(o, tag):
    """Every piece is closed, turned outwards; stones do not overlap; returns the paved share."""
    me = o.data; co = [v.co for v in me.vertices]; tops = []
    for m, fs in pieces(o):
        e = {}
        for f in fs:
            v = list(f.vertices)
            for a, b in zip(v, v[1:] + v[:1]): assert (a, b) not in e, (tag, 'double edge', m); e[a, b] = 1
        assert all((b, a) in e for a, b in e), (tag, 'open', m)
        vs = {v for f in fs for v in f.vertices}; c = sum((co[v] for v in vs), Vector()) / len(vs); vol = sum((f.center - c).dot(f.normal) * f.area for f in fs) / 3
        assert vol > 0, (tag, 'inside out', m, vol)
        if m == 0: f = max((f for f in fs if f.normal.z < -.8), key=lambda f: f.area); tops.append([(co[v].x, co[v].y) for v in reversed(f.vertices)])
        assert all(math.isfinite(x) for v in vs for x in co[v])
    grid = {}; bad = 0
    for i, p in enumerate(tops):
        x, y = L.centre(p); grid.setdefault((int(x // .6), int(y // .6)), []).append(i)
    for (gx, gy), l in grid.items():
        near = [j for a in (-1, 0, 1) for b in (-1, 0, 1) for j in grid.get((gx + a, gy + b), [])]
        for i in l:
            for j in near:
                if j <= i: continue

                q = tops[i]
                for a, b in zip(tops[j], tops[j][1:] + tops[j][:1]):
                    d = math.dist(a, b)
                    if d > 1e-9 and q: nx, ny = (b[1] - a[1]) / d, (a[0] - b[0]) / d; q = L.clip(q, nx, ny, nx * a[0] + ny * a[1])
                if q: a = abs(L.area(q)); most[0] = max(most[0], a); bad += a > 2e-4
    assert not bad, (tag, 'stones overlap', bad); assert len(me.uv_layers) == 1 and len(me.materials) == 3 and 'stone' in me.attributes
    return sum(L.area(p) for p in tops) / o['metres'], len(tops)
new = lambda pts, closed=False, ground=None: A.make_paving(C, A.new_path(C, [([Vector(p) for p in pts], closed)]), ground)
ell = [(0, 0, 0), (5, 0, 0), (5, 2, 0), (2, 2, 0), (2, 4, 0), (0, 4, 0)]
def shapes():
    for st in B.STYLES:
        S.pattern = st; loose = st == 'STEPPING'; row = []
        for name, pts, closed, kw in (('straight', [(0, 0, 0), (4, 0, 0)], False, {}), ('corner', [(0, 0, 0), (4, 0, 0), (4, 4, 0), (8, 5, 0)], False, {}), ('sharp', [(0, 0, 0), (4, 0, 0), (4, 4, 0), (7, 1, 0)], False, {'curve': 0}),
                ('ring', [(0, 0, 0), (6, 0, 0), (6, 6, 0), (0, 6, 0)], True, {'fill': False}), ('sharp ring', [(0, 0, 0), (6, 0, 0), (6, 6, 0), (0, 6, 0)], True, {'fill': False, 'curve': 0}), ('area', ell, True, {}), ('area back', ell[::-1], True, {}), ('turned', [(0, 0, 0), (4, 0, 0), (4, 4, 0)], False, {'turn': .5})):
            S.curve = kw.get('curve', 1.2); S.fill = kw.get('fill', True); o = new(pts, closed)
            if 'turn' in kw: o.paving.turn = .5
            share, n = check(o, (st, name)); assert n == o['stones']; row.append(f'{name} {share:.2f}'); assert loose or share > (.60 if st in ('COBBLES', 'ARCS') else .80), (st, name, share); assert not loose or n > 4
            w = world(o); top = max(v.z for v in w); assert .02 < top < .09, (st, name, top); assert abs(min(v.z for v in w) + B.DEEP) < .01, min(v.z for v in w)
            if name == 'straight': assert abs(max(abs(v.y) for v in w) - (.75 if loose else .83)) < (.4 if loose else .002) and (loose or -.002 < min(v.x for v in w) and max(v.x for v in w) < 4.002), (min(v.x for v in w), max(v.x for v in w))
            if name.startswith('area') and not loose: assert abs(o['metres'] - 14) < .01 and abs(min(v.x for v in w) + .08) < .002 and abs(max(v.x for v in w) - 5.08) < .002
            clean_up()
        print(st, '|', ', '.join(row))
if PART == 'shapes': shapes()
S.curve, S.fill = 1.2, True
def hills():
    # hills: nothing of the ground pokes through, nothing hovers
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=80, y_subdivisions=80, size=20); g = C.object
    for v in g.data.vertices: v.co.z = .5 * math.sin(v.co.x * .7) + .35 * math.cos(v.co.y * .9)
    C.view_layer.update(); f = B.ground_height(C, g); bed = 0
    for st in B.STYLES:
        S.pattern = st
        for pts, closed in (([(-6, -5, 0), (5, -5, 0), (6, 6, 0)], False), ([(-6, -4, 0), (0, -4, 0), (1, 5, 0), (-5, 6, 0)], True)):
            o = new(pts, closed, g); check(o, (st, 'hills')); w = world(o); tree = BVHTree.FromPolygons(w, [tuple(p.vertices) for p in o.data.polygons]); random.seed(1); low, high, off = 9, -9, 0
            for p in o.data.polygons:
                if p.material_index == 0 and p.normal.z > .5 and p.area > .0005:
                    c = o.matrix_world @ p.center; d = c.z - f(c); low, high = min(low, d), max(high, d)
            for _ in range(1500):
                q = Vector((random.uniform(-6, 6), random.uniform(-5, 6), 5)); h, _, face, _ = tree.ray_cast(q, Vector((0, 0, -1)))
                if h and h.z < f(q) - (.015 if o.data.polygons[face].material_index == 2 else 0): off += 1
            assert low > .004 and high < .13, (st, low, high); assert not off, (st, 'ground on top', off); print(st, 'on hills', 'area' if closed else 'path', round(low, 3), round(high, 3)); bpy.data.objects.remove(o)
    clean_up()
if PART == 'hills': hills()
def buttons():
    # slope without ground
    S.pattern = 'SLABS'; o = new([(0, 0, 0), (6, 0, 3)]); r = [v.z - v.x * .5 for v in world(o)]; assert max(r) < .09 and min(r) > -.10, (min(r), max(r)); clean_up()
    o = new([(0, 0, 0), (6, 0, 3), (6, 4, 3), (0, 4, 0)], True); r = [v.z - v.x * .5 for v in world(o)]; assert max(r) < .09 and min(r) > -.10, (min(r), max(r)); clean_up()
    # buttons: straight, curves, faces and edges of a mesh
    bpy.ops.paving.straight(); o = C.object; assert o['metres'] == 6; clean_up()
    for kind in ('bezier_circle', 'nurbs_circle', 'nurbs_path', 'bezier_curve'):
        S.pattern = 'BRICKS'; getattr(bpy.ops.curve, 'primitive_' + kind + '_add')(radius=3); c = C.object; bpy.ops.paving.along(); o = C.object; share, _ = check(o, kind); print(kind, round(share, 2), o['stones']); assert o.paving.path == c and (share > .85 or kind == 'nurbs_path'); clean_up()
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=4); m = C.object; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); assert bpy.ops.paving.along() == {'FINISHED'}; o = C.object; assert abs(o['metres'] - 16) < .01; check(o, 'faces'); clean_up()
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4, size=4); m = C.object; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='EDGE'); bm = bmesh.from_edit_mesh(m.data)
    for e in bm.edges: e.select_set(all(v.co.y < -1.9 for v in e.verts))
    bmesh.update_edit_mesh(m.data); bpy.ops.paving.along(); assert abs(C.object['metres'] - 6) < .01, C.object['metres']; clean_up()
    # settings live, own material stays, follows the line, too many, plain
    S.pattern = 'BRICKS'; bpy.ops.paving.straight(); o = C.object; s = o.paving; mine = bpy.data.materials.new('mine'); o.data.materials[2] = mine
    s.width = 3; assert o['metres'] == 12; s.colour = 'SLATE'; assert o.data.materials[0].name == 'Paving Dark slate' and o.data.materials[2] == mine; s.pattern = 'HEX'; assert abs(s.length - .25) < 1e-6 and s.width == 3 and o.data.materials[0].name == 'Paving Concrete' and o.data.materials[2] == mine
    s.path.data.splines[0].points[1].co.x = 7; C.view_layer.update(); A._wait.add(s.path.name); A._follow(); assert o['metres'] == 21
    s.path.location.y = 5; C.view_layer.update(); assert s.path.name in A._wait, 'handler'; A._follow(); assert min(v.y for v in world(o)) > 3.3
    n = len(o.data.polygons); s.length = .03; assert o['too_many'] == 23333 or o['too_many'] == 0, o['too_many']; s.width = 90; assert o['too_many'] > 40000; s.length = 1; s.width = 3; assert o['too_many'] == 0
    s.kerb = False; assert all(m != 1 for m, _ in pieces(o)); s.gap = 5; s.gap = .006; s.round = .5; s.raised = -.05; s.round = 0; s.raised = 2; s.uneven = 1; check(o, 'extremes')
    bpy.ops.paving.edit_path(); assert C.mode == 'EDIT_CURVE'; bpy.ops.object.mode_set(mode='OBJECT'); C.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.paving.plain(); assert s.path is None and not o.lock_location[0]; s.width = 2; clean_up()
if PART == 'buttons': buttons()
def simple(q):
    n = len(q); side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return not any(side(q[i], q[(i+1) % n], q[j]) * side(q[i], q[(i+1) % n], q[(j+1) % n]) < 0 and side(q[j], q[(j+1) % n], q[i]) * side(q[j], q[(j+1) % n], q[(i+1) % n]) < 0 for i in range(n) for j in range(i + 2, n) if (j + 1) % n != i)
def lines():
    # made-up lines
    random.seed(5); t = time.time(); worst = 1; done = 0; which = 0; S.raised = .03
    while time.time() - t < 40:
        S.pattern = st = random.choice([k for k in B.STYLES if k != 'STEPPING']); S.width = random.uniform(.5, 3); S.curve = random.choice([0, 0, 1, 3]); k = random.randint(3, 8); closed = random.random() < .6
        if closed: a = sorted(random.uniform(0, 6.28) for _ in range(k)); pts = [(math.cos(x) * r, math.sin(x) * r, 0) for x in a for r in [random.uniform(1, 4)]]
        else: pts = [(i * random.uniform(2.2, 3), random.uniform(-2, 2), 0) for i in range(k)]
        o = new(pts, closed); w = world(o)
        if closed and simple([p[:2] for p in pts]):
            share, n = check(o, (st, pts)); done += 1
            if o['metres'] > 8 and st not in ('COBBLES', 'ARCS') and share < worst: worst, which = share, (st, pts)
        else: assert all(math.isfinite(x) for v in w for x in v)
        clean_up(); random.random()
    print(done, 'made-up areas OK, lowest paved share', round(worst, 2), which); assert worst > .8 and done > 20
if PART == 'lines': lines()
S.pattern = 'COBBLES'; S.width = 4; t = time.time(); o = new([(0, 0, 0), (50, 0, 0)]); print('200 m2 of cobbles', o['stones'], 'stones', len(o.data.polygons), 'faces', round(time.time() - t, 2), 's')
bpy.ops.wm.save_as_mainfile(filepath=bpy.app.tempdir + 'x.blend'); bpy.ops.wm.open_mainfile(filepath=bpy.app.tempdir + 'x.blend'); o = next(o for o in bpy.data.objects if o.paving.path); o.paving.width = 1; assert o['metres'] == 50
bpy.ops.preferences.addon_disable(module='bl_ext.user_default.paths_paving'); print('ALL OK', PART, bpy.app.version_string)
