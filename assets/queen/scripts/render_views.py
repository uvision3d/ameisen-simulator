"""Control renders.  blender -b queen.blend -P scripts/render_views.py -- [views=front,side,...] [out=dir]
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
rig = bpy.data.objects.get('Queen_Rig')
mesh = bpy.data.objects.get('Queen')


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
        bpy.ops.mesh.primitive_plane_add(size=0.06, location=(0, 0, -0.00001))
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
    cam_d.clip_start = 0.00005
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


def render_view(cam, view, fname):
    cd = cam.data
    sc.render.resolution_percentage = 100
    ground = bpy.data.objects.get('Ground')
    ground.hide_render = view in ('bottom',)
    c = Vector((0, -0.2 * mm, 1.2 * mm))
    if view == 'front':
        cd.type = 'ORTHO'; cd.ortho_scale = 10.5 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.5)
        look_at(cam, (0, -0.05, 1.3 * mm), (0, 0, 1.3 * mm))
    elif view == 'rear':
        cd.type = 'ORTHO'; cd.ortho_scale = 10.5 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.5)
        look_at(cam, (0, 0.05, 1.3 * mm), (0, 0, 1.3 * mm))
    elif view == 'side':
        cd.type = 'ORTHO'; cd.ortho_scale = 13.0 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.42)
        look_at(cam, (0.05, -1.0 * mm, 1.9 * mm), (0, -1.0 * mm, 1.9 * mm))
    elif view == 'top':
        cd.type = 'ORTHO'; cd.ortho_scale = 12.5 * mm
        sc.render.resolution_x, sc.render.resolution_y = int(RES * 0.85), RES
        look_at(cam, (0, -0.8 * mm, 0.05), (0, -0.8 * mm, 0), up=Vector((0, -1, 0)))
    elif view == 'bottom':
        cd.type = 'ORTHO'; cd.ortho_scale = 11.5 * mm
        sc.render.resolution_x, sc.render.resolution_y = int(RES * 0.85), RES
        look_at(cam, (0, -0.3 * mm, -0.05), (0, -0.3 * mm, 0), up=Vector((0, -1, 0)))
    elif view == 'q34':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.66)
        look_at(cam, (13 * mm, -17 * mm, 11 * mm), (0, -0.3 * mm, 1.0 * mm))
    elif view == 'q34b':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.66)
        look_at(cam, (-14 * mm, 15 * mm, 9 * mm), (0, 0.2 * mm, 1.0 * mm))
    elif view == 'head':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (2.6 * mm, -8.0 * mm, 3.8 * mm), (0, -3.4 * mm, 1.45 * mm))
    elif view == 'headfront':
        cd.type = 'ORTHO'; cd.ortho_scale = 3.6 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (0, -0.05, 1.5 * mm), (0, 0, 1.5 * mm))
    elif view == 'headtop':
        cd.type = 'ORTHO'; cd.ortho_scale = 3.4 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.9)
        look_at(cam, (0, -3.2 * mm, 0.05), (0, -3.2 * mm, 0), up=Vector((0, -1, 0)))
    elif view == 'headside':
        cd.type = 'ORTHO'; cd.ortho_scale = 3.4 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (0.05, -3.3 * mm, 1.5 * mm), (0, -3.3 * mm, 1.5 * mm))
    elif view == 'gaster':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (7.5 * mm, 9.5 * mm, 7.5 * mm), (0, 2.6 * mm, 1.3 * mm))
    elif view == 'legs':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.66)
        look_at(cam, (12 * mm, -6 * mm, 2.0 * mm), (1.5 * mm, -1.0 * mm, 0.6 * mm))
    elif view == 'groomcam':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (9.0 * mm, -9.0 * mm, 5.0 * mm), (1.2 * mm, -3.4 * mm, 1.0 * mm))
    elif view == 'groomtop':
        cd.type = 'ORTHO'; cd.ortho_scale = 6.0 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (1.0 * mm, -3.5 * mm, 0.05), (1.0 * mm, -3.5 * mm, 0), up=Vector((0, -1, 0)))
    elif view == 'groomside':
        cd.type = 'ORTHO'; cd.ortho_scale = 6.0 * mm
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (0.05, -3.5 * mm, 1.2 * mm), (0, -3.5 * mm, 1.2 * mm))
    elif view == 'strigil':
        # fore tibia apex (tibia_L1 tail) seen from in front / inside / below
        sc.frame_set(sc.frame_current)
        pb = rig.pose.bones['tibia_L1']
        t = rig.matrix_world @ pb.tail
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, t + Vector((-0.42 * mm, -0.55 * mm, 0.05 * mm)), t - Vector((0, 0, 0.05 * mm)))
    elif view == 'tip':
        cd.type = 'PERSP'; cd.lens = 50; cd.sensor_width = 36
        sc.render.resolution_x, sc.render.resolution_y = RES, int(RES * 0.75)
        look_at(cam, (1.8 * mm, 8.5 * mm, 2.4 * mm), (0, 4.4 * mm, 1.3 * mm))
    sc.render.filepath = fname
    bpy.ops.render.render(write_still=True)
    print('RENDERED', fname)


cam = setup()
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
