"""LOD0: the full model (worker.blend) with its 1024 textures as WebP.
  blender -b worker.blend --factory-startup -P scripts/build_lod0.py
Writes textures/worker_lod0_*.webp and worker_lod0.glb (prune + quantize, like the queen's lod0).
worker.blend itself is not changed (not saved).
"""
import bpy, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import export_util
RAW = os.path.join(os.environ.get('WORKER_TMP', __import__('tempfile').gettempdir()), 'worker_lod0_raw.glb')
QUALITY = {'basecolor': 90, 'orm': 90, 'normal': 92}

rig = bpy.data.objects['Worker_Rig']; mesh = bpy.data.objects['Worker']
mat = mesh.data.materials[0]
for n in mat.node_tree.nodes:
    if n.type != 'TEX_IMAGE':
        continue
    img = n.image
    kind = [k for k in QUALITY if 'worker_' + k in img.name][0]
    out = os.path.join(ROOT, 'textures', 'worker_lod0_%s.webp' % kind)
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
    new.name = 'worker_lod0_' + kind
    n.image = new
    print('WEBP', kind, os.path.getsize(out))
export_util.export_glb(rig, mesh, RAW, os.path.join(ROOT, 'worker_lod0.glb'))
