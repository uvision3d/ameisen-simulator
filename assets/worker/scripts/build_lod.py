"""LOD1 (game asset, <= 1500 triangles, 24 bones) and LOD2 (far, <= 300 triangles, same 24 bones),
built from the same anatomy, textures baked from the high-poly model, animations retargeted from
the high-poly rig. Based on the queen's build_lod1.py.
  blender -b worker.blend --factory-startup -P scripts/build_lod.py -- lod=1 [res=512]
  blender -b worker.blend --factory-startup -P scripts/build_lod.py -- lod=2 [res=128]
Writes worker_lodN.blend, textures/worker_lodN_*.webp and worker_lodN.glb (meshopt + quantization).

Skeleton LOD1/LOD2 (24 bones):
  mesosoma (root; petiole + gaster rigid on it) - head (mandibles rigid on it)
  - scape_L/R - funiculus_L/R (= funiculus1..4)
  - per leg: femur_XX (= coxa + trochanter + femur, pivot at the coxa base) - tibia_XX - tarsus_XX (= tarsus1 + 2)
Retarget: head/scape/tibia directions from the source; the leg is solved as an exact 2-bone chain
(coxa base -> knee -> ankle), so the ankle and the tarsus tip are exactly where the source has them.
"""
import bpy, sys, os, json, math, subprocess
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build
import wlib, anatomy, texture, anim, export_util

args = dict(a.split('=', 1) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if '=' in a)
LODN = int(args.get('lod', '1'))
OUT_RES = int(args.get('res', '512' if LODN == 1 else '128'))
BAKE_RES = max(512, OUT_RES * 2)
UV_ANGLE = float(args.get('uv_angle', '78'))
TEX = os.path.join(ROOT, 'textures')
TMPD = os.environ.get('WORKER_TMP', __import__('tempfile').gettempdir())
KEY_TOL = (2e-4, 5e-7)   # animation key reduction: rotation 0.011 deg, translation 0.0005 mm (see anim.reduce_keys)
RAW = os.path.join(TMPD, 'worker_lod%d_raw.glb' % LODN)
LEGS = ('L1', 'R1', 'L2', 'R2', 'L3', 'R3')


# ----------------------------------------------------------------------------- texture helpers (as the queen)
def fill_outside(img, mask, grow=8):
    img = img.copy(); m = mask.copy()
    for _ in range(grow):
        acc = np.zeros_like(img); cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            mm = np.roll(m, (dy, dx), axis=(0, 1))
            acc += np.roll(img, (dy, dx), axis=(0, 1)) * mm[..., None]
            cnt += mm
        new = (~m) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        m = m | new
    return push_pull(img, m)


def push_pull(img, mask):
    if mask.all() or min(mask.shape) <= 1:
        return img
    h, w = mask.shape
    m = mask.astype(np.float32)[..., None]
    v = img * m
    sv = v.reshape(h // 2, 2, w // 2, 2, -1).sum(axis=(1, 3))
    sm = m.reshape(h // 2, 2, w // 2, 2, 1).sum(axis=(1, 3))
    cmask = sm[..., 0] > 0
    coarse = np.where(sm > 0, sv / np.maximum(sm, 1e-8), 0)
    coarse = push_pull(coarse, cmask)
    up = coarse.repeat(2, axis=0).repeat(2, axis=1)
    return np.where(mask[..., None], img, up)


def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def bake_image(name):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, BAKE_RES, BAKE_RES, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    return img


def img_array(img):
    a = np.empty(BAKE_RES * BAKE_RES * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(BAKE_RES, BAKE_RES, 4)[::-1]


def downs(a):
    f = BAKE_RES // OUT_RES
    h, w = a.shape[:2]
    return a.reshape(h // f, f, w // f, f, -1).mean(axis=(1, 3))


def save_webp(arr01, path, quality):
    h, w = arr01.shape[:2]
    img = bpy.data.images.new('tmp_save', w, h, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr01, 0, 1)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.file_format = 'WEBP'
    img.filepath_raw = path
    img.save(filepath=path, quality=quality)
    bpy.data.images.remove(img)
    return path


def bake_textures(hi, lo):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    for o in (hi, lo):
        for md in o.modifiers:
            md.show_render = md.show_viewport = False
    texture.unwrap(lo, pack_margin=0.006 if LODN == 1 else 0.012, angle=UV_ANGLE)
    tmat = bpy.data.materials.new('LOD_BakeTarget'); tmat.use_nodes = True
    lo.data.materials.clear(); lo.data.materials.append(tmat)
    tn = tmat.node_tree.nodes.new('ShaderNodeTexImage')
    hmat = hi.data.materials[0]
    himg = {}
    for n in hmat.node_tree.nodes:
        if n.type == 'TEX_IMAGE':
            for k in ('basecolor', 'orm', 'normal'):
                if 'worker_' + k in n.image.name:
                    himg[k] = n.image
    emat = bpy.data.materials.new('HI_Emit'); emat.use_nodes = True
    ent = emat.node_tree; ent.nodes.clear()
    eo = ent.nodes.new('ShaderNodeOutputMaterial')
    em = ent.nodes.new('ShaderNodeEmission')
    ei = ent.nodes.new('ShaderNodeTexImage')
    ent.links.new(ei.outputs['Color'], em.inputs['Color'])
    ent.links.new(em.outputs[0], eo.inputs[0])
    # cage / ray distance: the low-poly surface lies up to ~0.1 mm (LOD2) off the high-poly one
    cage, ray = (0.00004, 0.00015) if LODN == 1 else (0.00008, 0.0003)

    def run(kind, typ, **kw):
        img = bake_image('lod_' + kind)
        tn.image = img
        for n in tmat.node_tree.nodes:
            n.select = False
        tn.select = True; tmat.node_tree.nodes.active = tn
        bpy.ops.object.select_all(action='DESELECT')
        hi.select_set(True); lo.select_set(True)
        bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=cage,
                            max_ray_distance=ray, margin=0, use_clear=True, **kw)
        return img_array(img)

    tnt = tmat.node_tree
    wem = tnt.nodes.new('ShaderNodeEmission'); wem.inputs['Color'].default_value = (1, 1, 1, 1)
    tout = [n for n in tnt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    keep = [l.from_socket for l in tout.inputs[0].links]
    tnt.links.new(wem.outputs[0], tout.inputs[0])
    mimg = bake_image('lod_mask')
    tn.image = mimg
    for n in tnt.nodes:
        n.select = False
    tn.select = True; tnt.nodes.active = tn
    bpy.ops.object.select_all(action='DESELECT')
    lo.select_set(True); bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type='EMIT', use_selected_to_active=False, margin=0, use_clear=True)
    mask = img_array(mimg)[..., 0] > 0.5
    print('UV coverage %.3f' % mask.mean())
    assert len(set(map(id, himg.values()))) == 3, himg
    bpy.data.images.remove(mimg)
    if keep:
        tnt.links.new(keep[0], tout.inputs[0])
    else:
        tnt.links.remove(tout.inputs[0].links[0])
    hi.data.materials[0] = emat
    ei.image = himg['basecolor']
    base = run('basecolor', 'EMIT')
    ei.image = himg['orm']
    orm = run('orm', 'EMIT')
    hi.data.materials[0] = hmat
    nrm = run('normal', 'NORMAL', normal_space='TANGENT')
    p = 'worker_lod%d_' % LODN
    paths = {}
    base_rgb = fill_outside(base[..., :3], mask)
    paths['worker_basecolor.jpg'] = save_webp(lin2srgb(downs(base_rgb)), os.path.join(TEX, p + 'basecolor.webp'), 90)
    orm_rgb = fill_outside(orm[..., :3], mask)
    orm_rgb[..., 2] = 0.0
    paths['worker_orm.jpg'] = save_webp(downs(orm_rgb), os.path.join(TEX, p + 'orm.webp'), 90)
    n = fill_outside(nrm[..., :3], mask) * 2 - 1
    f = BAKE_RES // OUT_RES
    nv = n.reshape(OUT_RES, f, OUT_RES, f, 3).mean(axis=(1, 3))
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    nv[..., 2] = np.abs(nv[..., 2])
    paths['worker_normal.jpg'] = save_webp(nv * 0.5 + 0.5, os.path.join(TEX, p + 'normal.webp'), 86)
    for k in ('basecolor', 'orm', 'normal'):
        bpy.data.images.remove(bpy.data.images['lod_' + k])
    bpy.data.materials.remove(tmat); bpy.data.materials.remove(emat)
    for o in (hi, lo):
        for md in o.modifiers:
            md.show_render = md.show_viewport = True
    return paths


# ----------------------------------------------------------------------------- animation transfer
def aim(P, target):
    """rotate the pose matrix P about its head so that its local +Y axis points at target"""
    head = P.translation.copy()
    ydir = (P.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = ydir.rotation_difference((target - head).normalized())
    return Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ P


def retarget(hi_rig, lo_rig):
    sc = bpy.context.scene
    assert hi_rig.matrix_world == Matrix.Identity(4) and lo_rig.matrix_world == Matrix.Identity(4)
    hb = hi_rig.data.bones
    lb = lo_rig.data.bones
    order = [b.name for b in lb]                    # parents come first
    baked, stats = {}, {}

    def carried(src, name):
        """the LOD bone rigidly carried by the posed source bone src"""
        return hi_rig.pose.bones[src].matrix @ hb[src].matrix_local.inverted() @ lb[name].matrix_local

    for clip, n in anim.CLIPS.items():
        hi_rig.animation_data.action = bpy.data.actions['HI_' + clip]
        frames, worst = [], dict(ankle=0.0, tip=0.0, funiculus=0.0)
        for f in range(n + 1):
            sc.frame_set(f)
            hp = hi_rig.pose.bones
            P = {}
            for nm in ('mesosoma', 'head', 'scape_L', 'scape_R'):
                P[nm] = carried(nm, nm)
            for s in ('L', 'R'):
                P['funiculus_' + s] = aim(carried('funiculus1_' + s, 'funiculus_' + s), hp['funiculus4_' + s].tail)
                worst['funiculus'] = max(worst['funiculus'], ((P['funiculus_' + s] @ Vector((0, lb['funiculus_' + s].length, 0))) - hp['funiculus4_' + s].tail).length)
            for leg in LEGS:
                B = hp['coxa_' + leg].head.copy()
                Ks = hp['tibia_' + leg].head.copy()
                A = hp['tibia_' + leg].tail.copy()
                L1, L2 = lb['femur_' + leg].length, lb['tibia_' + leg].length
                ax = (A - B).normalized()
                pole = (Ks - B) - ax * (Ks - B).dot(ax)
                K = wlib.two_bone_knee(B, A, L1, L2, pole if pole.length > 1e-9 else Vector((0, 0, 1)))
                Pf = carried('coxa_' + leg, 'femur_' + leg)
                Pf = Matrix.Translation(B - Pf.translation) @ Pf
                P['femur_' + leg] = aim(Pf, K)
                Pt = carried('tibia_' + leg, 'tibia_' + leg)
                Pt = Matrix.Translation(K - Pt.translation) @ Pt
                P['tibia_' + leg] = aim(Pt, A)
                tip = hp['tarsus2_' + leg].tail.copy()
                Pa = carried('tarsus1_' + leg, 'tarsus_' + leg)
                Pa = Matrix.Translation(P['tibia_' + leg] @ Vector((0, L2, 0)) - Pa.translation) @ Pa
                P['tarsus_' + leg] = aim(Pa, tip)
                worst['ankle'] = max(worst['ankle'], ((P['tibia_' + leg] @ Vector((0, L2, 0))) - A).length)
                worst['tip'] = max(worst['tip'], ((P['tarsus_' + leg] @ Vector((0, lb['tarsus_' + leg].length, 0))) - tip).length)
            fr = {}
            for nm in order:
                b = lb[nm]
                if b.parent:
                    L = (b.parent.matrix_local.inverted() @ b.matrix_local).inverted() @ (P[b.parent.name].inverted() @ P[nm])
                else:
                    L = b.matrix_local.inverted() @ P[nm]
                loc, rot, scl = L.decompose()
                if loc.length < 2e-7:
                    loc = Vector((0, 0, 0))
                if (scl - Vector((1, 1, 1))).length < 2e-5:
                    scl = Vector((1, 1, 1))
                fr[nm] = (loc, rot, scl)
            frames.append(fr)
        baked[clip] = frames
        stats[clip] = dict(frames=n, seconds=n / anim.FPS, **{k + '_error_mm': round(v * 1000, 4) for k, v in worst.items()})
        print('RETARGET', clip, stats[clip])
    hi_rig.animation_data.action = None
    for pb in lo_rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    anim.write_actions(lo_rig, baked, reduce=KEY_TOL)
    lo_rig['clips'] = json.dumps(stats)
    return stats


# ----------------------------------------------------------------------------- main
def main():
    sc = bpy.context.scene
    hi_rig = bpy.data.objects['Worker_Rig']; hi = bpy.data.objects['Worker']
    sock = bpy.data.objects.get('load_socket')
    if sock:
        bpy.data.objects.remove(sock, do_unlink=True)
    hi_rig.name = 'HI_Rig'; hi.name = 'HI_Mesh'
    hi_rig.data.name = 'HI_Armature'; hi.data.name = 'HI_MeshData'
    hi.data.materials[0].name = 'HI_Cuticle'
    for clip in anim.CLIPS:
        bpy.data.actions[clip].name = 'HI_' + clip
    for pb in hi_rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    hi_rig.animation_data.action = None
    anatomy.set_lod(LODN)
    parts, bones, legs = anatomy.build()
    rig = build.make_armature(bones)
    lo = build.make_mesh(parts, rig)
    build.make_socket(rig)
    tris = sum(len(f) - 2 for p in parts for f in p.faces)
    print('LOD%d PARTS' % LODN, len(parts), 'TRIS', tris, 'BONES', len(bones))
    paths = bake_textures(hi, lo)
    texture.gltf_material(lo, paths, name='Worker_Cuticle')
    for n in lo.data.materials[0].node_tree.nodes:          # image names = file names in the glb
        if n.type == 'TEX_IMAGE':
            n.image.name = os.path.splitext(os.path.basename(n.image.filepath))[0]
    retarget(hi_rig, rig)
    for o in (hi, hi_rig):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a.name.startswith('HI_'):
            bpy.data.actions.remove(a)
    for m in list(bpy.data.materials):
        if m.name != 'Worker_Cuticle':
            bpy.data.materials.remove(m)
    for _ in range(3):
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    sc.frame_start = 0; sc.frame_end = anim.CLIPS['idle']
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'worker_lod%d.blend' % LODN), compress=True)
    export_util.export_glb(rig, lo, RAW, os.path.join(ROOT, 'worker_lod%d.glb' % LODN), optimize='optimize_lod.sh')


main()
