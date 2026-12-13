"""Main build script.  Run:
  blender -b --factory-startup -P scripts/build.py -- [--notex] [--noanim] [--noexport]
Creates queen.blend (and queen.glb) in the asset folder, in real metres.
"""
import bpy, sys, os, json, math, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import qlib, anatomy
importlib.reload(qlib); importlib.reload(anatomy)
from qlib import S
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OPT = set(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = 'MILLIMETERS'
    sc.render.fps = 30
    return sc


def make_armature(bones):
    arm = bpy.data.armatures.new('Queen_Armature')
    arm.display_type = 'STICK'
    obj = bpy.data.objects.new('Queen_Rig', arm)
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


def make_mesh(parts, rig):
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
    me = bpy.data.meshes.new('Queen_Mesh')
    me.from_pydata(verts, [], faces)
    me.validate(clean_customdata=False)
    me.update()
    obj = bpy.data.objects.new('Queen', me)
    bpy.context.scene.collection.objects.link(obj)
    for poly in me.polygons:
        poly.use_smooth = True
    a = me.attributes.new('island', 'INT', 'POINT')
    a.data.foreach_set('value', island)
    for nm, data in (('mask', mask), ('mask2', mask2)):
        ca = me.color_attributes.new(nm, 'FLOAT_COLOR', 'POINT')
        flat = [c for col in data for c in col]
        ca.data.foreach_set('color', flat)
    for b, lst in groups.items():
        vg = obj.vertex_groups.new(name=b)
        for idx, val in lst:
            vg.add([idx], val, 'REPLACE')
    obj.parent = rig
    mod = obj.modifiers.new('Armature', 'ARMATURE')
    mod.object = rig
    obj['parts'] = json.dumps(meta)
    return obj


def main():
    sc = reset_scene()
    parts, bones, legs = anatomy.build()
    rig = make_armature(bones)
    mesh = make_mesh(parts, rig)
    tris = sum(len(p.faces) for p in parts)
    tri_count = sum(len(f) - 2 for p in parts for f in p.faces)
    print('PARTS', len(parts), 'TRIS', tri_count, 'VERTS', sum(len(p.verts) for p in parts))
    import texture
    per = {}
    for p in parts:
        c = texture.part_class(p.name, p.kind)
        per[c] = per.get(c, 0) + sum(len(f) - 2 for f in p.faces)
    print('TRIS_BY_CLASS', sorted(per.items(), key=lambda kv: -kv[1]))
    rig['legs'] = json.dumps({k: {kk: list(vv) for kk, vv in g.items()} for k, g in legs.items()})
    if 'notex' not in OPT:
        import texture; importlib.reload(texture)
        texture.run(mesh, ROOT)
    else:
        import texture; importlib.reload(texture)
        texture.preview_material(mesh)
    if 'noanim' not in OPT:
        import anim; importlib.reload(anim)
        anim.run(rig, mesh, legs)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'queen.blend'), compress=True)
    if 'noexport' not in OPT and 'noanim' not in OPT:
        export_glb(rig, mesh)


RAW_GLB = os.path.join(os.environ.get('QUEEN_TMP', __import__('tempfile').gettempdir()), 'queen_raw.glb')


def export_glb(rig, mesh):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True); mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=RAW_GLB, export_format='GLB', use_selection=True,
        export_yup=True, export_apply=False, export_texcoords=True, export_normals=True,
        export_tangents=True, export_materials='EXPORT', export_image_format='AUTO',
        export_skins=True, export_def_bones=True, export_animations=True,
        export_animation_mode='ACTIONS', export_force_sampling=False, export_frame_step=1,
        export_optimize_animation_size=False, export_anim_single_armature=True,
        export_reset_pose_bones=True, export_morph=False, export_vertex_color='NONE',
        export_all_influences=False, export_extras=False)
    import subprocess
    subprocess.run(['bash', os.path.join(HERE, 'optimize_glb.sh'), RAW_GLB, os.path.join(ROOT, 'queen.glb')], check=True)


if __name__ == '__main__':
    main()
