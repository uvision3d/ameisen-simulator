"""Animations: idle, walk (alternating tripod), groom (antenna through the strigil), lay.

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
CLIPS = {'idle': 150, 'walk': 15, 'groom': 90, 'lay': 120}
WALK = dict(stride=2.4, duty=0.55, lift=0.32)      # mm, fraction, mm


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
        from qlib import two_bone_knee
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
            c = pbs[nm + leg].constraints.new('DAMPED_TRACK')
            c.target = obj
            c.subtarget = tgt + leg
            c.head_tail = 1.0
            c.track_axis = 'TRACK_Y'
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
def antenna_idle(r, t, T, s, phase, amp=1.0):
    w = 2 * math.pi / T
    sn = 'L' if s > 0 else 'R'
    yaw = amp * (9 * math.sin(w * t + phase) + 4 * math.sin(3 * w * t + 1.3 * phase))
    pitch = amp * (6 * math.sin(2 * w * t + 0.7 + phase) - 2)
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
    m = 3 * (0.5 - 0.5 * math.cos(2 * w * t))
    r.rot('mandible_L', z=m); r.rot('mandible_R', z=-m)
    br = math.sin(2 * w * t)                   # abdominal pumping, 2 breaths per 5 s
    r.scale('gaster2', 1 + 0.012 * br, 1 + 0.02 * br, 1 + 0.015 * br)
    r.scale('gaster3', 1 - 0.004 * br, 1 + 0.01 * br, 1 - 0.004 * br)
    r.rot('gaster1', x=-1.0 * math.sin(w * t + 1.0), z=1.0 * math.sin(w * t))
    r.rot('petiole', x=-0.5 * math.sin(w * t + 1.0))
    r.loc('mesosoma', (0, 0.02 * math.sin(w * t), 0.025 * math.sin(2 * w * t)))
    r.rot('mesosoma', y=1.0 * math.sin(w * t + 0.5), x=0.6 * math.sin(w * t))
    for leg in LEG_IDS:
        r.set_foot(leg)


def foot_cycle(p, duty, stride, lift):
    """returns (dy, dz, tilt) for local phase p in [0,1): stance first."""
    if p < duty:
        q = p / duty
        return -stride / 2 + stride * q, 0.0, 0.0
    q = (p - duty) / (1 - duty)
    # Hermite: position from +S/2 to -S/2, end tangents equal to the stance velocity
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


def pose_walk(r, t):
    T = CLIPS['walk'] / FPS
    ph = t / T
    w = 2 * math.pi * ph
    for leg in LEG_IDS:
        off = 0.0 if leg in TRIPOD_A else 0.5
        p = (ph + off) % 1.0
        side = 1 if leg[0] == 'L' else -1
        st = WALK['stride']
        dy, dz, tilt = foot_cycle(p, WALK['duty'], st, WALK['lift'] * (0.9 if leg[1] == '3' else 1.0))
        # slight inward swing path for the middle legs
        dx = -0.10 * side * math.sin(math.pi * max(0, (p - WALK['duty']) / (1 - WALK['duty'])))
        r.set_foot(leg, offset_mm=(dx, dy, dz), tilt=tilt)
    # body: bob twice per cycle, yaw/roll sway with the tripods
    r.loc('mesosoma', (0.0, 0.0, 0.035 * math.cos(2 * w)))
    r.rot('mesosoma', z=1.6 * math.sin(w), y=0.9 * math.sin(w + 0.6))
    r.rot('head', z=-1.2 * math.sin(w), x=1.0 * math.cos(2 * w))
    r.rot('petiole', z=0.8 * math.sin(w - 0.6))
    r.rot('gaster1', z=1.8 * math.sin(w - 1.0), x=0.6 * math.cos(2 * w - 0.8))
    r.rot('gaster2', z=0.8 * math.sin(w - 1.4))
    for s, sn, ph0 in ((1, 'L', 0.0), (-1, 'R', math.pi)):
        r.rot('scape_' + sn, x=4 + 3 * math.sin(w + ph0), z=s * (5 * math.sin(w + ph0) - 4))
        for k in range(1, 5):
            r.rot('funiculus%d_%s' % (k, sn), x=-3 + 4 * math.sin(w + ph0 - 0.6 * k), z=s * 2 * math.sin(w + ph0 - 0.5 * k))


GROOM = dict(strokes=[(0.65, 1.30, 1.60), (1.60, 2.25, 2.45)], c_stroke=0.122, c_return=0.36, out=1.2, pole=(1.0, 0.15, 0.55))


def groom_head_antenna(r, t):
    e = env(t, 0.0, 0.55, 2.40, 3.0)
    r.rot('head', x=6 * e, y=5 * e, z=-8 * e)          # head lowered, left side down, turned slightly away
    # left antenna swung outward-back and down so the foreleg can reach it beside the head
    r.rot('scape_L', x=-15 * e, z=40 * e)
    r.rot('funiculus1_L', z=80 * e)                     # funiculus bent down/back beside the foreleg
    for k in range(2, 5):
        r.rot('funiculus%d_L' % k, x=-3 * e)
    T = CLIPS['groom'] / FPS
    antenna_idle(r, t, T, -1, 1.0, amp=0.6)
    r.rot('mandible_L', z=4 * e); r.rot('mandible_R', z=-4 * e)
    r.rot('mesosoma', y=2.0 * e, x=-1.0 * e)
    r.loc('mesosoma', (-0.04 * e, 0.05 * e, 0.03 * e))
    r.rot('gaster1', x=1.0 * e, z=-1.0 * e)
    for leg in LEG_IDS:
        if leg != 'L1':
            r.set_foot(leg)


def funiculus_point(r, s):
    """point on the left funiculus, s=0 at the pedicel base, 1 at the tip (armature space)"""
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
    up = Vector((0, 0, 1))
    B = r.obj.pose.bones['coxa_L1'].head
    want = Vector((0.25, -0.9, 0.15))             # tarsus across the antenna, pointing forward
    v = (want - d * want.dot(d)).normalized()
    A = P.copy()
    for _ in range(3):
        u = (A - B).normalized()                   # approx. tibia direction at the apex
        bis = (v - u).normalized()
        A = P - bis * (c * S)
    # keep the tarsus off the ground
    Lt = (r.legs['L1']['T'] - r.legs['L1']['A']).length
    if A.z + v.z * Lt < 0.06 * S:
        v.z = (0.06 * S - A.z) / Lt
        v.normalize()
    return A, v


def pose_groom(r, t):
    groom_head_antenna(r, t)
    r.update()
    g = r.legs['L1']
    rest_A, rest_v = g['A'], (g['A2'] - g['A']).normalized()
    st = GROOM['strokes']
    if t < st[0][0] or t >= st[-1][2]:
        # lift to / lower from the antenna base
        k = smoother(t / st[0][0]) if t < st[0][0] else 1 - smoother((t - st[-1][2]) / (CLIPS['groom'] / FPS - st[-1][2]))
        A1, v1 = strigil_target(r, 0.06, GROOM['c_return'])
        ctrl = (rest_A + A1) / 2 + Vector((GROOM['out'], 0.0, 0.3)) * S   # swing out sideways, clear of the head
        A = (1 - k) ** 2 * rest_A + 2 * (1 - k) * k * ctrl + k * k * A1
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
        if a <= t < b:                      # stroke: pull the funiculus through the strigil, base -> tip
            q = smooth((t - a) / (b - a))
            s_param = 0.06 + 0.84 * q
            # engage / disengage at the ends of the stroke
            cc = GROOM['c_return'] + (GROOM['c_stroke'] + 0.07 * s_param - GROOM['c_return']) * env((t - a) / (b - a), 0.0, 0.15, 0.85, 1.0)
            A, v = strigil_target(r, s_param, cc)
            r.fk_leg('L1', A, v, GROOM['pole'])
            return
        if b <= t < c:                      # move back to the base, clear of the antenna
            q = smooth((t - b) / (c - b))
            s_param = 0.90 - 0.84 * q
            A, v = strigil_target(r, s_param, GROOM['c_return'] + 0.25 * math.sin(math.pi * q))
            r.fk_leg('L1', A, v, GROOM['pole'])
            return


def pose_lay(r, t):
    e = env(t, 0.0, 1.2, 2.7, 4.0)
    hold = env(t, 1.2, 1.5, 2.4, 2.7)
    pulse = hold * (0.5 - 0.5 * math.cos(2 * math.pi * (t - 1.2) / 0.6))
    r.loc('mesosoma', (0, -0.05 * e, 0.16 * e))
    r.rot('mesosoma', x=3.0 * e)                 # front up a little
    r.rot('petiole', x=-3 * e)
    r.rot('gaster1', x=-6 * e)
    r.rot('gaster2', x=-5 * e - 1.5 * pulse)
    r.rot('gaster3', x=-9 * e - 3 * pulse)
    r.scale('gaster3', 1 - 0.01 * pulse, 1 + 0.03 * pulse, 1 - 0.01 * pulse)
    r.rot('head', x=-4 * e)
    T = CLIPS['lay'] / FPS
    antenna_idle(r, t, T, 1, 0.0, amp=0.5)
    antenna_idle(r, t, T, -1, 2.0, amp=0.5)
    for leg in LEG_IDS:
        r.set_foot(leg)


POSERS = {'idle': pose_idle, 'walk': pose_walk, 'groom': pose_groom, 'lay': pose_lay}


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


def write_actions(obj, baked):
    obj.animation_data_create()
    obj.animation_data.action = None
    for name, frames in baked.items():
        act = bpy.data.actions.get(name)
        if act:
            bpy.data.actions.remove(act)
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        obj.animation_data.action = act
        bones = list(frames[0].keys())
        for nm in bones:
            pb = obj.pose.bones[nm]
            locs = [fr[nm][0] for fr in frames]
            rots = [fr[nm][1] for fr in frames]
            scs = [fr[nm][2] for fr in frames]
            # quaternion continuity
            for i in range(1, len(rots)):
                if rots[i].dot(rots[i - 1]) < 0:
                    rots[i] = -rots[i]
            moving_l = max(l.length for l in locs) > 1e-9
            moving_r = max(1.0 - abs(q.w) for q in rots) > 1e-9
            moving_s = max((s - Vector((1, 1, 1))).length for s in scs) > 1e-6
            for f in range(len(frames)):
                if moving_l:
                    pb.location = locs[f]
                    pb.keyframe_insert('location', frame=f, group=nm)
                if moving_r:
                    pb.rotation_quaternion = rots[f]
                    pb.keyframe_insert('rotation_quaternion', frame=f, group=nm)
                if moving_s:
                    pb.scale = scs[f]
                    pb.keyframe_insert('scale', frame=f, group=nm)
        act.frame_range = (0, len(frames) - 1)
        act.use_frame_range = True
        try:
            for fc in act.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        except Exception:
            pass
        # store in an NLA track so the exporter sees every clip
        obj.animation_data.action = None
        tr = obj.animation_data.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 0, act)
        tr.mute = True
    obj.animation_data.action = None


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
