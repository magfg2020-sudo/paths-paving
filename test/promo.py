"""Listing pictures. blender -b --factory-startup -P promo.py -- shot outdir"""
import bpy, sys, os, math
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); up = os.path.dirname(here); sys.path[:0] = [here] + [os.path.join(up, k) for k in ('scale-people', 'doors-windows', 'railings-fences', 'roofs', 'string-lights')]
from mathutils import Vector
import roofs as A, doors_windows as D, railings_fences as RF, paths_paving as G; A.register(); D.register(); RF.register(); G.register()
from scale_people import figure as F
shot, out = sys.argv[sys.argv.index('--') + 1:][:2]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
C = bpy.context; sc = C.scene; OR = (.90, .20, .03, 1)
def mat(n, c, r=.85):
    k = bpy.data.materials.new(n); k.use_nodes = True; b = k.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = r; return k
CREAM, OCHRE, WHITE, SAGE, GRASS, PATH, CLAY = mat('a', (.80, .70, .54)), mat('b', (.70, .40, .15)), mat('c', (.82, .80, .75)), mat('d', (.42, .50, .38)), mat('e', (.17, .25, .07), .95), mat('f', (.50, .47, .42)), mat('g', (.80, .78, .74))
def box(x0, x1, y0, y1, z0, z1, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)); o = C.object; o.scale = (x1-x0, y1-y0, z1-z0); o.data.materials.append(m); C.view_layer.update(); return o
def house(pts, h, m, z=0, t=.3):
    """One mesh of walls along a plan (counter-clockwise)."""
    q = A.S.grow([tuple(p) for p in pts], [-t] * len(pts))[0]; n = len(pts); me = bpy.data.meshes.new('house')
    v = [(*p, z) for p in pts] + [(*p, z + h) for p in pts] + [(*p, z) for p in q] + [(*p, z + h) for p in q]
    f = [x for i in range(n) for j in [(i + 1) % n] for x in [(i, j, n + j, n + i), (2*n + j, 2*n + i, 3*n + i, 3*n + j), (n + i, n + j, 3*n + j, 3*n + i), (j, i, 2*n + i, 2*n + j)]]
    me.from_pydata(v, [], f); me.materials.append(m); o = bpy.data.objects.new('house', me); sc.collection.objects.link(o); C.view_layer.update(); return o
def roof(obs, cover='TILES', **k):
    for o in C.selected_objects: o.select_set(False)
    for o in obs: o.select_set(True)
    C.view_layer.objects.active = obs[0]; assert bpy.ops.roofs.add() == {'FINISHED'}; r = C.object; r.roofs.cover = cover
    for a, b in k.items(): setattr(r.roofs, a, math.radians(b) if a == 'pitch' else b)
    m = r.data.materials[2] = obs[0].data.materials[0]; C.view_layer.update(); return r
def put(style, wall, p, n=(0, -1, 0), **k):
    S = sc.doors_windows; D._apply_style(S, style)
    for a, b in k.items(): setattr(S, a, b)
    C.view_layer.update(); sp = D.find_spot(C, wall, Vector(p), Vector(n), S); assert sp and sp.fits, (style, p); o = D.make(C, S, sp); C.view_layer.update(); return o
def one(x, y, z=0, yaw=0, **k): return F.add(C, location=(x, y, z), turn=math.radians(yaw), **k)
def cam(loc, at, lens=35, ortho=None):
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = loc; c.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
def sun(x, z, e):
    l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = e; l.data.angle = .03; l.rotation_euler = (math.radians(x), 0, math.radians(z)); sc.collection.objects.link(l)
def world(c, s):
    sc.world.use_nodes = True; b = sc.world.node_tree.nodes['Background']; b.inputs[0].default_value = (*c, 1); b.inputs[1].default_value = s
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.eevee.taa_render_samples = 48
try: sc.eevee.use_raytracing = True
except AttributeError: pass
W = sc.paving
def pave(st, pts, closed=False, ground=None, **k):
    W.pattern = st; W.kerb = True; W.width = 1.5; W.curve = 1.2; W.fill = True; W.seed = 3
    for a, b in k.items(): setattr(W, a, b)
    return G.make_paving(C, G.new_path(C, [([Vector(p) for p in pts], closed)]), ground)
def fence(st, pts, **k):
    S = sc.railings_fences; S.style = st; o = RF.make_railing(C, RF.new_path(C, [([Vector(p) for p in pts], False)]))
    for a, b in k.items(): setattr(o.railings_fences, a, b)
def tree(x, y, h, r, seed=1):
    from mathutils import noise
    box(x - .1, x + .1, y - .1, y + .1, 0, h * .5, WOOD); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1, location=(x, y, h - r * .8)); o = C.object
    for v in o.data.vertices: v.co *= r * (1 + .30 * noise.noise(v.co * 2.1 + Vector((seed, 0, 0))) + .16 * noise.noise(v.co * 7) + .10 * noise.noise(v.co * 17))
    o.data.materials.append(LEAF); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
def lamp(p, e, r=.15, c=(1, .55, .22)):
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT')); l.data.energy = e; l.data.shadow_soft_size = r; l.data.color = c; l.location = p; sc.collection.objects.link(l)
WOOD, DECK, DARK = mat('wood', (.20, .10, .045), .7), mat('deck', (.24, .15, .09), .6), mat('dark', (.03, .035, .04), .5)
LEAF = mat('leaf', (.060, .125, .025), .9)
def lawn(hill=False):
    """Ground with short grass"""
    bpy.ops.mesh.primitive_grid_add(size=60, x_subdivisions=240, y_subdivisions=240, location=(0, 12, 0)); g = C.object; g.data.materials.append(GRASS); t = GRASS.node_tree; n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 9; n.inputs['Detail'].default_value = 9
    m = t.nodes.new('ShaderNodeValToRGB'); m.color_ramp.elements[0].color = (.055, .105, .018, 1); m.color_ramp.elements[1].color = (.17, .25, .055, 1); m.color_ramp.elements[0].position = .3; m.color_ramp.elements[1].position = .7
    c = t.nodes.new('ShaderNodeTexCoord'); t.links.new(c.outputs['Object'], n.inputs['Vector']); t.links.new(n.outputs[0], m.inputs[0]); t.links.new(m.outputs[0], t.nodes['Principled BSDF'].inputs[0]); u = t.nodes.new('ShaderNodeBump'); u.inputs['Distance'].default_value = .06; t.links.new(n.outputs[0], u.inputs['Height']); t.links.new(u.outputs[0], t.nodes['Principled BSDF'].inputs['Normal'])
    if hill:
        for v in g.data.vertices: v.co.z = 1.1 * math.sin(v.co.x * .28 + 1) + .8 * math.cos(v.co.y * .33) + .18 * math.sin(v.co.x * 1.1 + v.co.y * .8)
    C.view_layer.update(); return g
if shot in ('hero', 'cover'):
    g = lawn(); h = house([(-5.5, 0), (5.5, 0), (5.5, 7), (-5.5, 7)], 2.9, CREAM); r = roof([h], pitch=40, overhang=.45)
    put('PANEL', h, (.6, 0, 1), casing_width=.11, width=1.05).data.materials[1] = mat('bl', (.03, .14, .20), .4)
    for x in (-3.3, 3.7): put('BARS', h, (x, 0, 1.45), width=1.6, casing=True, casing_width=.1)
    pave('ARCS', [(-14, -7.6, 0), (14, -7.6, 0)], width=3.0, kerb_width=.12)
    pave('HERRINGBONE', [(.6, -6.0, 0), (.6, -2.7, 0)], width=1.4, kerb=True); pave('BROKEN', [(-4.9, -.12, 0), (-4.9, -2.7, 0), (2.4, -2.7, 0), (2.4, -.12, 0)], True)
    pave('STEPPING', [(2.7, -1.6, 0), (4.4, -2.0, 0), (6.4, -1.2, 0), (7.2, 2, 0), (7.4, 6, 0)], width=.5, curve=3)
    fence('PICKET', [(-14, -5.8, 0), (-.25, -5.8, 0)]); fence('PICKET', [(1.45, -5.8, 0), (14, -5.8, 0)])
    tree(-8.2, 1, 5.6, 2.1, 1); tree(9.6, 6, 6.6, 2.5, 5); tree(-3, 13, 8, 3, 9)
    one(.45, -5.0, .03, 180, kind='WOMAN', color=OR, pose='WALK'); one(-3.4, -1.6, .03, 30, kind='MAN', color=(.75, .72, .66, 1))
    if shot == 'hero': one(3.2, -7.2, .03, 80, kind='CHILD', color=OR, pose='WALK')
    world((.45, .62, .90), .55); sun(52, 42, 4.6); cam((-4.4, -14.6, 3.5), (.9, -2.6, 3.5), 29); sc.camera.data.shift_y = -.125
    if shot == 'cover': sc.render.resolution_x = 1080; cam((-1.9, -12.6, 4.2), (.6, -3.2, 4.2), 34); sc.camera.data.shift_y = -.30; sc.camera.data.shift_x = .02
elif shot == 'styles':
    box(-40, 40, -40, 40, -.2, 0, mat('base', (.30, .33, .30), .95))
    for i, st in enumerate(G.B.STYLES):
        x, y = (i % 4) * 3.55, -(i // 4) * 3.65; pave(st, [(x, y, 0), (x + 3.0, y, 0), (x + 3.0, y + 3.0, 0), (x, y + 3.0, 0)], True)
    sun(50, -38, 4.4); world((.6, .72, .95), .45); cam((6.8, -13, 15.5), (6.8, -.55, 0), ortho=14.3); sc.render.resolution_y = 860
elif shot == 'hills':
    g = lawn(True); pave('COBBLES', [(-9, -4, 0), (-3, -1.5, 0), (2.5, 2, 0), (-1.5, 7.5, 0), (5, 13, 0), (3, 20, 0)], ground=g, width=1.7, curve=4); f = G.B.ground_height(C, g)
    one(-1.0, 0.0, f(Vector((-1.0, 0, 0))) + .03, 60, color=OR, pose='WALK'); one(1.5, 9.8, f(Vector((1.5, 9.8, 0))) + .03, 40, kind='WOMAN', color=OR, pose='WALK')
    for x, y, q, k in ((-7, 7, 5.4, 2), (8, 9, 6.4, 6), (10, 20, 8, 3), (-9, 19, 7, 4)): z = f(Vector((x, y, 0))); tree(x, y, q, q * .38, k); C.object.location.z += z
    world((.45, .62, .90), .55); sun(58, 60, 4.6); z = f(Vector((-8.5, -7, 0))); cam((-8.5, -7.5, z + 3.0), (0.3, 4.6, z - .3), 33)
elif shot == 'icon':
    box(-3, 3, -3, 3, -.2, 0, mat('i', (.93, .90, .84))); pave('ARCS', [(-.55, -.55, 0), (.55, -.55, 0), (.55, .55, 0), (-.55, .55, 0)], True, arc=1.1, length=.14, breadth=.15, kerb_width=.12, round=.03, gap=.02, kerb_length=1.23, colour='MIXED', raised=.09); sun(45, -35, 4.4); world((.7, .8, .95), .4); cam((-1.2, -4, 5), (0, .03, 0), ortho=1.62); sc.render.resolution_x = sc.render.resolution_y = 256
sc.render.filepath = os.path.join(os.path.abspath(out), shot + '.png'); bpy.ops.render.render(write_still=True)
