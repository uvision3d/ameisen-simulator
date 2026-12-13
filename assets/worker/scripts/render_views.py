"""Control renders of the worker (copied from the queen's render_views.py, worker cameras).
Extra: load=1 shows a 0.4 mm sand pellet at the empty load_socket.
Control renders.  blender -b queen.blend -P scripts/render_views.py -- [views=front,side,...] [out=dir]
[engine=WORKBENCH(default, fast checks)|EEVEE|CYCLES] [res=1600] [anim=walk frames=0,4,8] [plane=1] [prefix=]
Views: front side top bottom rear q34 q34b head headside legs
"""
import bpy, sys, os, math
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
args = dict(a.split('=', 1) for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if '=' in a)
VIEWS = args.get('views', 'front,side,top,q34,head').split(',')
OUT = args.get('out', os.path.join(ROOT, 'renders'))
ENGINE = args.get('engine', 'WORKBENCH')
RES = int(args.get('res', '1600'))
PREFIX = args.get('prefix', '')
os.makedirs(OUT, exist_ok=True)
mm = 0.001

sc = bpy.context.scene
rig = bpy.data.objects.get('Worker_Rig')
mesh = bpy.data.objects.get('Worker')


def setup():
    if ENGINE == 'WORKBENCH':
        # fast check renders (like a viewport screenshot): solid shading, texture colour, cavity + outline
        sc.render.engine = 'BLENDER_WORKBENCH'
        sh = sc.display.shading
        sh.light = 'STUDIO'
        # clay colours show the form best (the baked texture is almost black); wb=tex uses the texture
        sh.color_type = 'TEXTURE' if args.get('wb') == 'tex' else 'OBJECT'
        sh.background_type = 'VIEWPORT'
        sh.background_color = (0.62, 0.64, 0.67)
        if sc.world is None:
            sc.world = bpy.data.worlds.new('World')
        sc.world.color = (0.62, 0.64, 0.67)      # final render uses the world colour
        sh.show_cavity = True
        sh.cavity_type = 'BOTH'
        sh.cavity_ridge_factor = 1.0
        sh.cavity_valley_factor = 1.0
        sh.show_object_outline = True
        sh.show_shadows = True
        sh.shadow_intensity = 0.35
        sh.show_specular_highlight = True
        sc.display.render_aa = args.get('aa', '8')
    elif ENGINE == 'CYCLES':
        sc.render.engine = 'CYCLES'
        sc.cycles.device = 'CPU'
        sc.cycles.samples = int(args.get('samples', '48'))
        sc.cycles.use_denoising = True
    else:
        sc.render.engine = 'BLENDER_EEVEE_NEXT'
        sc.eevee.taa_render_samples = int(args.get('samples', '32'))
        try:
            sc.eevee.use_shadows = True
            sc.eevee.use_raytracing = False
        except Exception:
            pass
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    if sc.world is None:
        sc.world = bpy.data.worlds.new('World')
    w = sc.world
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.55, 0.57, 0.6, 1)
    bg.inputs[1].default_value = 0.6
    for nm, d, en, ang in (('Key', (0.45, 0.55, -0.70), 3.2, 3),
                            ('Fill', (-0.7, 0.3, -0.45), 1.0, 10),
                            ('Rim', (0.1, -0.8, -0.45), 1.8, 3)):
        if nm in bpy.data.objects:
            continue
        ld = bpy.data.lights.new(nm, 'SUN')
        ld.energy = en
        ld.angle = math.radians(ang)
        lo = bpy.data.objects.new(nm, ld)
        lo.rotation_euler = Vector(d).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(lo)
    if 'Ground' not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=0.03, location=(0, 0, -0.000005))
        g = bpy.context.active_object
        g.name = 'Ground'
        m = bpy.data.materials.new('GroundMat')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (0.42, 0.40, 0.37, 1)
        b.inputs['Roughness'].default_value = 0.9
        g.data.materials.append(m)
    if mesh:
        mesh.color = (0.62, 0.47, 0.36, 1)
    bpy.data.objects['Ground'].color = (0.88, 0.87, 0.84, 1)
    cam_d = bpy.data.cameras.new('Cam')
    cam_d.clip_start = 0.00002
    cam_d.clip_end = 1.0
    cam = bpy.data.objects.new('Cam', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def look_at(cam, loc, target, up=Vector((0, 0, 1))):
    cam.location = Vector(loc)
    d = (Vector(target) - Vector(loc)).normalized()
    # camera looks down its -Z, up is +Y
    z = -d
    x = Vector(up).cross(z)
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x)
    from mathutils import Matrix
    M = Matrix((x, y, z)).transposed()
    cam.rotation_euler = M.to_euler()


VIEWS_DEF = {
    # name: (type, ortho_scale_mm or lens, aspect (h/w), cam location mm, target mm, up)
    'front':     ('ORTHO', 4.6, 0.55, (0, -50, 0.6), (0, 0, 0.6), None),
    'rear':      ('ORTHO', 4.6, 0.55, (0, 50, 0.6), (0, 0, 0.6), None),
    'side':      ('ORTHO', 6.4, 0.40, (50, -0.45, 0.9), (0, -0.45, 0.9), None),
    'sideR':     ('ORTHO', 6.4, 0.40, (-50, -0.45, 0.9), (0, -0.45, 0.9), None),
    'top':       ('ORTHO', 5.8, 1.18, (0, -0.4, 50), (0, -0.4, 0), (0, -1, 0)),
    'bottom':    ('ORTHO', 5.8, 1.18, (0, -0.4, -50), (0, -0.4, 0), (0, -1, 0)),
    'q34':       ('PERSP', 50, 0.66, (6.2, -7.8, 5.0), (0, -0.2, 0.45), None),
    'q34b':      ('PERSP', 50, 0.66, (-6.5, 7.0, 4.2), (0, 0.0, 0.45), None),
    'q34c':      ('PERSP', 50, 0.66, (-5.5, -8.0, 1.6), (0, -0.4, 0.5), None),
    'q34d':      ('PERSP', 50, 0.66, (7.5, 5.5, 2.0), (0, -0.1, 0.5), None),
    'head':      ('PERSP', 50, 0.75, (1.3, -4.4, 2.0), (0, -1.75, 0.62), None),
    'headfront': ('ORTHO', 1.75, 0.75, (0, -50, 0.62), (0, 0, 0.62), None),
    'headtop':   ('ORTHO', 1.75, 0.95, (0, -1.75, 50), (0, -1.75, 0), (0, -1, 0)),
    'headside':  ('ORTHO', 1.75, 0.75, (50, -1.80, 0.62), (0, -1.80, 0.62), None),
    'headbottom':('ORTHO', 1.75, 0.95, (0, -1.75, -50), (0, -1.75, 0), (0, -1, 0)),
    'mand':      ('PERSP', 80, 0.75, (1.0, -3.7, 0.12), (0, -2.15, 0.30), None),
    'meso':      ('ORTHO', 2.2, 0.6, (50, -0.55, 0.75), (0, -0.55, 0.75), None),
    'mesotop':   ('ORTHO', 2.2, 0.9, (0, -0.55, 50), (0, -0.55, 0), (0, -1, 0)),
    'petiole':   ('PERSP', 60, 0.75, (2.6, 1.9, 1.8), (0, 0.22, 0.70), None),
    'gaster':    ('PERSP', 50, 0.75, (3.4, 4.3, 3.4), (0, 1.0, 0.65), None),
    'tip':       ('PERSP', 50, 0.75, (0.8, 4.2, 1.1), (0, 1.75, 0.62), None),
    'legs':      ('PERSP', 50, 0.66, (5.6, -2.8, 0.9), (0.7, -0.5, 0.3), None),
    'feet':      ('PERSP', 50, 0.66, (5.0, -3.5, 0.25), (0.9, -0.4, 0.05), None),
    'groomcam':  ('PERSP', 50, 0.75, (4.2, -4.2, 2.3), (0.55, -1.6, 0.45), None),
    'groomtop':  ('ORTHO', 2.8, 0.75, (0.45, -1.65, 50), (0.45, -1.65, 0), (0, -1, 0)),
    'digcam':    ('PERSP', 50, 0.75, (4.6, -6.4, 1.3), (0.1, -1.5, 0.3), None),
    'antcam':    ('PERSP', 50, 0.75, (3.4, -6.4, 2.6), (0.0, -2.2, 0.5), None),
}


def render_view(cam, view, fname):
    cd = cam.data
    sc.render.resolution_percentage = 100
    ground = bpy.data.objects.get('Ground')
    ground.hide_render = view in ('bottom', 'headbottom', 'mand')
    if view == 'strigil':
        sc.frame_set(sc.frame_current)
        pb = rig.pose.bones['tibia_L1']
        t = rig.matrix_world @ pb.tail
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, t + Vector((-0.20 * mm, -0.26 * mm, 0.03 * mm)), t - Vector((0, 0, 0.025 * mm)))
    else:
        typ, sz, asp, loc, tgt, up = VIEWS_DEF[view]
        cd.type = typ
        if typ == 'ORTHO':
            cd.ortho_scale = sz * mm
        else:
            cd.lens = sz; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * asp)
        look_at(cam, Vector(loc) * mm, Vector(tgt) * mm, up=Vector(up) if up else Vector((0, 0, 1)))
    sc.render.filepath = fname
    bpy.ops.render.render(write_still=True)
    print('RENDERED', fname)


cam = setup()
if args.get('load') and 'load_socket' in bpy.data.objects:
    import bmesh
    me_l = bpy.data.meshes.new('LoadMesh'); bm_l = bmesh.new()
    bmesh.ops.create_uvsphere(bm_l, u_segments=16, v_segments=10, radius=0.2 * mm)
    bmesh.ops.translate(bm_l, verts=bm_l.verts, vec=(0, -0.2 * mm, 0))   # surface touches the grip point (socket -Y = forward in Blender)
    bm_l.to_mesh(me_l); bm_l.free()
    lo_ = bpy.data.objects.new('Load', me_l); sc.collection.objects.link(lo_)
    lo_.parent = bpy.data.objects['load_socket']
    lo_.color = (0.85, 0.75, 0.45, 1)
_dis = [x for x in args.get('nomap', '').split(',') if x]
if _dis and mesh:
    _nt = mesh.active_material.node_tree
    for _l in list(_nt.links):
        _n = _l.from_node
        if _n.type == 'TEX_IMAGE' and _n.image and any(k in _n.image.name for k in _dis):
            _nt.links.remove(_l)
anim = args.get('anim')
if anim and rig:
    act = bpy.data.actions.get(anim)
    rig.animation_data_create()
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    rig.animation_data.action = act
    frames = [int(f) for f in args.get('frames', '0').split(',')]
    for f in frames:
        sc.frame_set(f)
        for v in VIEWS:
            render_view(cam, v, os.path.join(OUT, '%s%s_%s_f%03d.png' % (PREFIX, anim, v, f)))
else:
    if rig and rig.animation_data:
        rig.animation_data.action = None
        for t in rig.animation_data.nla_tracks:
            t.mute = True
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    for v in VIEWS:
        render_view(cam, v, os.path.join(OUT, '%s%s.png' % (PREFIX, v)))
