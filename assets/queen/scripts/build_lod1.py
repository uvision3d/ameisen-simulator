"""LOD1 game asset (~4k triangles, 37 bones) built from the same anatomy, textures baked
from the high-poly model, animations retargeted from the high-poly rig.
  blender -b queen.blend --factory-startup -P scripts/build_lod1.py
Writes queen_lod1.blend, textures/queen_lod1_*.webp and queen_lod1.glb (meshopt + quantization).
"""
import bpy, sys, os, json, math, subprocess
import numpy as np
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build            # (reloads qlib + anatomy on import)
import qlib, anatomy, texture, anim

BAKE_RES = 1024         # baked at 1024, filled and downsampled to OUT_RES
OUT_RES = 512
UV_ANGLE = float(os.environ.get('LOD1_UV_ANGLE', '78'))
TEX = os.path.join(ROOT, 'textures')
RAW = os.path.join(os.environ.get('QUEEN_TMP', __import__('tempfile').gettempdir()), 'queen_lod1_raw.glb')

# LOD1 bone -> (first, last) high-poly bone of the chain it replaces
def chain(name):
    special = {'gaster2': ('gaster2', 'gaster3')}
    for sn in ('L', 'R'):
        special['funiculus1_' + sn] = ('funiculus1_' + sn, 'funiculus2_' + sn)
        special['funiculus2_' + sn] = ('funiculus3_' + sn, 'funiculus4_' + sn)
    for leg in ('L1', 'R1', 'L2', 'R2', 'L3', 'R3'):
        special['tarsus_' + leg] = ('tarsus1_' + leg, 'tarsus2_' + leg)
    return special.get(name, (name, name))


# ----------------------------------------------------------------------------- texture helpers
def fill_outside(img, mask, grow=8):
    """edge-extend the islands by `grow` texels, then push-pull fill the rest (mip-safe)"""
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
    """fill texels outside the islands with the average of the nearby islands"""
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
    return a.reshape(BAKE_RES, BAKE_RES, 4)[::-1]     # top row first (PIL order)


def down2(a):
    """2x2 box downsample (BAKE_RES -> OUT_RES)"""
    h, w = a.shape[:2]
    return a.reshape(h // 2, 2, w // 2, 2, -1).mean(axis=(1, 3))


def save_webp(arr01, path, quality):
    """arr01: OUT_RES x OUT_RES x 3, top row first, already display-encoded; saved via Blender"""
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
    texture.unwrap(lo, pack_margin=0.006, angle=UV_ANGLE)
    # target material on the LOD mesh
    tmat = bpy.data.materials.new('LOD_BakeTarget'); tmat.use_nodes = True
    lo.data.materials.clear(); lo.data.materials.append(tmat)
    tn = tmat.node_tree.nodes.new('ShaderNodeTexImage')
    # emission material on the high-poly mesh (transfers its baked maps 1:1)
    hmat = hi.data.materials[0]
    himg = {}
    for n in hmat.node_tree.nodes:
        if n.type == 'TEX_IMAGE':
            for k in ('basecolor', 'orm', 'normal'):
                if 'queen_' + k in n.image.name:      # ('orm' alone would also match 'normal')
                    himg[k] = n.image
    emat = bpy.data.materials.new('HI_Emit'); emat.use_nodes = True
    ent = emat.node_tree; ent.nodes.clear()
    eo = ent.nodes.new('ShaderNodeOutputMaterial')
    em = ent.nodes.new('ShaderNodeEmission')
    ei = ent.nodes.new('ShaderNodeTexImage')
    ent.links.new(ei.outputs['Color'], em.inputs['Color'])
    ent.links.new(em.outputs[0], eo.inputs[0])

    def run(kind, typ, **kw):
        img = bake_image('lod1_' + kind)
        tn.image = img
        for n in tmat.node_tree.nodes:
            n.select = False
        tn.select = True; tmat.node_tree.nodes.active = tn
        bpy.ops.object.select_all(action='DESELECT')
        hi.select_set(True); lo.select_set(True)
        bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=0.00008,
                            max_ray_distance=0.0003, margin=0, use_clear=True, **kw)
        a = img_array(img)
        print('BAKED', kind, 'coverage %.3f' % (a[..., 3] > 0.5).mean())
        return a

    # coverage mask of the LOD1 UV islands: white emission baked from the LOD mesh alone
    # (selected-to-active bakes write alpha everywhere, so they cannot give the mask)
    tnt = tmat.node_tree
    wem = tnt.nodes.new('ShaderNodeEmission'); wem.inputs['Color'].default_value = (1, 1, 1, 1)
    tout = [n for n in tnt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    keep = [l.from_socket for l in tout.inputs[0].links]
    tnt.links.new(wem.outputs[0], tout.inputs[0])
    mimg = bake_image('lod1_mask')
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
    paths = {}
    base_rgb = fill_outside(base[..., :3], mask)
    paths['queen_basecolor.jpg'] = save_webp(lin2srgb(down2(base_rgb)), os.path.join(TEX, 'queen_lod1_basecolor.webp'), 90)
    orm_rgb = fill_outside(orm[..., :3], mask)
    orm_rgb[..., 2] = 0.0
    paths['queen_orm.jpg'] = save_webp(down2(orm_rgb), os.path.join(TEX, 'queen_lod1_orm.webp'), 90)
    n = fill_outside(nrm[..., :3], mask) * 2 - 1
    # downsample in vector space, renormalise
    nv = n.reshape(OUT_RES, 2, OUT_RES, 2, 3).mean(axis=(1, 3))
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    nv[..., 2] = np.abs(nv[..., 2])
    paths['queen_normal.jpg'] = save_webp(nv * 0.5 + 0.5, os.path.join(TEX, 'queen_lod1_normal.webp'), 92)
    for k in ('basecolor', 'orm', 'normal'):
        bpy.data.images.remove(bpy.data.images['lod1_' + k])
    bpy.data.materials.remove(tmat); bpy.data.materials.remove(emat)
    for o in (hi, lo):
        for md in o.modifiers:
            md.show_render = md.show_viewport = True
    return paths


# ----------------------------------------------------------------------------- animation transfer
def retarget(hi_rig, lo_rig):
    sc = bpy.context.scene
    assert hi_rig.matrix_world == Matrix.Identity(4) and lo_rig.matrix_world == Matrix.Identity(4)
    hb = hi_rig.data.bones
    lbones = list(lo_rig.data.bones)
    baked, stats = {}, {}
    for clip, n in anim.CLIPS.items():
        hi_rig.animation_data.action = bpy.data.actions['HI_' + clip]
        frames = []
        worst_tail = 0.0
        for f in range(n + 1):
            sc.frame_set(f)
            P = {}
            for b in lbones:
                h1, hn = chain(b.name)
                Ph1 = hi_rig.pose.bones[h1].matrix
                P0 = Ph1 @ hb[h1].matrix_local.inverted() @ b.matrix_local
                if hn != h1:
                    head = P0.translation.copy()
                    tail0 = P0 @ Vector((0, b.length, 0))
                    target = hi_rig.pose.bones[hn].tail.copy()
                    q = (tail0 - head).rotation_difference(target - head)
                    P0 = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ P0
                    worst_tail = max(worst_tail, ((P0 @ Vector((0, b.length, 0))) - target).length)
                P[b.name] = P0
            fr = {}
            for b in lbones:
                if b.parent:
                    L = (b.parent.matrix_local.inverted() @ b.matrix_local).inverted() @ (P[b.parent.name].inverted() @ P[b.name])
                else:
                    L = b.matrix_local.inverted() @ P[b.name]
                loc, rot, scl = L.decompose()
                if loc.length < 2e-7:              # < 0.2 um: numerical noise
                    loc = Vector((0, 0, 0))
                if (scl - Vector((1, 1, 1))).length < 2e-5:
                    scl = Vector((1, 1, 1))
                fr[b.name] = (loc, rot, scl)
            frames.append(fr)
        baked[clip] = frames
        stats[clip] = dict(frames=n, seconds=n / anim.FPS, chain_tail_error_mm=round(worst_tail * 1000, 4))
        print('RETARGET', clip, n, 'frames, chain tail error %.4f mm' % (worst_tail * 1000))
    hi_rig.animation_data.action = None
    for pb in lo_rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    anim.write_actions(lo_rig, baked)
    lo_rig['clips'] = json.dumps(stats)


# ----------------------------------------------------------------------------- main
def main():
    sc = bpy.context.scene
    hi_rig = bpy.data.objects['Queen_Rig']; hi = bpy.data.objects['Queen']
    hi_rig.name = 'HI_Rig'; hi.name = 'HI_Mesh'
    hi_rig.data.name = 'HI_Armature'; hi.data.name = 'HI_MeshData'
    hi.data.materials[0].name = 'HI_Cuticle'
    for clip in anim.CLIPS:
        bpy.data.actions[clip].name = 'HI_' + clip
    for pb in hi_rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    hi_rig.animation_data.action = None
    anatomy.set_lod1()
    parts, bones, legs = anatomy.build()
    rig = build.make_armature(bones)
    lo = build.make_mesh(parts, rig)
    tris = sum(len(f) - 2 for p in parts for f in p.faces)
    print('LOD1 PARTS', len(parts), 'TRIS', tris, 'BONES', len(bones))
    paths = bake_textures(hi, lo)
    texture.gltf_material(lo, paths, name='Queen_Cuticle')
    retarget(hi_rig, rig)
    # drop the high-poly data, keep only the LOD1 asset in the file
    for o in (hi, hi_rig):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a.name.startswith('HI_'):
            bpy.data.actions.remove(a)
    for m in list(bpy.data.materials):
        if m.name != 'Queen_Cuticle':
            bpy.data.materials.remove(m)
    for _ in range(3):
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    for img in bpy.data.images:
        print('IMAGE', img.name, img.filepath)
    sc.frame_start = 0; sc.frame_end = anim.CLIPS['idle']
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'queen_lod1.blend'), compress=True)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True); lo.select_set(True)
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
    subprocess.run(['bash', os.path.join(HERE, 'optimize_lod1.sh'), RAW, os.path.join(ROOT, 'queen_lod1.glb')], check=True)


main()
