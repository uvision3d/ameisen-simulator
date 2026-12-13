"""Worker animations (machinery copied from the queen's anim.py): idle, walk (alternating tripod),
dig, carry, groom (antenna through the strigil), antennate (antennal contact).

Legs are driven by temporary IK control bones (feet planted on the ground),
everything else by FK curves. Every frame is evaluated and the resulting
local bone transforms of the deform bones are baked into one Action per clip
(seamless loops: last frame == first frame). Control bones and constraints are
removed afterwards, so the exported rig is pure FK.
"""
import bpy, math, json
from mathutils import Vector, Matrix, Quaternion, Euler

FPS = 30
S = 0.001
LEG_IDS = ['L1', 'L2', 'L3', 'R1', 'R2', 'R3']
TRIPOD_A = ('L1', 'R2', 'L3')
CLIPS = {'idle': 120, 'walk': 12, 'dig': 60, 'carry': 12, 'groom': 90, 'antennate': 90}
WALK = dict(stride=1.4, duty=0.55, lift=0.15)      # mm, fraction, mm  -> 1.4 mm / 0.4 s = 3.5 mm/s at timeScale 1
# centre of each leg's step path relative to the rest pose (mm, +y = backwards): the forelegs step
# a little behind, the hind legs a little in front of their rest position (keeps every foot in reach
# of the rigid coxa+femur unit of the LOD1/LOD2 skeleton)
STEP_CENTRE = {'1': 0.30, '2': 0.0, '3': -0.25}


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def smoother(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def env(t, a, b, c, d):
    """0 before a, ramps to 1 at b, holds, ramps to 0 from c to d"""
    return smoother((t - a) / (b - a)) * (1 - smoother((t - c) / (d - c)))


class Rig:
    def __init__(self, obj, legs):
        self.obj = obj
        self.legs = {k: {kk: Vector(vv) * S for kk, vv in g.items() if kk != 'td'} for k, g in legs.items()}
        self.rest = {b.name: b.matrix_local.copy() for b in obj.data.bones}
        self.deform = [b.name for b in obj.data.bones if b.use_deform]

    # rotation given in ARMATURE axes (x = left, y = back, z = up), applied in the bone's rest frame
    def rot(self, bone, x=0.0, y=0.0, z=0.0, order='XYZ'):
        R = self.rest[bone].to_3x3()
        q = Euler((math.radians(x), math.radians(y), math.radians(z)), order).to_quaternion()
        local = (R.inverted() @ q.to_matrix() @ R).to_quaternion()
        pb = self.obj.pose.bones[bone]
        pb.rotation_quaternion = local

    def loc(self, bone, v_mm):
        """translation in armature axes (mm)"""
        R = self.rest[bone].to_3x3()
        self.obj.pose.bones[bone].location = R.inverted() @ (Vector(v_mm) * S)

    def scale(self, bone, sx=1, sy=1, sz=1):
        self.obj.pose.bones[bone].scale = (sx, sy, sz)

    def reset(self):
        for leg in LEG_IDS:
            for c in self.obj.pose.bones['tibia_' + leg].constraints:
                if c.type == 'IK':
                    c.mute = False
        for pb in self.obj.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)

    def set_foot(self, leg, offset_mm=(0, 0, 0), tilt=0.0, ankle=None, direction=None):
        """place the IK foot control: ankle position (armature space) and tarsus direction."""
        g = self.legs[leg]
        A = g['A'] + Vector(offset_mm) * S if ankle is None else ankle
        d_rest = (g['A2'] - g['A']).normalized()
        if direction is None:
            d = d_rest
            if tilt:
                ax = d.cross(Vector((0, 0, 1))).normalized()
                d = Matrix.Rotation(math.radians(tilt), 3, ax) @ d
        else:
            d = direction.normalized()
        pb = self.obj.pose.bones['IK_' + leg]
        rest = self.rest['IK_' + leg]
        q = d_rest.rotation_difference(d)
        M = Matrix.Translation(A) @ q.to_matrix().to_4x4() @ rest.to_3x3().to_4x4()
        pb.matrix = M

    def fk_leg(self, leg, ankle, direction, pole):
        """analytic 2-bone leg (femur, tibia) with an explicit knee direction; the IK
        constraint of this leg is muted, the tarsi still follow the foot control."""
        from wlib import two_bone_knee
        pbs = self.obj.pose.bones
        for c in pbs['tibia_' + leg].constraints:
            if c.type == 'IK':
                c.mute = True
        self.set_foot(leg, ankle=ankle, direction=direction)
        self.update()
        fem, tib = pbs['femur_' + leg], pbs['tibia_' + leg]
        C = fem.head.copy()
        K = two_bone_knee(C, ankle, fem.length, tib.length, Vector(pole))
        for pb, a, b in ((fem, C, K), (tib, None, ankle)):
            M0 = pb.matrix.copy()
            h = M0.translation.copy() if a is None else a
            q = M0.col[1].xyz.normalized().rotation_difference((b - h).normalized())
            pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ M0.to_3x3().to_4x4()
            self.update()

    def update(self):
        bpy.context.view_layer.update()

    def sample(self):
        out = {}
        for nm in self.deform:
            pb = self.obj.pose.bones[nm]
            M = self.obj.convert_space(pose_bone=pb, matrix=pb.matrix, from_space='POSE', to_space='LOCAL')
            l, r, s = M.decompose()
            out[nm] = (l.copy(), r.copy(), s.copy())
        return out

    def bone_point(self, bone, t):
        pb = self.obj.pose.bones[bone]
        return pb.head.lerp(pb.tail, t)


# ----------------------------------------------------------------------------- setup
def add_controls(obj, legs):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = obj.data.edit_bones
    for leg in LEG_IDS:
        g = legs[leg]
        a = eb.new('IK_' + leg)
        a.head = Vector(g['A']) * S
        a.tail = Vector(g['A2']) * S
        a.use_deform = False
        a.align_roll(Vector((0, 0, 1)))
        b = eb.new('IKT_' + leg)
        b.head = Vector(g['A2']) * S
        b.tail = Vector(g['T']) * S
        b.use_deform = False
        b.parent = a
        b.align_roll(Vector((0, 0, 1)))
    bpy.ops.object.mode_set(mode='POSE')
    for leg in LEG_IDS:
        pbs = obj.pose.bones
        for nm in ('IK_' + leg, 'IKT_' + leg):
            pbs[nm].rotation_mode = 'QUATERNION'
        ik = pbs['tibia_' + leg].constraints.new('IK')
        ik.target = obj
        ik.subtarget = 'IK_' + leg
        ik.chain_count = 3
        ik.use_tail = True
        ik.use_stretch = False
        ik.iterations = 500
        pbs['coxa_' + leg].ik_stiffness_x = 0.6
        pbs['coxa_' + leg].ik_stiffness_y = 0.9
        pbs['coxa_' + leg].ik_stiffness_z = 0.6
        for nm in ('coxa_', 'femur_', 'tibia_'):
            pbs[nm + leg].lock_ik_y = True
        for nm, tgt in (('tarsus1_', 'IK_'), ('tarsus2_', 'IKT_')):
            # TRACK_TO with the control's Z as up axis: the tarsus does not roll with the tibia
            # (a rolling tarsus swings the claws into the ground)
            c = pbs[nm + leg].constraints.new('TRACK_TO')
            c.target = obj
            c.subtarget = tgt + leg
            c.head_tail = 1.0
            c.track_axis = 'TRACK_Y'
            c.up_axis = 'UP_Z'
            c.use_target_z = True
    bpy.ops.object.mode_set(mode='OBJECT')


def remove_controls(obj):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='POSE')
    for pb in obj.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    bpy.ops.object.mode_set(mode='EDIT')
    for nm in [b.name for b in obj.data.edit_bones if b.name.startswith(('IK_', 'IKT_'))]:
        obj.data.edit_bones.remove(obj.data.edit_bones[nm])
    bpy.ops.object.mode_set(mode='OBJECT')


# ----------------------------------------------------------------------------- clips
def antenna_idle(r, t, T, s, phase, amp=1.0, base_x=0.0, base_z=0.0):
    w = 2 * math.pi / T
    sn = 'L' if s > 0 else 'R'
    yaw = amp * (9 * math.sin(w * t + phase) + 4 * math.sin(3 * w * t + 1.3 * phase)) + base_z
    pitch = amp * (5 * math.sin(2 * w * t + 0.7 + phase) - 5) + base_x
    r.rot('scape_' + sn, x=pitch, z=yaw * s)
    for k in range(1, 5):
        tap = 5 * math.sin(2 * w * t - 0.7 * k + phase) + 2.5 * math.sin(4 * w * t + phase - 0.5 * k) - 1.5
        r.rot('funiculus%d_%s' % (k, sn), x=amp * tap * (0.5 + 0.1 * k))


def pose_idle(r, t):
    T = CLIPS['idle'] / FPS
    w = 2 * math.pi / T
    antenna_idle(r, t, T, 1, 0.0)
    antenna_idle(r, t, T, -1, 2.1)
    r.rot('head', x=-2.5 * math.sin(w * t + 0.4), z=3 * math.sin(w * t))
    m = 4 * (0.5 - 0.5 * math.cos(2 * w * t))
    r.rot('mandible_L', z=m); r.rot('mandible_R', z=-m)
    br = math.sin(2 * w * t)                   # abdominal pumping, 2 breaths per 4 s
    r.scale('gaster2', 1 + 0.008 * br, 1 + 0.012 * br, 1 + 0.010 * br)
    r.scale('gaster3', 1 - 0.003 * br, 1 + 0.006 * br, 1 - 0.003 * br)
    r.rot('gaster1', x=-1.0 * math.sin(w * t + 1.0), z=1.2 * math.sin(w * t))
    r.rot('petiole', x=-0.5 * math.sin(w * t + 1.0))
    r.loc('mesosoma', (0, 0.01 * math.sin(w * t), 0.012 * math.sin(2 * w * t)))
    r.rot('mesosoma', y=1.0 * math.sin(w * t + 0.5), x=0.6 * math.sin(w * t))
    for leg in LEG_IDS:
        r.set_foot(leg)


def foot_cycle(p, duty, stride, lift):
    """returns (dy, dz, tilt) for local phase p in [0,1): stance first."""
    if p < duty:
        q = p / duty
        return -stride / 2 + stride * q, 0.0, 0.0
    q = (p - duty) / (1 - duty)
    y0, y1 = stride / 2, -stride / 2
    m = stride / duty * (1 - duty)
    h00 = 2 * q ** 3 - 3 * q ** 2 + 1
    h10 = q ** 3 - 2 * q ** 2 + q
    h01 = -2 * q ** 3 + 3 * q ** 2
    h11 = q ** 3 - q ** 2
    y = h00 * y0 + h10 * m + h01 * y1 + h11 * m
    z = lift * math.sin(math.pi * q) ** 1.2
    tilt = 18 * math.sin(math.pi * q)
    return y, z, tilt


def gait(r, t, T):
    """alternating tripod L1-R2-L3 / R1-L2-R3, feet planted during stance (on the spot)"""
    ph = t / T
    for leg in LEG_IDS:
        off = 0.0 if leg in TRIPOD_A else 0.5
        p = (ph + off) % 1.0
        side = 1 if leg[0] == 'L' else -1
        dy, dz, tilt = foot_cycle(p, WALK['duty'], WALK['stride'], WALK['lift'] * (0.9 if leg[1] == '3' else 1.0))
        dx = -0.05 * side * math.sin(math.pi * max(0, (p - WALK['duty']) / (1 - WALK['duty'])))
        r.set_foot(leg, offset_mm=(dx, dy + STEP_CENTRE[leg[1]], dz), tilt=tilt)
    return 2 * math.pi * ph


def body_sway(r, w, carry=False):
    r.loc('mesosoma', (0.0, 0.0, 0.015 * math.cos(2 * w) + (0.02 if carry else 0.0)))
    r.rot('mesosoma', z=1.6 * math.sin(w), y=0.9 * math.sin(w + 0.6), x=(-2.0 if carry else 0.0))
    r.rot('petiole', z=0.8 * math.sin(w - 0.6))
    r.rot('gaster1', z=1.8 * math.sin(w - 1.0), x=0.6 * math.cos(2 * w - 0.8) + (2.0 if carry else 0.0))
    r.rot('gaster2', z=0.8 * math.sin(w - 1.4))


def pose_walk(r, t):
    w = gait(r, t, CLIPS['walk'] / FPS)
    body_sway(r, w)
    r.rot('head', z=-1.2 * math.sin(w), x=1.0 * math.cos(2 * w))
    for s, sn, ph0 in ((1, 'L', 0.0), (-1, 'R', math.pi)):
        r.rot('scape_' + sn, x=-1 + 3 * math.sin(w + ph0), z=s * (5 * math.sin(w + ph0) - 4))
        for k in range(1, 5):
            r.rot('funiculus%d_%s' % (k, sn), x=-3 + 4 * math.sin(w + ph0 - 0.6 * k), z=s * 2 * math.sin(w + ph0 - 0.5 * k))


CARRY = dict(head=-16.0, grip=9.0)


def pose_carry(r, t):
    """walking with the head raised and a load held between the mandible tips (load_socket)"""
    w = gait(r, t, CLIPS['carry'] / FPS)
    body_sway(r, w, carry=True)
    r.rot('head', x=CARRY['head'] + 0.8 * math.cos(2 * w), z=-0.8 * math.sin(w))
    g = CARRY['grip']
    r.rot('mandible_L', z=g); r.rot('mandible_R', z=-g)
    for s, sn, ph0 in ((1, 'L', 0.0), (-1, 'R', math.pi)):
        # antennae held higher and further out, clear of the load
        r.rot('scape_' + sn, x=-6 + 3 * math.sin(w + ph0), z=s * (10 + 4 * math.sin(w + ph0)))
        for k in range(1, 5):
            r.rot('funiculus%d_%s' % (k, sn), x=-4 + 3 * math.sin(w + ph0 - 0.6 * k))


DIG = dict(bites=2, strokes=4, stroke=0.75, lift=0.20, head=-1.0, nod=6.0, gape=28.0)


def bump(x, c, wdt):
    """smooth periodic bump on [0,1): 1 at c, 0 beyond +-wdt"""
    d = (x - c + 0.5) % 1.0 - 0.5
    return smoother(1 - abs(d) / wdt) if abs(d) < wdt else 0.0


def pose_dig(r, t):
    """digging: head down, mandibles open and bite into the substrate (2 bites per loop),
    the forelegs alternately rake the loosened sand backwards under the body (4 strokes each)."""
    T = CLIPS['dig'] / FPS
    ph = t / T
    r.rot('mesosoma', x=2.5 + 0.5 * math.sin(2 * math.pi * 2 * ph))
    r.loc('mesosoma', (0, -0.02, -0.015))
    pb = (ph * DIG['bites']) % 1.0
    down = bump(pb, 0.45, 0.40)                 # head pushes down/forward ...
    gape = bump(pb, 0.33, 0.25)                 # ... with open mandibles, closes (bite) at 0.5
    r.rot('head', x=DIG['head'] + DIG['nod'] * down, z=2.0 * math.sin(2 * math.pi * ph))
    m = DIG['gape'] * gape
    r.rot('mandible_L', z=m); r.rot('mandible_R', z=-m)
    r.rot('petiole', x=-2.0); r.rot('gaster1', x=-4.0 + 1.0 * math.sin(2 * math.pi * 2 * ph))
    for s, sn, ph0 in ((1, 'L', 0.0), (-1, 'R', 1.7)):
        # antennae raised and spread out of the way of the forelegs, tapping the ground ahead
        r.rot('scape_' + sn, x=-24 + 4 * math.sin(2 * math.pi * 2 * ph + ph0), z=s * (18 + 3 * math.sin(2 * math.pi * ph + ph0)))
        for k in range(1, 5):
            r.rot('funiculus%d_%s' % (k, sn), x=-6 + 4 * math.sin(2 * math.pi * 4 * ph - 0.6 * k + ph0))
    for leg in LEG_IDS:
        if leg[1] != '1':
            r.set_foot(leg)
            continue
        side = 1 if leg[0] == 'L' else -1
        p = (ph * DIG['strokes'] + (0.0 if side > 0 else 0.5)) % 1.0
        dy, dz, tilt = foot_cycle(p, 0.5, DIG['stroke'], DIG['lift'])
        # forefoot reaches under the head and rakes backwards along the ground
        r.set_foot(leg, offset_mm=(-0.06 * side, dy + 0.12, dz), tilt=tilt * 1.5)


GROOM = dict(strokes=[(0.65, 1.30, 1.60), (1.60, 2.25, 2.45)], c_stroke=0.070, c_return=0.17, out=0.72,
             pole=(1.0, 0.15, 0.55), off=0.042, ret=0.12, clear=0.03,
             head_x=6.0, head_z=-8.0, scape_x=-15.0, scape_z=50.0, meso_x=-1.0, funi_z=80.0, s0=0.12, s_end=0.75)


def groom_head_antenna(r, t):
    e = env(t, 0.0, 0.55, 2.40, 3.0)
    r.rot('head', x=GROOM['head_x'] * e, y=5 * e, z=GROOM['head_z'] * e)
    r.rot('scape_L', x=GROOM['scape_x'] * e, z=GROOM['scape_z'] * e)
    r.rot('funiculus1_L', z=GROOM['funi_z'] * env(t, 0.30, 0.65, 2.40, 3.0))  # curl late: keeps the tip out of the approaching leg
    for k in range(2, 5):
        r.rot('funiculus%d_L' % k, x=-3 * e)
    T = CLIPS['groom'] / FPS
    antenna_idle(r, t, T, -1, 1.0, amp=0.6, base_x=-GROOM['head_x'] * e)
    r.rot('mandible_L', z=4 * e); r.rot('mandible_R', z=-4 * e)
    r.rot('mesosoma', y=2.0 * e, x=GROOM['meso_x'] * e)
    r.loc('mesosoma', (-0.02 * e, 0.02 * e, 0.015 * e))
    r.rot('gaster1', x=1.0 * e, z=-1.0 * e)
    for leg in LEG_IDS:
        if leg != 'L1':
            r.set_foot(leg)


def funiculus_point(r, s):
    segs = ['funiculus1_L', 'funiculus2_L', 'funiculus3_L', 'funiculus4_L']
    lens = [r.obj.pose.bones[b].length for b in segs]
    d = s * sum(lens)
    for b, L in zip(segs, lens):
        if d <= L or b == segs[-1]:
            pb = r.obj.pose.bones[b]
            return pb.head.lerp(pb.tail, min(d / L, 1.0)), (pb.tail - pb.head).normalized()
        d -= L


def strigil_target(r, s, c):
    """ankle position and tarsus direction so that the funiculus lies in the notch between
    tibial spur and basitarsus (c = distance of the antenna axis from the ankle, mm)"""
    P, d = funiculus_point(r, s)
    B = r.obj.pose.bones['coxa_L1'].head
    want = Vector((0.25, -0.9, 0.15))
    v = (want - d * want.dot(d)).normalized()
    A = P.copy()
    for _ in range(3):
        u = (A - B).normalized()
        bis = (v - u).normalized()
        A = P - bis * (c * S)
    Lt = (r.legs['L1']['T'] - r.legs['L1']['A']).length
    if A.z + v.z * Lt < GROOM['clear'] * S:
        v.z = (GROOM['clear'] * S - A.z) / Lt
        v.normalize()
    return A, v


def pose_groom(r, t):
    groom_head_antenna(r, t)
    r.update()
    g = r.legs['L1']
    rest_A, rest_v = g['A'], (g['A2'] - g['A']).normalized()
    st = GROOM['strokes']
    if t < st[0][0] or t >= st[-1][2]:
        k = smoother(t / st[0][0]) if t < st[0][0] else 1 - smoother((t - st[-1][2]) / (CLIPS['groom'] / FPS - st[-1][2]))
        A1, v1 = strigil_target(r, GROOM['s0'], GROOM['c_return'])
        ctrl = (rest_A + A1) / 2 + Vector((GROOM['out'], 0.0, 0.10)) * S
        A = (1 - k) ** 2 * rest_A + 2 * (1 - k) * k * ctrl + k * k * A1
        # keep the ankle within reach of a rigid coxa+femur unit (LOD1/2 skeleton)
        bb = r.obj.data.bones
        reach = ((bb['tibia_L1'].head_local - bb['coxa_L1'].head_local).length + bb['tibia_L1'].length) * 0.997
        Bc = r.obj.pose.bones['coxa_L1'].head
        if (A - Bc).length > reach:
            A = Bc + (A - Bc).normalized() * reach
        if k < 1e-4:
            r.set_foot('L1')
        else:
            C0, K0, A0 = g['C'], g['K'], g['A']
            ax = (A0 - C0).normalized()
            rest_pole = (K0 - C0) - ax * (K0 - C0).dot(ax)
            pole = rest_pole.normalized().lerp(Vector(GROOM['pole']).normalized(), smoother(k * 1.5))
            r.fk_leg('L1', A, rest_v.slerp(v1, k), pole)
        return
    for (a, b, c) in st:
        if a <= t < b:
            q = smooth((t - a) / (b - a))
            s_param = GROOM['s0'] + (GROOM['s_end'] - GROOM['s0']) * q
            cc = GROOM['c_return'] + (GROOM['c_stroke'] + GROOM['off'] * s_param - GROOM['c_return']) * env((t - a) / (b - a), 0.0, 0.15, 0.85, 1.0)
            A, v = strigil_target(r, s_param, cc)
            r.fk_leg('L1', A, v, GROOM['pole'])
            return
        if b <= t < c:
            q = smooth((t - b) / (c - b))
            s_param = GROOM['s_end'] - (GROOM['s_end'] - GROOM['s0']) * q
            A, v = strigil_target(r, s_param, GROOM['c_return'] + GROOM['ret'] * math.sin(math.pi * q))
            r.fk_leg('L1', A, v, GROOM['pole'])
            return


ANTENNATE = dict(freq=3.0)


def pose_antennate(r, t):
    """antennal contact with a nestmate in front: both antennae reach forward and drum
    alternately (about 6 strokes per second), the head turns slightly, the body leans in."""
    T = CLIPS['antennate'] / FPS
    w = 2 * math.pi / T
    e = 1.0                                         # held forward for the whole loop (blend in/out in the app)
    r.rot('head', x=-7 * e + 1.5 * math.sin(2 * w * t), z=5 * math.sin(w * t))
    r.loc('mesosoma', (0, -0.04 * e, 0.012 * e))
    r.rot('mesosoma', x=-1.5 * e)
    r.rot('mandible_L', z=3 * e); r.rot('mandible_R', z=-3 * e)
    f = ANTENNATE['freq'] * T                       # integer number of drum strokes per loop
    for s, sn, ph0 in ((1, 'L', 0.0), (-1, 'R', math.pi)):
        drum = math.sin(2 * math.pi * f * t / T + ph0)
        sweep = math.sin(w * t + 0.8 * ph0)
        r.rot('scape_' + sn, x=-12 * e + 7 * e * drum, z=s * (-10 * e + 6 * e * sweep))
        r.rot('funiculus1_' + sn, x=-8 * e + 8 * e * math.sin(2 * math.pi * f * t / T + ph0 - 0.8))
        for k in range(2, 5):
            r.rot('funiculus%d_%s' % (k, sn), x=(-3 * e + 4 * e * math.sin(2 * math.pi * f * t / T + ph0 - 0.8 * k)))
    r.rot('gaster1', x=-1.0 * math.sin(w * t), z=0.8 * math.sin(w * t))
    for leg in LEG_IDS:
        r.set_foot(leg)


POSERS = {'idle': pose_idle, 'walk': pose_walk, 'dig': pose_dig, 'carry': pose_carry,
          'groom': pose_groom, 'antennate': pose_antennate}


def bake_clip(r, name):
    n = CLIPS[name]
    frames = []
    for f in range(n + 1):
        t = (f % n) / FPS          # last frame == first frame -> seamless loop
        r.reset()
        POSERS[name](r, t)
        r.update()
        frames.append(r.sample())
    return frames


def ik_error(r, name, frames_check=None):
    """distance tibia tail -> IK target (mm) as a quality check of the leg solver"""
    worst = 0.0
    for leg in LEG_IDS:
        tib = r.obj.pose.bones['tibia_' + leg]
        tgt = r.obj.pose.bones['IK_' + leg]
        worst = max(worst, (tib.tail - tgt.head).length / S)
    return worst


def reduce_keys(vals, rot, tol):
    """indices of the keys to keep: greedy longest spans such that EVERY dropped frame is reproduced
    within tol by interpolating the two kept neighbours (rot: angle in rad, checked against slerp
    (three.js) and normalised lerp (Blender); else: distance in m). Unlike a neighbour-only test the
    error cannot accumulate along long runs of dropped keys."""
    n = len(vals)
    keep = [0]
    a = 0
    while a < n - 1:
        b = a + 1
        while b + 1 < n:
            c = b + 1
            ok = True
            for i in range(a + 1, c):
                t = (i - a) / (c - a)
                if rot:
                    qa, qc, qi = vals[a], vals[c], vals[i]
                    e1 = qi.rotation_difference(qa.slerp(qc, t)).angle
                    ql = Quaternion([qa[k] * (1 - t) + qc[k] * t for k in range(4)]).normalized()
                    e2 = qi.rotation_difference(ql).angle
                    err = max(e1 if e1 <= math.pi else 2 * math.pi - e1, e2 if e2 <= math.pi else 2 * math.pi - e2)
                else:
                    err = (vals[i] - vals[a].lerp(vals[c], t)).length
                if err > tol:
                    ok = False
                    break
            if not ok:
                break
            b = c
        keep.append(b)
        a = b
    return keep


def write_actions(obj, baked, reduce=None):
    """one Action per clip. Every clip keys rotation / location / scale of every deform bone that is
    rotated / translated / scaled in ANY clip, so a clip is self-contained: no bone keeps a value left
    over from another clip (Blender playback, three.js mixer). Channels that are constant within a
    clip get only two keys (first and last frame). reduce=(rot_tol_rad, loc_tol_m): drop keys that
    interpolation reproduces within these tolerances (LOD1/2 export size)."""
    obj.animation_data_create()
    obj.animation_data.action = None
    any_scale, any_loc, any_rot = set(), set(), set()
    for frames in baked.values():
        for nm in frames[0]:
            if max((fr[nm][2] - Vector((1, 1, 1))).length for fr in frames) > 1e-6:
                any_scale.add(nm)
            if max(fr[nm][0].length for fr in frames) > 1e-9:
                any_loc.add(nm)
            if max(1.0 - abs(fr[nm][1].w) for fr in frames) > 1e-12:
                any_rot.add(nm)
    for name, frames in baked.items():
        act = bpy.data.actions.get(name)
        if act:
            bpy.data.actions.remove(act)
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        obj.animation_data.action = act
        last = len(frames) - 1
        for nm in frames[0].keys():
            pb = obj.pose.bones[nm]
            locs = [fr[nm][0] for fr in frames]
            rots = [fr[nm][1] for fr in frames]
            scs = [fr[nm][2] for fr in frames]
            for i in range(1, len(rots)):
                if rots[i].dot(rots[i - 1]) < 0:
                    rots[i] = -rots[i]
            chans = []
            if nm in any_loc:          # a bone that is never translated (rotated) in any clip needs no
                chans.append(('location', locs, max((l - locs[0]).length for l in locs) > 1e-10))
            if nm in any_rot:          # such channel: it stays at its rest value in every clip
                chans.append(('rotation_quaternion', rots, max(1.0 - abs(q.dot(rots[0])) for q in rots) > 1e-12))
            if nm in any_scale:
                chans.append(('scale', scs, max((v - scs[0]).length for v in scs) > 1e-9))
            for path, vals, moving in chans:
                if not moving:
                    keys = (0, last)
                elif reduce and path != 'scale':
                    keys = reduce_keys(vals, path == 'rotation_quaternion', reduce[0] if path == 'rotation_quaternion' else reduce[1])
                else:
                    keys = range(len(frames))
                for f in keys:
                    setattr(pb, path, vals[f])
                    pb.keyframe_insert(path, frame=f, group=nm)
        act.frame_range = (0, last)
        act.use_frame_range = True
        try:
            for fc in act.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        except Exception:
            pass
        obj.animation_data.action = None
        tr = obj.animation_data.nla_tracks.new()
        tr.name = name
        tr.strips.new(name, 0, act)
        tr.mute = True
    obj.animation_data.action = None
    for pb in obj.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)


def run(obj, mesh, legs):
    sc = bpy.context.scene
    sc.render.fps = FPS
    add_controls(obj, legs)
    r = Rig(obj, legs)
    baked = {}
    stats = {}
    for name in CLIPS:
        frames = []
        worst = 0.0
        n = CLIPS[name]
        for f in range(n + 1):
            t = (f % n) / FPS
            r.reset()
            POSERS[name](r, t)
            r.update()
            worst = max(worst, ik_error(r, name))
            frames.append(r.sample())
        baked[name] = frames
        stats[name] = dict(frames=n, seconds=n / FPS, ik_error_mm=round(worst, 4))
        print('CLIP', name, n, 'frames', 'max IK error %.4f mm' % worst)
    r.reset()
    remove_controls(obj)
    for pb in obj.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    write_actions(obj, baked)
    obj['clips'] = json.dumps(stats)
    sc.frame_start = 0
    sc.frame_end = CLIPS['idle']
    return stats
