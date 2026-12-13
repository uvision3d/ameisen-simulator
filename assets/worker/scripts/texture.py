"""Worker (copied from the queen's texture.py, worker colours and scales).
Materials: a procedural cuticle shader (source) that is baked into 1024^2 PBR
textures (BaseColor, Normal, ORM), then replaced by a glTF-ready image material."""
import bpy, bmesh, os, json, math
import numpy as np

RES = 1024


def _node(nt, typ, loc, **kw):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _mix(nt, a, b, fac, loc, blend='MIX'):
    m = _node(nt, 'ShaderNodeMix', loc, data_type='RGBA', blend_type=blend)
    nt.links.new(fac, m.inputs['Factor'])
    if isinstance(a, tuple):
        m.inputs[6].default_value = a
    else:
        nt.links.new(a, m.inputs[6])
    if isinstance(b, tuple):
        m.inputs[7].default_value = b
    else:
        nt.links.new(b, m.inputs[7])
    return m.outputs[2]


def _mixf(nt, a, b, fac, loc):
    m = _node(nt, 'ShaderNodeMix', loc, data_type='FLOAT')
    nt.links.new(fac, m.inputs['Factor'])
    for idx, val in ((2, a), (3, b)):
        if isinstance(val, (int, float)):
            m.inputs[idx].default_value = val
        else:
            nt.links.new(val, m.inputs[idx])
    return m.outputs[0]


def _math(nt, op, a, b, loc, clamp=False):
    m = _node(nt, 'ShaderNodeMath', loc, operation=op, use_clamp=clamp)
    for idx, val in ((0, a), (1, b)):
        if isinstance(val, (int, float)):
            m.inputs[idx].default_value = val
        else:
            nt.links.new(val, m.inputs[idx])
    return m.outputs[0]


def procedural_material():
    mat = bpy.data.materials.get('Worker_Procedural') or bpy.data.materials.new('Worker_Procedural')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _node(nt, 'ShaderNodeOutputMaterial', (1600, 0))
    bsdf = _node(nt, 'ShaderNodeBsdfPrincipled', (1300, 0))
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    m1 = _node(nt, 'ShaderNodeVertexColor', (-1400, 300), layer_name='mask')
    m2 = _node(nt, 'ShaderNodeVertexColor', (-1400, -100), layer_name='mask2')
    s1 = _node(nt, 'ShaderNodeSeparateColor', (-1200, 300))
    s2 = _node(nt, 'ShaderNodeSeparateColor', (-1200, -100))
    nt.links.new(m1.outputs['Color'], s1.inputs[0])
    nt.links.new(m2.outputs['Color'], s2.inputs[0])
    memb, app, eye = s1.outputs[0], s1.outputs[1], s1.outputs[2]
    pub = m1.outputs['Alpha']
    oce, mand, scar = s2.outputs[0], s2.outputs[1], s2.outputs[2]
    hair = m2.outputs['Alpha']
    tc = _node(nt, 'ShaderNodeTexCoord', (-1400, 700))
    # mottling noise (~0.3 mm)
    mp = _node(nt, 'ShaderNodeMapping', (-1200, 700))
    mp.inputs['Scale'].default_value = (6000, 6000, 6000)
    nt.links.new(tc.outputs['Object'], mp.inputs[0])
    nz = _node(nt, 'ShaderNodeTexNoise', (-1000, 700))
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 4
    nt.links.new(mp.outputs[0], nz.inputs[0])
    # fine microsculpture (~25 um reticulation)
    mp2 = _node(nt, 'ShaderNodeMapping', (-1200, 1000))
    mp2.inputs['Scale'].default_value = (40000, 40000, 40000)
    nt.links.new(tc.outputs['Object'], mp2.inputs[0])
    vor_m = _node(nt, 'ShaderNodeTexVoronoi', (-1000, 1000), feature='DISTANCE_TO_EDGE')
    nt.links.new(mp2.outputs[0], vor_m.inputs[0])
    # appressed pubescence: streaks along the body axis (Y), hairs pointing backwards
    mp3 = _node(nt, 'ShaderNodeMapping', (-1200, 1300))
    mp3.inputs['Scale'].default_value = (70000, 14000, 70000)
    nt.links.new(tc.outputs['Object'], mp3.inputs[0])
    nh = _node(nt, 'ShaderNodeTexNoise', (-1000, 1300))
    nh.inputs['Scale'].default_value = 1.0
    nh.inputs['Detail'].default_value = 2
    nt.links.new(mp3.outputs[0], nh.inputs[0])
    ramp = _node(nt, 'ShaderNodeMapRange', (-800, 1300))
    ramp.inputs['From Min'].default_value = 0.45
    ramp.inputs['From Max'].default_value = 0.75
    nt.links.new(nh.outputs['Fac'], ramp.inputs['Value'])
    hairfac = _math(nt, 'MULTIPLY', ramp.outputs[0], pub, (-600, 1300))
    # compound-eye facets (~18 um ommatidia)
    mp4 = _node(nt, 'ShaderNodeMapping', (-1200, 1600))
    mp4.inputs['Scale'].default_value = (55000, 55000, 55000)
    nt.links.new(tc.outputs['Object'], mp4.inputs[0])
    vor = _node(nt, 'ShaderNodeTexVoronoi', (-1000, 1600))
    nt.links.new(mp4.outputs[0], vor.inputs[0])
    facet = _math(nt, 'SUBTRACT', 1.0, _math(nt, 'MULTIPLY', vor.outputs['Distance'], 1.6, (-800, 1650)), (-650, 1600), clamp=True)
    facet = _math(nt, 'POWER', facet, 0.5, (-500, 1600))

    # ---- base colour
    var = _node(nt, 'ShaderNodeMapRange', (-800, 700))
    var.inputs['From Min'].default_value = 0.3
    var.inputs['From Max'].default_value = 0.7
    var.inputs['To Min'].default_value = 0.8
    var.inputs['To Max'].default_value = 1.2
    nt.links.new(nz.outputs['Fac'], var.inputs['Value'])
    col = _mix(nt, (0.016, 0.0125, 0.0105, 1), (0.050, 0.034, 0.023, 1), app, (-400, 400))
    col = _mix(nt, col, (0.070, 0.042, 0.020, 1), mand, (-250, 400))
    col = _mix(nt, col, (0.006, 0.005, 0.005, 1), scar, (-100, 400))
    colv = _node(nt, 'ShaderNodeMix', (50, 400), data_type='RGBA', blend_type='MULTIPLY')
    colv.inputs['Factor'].default_value = 1.0
    nt.links.new(col, colv.inputs[6])
    vcol = _node(nt, 'ShaderNodeCombineColor', (-100, 600))
    for i in range(3):
        nt.links.new(var.outputs[0], vcol.inputs[i])
    nt.links.new(vcol.outputs[0], colv.inputs[7])
    col = colv.outputs[2]
    col = _mix(nt, col, (0.105, 0.100, 0.094, 1), _math(nt, 'MULTIPLY', hairfac, 0.55, (100, 650)), (250, 400))
    col = _mix(nt, col, (0.085, 0.066, 0.050, 1), memb, (400, 400))
    col = _mix(nt, col, (0.008, 0.008, 0.009, 1), eye, (550, 400))
    col = _mix(nt, col, (0.16, 0.11, 0.07, 1), oce, (700, 400))
    col = _mix(nt, col, (0.30, 0.22, 0.13, 1), hair, (850, 400))
    nt.links.new(col, bsdf.inputs['Base Color'])

    # ---- roughness
    r = _mixf(nt, 0.40, 0.46, app, (-400, 0))
    r = _math(nt, 'ADD', r, _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', nz.outputs['Fac'], 0.5, (-600, -50)), 0.12, (-500, -50)), (-300, 0))
    r = _mixf(nt, r, 0.62, hairfac, (-150, 0))
    r = _mixf(nt, r, 0.62, memb, (0, 0))
    r = _mixf(nt, r, 0.38, mand, (150, 0))
    r = _mixf(nt, r, 0.30, eye, (300, 0))
    r = _mixf(nt, r, 0.12, oce, (450, 0))
    r = _mixf(nt, r, 0.50, hair, (600, 0))
    nt.links.new(r, bsdf.inputs['Roughness'])

    # ---- bump height
    micro = _math(nt, 'MULTIPLY', _math(nt, 'MINIMUM', vor_m.outputs['Distance'], 0.15, (-800, -400)), 2.0, (-650, -400))
    notmem = _math(nt, 'SUBTRACT', 1.0, memb, (-650, -500))
    noteye = _math(nt, 'SUBTRACT', 1.0, eye, (-650, -600))
    h = _math(nt, 'MULTIPLY', micro, _math(nt, 'MULTIPLY', notmem, noteye, (-500, -550)), (-350, -400))
    h = _math(nt, 'ADD', h, _math(nt, 'MULTIPLY', hairfac, 0.9, (-350, -650)), (-200, -400))
    h = _math(nt, 'ADD', h, _math(nt, 'MULTIPLY', facet, _math(nt, 'MULTIPLY', eye, 1.4, (-350, -800)), (-250, -800)), (-50, -400))
    bump = _node(nt, 'ShaderNodeBump', (1000, -400))
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.0000025
    nt.links.new(h, bump.inputs['Height'])
    nt.links.new(bump.outputs[0], bsdf.inputs['Normal'])
    bsdf.inputs['IOR'].default_value = 1.5
    bsdf.inputs['Specular IOR Level'].default_value = 0.5
    return mat


def preview_material(mesh):
    mat = procedural_material()
    mesh.data.materials.clear()
    mesh.data.materials.append(mat)
    return mat


# ----------------------------------------------------------------------------- UV
UV_SCALE = {'eye': 3.2, 'ocell': 3.0, 'head': 1.6, 'mandible': 1.8, 'antenna': 1.4, 'gaster': 1.05,
            'seta': 0.25, 'leg': 1.1, 'body': 1.0}


def part_class(name, kind):
    if kind == 'seta' or name.startswith(('strigil_tooth', 'basitarsal_comb')):
        return 'seta'
    if name.startswith('eye'):
        return 'eye'
    if name.startswith('ocellus'):
        return 'ocell'
    if name.startswith('head'):
        return 'head'
    if name.startswith('mandible'):
        return 'mandible'
    if name.startswith(('scape', 'radicle', 'flagellomere')):
        return 'antenna'
    if name.startswith('gaster'):
        return 'gaster'
    if name.startswith(('coxa', 'trochanter', 'femur', 'tibia', 'basitarsus', 'tarsomere', 'tarsus', 'claw', 'strigil', 'tibial')):
        return 'leg'
    return 'body'


def unwrap(mesh, pack_margin=0.004, angle=60):
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    me = mesh.data
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bm = bmesh.from_edit_mesh(me)
    uv = bm.loops.layers.uv.active
    meta = json.loads(mesh['parts'])
    island_of = [0] * len(bm.verts)
    cls_of_part = [part_class(m['name'], m['kind']) for m in meta]
    for pi, m in enumerate(meta):
        for k in range(m['start'], m['start'] + m['count']):
            island_of[k] = pi
    for f in bm.faces:
        c = cls_of_part[island_of[f.verts[0].index]]
        k = UV_SCALE[c]
        for l in f.loops:
            l[uv].uv = l[uv].uv * k
    bmesh.update_edit_mesh(me)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=pack_margin, margin_method='FRACTION', shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')


# ----------------------------------------------------------------------------- bake
def _new_image(name, non_color, float_buf=False):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=float_buf)
    img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    return img


def bake(mesh, mat, img, typ, samples, **kw):
    sc = bpy.context.scene
    sc.cycles.samples = samples
    nt = mat.node_tree
    tn = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage')
    tn.name = 'BAKE_TARGET'
    tn.location = (1300, 500)
    tn.image = img
    for n in nt.nodes:
        n.select = False
    tn.select = True
    nt.nodes.active = tn
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.bake(type=typ, margin=6, margin_type='EXTEND', use_clear=True, **kw)


def run(mesh, root):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.use_denoising = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new('World')
    sc.world.use_nodes = True
    sc.world.light_settings.distance = 0.00012      # AO distance 0.12 mm
    # disable the armature so the bake happens in the rest pose
    for md in mesh.modifiers:
        md.show_render = False
        md.show_viewport = False
    unwrap(mesh)
    mat = preview_material(mesh)
    img_c = _new_image('worker_basecolor', False)
    img_r = _new_image('rough_tmp', True)
    img_n = _new_image('worker_normal', True)
    img_ao = _new_image('ao_tmp', True)
    bake(mesh, mat, img_c, 'DIFFUSE', 16, pass_filter={'COLOR'})
    bake(mesh, mat, img_r, 'ROUGHNESS', 16)
    bake(mesh, mat, img_n, 'NORMAL', 16, normal_space='TANGENT')
    bake(mesh, mat, img_ao, 'AO', 64)
    tex = os.path.join(root, 'textures')
    os.makedirs(tex, exist_ok=True)
    # ORM: R = AO (softened), G = roughness, B = metallic (0)
    n = RES * RES * 4
    ao = np.empty(n, np.float32); img_ao.pixels.foreach_get(ao)
    ro = np.empty(n, np.float32); img_r.pixels.foreach_get(ro)
    orm = np.zeros(n, np.float32)
    orm[0::4] = 0.45 + 0.55 * ao[0::4]
    orm[1::4] = ro[1::4]
    orm[2::4] = 0.0
    orm[3::4] = 1.0
    img_orm = _new_image('worker_orm', True)
    img_orm.pixels.foreach_set(orm)
    paths = {}
    for img, fn in ((img_c, 'worker_basecolor.jpg'), (img_n, 'worker_normal.jpg'), (img_orm, 'worker_orm.jpg')):
        p = os.path.join(tex, fn)
        img.filepath_raw = p
        img.file_format = 'JPEG' if fn.endswith('.jpg') else 'PNG'
        if fn.endswith('.jpg'):
            img.save(filepath=p, quality={'worker_basecolor.jpg': 90, 'worker_normal.jpg': 92, 'worker_orm.jpg': 85}[fn])
        else:
            img.save(filepath=p)
        paths[fn] = p
    for img in (img_r, img_ao):
        bpy.data.images.remove(img)
    for md in mesh.modifiers:
        md.show_render = True
        md.show_viewport = True
    gltf_material(mesh, paths)
    mat.use_fake_user = True


def gltf_settings_group():
    g = bpy.data.node_groups.get('glTF Material Output')
    if g:
        return g
    g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    g.interface.new_socket('Thickness', in_out='INPUT', socket_type='NodeSocketFloat')
    return g


def gltf_material(mesh, paths, name='Worker_Cuticle'):
    """glTF-ready material; paths maps the keys worker_basecolor.jpg / worker_orm.jpg /
    worker_normal.jpg to image files (any format Blender reads)"""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = _node(nt, 'ShaderNodeOutputMaterial', (900, 0))
    bsdf = _node(nt, 'ShaderNodeBsdfPrincipled', (600, 0))
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    uvn = _node(nt, 'ShaderNodeUVMap', (-700, 0), uv_map='UVMap')

    def img_node(fn, non_color, loc):
        img = bpy.data.images.load(paths[fn], check_existing=True)
        img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
        n = _node(nt, 'ShaderNodeTexImage', loc, image=img)
        nt.links.new(uvn.outputs[0], n.inputs[0])
        return n

    c = img_node('worker_basecolor.jpg', False, (-300, 300))
    nt.links.new(c.outputs['Color'], bsdf.inputs['Base Color'])
    o = img_node('worker_orm.jpg', True, (-300, 0))
    sep = _node(nt, 'ShaderNodeSeparateColor', (0, 0))
    nt.links.new(o.outputs['Color'], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
    nrm = img_node('worker_normal.jpg', True, (-300, -300))
    nm = _node(nt, 'ShaderNodeNormalMap', (200, -300))
    nt.links.new(nrm.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    grp = _node(nt, 'ShaderNodeGroup', (600, -400))
    grp.node_tree = gltf_settings_group()
    nt.links.new(sep.outputs[0], grp.inputs['Occlusion'])
    bsdf.inputs['IOR'].default_value = 1.5
    mesh.data.materials.clear()
    mesh.data.materials.append(mat)
