"""Anatomy of a dealate, mated Lasius niger queen (Formicinae), in millimetres.

Blender axes: -Y = anterior (head), +X = the animal's LEFT, +Z = dorsal/up,
ground plane z = 0. Origin = ground point below the hind part of the mesosoma.

build() returns (parts, bones):
  parts: list of qlib.Part (closed mesh islands with bone binding + masks)
  bones: ordered list of dicts {name, head, tail, parent, up}
Mask channels (vertex colour attributes, used only for texture baking):
  mask  R = pale intersegmental membrane, G = appendage tint (legs/antennae),
        B = compound eye, A = pubescence strength
  mask2 R = ocellus, G = mandible, B = wing scar, A = seta (bristle)
"""
import math, random
from mathutils import Vector, Matrix, Quaternion
from mathutils.geometry import tessellate_polygon
from qlib import (Part, torus, grid_solid, uspace, segment, ellipsoid, seta, frame_from_axis,
                  two_bone_knee, Surface, se, smoothstep, interp, catmull, lerp, TAU)

RNG = random.Random(7)

# ----------------------------------------------------------------------------- key dimensions
NECK = Vector((0.0, -2.42, 1.50))       # head pivot (occipital foramen)
HEAD_PITCH = math.radians(12.0)          # prognathous head, mouth slightly down
M_HEAD = Matrix.Translation(NECK) @ Matrix.Rotation(HEAD_PITCH, 4, 'X')
R_HEAD = M_HEAD.to_3x3()

GASTER_Y0, GASTER_L = 0.86, 3.74        # gaster from y 0.86 to 4.60 mm
GASTER_BOUNDS = [0.272, 0.512, 0.712, 0.862]   # tergite boundaries (fraction of length)

APP = (0, 1, 0, 0.35)    # appendage mask
BODY = (0, 0, 0, 0.25)

# legs: B coxa base, cdir coxa direction, lengths, A ankle (tibia apex), tdir tarsus direction (xy)
LEGS = {
    1: dict(B=(0.30, -2.05, 1.00), cdir=(0.25, -0.60, -0.76), Lc=0.62, Ltr=0.24, Lf=1.45, Lt=1.32,
            Lb=0.62, Lr=0.92, A=(1.86, -3.30, 0.30), tdir=(0.72, -0.69), pole=(0.55, -0.25, 1.0), rc=1.12),
    2: dict(B=(0.40, -0.74, 0.88), cdir=(0.50, 0.10, -0.86), Lc=0.50, Ltr=0.22, Lf=1.50, Lt=1.38,
            Lb=0.70, Lr=0.96, A=(2.55, -1.02, 0.30), tdir=(0.97, -0.24), pole=(0.8, 0.0, 0.8), rc=1.0),
    3: dict(B=(0.42, 0.06, 0.92), cdir=(0.40, 0.40, -0.82), Lc=0.55, Ltr=0.25, Lf=1.75, Lt=1.70,
            Lb=0.85, Lr=1.10, A=(2.30, 1.90, 0.30), tdir=(0.52, 0.85), pole=(0.8, 0.2, 0.8), rc=1.0),
}
TARSO_FRAC = [0.25, 0.19, 0.16, 0.40]    # tarsomeres 2..5 as fraction of Lr

FUNI_LEN = [0.30, 0.17, 0.17, 0.17, 0.18, 0.18, 0.19, 0.19, 0.20, 0.21, 0.33]   # 11 flagellomeres
SCAPE_LEN = 1.52
FUNI_GROUPS = [(0, 3), (3, 6), (6, 9), (9, 11)]    # bones funiculus1..4

# LOD1 (game asset, ~4k triangles): set by build_lod1.py via set_lod1().  Same anatomy and
# proportions, lower grid resolutions (qlib 'lod' arguments), no setae / ocelli / carinae /
# spurs / claws / wing scars, flagellomeres merged into one tube per funiculus bone,
# tarsus as one tube, gaster without band relief, bones: funiculus1-2, one tarsus, gaster1-2.
LOD1 = False


def set_lod1():
    global LOD1, FUNI_GROUPS
    import qlib
    LOD1 = True
    qlib.LOD_ON = True
    FUNI_GROUPS = [(0, 6), (6, 11)]


def side_name(s):
    return 'L' if s > 0 else 'R'


def mirror(v, s):
    return Vector((v[0] * s, v[1], v[2]))


# ----------------------------------------------------------------------------- head
def head_capsule():
    def f(u, v):
        th = math.pi * u
        ay = se(-math.cos(th), 2.5)
        rs = se(math.sin(th), 2.5)
        cx = rs * se(math.cos(v), 2.3)
        cz = rs * se(math.sin(v), 2.3)
        W = 0.93 * (0.86 + 0.14 * smoothstep(-1.0, 0.1, ay))
        x = cx * W
        H = 0.57 if cz > 0 else 0.50
        z = cz * H + 0.06
        y = -0.85 + ay * 0.83
        back = smoothstep(0.35, 1.0, ay)
        y -= 0.26 * back * math.exp(-(x / 0.56) ** 2) * (0.5 + 0.5 * smoothstep(-0.4, 0.6, cz))
        # clypeus: convex trapezoidal plate on the face, anterior margin overhanging the mandibles
        front = smoothstep(-0.45, -0.95, ay)
        wx = 0.40 - 0.10 * smoothstep(-0.35, 0.2, z)
        plate = (1 - smoothstep(wx - 0.10, wx, abs(x))) * smoothstep(-0.42, -0.30, z) * (1 - smoothstep(0.10, 0.24, z))
        y -= 0.07 * front * plate
        y -= 0.04 * front * math.exp(-((x / 0.3) ** 2 + ((z + 0.1) / 0.2) ** 2))
        return Vector((x, y, z))

    us = uspace(30, ends=0.25)
    verts, faces, params = grid_solid(f, us, 44, lod=(18, 12))
    p = Part('head_capsule', verts, faces, bone='head', kind='head').set_mask(BODY)
    return p


def build_head(parts):
    cap = head_capsule()
    surf = Surface(cap)
    local = []          # parts built in head-local frame
    local.append(cap)
    info = {}
    for s in (1, -1):
        sn = side_name(s)
        # compound eye: lateral, slightly in front of the middle, dorsolateral
        loc, nor = surf.hit((s * 2.0, -0.86, 0.14), (-s, 0, 0))
        c = loc - nor * 0.085
        y_ax = Vector((0, -1, 0)); x_ax = nor
        z_ax = x_ax.cross(y_ax).normalized() * (1 if s > 0 else -1)
        y_ax = z_ax.cross(x_ax).normalized() * (1 if s > 0 else -1)
        R = Matrix((x_ax, y_ax, z_ax)).transposed()
        eye = ellipsoid('eye_' + sn, c, (0.155, 0.255, 0.195), 'head', M=R.to_4x4(), nu=12, nv=16,
                        mask=(0, 0, 1, 0), lod=(8, 6))
        local.append(eye)
        # antennal socket (torulus) on the frons, behind the clypeus
        loc, nor = surf.hit((s * 0.31, -1.22, 2.0), (0, 0, -1))
        info['socket_' + sn] = (loc.copy(), nor.copy())
        info['mand_' + sn] = Vector((s * 0.46, -1.36, -0.25))
        if LOD1:
            continue
        # torulus: raised rim around the antennal socket
        local.append(torus('torulus_' + sn, loc - nor * 0.012, nor, 0.085, 0.022, 'head'))
        # frontal carina: short ridge medial of the socket
        loc2, nor2 = surf.hit((s * 0.17, -1.20, 2.0), (0, 0, -1))
        tang = Vector((0, -1, 0)); tang = (tang - nor2 * tang.dot(nor2)).normalized()
        xa = tang.cross(nor2).normalized()
        R = Matrix((xa, -tang, nor2)).transposed().to_4x4()
        local.append(ellipsoid('frontal_carina_' + sn, loc2 - nor2 * 0.012, (0.05, 0.20, 0.028), 'head',
                               M=R, nu=8, nv=8, mask=BODY))
        # mandible articulation, antero-ventral corner
        info['mand_' + sn] = Vector((s * 0.46, -1.36, -0.25))
    # ocelli: median in front, two lateral behind, on the vertex
    for name, (x, y) in () if LOD1 else (('ocellus_M', (0.0, -0.64)), ('ocellus_L', (0.15, -0.47)), ('ocellus_R', (-0.15, -0.47))):
        loc, nor = surf.hit((x, y, 2.0), (0, 0, -1))
        R = frame_from_axis(Vector((0, 0, 0)), nor, Vector((0, -1, 0))).to_3x3()
        oc = ellipsoid(name, loc - nor * 0.012, (0.045, 0.035, 0.045), 'head', M=R.to_4x4(), nu=6, nv=8,
                       mask=(0, 0, 0, 0))
        oc.set_mask2((1, 0, 0, 0))
        local.append(oc)
    # setae on head: clypeal margin (long, forward-down) and dorsum
    hs = []
    for x in (-0.22, -0.08, 0.08, 0.22):
        loc, nor = surf.hit((x, -3.0, -0.05), (0, 1, 0))
        d = (nor + Vector((0, -0.3, -0.6))).normalized()
        hs.append(seta('seta_clyp', loc, d, 0.17, 0.008, 'head'))
    for (x, y) in ((-0.3, -0.95), (0.3, -0.95), (-0.12, -0.30), (0.12, -0.30), (-0.45, -0.45), (0.45, -0.45)):
        loc, nor = surf.hit((x, y, 2.0), (0, 0, -1))
        d = (nor + Vector((0, 0.5, 0))).normalized()
        hs.append(seta('seta_head', loc, d, 0.11, 0.007, 'head'))
    if not LOD1:
        local += hs
    for s in (1, -1):
        local.append(mandible(s, info['mand_' + side_name(s)]))
    for p in local:
        p.transform(M_HEAD)
    parts.extend(local)
    return info, cap


def mandible(s, art):
    """Triangular formicine mandible with 8 teeth on the masticatory margin (head-local)."""
    O = Vector((0.47, -1.36))
    Bb = Vector((0.25, -1.58))
    Ap = Vector((0.035, -2.03))
    ctrl = Vector((0.56, -1.88))
    outline = []
    n_ext = 4 if LOD1 else 9
    for i in range(n_ext):
        t = i / n_ext
        p = (1 - t) ** 2 * O + 2 * (1 - t) * t * ctrl + t * t * Ap
        outline.append(p)
    # masticatory margin from apex to basal angle with teeth
    mdir = (Bb - Ap)
    mlen = mdir.length
    mdir.normalize()
    nrm = Vector((mdir.y, -mdir.x))
    if nrm.x > 0:
        nrm = -nrm          # point towards the midline
    nteeth = 3 if LOD1 else 8
    for k in range(nteeth):
        t0 = k / nteeth * 0.94
        h = 0.075 if k == 0 else 0.052 * (1 - 0.07 * k)
        base = Ap + mdir * (t0 * mlen)
        tip = base + nrm * (h if k > 0 else 0.0) - mdir * 0.012 * (k > 0)
        if k == 0:
            outline.append(Ap.copy())
        else:
            outline.append(tip)
        notch = Ap + mdir * ((t0 + 0.5 / nteeth * 0.94) * mlen) - nrm * 0.005
        outline.append(notch)
    outline.append(Bb.copy())
    # basal margin back to O (a couple of points)
    for i in (1, 2):
        outline.append(Bb.lerp(O, i / 3))

    def thick(p):
        return 0.034 + 0.065 * math.exp(-(p - O).length / 0.25)

    def zc(p):
        d = (p - O).length
        return -0.25 - 0.10 * d * d - 0.03 * d

    tris = tessellate_polygon([[Vector((p.x, p.y, 0)) for p in outline]])
    n = len(outline)
    verts = []
    for p in outline:
        verts.append(Vector((p.x, p.y, zc(p) + thick(p) * 0.55)))
    for p in outline:
        verts.append(Vector((p.x, p.y, zc(p) - thick(p) * 0.45)))
    faces = []
    for (a, b, c) in tris:
        faces.append((a, b, c))
        faces.append((c + n, b + n, a + n))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    # fix possibly inconsistent tri orientation of tessellation: orient top faces upward
    fixed = []
    for f in faces:
        if len(f) == 3 and all(i < n for i in f):
            a, b, c = (verts[i] for i in f)
            if (b - a).cross(c - a).z < 0:
                f = (f[0], f[2], f[1])
        elif len(f) == 3:
            a, b, c = (verts[i] for i in f)
            if (b - a).cross(c - a).z > 0:
                f = (f[0], f[2], f[1])
        fixed.append(f)
    # side quads orientation depends on outline winding: test polygon area sign
    area = sum(outline[i].x * outline[(i + 1) % n].y - outline[(i + 1) % n].x * outline[i].y for i in range(n))
    if area < 0:   # CW seen from top -> side quads (i, i+n, j+n, j) point inward; flip
        fixed = [f if len(f) == 3 else tuple(reversed(f)) for f in fixed]
    if s < 0:
        verts = [Vector((-v.x, v.y, v.z)) for v in verts]
    name = 'mandible_' + side_name(s)
    p = Part(name, verts, fixed, bone=name, kind='mandible').set_mask((0, 0.5, 0, 0.1))
    p.set_mask2((0, 1, 0, 0))
    return p


# ----------------------------------------------------------------------------- antennae
def build_antenna(s, socket, parts, bones):
    sn = side_name(s)
    loc, nor = socket                     # head-local
    S0 = loc - nor * 0.025
    sdir = Vector((0.52 * s, -0.80, 0.20)).normalized()
    E = S0 + sdir * SCAPE_LEN
    # funiculus direction: forward-outward and down, slightly curving
    d0 = Vector((0.22 * s, -0.90, -0.34)).normalized()
    d1 = Vector((0.30 * s, -0.76, -0.56)).normalized()
    pts = [E.copy()]
    for k, L in enumerate(FUNI_LEN):
        t = k / (len(FUNI_LEN) - 1)
        d = d0.slerp(d1, t)
        pts.append(pts[-1] + d * L)
    local = []
    # radicle (basal bulb in the socket)
    if not LOD1:
      local.append(ellipsoid('radicle_' + sn, S0 + sdir * 0.03, (0.07, 0.085, 0.07), 'scape_' + sn,
                           M=frame_from_axis(Vector(), sdir).to_4x4(), nu=6, nv=8, mask=APP))
    # scape: thin neck, thickening distally, slight curve
    sc = segment('scape_' + sn, S0 + sdir * 0.06, E, lambda t: interp([(0, 0.02), (0.06, 0.042), (0.5, 0.05), (0.9, 0.064), (1.0, 0.03)], t),
                 'scape_' + sn, nv=8, nu=12, ext0=0.10 if LOD1 else 0.0, ext1=0.05,
                 bend=lambda t: (0.0, 0.05 * math.sin(math.pi * t)), mask=APP, lod=(6, 6))
    local.append(sc)
    # flagellomeres
    if LOD1:      # one tube per funiculus bone
        profs = [[(0, 0.02), (0.05, 0.045), (0.5, 0.055), (0.95, 0.064), (1, 0.03)],
                 [(0, 0.03), (0.05, 0.056), (0.6, 0.064), (0.9, 0.058), (1.0, 0.012)]]
        for g, (a, b) in enumerate(FUNI_GROUPS):
            local.append(segment('flagellomere_g%d_%s' % (g + 1, sn), pts[a], pts[b],
                                 lambda t, prof=profs[g]: interp(prof, t), 'funiculus%d_%s' % (g + 1, sn),
                                 nv=6, nu=8, ext0=0.03, ext1=0.0, mask=APP, lod=(6, 7)))
    for k in (range(0) if LOD1 else range(len(FUNI_LEN))):
        r = 0.050 + 0.026 * (k / 10.0)
        if k == 0:
            prof = [(0, 0.02), (0.15, 0.034), (0.7, 0.056), (0.92, 0.054), (1.0, 0.02)]
        elif k == len(FUNI_LEN) - 1:
            prof = [(0, 0.02), (0.12, r * 0.85), (0.5, r), (0.85, r * 0.75), (1.0, 0.01)]
        else:
            prof = [(0, 0.02), (0.12, r * 0.78), (0.6, r), (0.9, r * 0.95), (1.0, 0.02)]
        bi = [g for g, (a, b) in enumerate(FUNI_GROUPS) if a <= k < b][0]
        bone = 'funiculus%d_%s' % (bi + 1, sn)
        ext1 = 0.0 if k == len(FUNI_LEN) - 1 else 0.03
        seg = segment('flagellomere%d_%s' % (k + 1, sn), pts[k], pts[k + 1],
                      lambda t, prof=prof: interp(prof, t), bone, nv=6, nu=6, ext0=0.03, ext1=ext1, mask=APP)
        local.append(seg)
    # erect setae on scape (L. niger: scapes with standing hairs)
    for t in (() if LOD1 else (0.3, 0.5, 0.7, 0.88)):
        p = S0.lerp(E, t)
        side = sdir.cross(Vector((0, 0, 1))).normalized()
        d = (Vector((0, 0, 1)) * 0.8 + sdir * 0.5 + side * (0.4 if t in (0.5, 0.88) else -0.4)).normalized()
        local.append(seta('seta_scape', p + d * 0.045, d, 0.09, 0.006, 'scape_' + sn, sink=0.03))
    for p in local:
        p.transform(M_HEAD)
    parts.extend(local)
    W = lambda v: M_HEAD @ v
    bones.append(dict(name='scape_' + sn, head=W(S0), tail=W(E), parent='head', up=R_HEAD @ Vector((0, 0, 1))))
    prev = 'scape_' + sn
    for g, (a, b) in enumerate(FUNI_GROUPS):
        nm = 'funiculus%d_%s' % (g + 1, sn)
        bones.append(dict(name=nm, head=W(pts[a]), tail=W(pts[b]), parent=prev, up=R_HEAD @ Vector((0, 0, 1))))
        prev = nm
    return [W(p) for p in pts]


# ----------------------------------------------------------------------------- mesosoma
MESO_Y0, MESO_Y1 = -2.56, 0.60
ZTOP = [(-2.56, 1.50), (-2.42, 1.82), (-2.22, 2.03), (-2.00, 2.16), (-1.80, 2.30), (-1.55, 2.45),
        (-1.25, 2.53), (-0.95, 2.53), (-0.68, 2.47), (-0.52, 2.40), (-0.44, 2.37), (-0.34, 2.38),
        (-0.18, 2.35), (-0.05, 2.28), (0.03, 2.20), (0.09, 2.18), (0.16, 2.16),
        (0.28, 2.05), (0.42, 1.80), (0.53, 1.52), (0.60, 1.36)]
ZBOT = [(-2.56, 1.30), (-2.40, 1.06), (-2.15, 0.88), (-1.8, 0.80), (-1.2, 0.76), (-0.5, 0.76),
        (0.0, 0.82), (0.3, 0.92), (0.5, 1.05), (0.60, 1.18)]
HW = [(-2.56, 0.40), (-2.36, 0.52), (-2.10, 0.67), (-1.80, 0.79), (-1.40, 0.86), (-1.00, 0.85),
      (-0.60, 0.80), (-0.20, 0.70), (0.10, 0.62), (0.35, 0.52), (0.60, 0.36)]


def meso_section(y):
    return catmull(ZTOP, y), catmull(ZBOT, y), catmull(HW, y)


def build_mesosoma(parts):
    def cap(u):
        e = 0.07
        if u < e:
            return math.sqrt(max(0.0, 1 - (1 - u / e) ** 2))
        if u > 1 - e:
            return math.sqrt(max(0.0, 1 - (1 - (1 - u) / e) ** 2))
        return 1.0

    def f(u, v):
        y = MESO_Y0 + u * (MESO_Y1 - MESO_Y0)
        zt, zb, hw = meso_section(y)
        zm = zb + 0.45 * (zt - zb)
        c = cap(u)
        cv, sv = math.cos(v), math.sin(v)
        x = hw * c * se(cv, 2.4)
        if sv >= 0:
            z = zm + (zt - zm) * c * se(sv, 2.6)
        else:
            z = zm + (zm - zb) * c * se(sv, 2.2)
        return Vector((x, y, z))

    us = uspace(40, ends=0.15)
    verts, faces, params = grid_solid(f, us, 34, lod=(16, 16))
    meso = Part('mesosoma', verts, faces, bone='mesosoma', kind='mesosoma').set_mask(BODY)
    parts.append(meso)
    surf = Surface(meso)
    # neck (cervical sclerites) around the head pivot
    parts.append(ellipsoid('neck', NECK + Vector((0, 0.02, -0.02)), (0.30, 0.26, 0.27), 'mesosoma', nu=8, nv=12, mask=BODY, lod=(8, 4)))
    # wing scars: broken forewing and hindwing bases (mated queen tore off her wings)
    for s in (() if LOD1 else (1, -1)):
        for (y, z, size, nm) in ((-0.98, 2.14, 1.0, 'forewing'), (-0.10, 2.02, 0.65, 'hindwing')):
            loc, nor = surf.hit((s * 2.0, y, z), (-s, 0, 0))
            x_ax = nor
            y_ax = Vector((0, 1, 0))
            z_ax = x_ax.cross(y_ax).normalized()
            y_ax = z_ax.cross(x_ax).normalized()
            R = Matrix((x_ax, y_ax, z_ax)).transposed().to_4x4()
            rnd = random.Random(int(y * 100) + s)

            def noise(p, u, v, rnd=rnd):
                j = 1.0 + 0.25 * math.sin(5 * v + rnd.random() * 6) * math.sin(math.pi * u) + 0.15 * math.sin(11 * v)
                return Vector((p.x, p.y * j, p.z * j))

            sc = ellipsoid('%s_scar_%s' % (nm, side_name(s)), loc + nor * 0.005,
                           (0.055 * size, 0.20 * size, 0.075 * size), 'mesosoma', M=R, nu=6, nv=10, noise=noise)
            sc.set_mask((0, 0, 0, 0)); sc.set_mask2((0, 0, 1, 0))
            parts.append(sc)
    # setae on the dorsum (sparse, suberect, leaning backwards)
    for (x, y) in () if LOD1 else ((0.25, -2.1), (-0.25, -2.1), (0.45, -1.95), (-0.45, -1.95), (0.2, -1.45), (-0.2, -1.45),
                   (0.38, -1.05), (-0.38, -1.05), (0.0, -0.75), (0.15, -0.25), (-0.15, -0.25), (0.0, 0.20)):
        loc, nor = surf.hit((x, y, 4.0), (0, 0, -1))
        d = (nor + Vector((0, 0.7, 0))).normalized()
        parts.append(seta('seta_meso', loc, d, 0.13, 0.008, 'mesosoma'))
    return meso, surf


# ----------------------------------------------------------------------------- petiole
def build_petiole(parts):
    stalk = segment('petiole_stalk', (0, 0.40, 1.16), (0, 1.02, 1.17),
                    lambda t: interp([(0, 0.05), (0.12, 0.18), (0.5, 0.21), (0.88, 0.19), (1, 0.06)], t),
                    'petiole', nv=12, nu=10, mask=BODY, lod=(8, 5))
    parts.append(stalk)
    zb, zt = 0.98, 2.02
    zc = (zb + zt) / 2
    Hh = (zt - zb) / 2
    lean = math.tan(math.radians(9))

    def f(u, v):
        th = math.pi * u
        zz = -math.cos(th)                  # -1 bottom .. 1 top
        rs = math.sin(th) ** 0.85
        h = (zz + 1) / 2                    # 0..1 height
        w = 0.30 + 0.16 * smoothstep(0.0, 0.8, h)
        t = 0.20 - 0.09 * smoothstep(0.1, 1.0, h)
        x = w * rs * se(math.cos(v), 2.6)
        y = t * rs * math.sin(v)
        z = zc + zz * Hh
        # slightly emarginate dorsal margin
        if h > 0.85:
            z -= 0.04 * math.exp(-(x / 0.12) ** 2) * smoothstep(0.85, 1.0, h)
        y += 0.80 - (z - zb) * lean
        return Vector((x, y, z))

    verts, faces, params = grid_solid(f, uspace(16, ends=0.3), 20, lod=(10, 8))
    scale = Part('petiole_scale', verts, faces, bone='petiole', kind='petiole').set_mask(BODY)
    parts.append(scale)
    surf = Surface(scale)
    for x in (() if LOD1 else (-0.27, -0.14, 0.0, 0.14, 0.27)):
        loc, nor = surf.hit((x, 0.645, 3.0), (0, 0, -1))
        d = (nor + Vector((0, 0.3, 0.4))).normalized()
        parts.append(seta('seta_petiole', loc, d, 0.12, 0.007, 'petiole'))


# ----------------------------------------------------------------------------- gaster
def gaster_profile(t):
    """radial factor with tergite plates, raised posterior lips and recessed pale
    intersegmental membranes (physogastric queen). returns (factor, membrane_mask)"""
    g, m = 1.0, 0.0
    for b in GASTER_BOUNDS:
        d = t - b
        if -0.05 < d < 0.06:
            # lip at the end of the plate
            lip = 0.010 * math.exp(-((d + 0.024) / 0.008) ** 2)
            # recessed band
            band = smoothstep(-0.020, -0.013, d) * (1 - smoothstep(0.011, 0.019, d))
            # front of next plate tucked a bit lower
            tuck = 0.015 * smoothstep(0.012, 0.022, d) * (1 - smoothstep(0.022, 0.055, d))
            g += lip - 0.045 * band - tuck * (1 - band)
            m = max(m, smoothstep(-0.017, -0.012, d) * (1 - smoothstep(0.010, 0.016, d)))
    return g, m


def gaster_shape(t):
    tm = 0.40
    if t < tm:
        e = (1 - ((tm - t) / tm) ** 2.7) ** (1 / 2.7)
    else:
        e = (1 - ((t - tm) / (1 - tm)) ** 1.9) ** (1 / 1.9)
    return max(e, 0.0)


def build_gaster(parts):
    us = set(uspace(30, ends=0.25))
    for b in (() if LOD1 else GASTER_BOUNDS):
        for d in (-0.036, -0.028, -0.022, -0.017, -0.012, -0.006, 0.0, 0.006, 0.011, 0.016, 0.021, 0.030, 0.042):
            us.add(b + d)
    if not LOD1:
        us.update([0.985, 0.993, 0.997])
    us = sorted(u for u in us if 0 <= u <= 1)

    def f(u, v):
        t = u
        e = gaster_shape(t)
        g, m = (1.0, 0.0) if LOD1 else gaster_profile(t)
        W = 1.50 * e * g
        Ht = 1.18 * e * g
        Hb = 1.10 * e * g
        zc = 1.47 - 0.10 * smoothstep(0.5, 1.0, t) - 0.10 * (1 - smoothstep(0.0, 0.25, t))
        y = GASTER_Y0 + t * GASTER_L
        if t >= 1.0:
            y -= 0.035           # acidopore: small pit at the tip
        cv, sv = math.cos(v), math.sin(v)
        x = W * se(cv, 2.15)
        z = zc + (Ht if sv > 0 else Hb) * se(sv, 2.15)
        # tergite margins slightly oblique (dorsal parts further back)
        y += 0.06 * sv * e
        return Vector((x, y, z))

    verts, faces, params = grid_solid(f, us, 32, lod=(16, 14))
    mask, weights = [], []
    for (u, v), p in zip(params, verts):
        g, m = gaster_profile(u)
        # lateral pleural membrane between tergites and sternites (stretched in a gravid queen)
        sv, cv = math.sin(v), math.cos(v)
        pleura = 0.6 * math.exp(-((sv + 0.28) / 0.09) ** 2) * smoothstep(0.03, 0.12, u) * (1 - smoothstep(0.90, 0.97, u))
        mem = min(1.0, max(m, 0.75 * pleura))
        mask.append((mem, 0, 0, 1.0 - mem))
        y = p.y
        a = smoothstep(1.85, 2.55, y)
        b = smoothstep(3.05, 3.70, y)
        w1, w3 = 1 - a, b
        w2 = a - b
        if LOD1:              # gaster2 + gaster3 merged into one bone
            w2, w3 = a, 0.0
        w = {}
        for nm, val in (('gaster1', w1), ('gaster2', w2), ('gaster3', w3)):
            if val > 1e-4:
                w[nm] = val
        weights.append(w)
    gas = Part('gaster', verts, faces, weights=weights, mask=mask, kind='gaster')
    parts.append(gas)
    surf = Surface(gas)
    # setae: rows on posterior margins of tergites 1-4, ring (coronula) at the acidopore
    setae = []
    if LOD1:
        return
    for b in GASTER_BOUNDS:
        y = GASTER_Y0 + (b - 0.03) * GASTER_L
        for x in (-0.6, -0.3, 0.0, 0.3, 0.6):
            loc, nor = surf.hit((x, y, 4.0), (0, 0, -1))
            d = (nor + Vector((0, 0.9, 0))).normalized()
            setae.append(seta('seta_gaster', loc, d, 0.14, 0.008, None))
    tip = Vector((0, GASTER_Y0 + GASTER_L, 1.37))
    for k in range(8):
        a = TAU * k / 8
        o = tip + Vector((0.07 * math.cos(a), 0.0, 0.07 * math.sin(a)))
        loc, nor = surf.nearest(o - Vector((0, 0.05, 0)))
        d = (Vector((0, 1, 0)) * 0.8 + Vector((math.cos(a), 0, math.sin(a))) * 0.5).normalized()
        setae.append(seta('seta_acidopore', loc, d, 0.09, 0.006, None, sink=0.025))
    # copy blended gaster weights from the nearest gaster vertex
    from mathutils.kdtree import KDTree
    kd = KDTree(len(gas.verts))
    for i, v in enumerate(gas.verts):
        kd.insert(v, i)
    kd.balance()
    for st in setae:
        _, idx, _ = kd.find(st.verts[0])
        st.weights = [dict(weights[idx]) for _ in st.verts]
    parts.extend(setae)


# ----------------------------------------------------------------------------- legs
def leg_geometry(i, s):
    L = LEGS[i]
    B = mirror(L['B'], s)
    cdir = mirror(L['cdir'], s).normalized()
    C = B + cdir * L['Lc']
    A = mirror(L['A'], s)
    Lfem = L['Ltr'] + L['Lf']
    K = two_bone_knee(C, A, Lfem, L['Lt'], mirror(L['pole'], s))
    td = Vector((L['tdir'][0] * s, L['tdir'][1], 0)).normalized()
    dz = A.z - 0.07
    horiz = math.sqrt(max(L['Lb'] ** 2 - dz ** 2, 0.01))
    A2 = A + td * horiz + Vector((0, 0, -dz))
    dz2 = A2.z - 0.045
    horiz2 = math.sqrt(max(L['Lr'] ** 2 - dz2 ** 2, 0.01))
    T = A2 + td * horiz2 + Vector((0, 0, -dz2))
    return dict(B=B, C=C, K=K, A=A, A2=A2, T=T, td=td)


def build_leg(i, s, parts, bones):
    L = LEGS[i]
    sn = '%s%d' % (side_name(s), i)
    g = leg_geometry(i, s)
    B, C, K, A, A2, T = g['B'], g['C'], g['K'], g['A'], g['A2'], g['T']
    rc = L['rc']
    up = Vector((0, 0, 1))
    # coxa
    parts.append(segment('coxa_' + sn, B, C, lambda t: rc * interp([(0, 0.06), (0.12, 0.17), (0.35, 0.20), (0.8, 0.15), (1, 0.05)], t),
                         'coxa_' + sn, nv=12, nu=10, ext0=0.06, ext1=0.04, mask=APP, lod=(6, 4)))
    # trochanter + femur (one bone)
    fdir = (K - C).normalized()
    Ptr = C + fdir * L['Ltr']
    parts.append(segment('trochanter_' + sn, C, Ptr, lambda t: interp([(0, 0.03), (0.2, 0.095), (0.7, 0.10), (1, 0.04)], t),
                         'femur_' + sn, nv=8, nu=6, ext0=0.07, ext1=0.04, mask=APP, lod=(5, 3)))
    side_up = (up + mirror((1, 0, 0), s) * 0.3).normalized()
    parts.append(segment('femur_' + sn, Ptr - fdir * 0.06, K, lambda t: interp([(0, 0.03), (0.08, 0.092), (0.35, 0.138), (0.75, 0.12), (0.93, 0.095), (1, 0.03)], t),
                         'femur_' + sn, nv=10, nu=12, ext1=0.06, flat=0.82, up=side_up, mask=APP, lod=(6, 5)))
    # tibia with apical spur
    parts.append(segment('tibia_' + sn, K, A, lambda t: interp([(0, 0.03), (0.07, 0.068), (0.5, 0.080), (0.92, 0.096), (1, 0.03)], t),
                         'tibia_' + sn, nv=8, nu=10, ext0=0.05, ext1=0.03, mask=APP,
                         bend=lambda t: (0, 0.03 * math.sin(math.pi * t)), lod=(6, 5)))
    if LOD1:
        return lod1_tarsus(i, s, sn, g, parts, bones)
    tdir = (A - K).normalized()
    inner = (tdir.cross(up)).normalized() * (-s)        # towards the body midline side of the leg
    if inner.length < 0.5:
        inner = Vector((-s, 0, 0))
    post = (tdir.cross(inner)).normalized()
    spur_base = A - tdir * 0.05 + inner * 0.055
    if i == 1:
        # strigil: curved pectinate (comb) spur, plus comb on the basitarsus
        sdir = (tdir * 0.8 + inner * 0.25 - post * 0.3).normalized()
        parts.append(segment('strigil_spur_' + sn, spur_base, spur_base + sdir * 0.17,
                             lambda t: interp([(0, 0.012), (0.1, 0.024), (0.6, 0.016), (1, 0.003)], t),
                             'tibia_' + sn, nv=5, nu=6, ext0=0.03, mask=APP,
                             bend=lambda t: (0.0, -0.025 * t * t)))
        spur_surf = Surface(parts[-1])
        for k in range(5):
            p = spur_base + sdir * (0.05 + 0.025 * k)
            loc, nor = spur_surf.nearest(p - inner * 0.05)
            parts.append(seta('strigil_tooth', loc, (nor + sdir * 0.3).normalized(), 0.035, 0.004, 'tibia_' + sn,
                              mask2=(0, 0, 0, 0.6), sink=0.008))
    else:
        sdir = (tdir * 0.85 + inner * 0.35).normalized()
        parts.append(segment('tibial_spur_' + sn, spur_base, spur_base + sdir * 0.15,
                             lambda t: interp([(0, 0.012), (0.1, 0.02), (1, 0.003)], t),
                             'tibia_' + sn, nv=5, nu=5, ext0=0.03, mask=APP))
    # tibia setae (outer side, sparse)
    for t in (0.3, 0.55, 0.8):
        p = K.lerp(A, t)
        outer = (-inner + up * 0.5).normalized()
        d = (outer + tdir * 0.9).normalized()
        parts.append(seta('seta_tibia', p + outer * 0.06, d, 0.08, 0.006, 'tibia_' + sn, sink=0.03))
    # basitarsus
    parts.append(segment('basitarsus_' + sn, A, A2, lambda t: interp([(0, 0.025), (0.1, 0.053), (0.9, 0.057), (1, 0.025)], t),
                         'tarsus1_' + sn, nv=7, nu=8, ext0=0.05, ext1=0.03, mask=APP))
    if i == 1:
        bdir = (A2 - A).normalized()
        binner = bdir.cross(up).normalized() * (-s)
        for k in range(7):
            p = A + bdir * (0.06 + 0.04 * k) + binner * 0.04
            parts.append(seta('basitarsal_comb', p, (binner + bdir * 0.4 - up * 0.3).normalized(), 0.05, 0.004,
                              'tarsus1_' + sn, mask2=(0, 0, 0, 0.6), sink=0.02))
    # tarsomeres 2-5
    p0 = A2
    seg_dir = (T - A2).normalized()
    total = (T - A2).length
    for k, fr in enumerate(TARSO_FRAC):
        p1 = p0 + seg_dir * (fr * total)
        r = 0.048 - 0.003 * k
        last = k == 3
        prof = [(0, 0.022), (0.15, r), (0.8, r * (1.08 if last else 1.0)), (1, 0.02)]
        parts.append(segment('tarsomere%d_%s' % (k + 2, sn), p0, p1, lambda t, prof=prof: interp(prof, t),
                             'tarsus2_' + sn, nv=6, nu=6, ext0=0.03, ext1=0.02, mask=APP))
        p0 = p1
    # paired claws, curved downwards
    side = seg_dir.cross(up).normalized()
    for c in (1, -1):
        cb = T - seg_dir * 0.02 + side * 0.022 * c
        cdir2 = (seg_dir * 0.8 + side * 0.35 * c - up * 0.12).normalized()
        parts.append(segment('claw_%s_%d' % (sn, c), cb, cb + cdir2 * 0.11,
                             lambda t: interp([(0, 0.018), (0.2, 0.017), (1, 0.003)], t), 'tarsus2_' + sn,
                             nv=5, nu=6, ext0=0.03, mask=APP, bend=lambda t: (0, -0.028 * t * t)))
    sideX = mirror((1, 0, 0), s)
    bones.append(dict(name='coxa_' + sn, head=B, tail=C, parent='mesosoma', up=sideX))
    bones.append(dict(name='femur_' + sn, head=C, tail=K, parent='coxa_' + sn, up=up))
    bones.append(dict(name='tibia_' + sn, head=K, tail=A, parent='femur_' + sn, up=up))
    bones.append(dict(name='tarsus1_' + sn, head=A, tail=A2, parent='tibia_' + sn, up=up))
    bones.append(dict(name='tarsus2_' + sn, head=A2, tail=T, parent='tarsus1_' + sn, up=up))
    return g


def lod1_tarsus(i, s, sn, g, parts, bones):
    """LOD1: basitarsus + tarsomeres 2-5 as one tube A -> T, bent at A2 (bend offsets in the
    tube frame), one bone tarsus_XX; then the leg bones."""
    B, C, K, A, A2, T = g['B'], g['C'], g['K'], g['A'], g['A2'], g['T']
    up = Vector((0, 0, 1))
    ext0, ext1 = 0.05, 0.02
    axis = T - A
    Lax = axis.length
    M = frame_from_axis(A, axis, up)
    xa, za = M.col[0].xyz, M.col[2].xyz
    l1, l2 = (A2 - A).length, (T - A2).length
    Ltot = Lax + ext0 + ext1

    def poly(y):          # point on the polyline A-A2-T at the projection y along the axis
        t = max(0.0, min(1.0, y / Lax))
        q = t * (l1 + l2)
        return A.lerp(A2, q / l1) if q <= l1 else A2.lerp(T, (q - l1) / l2)

    def bend(u):
        y = -ext0 + u * Ltot
        off = poly(y) - (A + axis.normalized() * max(0.0, min(Lax, y)))
        return (off.dot(xa), off.dot(za))

    fb = l1 / (l1 + l2)
    prof = [(0, 0.025), (0.06, 0.05), (fb * 0.9, 0.056), (fb + 0.03, 0.04), (fb + 0.08, 0.047), (0.9, 0.045), (1, 0.02)]
    parts.append(segment('tarsus_' + sn, A, T, lambda t: interp(prof, t), 'tarsus_' + sn,
                         nv=6, nu=10, ext0=ext0, ext1=ext1, mask=APP, bend=bend, lod=(5, 8)))
    sideX = mirror((1, 0, 0), s)
    bones.append(dict(name='coxa_' + sn, head=B, tail=C, parent='mesosoma', up=sideX))
    bones.append(dict(name='femur_' + sn, head=C, tail=K, parent='coxa_' + sn, up=up))
    bones.append(dict(name='tibia_' + sn, head=K, tail=A, parent='femur_' + sn, up=up))
    bones.append(dict(name='tarsus_' + sn, head=A, tail=T, parent='tibia_' + sn, up=up))
    return g


# ----------------------------------------------------------------------------- assemble
def build():
    parts, bones = [], []
    up = Vector((0, 0, 1))
    bones.append(dict(name='mesosoma', head=Vector((0, -0.90, 1.55)), tail=Vector((0, -1.90, 1.55)), parent=None, up=up))
    bones.append(dict(name='head', head=NECK.copy(), tail=M_HEAD @ Vector((0, -1.0, 0)), parent='mesosoma', up=R_HEAD @ up))
    build_mesosoma(parts)
    info, cap = build_head(parts)
    for s in (1, -1):
        sn = side_name(s)
        art = M_HEAD @ info['mand_' + sn]
        apex = M_HEAD @ Vector((0.035 * s, -1.99, -0.42))
        bones.append(dict(name='mandible_' + sn, head=art, tail=apex, parent='head', up=R_HEAD @ up))
    for s in (1, -1):
        build_antenna(s, info['socket_' + side_name(s)], parts, bones)
    build_petiole(parts)
    bones.append(dict(name='petiole', head=Vector((0, 0.42, 1.18)), tail=Vector((0, 0.98, 1.24)), parent='mesosoma', up=up))
    build_gaster(parts)
    bones.append(dict(name='gaster1', head=Vector((0, 0.98, 1.24)), tail=Vector((0, 2.20, 1.48)), parent='petiole', up=up))
    if LOD1:
        bones.append(dict(name='gaster2', head=Vector((0, 2.20, 1.48)), tail=Vector((0, 4.55, 1.34)), parent='gaster1', up=up))
    else:
      bones.append(dict(name='gaster2', head=Vector((0, 2.20, 1.48)), tail=Vector((0, 3.40, 1.44)), parent='gaster1', up=up))
      bones.append(dict(name='gaster3', head=Vector((0, 3.40, 1.44)), tail=Vector((0, 4.55, 1.34)), parent='gaster2', up=up))
    legs = {}
    for i in (1, 2, 3):
        for s in (1, -1):
            legs['%s%d' % (side_name(s), i)] = build_leg(i, s, parts, bones)
    return parts, bones, legs
