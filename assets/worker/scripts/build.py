"""Main build script for the worker (LOD0 = full detail).  Run from assets/worker:
  blender -b --factory-startup -P scripts/build.py -- [notex] [noanim] [noexport]
Creates worker.blend (and worker_lod0.glb via build_lod0.py) in real metres.
Same pipeline as assets/queen/scripts/build.py.
"""
import bpy, sys, os, json, math, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import wlib, anatomy
importlib.reload(wlib); importlib.reload(anatomy)
from wlib import S
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OPT = set(a.lstrip('-') for a in argv)
TMP = os.environ.get('WORKER_TMP', __import__('tempfile').gettempdir())


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = 'MILLIMETERS'
    sc.render.fps = 30
    return sc


def make_armature(bones, name='Worker_Rig'):
    arm = bpy.data.armatures.new('Worker_Armature')
    arm.display_type = 'STICK'
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    ebs = {}
    for b in bones:
        eb = arm.edit_bones.new(b['name'])
        eb.head = Vector(b['head']) * S
        eb.tail = Vector(b['tail']) * S
        eb.align_roll(Vector(b['up']))
        eb.use_deform = True
        ebs[b['name']] = eb
    for b in bones:
        if b['parent']:
            ebs[b['name']].parent = ebs[b['parent']]
            ebs[b['name']].use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in obj.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    return obj


def make_mesh(parts, rig, name='Worker'):
    verts, faces, island, groups = [], [], [], {}
    mask, mask2 = [], []
    meta = []
    for pi, p in enumerate(parts):
        off = len(verts)
        verts.extend([v * S for v in p.verts])
        faces.extend([tuple(i + off for i in f) for f in p.faces])
        island.extend([pi] * len(p.verts))
        mask.extend(p.mask); mask2.extend(p.mask2)
        for k in range(len(p.verts)):
            w = p.weights[k] if p.weights else {p.bone: 1.0}
            for b, val in w.items():
                groups.setdefault(b, []).append((off + k, val))
        meta.append(dict(name=p.name, kind=p.kind, start=off, count=len(p.verts),
                         bone=p.bone or 'blend'))
    me = bpy.data.meshes.new('Worker_Mesh')
    me.from_pydata(verts, [], faces)
    me.validate(clean_customdata=False)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    for poly in me.polygons:
        poly.use_smooth = True
    a = me.attributes.new('island', 'INT', 'POINT')
    a.data.foreach_set('value', island)
    for nm, data in (('mask', mask), ('mask2', mask2)):
        ca = me.color_attributes.new(nm, 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', [c for col in data for c in col])
    for b, lst in groups.items():
        vg = obj.vertex_groups.new(name=b)
        for idx, val in lst:
            vg.add([idx], val, 'REPLACE')
    obj.parent = rig
    mod = obj.modifiers.new('Armature', 'ARMATURE')
    mod.object = rig
    obj['parts'] = json.dumps(meta)
    return obj


def make_socket(rig):
    """Empty 'load_socket' at the grip point between the mandible tips, parented to the head bone
    (exported as a child node of the joint 'head').
    Blender local axes: -Y = forward along the head axis, +Z = head dorsal. After the glTF
    Y-up conversion this is three.js local +Z = forward, +Y = up (like the model itself)."""
    p, fwd, upv = anatomy.load_socket()
    e = bpy.data.objects.new('load_socket', None)
    e.empty_display_type = 'ARROWS'
    e.empty_display_size = 0.0002
    bpy.context.scene.collection.objects.link(e)
    y = -fwd
    z = (upv - fwd * upv.dot(fwd)).normalized()
    x = y.cross(z).normalized()
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = p * S
    e.parent = rig
    e.parent_type = 'BONE'
    e.parent_bone = 'head'
    bpy.context.view_layer.update()
    e.matrix_world = M
    return e


def main():
    sc = reset_scene()
    parts, bones, legs = anatomy.build()
    rig = make_armature(bones)
    mesh = make_mesh(parts, rig)
    sock = make_socket(rig)
    tri_count = sum(len(f) - 2 for p in parts for f in p.faces)
    print('PARTS', len(parts), 'TRIS', tri_count, 'VERTS', sum(len(p.verts) for p in parts), 'BONES', len(bones))
    import texture; importlib.reload(texture)
    per = {}
    for p in parts:
        c = texture.part_class(p.name, p.kind)
        per[c] = per.get(c, 0) + sum(len(f) - 2 for f in p.faces)
    print('TRIS_BY_CLASS', sorted(per.items(), key=lambda kv: -kv[1]))
    rig['legs'] = json.dumps({k: {kk: list(vv) for kk, vv in g.items()} for k, g in legs.items()})
    if 'notex' not in OPT:
        texture.run(mesh, ROOT)
    else:
        texture.preview_material(mesh)
    if 'noanim' not in OPT:
        import anim; importlib.reload(anim)
        anim.run(rig, mesh, legs)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'worker.blend'), compress=True)


if __name__ == '__main__':
    main()
