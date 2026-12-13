"""Comparison renders (Workbench, fast), from the exported glb files:
  renders/compare_queen.png   worker_lod0 next to queen_lod0 (assets/queen, read only), same scale,
                              side + top view, 1-mm grid on the ground
  renders/compare_lod.png     worker LOD0 / LOD1 / LOD2 (from the .blend files, rest pose) large
                              (clay + baked textures) and at about 30 px body length
  blender -b --factory-startup -P scripts/render_compare.py
"""
import bpy, os, math
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
QUEEN = os.path.join(os.path.dirname(ROOT), 'queen', 'queen_lod0.glb')
OUT = os.path.join(ROOT, 'renders')
TMP = os.environ.get('WORKER_TMP', __import__('tempfile').gettempdir())
mm = 0.001
sc = bpy.context.scene


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def load(path, x=0.0, y=0.0, colour=(0.45, 0.36, 0.30, 1)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.location.x += x; o.location.y += y
        o.color = colour
    return new


def load_blend(path, x=0.0, colour=(0.45, 0.36, 0.30, 1)):
    """append Worker + Worker_Rig from a .blend (Blender cannot import EXT_meshopt_compression glb)"""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in ('Worker', 'Worker_Rig')]
    for o in dst.objects:
        sc.collection.objects.link(o)
        if o.parent is None:
            o.location.x += x
        if o.type == 'ARMATURE' and o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
        o.color = colour
    return dst.objects


def setup(res_x, res_y, tex=False):
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'TEXTURE' if tex else 'OBJECT'
    sh.show_cavity = True; sh.cavity_type = 'BOTH'
    sh.show_object_outline = False
    sh.show_shadows = True
    sc.display.shadow_shift = 0.1
    sc.render.resolution_x, sc.render.resolution_y = res_x, res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.world.color = (0.75, 0.75, 0.76) if sc.world else None
    sc.render.image_settings.file_format = 'PNG'


def ground(size_mm=30, grid=True):
    bpy.ops.mesh.primitive_plane_add(size=size_mm * mm, location=(0, 0, -0.00001))
    g = bpy.context.active_object
    g.color = (0.62, 0.62, 0.62, 1)
    if grid:   # 1 mm grid lines as thin boxes
        n = int(size_mm / 2)
        for i in range(-n, n + 1):
            for axis in (0, 1):
                bpy.ops.mesh.primitive_cube_add(size=1, location=(i * mm if axis == 0 else 0, i * mm if axis == 1 else 0, 0))
                c = bpy.context.active_object
                c.scale = ((0.015 if i % 5 else 0.04) * mm, size_mm * mm, 0.002 * mm) if axis == 0 else (size_mm * mm, (0.015 if i % 5 else 0.04) * mm, 0.002 * mm)
                c.color = (0.35, 0.35, 0.35, 1) if i % 5 else (0.15, 0.15, 0.15, 1)


def camera(loc, target, ortho=None, lens=50):
    cam = bpy.data.cameras.new('cam')
    ob = bpy.data.objects.new('cam', cam)
    sc.collection.objects.link(ob)
    ob.location = Vector(loc)
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        cam.type = 'ORTHO'; cam.ortho_scale = ortho
    else:
        cam.lens = lens
    cam.clip_start = 0.0001; cam.clip_end = 10
    sc.camera = ob
    return ob


def render(path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def sheet(paths, out, cols, labels=None):
    import numpy as np
    imgs = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.array(im.pixels[:]).reshape(h, w, 4)[::-1]
        imgs.append(a); bpy.data.images.remove(im)
    h = max(i.shape[0] for i in imgs); w = max(i.shape[1] for i in imgs)
    rows = (len(imgs) + cols - 1) // cols
    big = np.ones((rows * h, cols * w, 4))
    for k, a in enumerate(imgs):
        r, c = divmod(k, cols)
        big[r * h:r * h + a.shape[0], c * w:c * w + a.shape[1]] = a
    im = bpy.data.images.new('sheet', cols * w, rows * h, alpha=True)
    im.pixels[:] = big[::-1].ravel()
    im.filepath_raw = out; im.file_format = 'PNG'; im.save()
    print('SHEET', out, big.shape)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
if not sc.world:
    sc.world = bpy.data.worlds.new('w')

# ---------------------------------------------------------------- worker next to queen
clear()
setup(1800, 900)
load(QUEEN, y=4.8 * mm)                                   # glTF +Z forward = Blender -Y
load(os.path.join(ROOT, 'worker_lod0.glb'), y=-4.6 * mm)
ground(36)
# side view from +X: the view's horizontal axis is Blender Y, both animals in one row
camera((60 * mm, 2.0 * mm, 1.6 * mm), (0, 2.0 * mm, 1.6 * mm), ortho=23 * mm)
p1 = os.path.join(TMP, 'cmp_side.png'); render(p1)
cam = sc.camera
cam.location = (0, 2.0 * mm, 60 * mm); cam.rotation_euler = (0, 0, math.radians(90))
sc.render.resolution_x, sc.render.resolution_y = 1800, 900
p2 = os.path.join(TMP, 'cmp_top.png'); render(p2)
sheet([p1, p2], os.path.join(OUT, 'compare_queen.png'), 1)

# ---------------------------------------------------------------- LOD comparison
clear()
setup(900, 700)
for i, f in enumerate(('worker.blend', 'worker_lod1.blend', 'worker_lod2.blend')):
    load_blend(os.path.join(ROOT, f), x=(i - 1) * 5.0 * mm)
ground(30, grid=False)
camera((30 * mm, -40 * mm, 30 * mm), (0, -0.3 * mm, 0.5 * mm), ortho=16 * mm)
sc.render.resolution_x, sc.render.resolution_y = 2400, 900
big_clay = os.path.join(TMP, 'lod_big_clay.png'); render(big_clay)
setup(2400, 900, tex=True)
big_tex = os.path.join(TMP, 'lod_big_tex.png'); render(big_tex)
# about 30 px body length: top view, 3 ants 5 mm apart -> 15 mm wide frame, 4 mm ~ 30 px -> 112 px wide
cam = sc.camera
cam.data.ortho_scale = 15 * mm
cam.location = (0, -0.5 * mm, 60 * mm); cam.rotation_euler = (0, 0, 0)
setup(112, 60, tex=True)
small = os.path.join(TMP, 'lod_small.png'); render(small)
# upscale the tiny render (nearest) so the pixels stay visible on the sheet
import numpy as np
im = bpy.data.images.load(small)
w, h = im.size
a = np.array(im.pixels[:]).reshape(h, w, 4)
a = a.repeat(8, 0).repeat(8, 1)          # nearest neighbour x8
im8 = bpy.data.images.new('small8', w * 8, h * 8, alpha=True)
im8.pixels[:] = a.ravel()
small8 = os.path.join(TMP, 'lod_small_x8.png')
im8.filepath_raw = small8; im8.file_format = 'PNG'; im8.save()
sheet([big_clay, big_tex, small8], os.path.join(OUT, 'compare_lod.png'), 1)
