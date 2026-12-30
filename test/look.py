"""All patterns in one picture. blender -b --factory-startup -P look.py -- out.png [ground]"""
import bpy, sys, os, math, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mathutils import Vector
import paths_paving as A; A.register()
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
C = bpy.context; sc = C.scene; hilly = 'ground' in sys.argv
bpy.ops.mesh.primitive_grid_add(size=40, x_subdivisions=160, y_subdivisions=160); g = C.object; m = bpy.data.materials.new('w'); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.12, .19, .05, 1); g.data.materials.append(m)
if hilly:
    for v in g.data.vertices: v.co.z = .5 * math.sin(v.co.x * .7) + .35 * math.cos(v.co.y * .9)
C.view_layer.update()
for i, st in enumerate(A.B.STYLES):
    sc.paving.pattern = st; x, y = (i % 4) * 4.4 - 8.4, 1 - (i // 4) * 6.6
    for pts, closed in ([(0, 0), (0, 3.4), (2.6, 3.4)], False), ([(1.2, -.2), (3.3, -.2), (3.3, 2.1), (2.2, 2.1), (2.2, 1.1), (1.2, 1.1)], True):
        t = time.time(); p = A.new_path(C, [([Vector((x + a, y + b, 0)) for a, b in pts], closed)]); o = A.make_paving(C, p, g if hilly else None); print(st, closed, o['stones'], round(o['metres'], 2), len(o.data.polygons), round(time.time() - t, 3))
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = (-.3, -11, 17); c.rotation_euler = (Vector((-.3, -.5, 0)) - c.location).to_track_quat('-Z', 'Y').to_euler(); c.data.type = 'ORTHO'; c.data.ortho_scale = 18.6
l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 4; l.rotation_euler = (.9, 0, -.8); sc.collection.objects.link(l)
sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.5, .65, .9, 1); sc.world.node_tree.nodes['Background'].inputs[1].default_value = .4
if 'near' in sys.argv: c.data.type = 'PERSP'; c.data.lens = 40; c.location = (-6.2, -3.2, 2.2); c.rotation_euler = (Vector((-4.6, 2.2, 0)) - c.location).to_track_quat('-Z', 'Y').to_euler()
sc.view_settings.view_transform = 'AgX'; sc.eevee.taa_render_samples = 24; sc.render.resolution_x, sc.render.resolution_y = 2000, 1300; sc.render.filepath = os.path.abspath(sys.argv[sys.argv.index('--') + 1]); bpy.ops.render.render(write_still=True)
