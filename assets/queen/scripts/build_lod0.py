"""LOD0: the full model (queen.blend) with its 1024 textures as WebP.
  blender -b queen.blend --factory-startup -P scripts/build_lod0.py
Writes textures/queen_lod0_*.webp and queen_lod0.glb (prune + quantize like queen.glb).
queen.blend itself is not changed (not saved).
"""
import bpy, os, sys, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build
RAW = os.path.join(os.environ.get('QUEEN_TMP', __import__('tempfile').gettempdir()), 'queen_lod0_raw.glb')
QUALITY = {'basecolor': 90, 'orm': 90, 'normal': 92}

rig = bpy.data.objects['Queen_Rig']; mesh = bpy.data.objects['Queen']
mat = mesh.data.materials[0]
for n in mat.node_tree.nodes:
    if n.type != 'TEX_IMAGE':
        continue
    img = n.image
    kind = [k for k in QUALITY if 'queen_' + k in img.name][0]      # ('orm' alone matches 'normal')
    out = os.path.join(ROOT, 'textures', 'queen_lod0_%s.webp' % kind)
    cs = img.colorspace_settings.name
    w = bpy.data.images.new('w_' + kind, img.size[0], img.size[1], alpha=False)
    w.colorspace_settings.name = 'Non-Color'          # copy the stored (encoded) values 1:1
    px = [0.0] * (img.size[0] * img.size[1] * 4)
    src = bpy.data.images.load(img.filepath, check_existing=False)
    src.colorspace_settings.name = 'Non-Color'
    src.pixels.foreach_get(px)
    w.pixels.foreach_set(px)
    w.file_format = 'WEBP'
    w.filepath_raw = out
    w.save(filepath=out, quality=QUALITY[kind])
    bpy.data.images.remove(w); bpy.data.images.remove(src)
    new = bpy.data.images.load(out)
    new.colorspace_settings.name = cs
    n.image = new
    print('WEBP', kind, os.path.getsize(out))
build.RAW_GLB = RAW
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True); mesh.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.gltf(
    filepath=RAW, export_format='GLB', use_selection=True,
    export_yup=True, export_apply=False, export_texcoords=True, export_normals=True,
    export_tangents=True, export_materials='EXPORT', export_image_format='AUTO',
    export_skins=True, export_def_bones=True, export_animations=True,
    export_animation_mode='ACTIONS', export_force_sampling=False, export_frame_step=1,
    export_optimize_animation_size=False, export_anim_single_armature=True,
    export_reset_pose_bones=True, export_morph=False, export_vertex_color='NONE',
    export_all_influences=False, export_extras=False)
subprocess.run(['bash', os.path.join(HERE, 'optimize_glb.sh'), RAW, os.path.join(ROOT, 'queen_lod0.glb')], check=True)
