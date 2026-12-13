"""Anatomy of a Lasius niger WORKER (Formicinae), in millimetres.

Blender axes: -Y = anterior (head), +X = the animal's LEFT, +Z = dorsal/up,
ground plane z = 0. Origin = ground point below the hind part of the mesosoma.
Same conventions and mask channels as assets/queen/scripts/anatomy.py.

Reference values (Seifert 2018, Die Ameisen Mittel- und Nordeuropas; antwiki):
total length 3.5-4.5 mm, CS (head size) ~0.9 mm, CL/CW ~1.07, SL/CS ~1.0, EL/CS ~0.25,
Weber length ~1.3 mm, mesosoma without wing articulation (pronotum, mesonotum, distinct
metanotal groove, propodeum with spiracle), one petiolar scale, gaster 5 visible tergites,
mandible with 7-9 (mostly 8) teeth, antenna 12-segmented (scape + 11), ocelli tiny,
many standing setae on scape, hind tibia, mesosoma, gaster; dense appressed pubescence.

build() returns (parts, bones, legs).
  mask  R = pale tergite margin, G = appendage tint, B = compound eye, A = pubescence
  mask2 R = ocellus, G = mandible, B = spiracle, A = seta
LOD levels (set_lod(1|2)): 1 = game asset (<= 1500 triangles, 24 bones: no mandible /
petiole / gaster bones, coxa merged into the femur bone, one funiculus bone, one tarsus bone),
2 = far LOD (<= 300 triangles, same 24 bones, bipyramid legs).
"""
import math, random
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon
from wlib import (Part, torus, grid_solid, uspace, segment, ellipsoid, seta, frame_from_axis,
                  two_bone_knee, Surface, se, smoothstep, interp, catmull, TAU)

RNG = random.Random(11)

# ----------------------------------------------------------------------------- key dimensions
NECK = Vector((0.0, -1.20, 0.76))       # head pivot (occipital foramen)
HEAD_PITCH = math.radians(15.0)          # prognathous head, mouth slightly down
M_HEAD = Matrix.Translation(NECK) @ Matrix.Rotation(HEAD_PITCH, 4, 'X')
R_HEAD = M_HEAD.to_3x3()

GASTER_Y0, GASTER_L = 0.30, 1.42        # gaster from y 0.30 to 1.72 mm
GASTER_BOUNDS = [0.30, 0.53, 0.72, 0.87]   # tergite margins (fraction of length)

APP = (0, 1, 0, 0.35)    # appendage mask
BODY = (0, 0, 0, 0.30)

# legs: B coxa base, cdir coxa direction, lengths, A ankle (tibia apex), tdir tarsus direction (xy)
LEGS = {
    1: dict(B=(0.15, -0.92, 0.53), cdir=(0.25, -0.42, -0.87), Lc=0.36, Ltr=0.10, Lf=0.76, Lt=0.63,
            Lb=0.40, Lr=0.38, A=(0.74, -1.74, 0.15), tdir=(0.62, -0.78), pole=(0.55, -0.25, 1.0), rc=0.50),
    2: dict(B=(0.165, -0.49, 0.535), cdir=(0.50, 0.10, -0.86), Lc=0.27, Ltr=0.10, Lf=0.80, Lt=0.68,
            Lb=0.45, Lr=0.38, A=(1.08, -0.58, 0.15), tdir=(0.97, -0.22), pole=(0.8, 0.0, 0.8), rc=0.44),
    3: dict(B=(0.15, -0.13, 0.545), cdir=(0.40, 0.40, -0.82), Lc=0.30, Ltr=0.11, Lf=0.98, Lt=0.88,
            Lb=0.60, Lr=0.42, A=(1.12, 1.06, 0.15), tdir=(0.47, 0.88), pole=(0.8, 0.2, 0.8), rc=0.44),
}
TARSO_FRAC = [0.25, 0.19, 0.16, 0.40]    # tarsomeres 2..5 as fraction of Lr
ANKLE_Z = 0.15

FUNI_LEN = [0.13, 0.075, 0.075, 0.08, 0.08, 0.085, 0.085, 0.09, 0.09, 0.095, 0.16]   # pedicel + 10
SCAPE_LEN = 0.86
FUNI_GROUPS = [(0, 3), (3, 6), (6, 9), (9, 11)]    # bones funiculus1..4 (LOD0)
MAND_S = 0.60                                       # mandible scale relative to the queen's outline

LOD = 0


def set_lod(level):
    global LOD, FUNI_GROUPS
    import wlib
    LOD = level
    wlib.LOD_ON = level > 0
    wlib.LOD_LEVEL = level
    FUNI_GROUPS = [(0, 11)]


def side_name(s):
    return 'L' if s > 0 else 'R'


def mirror(v, s):
    return Vector((v[0] * s, v[1], v[2]))


# ----------------------------------------------------------------------------- head
HL2, HCY = 0.46, -0.48          # half length, centre (head-local y)


def head_capsule():
    def f(u, v):
        th = math.pi * u
        ay = se(-math.cos(th), 2.5)
        rs = se(math.sin(th), 2.5)
        cx = rs * se(math.cos(v), 2.3)
        cz = rs * se(math.sin(v), 2.3)
        W = 0.43 * (0.88 + 0.12 * smoothstep(-1.0, 0.2, ay))
        x = cx * W
        H = 0.27 if cz > 0 else 0.23
        z = cz * H + 0.03
        y = HCY + ay * HL2
        back = smoothstep(0.35, 1.0, ay)
        y -= 0.05 * back * math.exp(-(x / 0.26) ** 2) * (0.5 + 0.5 * smoothstep(-0.4, 0.6, cz))
        # clypeus: convex plate on the face, anterior margin overhanging the mandibles
        front = smoothstep(-0.45, -0.95, ay)
        wx = 0.22 - 0.05 * smoothstep(-0.18, 0.1, z)
        plate = (1 - smoothstep(wx - 0.05, wx, abs(x))) * smoothstep(-0.20, -0.13, z) * (1 - smoothstep(0.06, 0.13, z))
        y -= 0.035 * front * plate
        y -= 0.02 * front * math.exp(-((x / 0.16) ** 2 + ((z + 0.05) / 0.10) ** 2))
        return Vector((x, y, z))

    us = uspace(26, ends=0.25)
    verts, faces, params = grid_solid(f, us, 36, lod={1: (10, 6), 2: (6, 3)})
    return Part('head_capsule', verts, faces, bone='head', kind='head').set_mask(BODY)


def build_head(parts):
    cap = head_capsule()
    surf = Surface(cap)
    local = [cap]
    info = {}
    for s in (1, -1):
        sn = side_name(s)
        # compound eye: lateral, at mid-length of the head, slightly dorsal
        loc, nor = surf.hit((s * 1.0, -0.50, 0.07), (-s, 0, 0))
        c = loc - nor * 0.03
        y_ax = Vector((0, -1, 0)); x_ax = nor
        z_ax = x_ax.cross(y_ax).normalized() * (1 if s > 0 else -1)
        y_ax = z_ax.cross(x_ax).normalized() * (1 if s > 0 else -1)
        R = Matrix((x_ax, y_ax, z_ax)).transposed()
        if LOD < 2:
            local.append(ellipsoid('eye_' + sn, c, (0.07, 0.11, 0.085), 'head', M=R.to_4x4(), nu=10, nv=14,
                                   mask=(0, 0, 1, 0), lod={1: (6, 2)}))
        # antennal socket (torulus) on the frons, at the posterior clypeal margin
        loc, nor = surf.hit((s * 0.15, -0.70, 1.0), (0, 0, -1))
        info['socket_' + sn] = (loc.copy(), nor.copy())
        info['mand_' + sn] = Vector((s * MAND_O[0], MAND_O[1], -0.13))
        if LOD:
            continue
        local.append(torus('torulus_' + sn, loc - nor * 0.006, nor, 0.042, 0.011, 'head', nu=12, nv=5))
        # frontal carina: short ridge medial of the socket
        loc2, nor2 = surf.hit((s * 0.085, -0.66, 1.0), (0, 0, -1))
        tang = Vector((0, -1, 0)); tang = (tang - nor2 * tang.dot(nor2)).normalized()
        xa = tang.cross(nor2).normalized()
        R = Matrix((xa, -tang, nor2)).transposed().to_4x4()
        local.append(ellipsoid('frontal_carina_' + sn, loc2 - nor2 * 0.006, (0.024, 0.10, 0.013), 'head',
                               M=R, nu=7, nv=8, mask=BODY))
        # propodeal-like detail of the head: none
    # ocelli: tiny in workers of Lasius niger (median in front, two lateral behind)
    for name, (x, y) in () if LOD else (('ocellus_M', (0.0, -0.30)), ('ocellus_L', (0.065, -0.23)), ('ocellus_R', (-0.065, -0.23))):
        loc, nor = surf.hit((x, y, 1.0), (0, 0, -1))
        R = frame_from_axis(Vector((0, 0, 0)), nor, Vector((0, -1, 0))).to_3x3()
        oc = ellipsoid(name, loc - nor * 0.006, (0.017, 0.013, 0.017), 'head', M=R.to_4x4(), nu=5, nv=6,
                       mask=(0, 0, 0, 0))
        oc.set_mask2((1, 0, 0, 0))
        local.append(oc)
    # setae: clypeal margin (long, forward-down), clypeus surface and vertex
    if not LOD:
        for x in (-0.13, -0.045, 0.045, 0.13):
            loc, nor = surf.hit((x, -3.0, -0.03), (0, 1, 0))
            d = (nor + Vector((0, -0.3, -0.6))).normalized()
            local.append(seta('seta_clyp', loc, d, 0.085, 0.0042, 'head', sink=0.01))
        for (x, y) in ((-0.17, -0.48), (0.17, -0.48), (-0.07, -0.18), (0.07, -0.18), (-0.26, -0.30), (0.26, -0.30),
                       (0.0, -0.80), (-0.10, -0.58), (0.10, -0.58)):
            loc, nor = surf.hit((x, y, 1.0), (0, 0, -1))
            d = (nor + Vector((0, 0.5, 0))).normalized()
            local.append(seta('seta_head', loc, d, 0.06, 0.0036, 'head', sink=0.01))
        # ventral side of the head (gula): a few setae, L. niger
        for (x, y) in ((-0.12, -0.55), (0.12, -0.55), (0.0, -0.35)):
            loc, nor = surf.hit((x, y, -1.0), (0, 0, 1))
            d = (nor + Vector((0, -0.4, 0))).normalized()
            local.append(seta('seta_gula', loc, d, 0.06, 0.0036, 'head', sink=0.01))
    for s in (1, -1):
        local.append(mandible(s))
    for p in local:
        p.transform(M_HEAD)
    parts.extend(local)
    return info, cap


def mandible(s):
    """Triangular formicine mandible with 8 teeth (LOD1: 3) on the masticatory margin, head-local.
    Outline of the queen's mandible scaled by MAND_S (worker mandibles are relatively larger)."""
    k = MAND_S
    O = Vector(MAND_O)
    Bb = Vector((0.135, -0.925))
    if LOD == 2:                             # coarse head capsule: base sits deeper in the head
        O += Vector((-0.02, 0.07)); Bb += Vector((0.0, 0.07))
    Ap = Vector((MAND_APEX.x, MAND_APEX.y))
    ctrl = Vector((0.275, -1.07))
    outline = []
    n_ext = {0: 9, 1: 3, 2: 1}[LOD]          # LOD2: plain triangle
    for i in range(n_ext):
        t = i / n_ext
        outline.append((1 - t) ** 2 * O + 2 * (1 - t) * t * ctrl + t * t * Ap)
    mdir = (Bb - Ap)
    mlen = mdir.length
    mdir.normalize()
    nrm = Vector((mdir.y, -mdir.x))
    if nrm.x > 0:
        nrm = -nrm          # towards the midline
    nteeth = {0: 8, 1: 3, 2: 0}[LOD]
    if nteeth == 0:
        outline.append(Ap.copy())
    for kk in range(nteeth):
        t0 = kk / nteeth * 0.94
        h = (0.075 if kk == 0 else 0.052 * (1 - 0.06 * kk)) * k
        base = Ap + mdir * (t0 * mlen)
        tip = base + nrm * (h if kk > 0 else 0.0) - mdir * 0.012 * k * (kk > 0)
        outline.append(Ap.copy() if kk == 0 else tip)
        notch = Ap + mdir * ((t0 + 0.5 / nteeth * 0.94) * mlen) - nrm * 0.005 * k
        outline.append(notch)
    outline.append(Bb.copy())
    for i in ((1, 2) if LOD == 0 else (1,) if LOD == 1 else ()):
        outline.append(Bb.lerp(O, i / 3))

    def thick(p):
        d = (p - O).length / k
        return (0.034 + 0.065 * math.exp(-d / 0.25)) * k * 1.1

    def zc(p):
        d = (p - O).length / k
        return (-0.25 - 0.10 * d * d - 0.03 * d) * k + 0.035 * math.exp(-(d / 0.25) ** 2)

    tris = tessellate_polygon([[Vector((p.x, p.y, 0)) for p in outline]])
    n = len(outline)
    verts = [Vector((p.x, p.y, zc(p) + thick(p) * 0.55)) for p in outline]
    verts += [Vector((p.x, p.y, zc(p) - thick(p) * 0.45)) for p in outline]
    faces = []
    for (a, b, c) in tris:
        faces.append((a, b, c))
        faces.append((c + n, b + n, a + n))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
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
    area = sum(outline[i].x * outline[(i + 1) % n].y - outline[(i + 1) % n].x * outline[i].y for i in range(n))
    if area < 0:
        fixed = [f if len(f) == 3 else tuple(reversed(f)) for f in fixed]
    if s < 0:
        verts = [Vector((-v.x, v.y, v.z)) for v in verts]
    name = 'mandible_' + side_name(s)
    bone = name if LOD == 0 else 'head'
    p = Part(name, verts, fixed, bone=bone, kind='mandible').set_mask((0, 0.5, 0, 0.1))
    p.set_mask2((0, 1, 0, 0))
    return p


MAND_APEX = Vector((0.016, -1.19, -0.235))        # head-local (x mirrored per side)
MAND_O = (0.22, -0.79)


# ----------------------------------------------------------------------------- antennae
def build_antenna(s, socket, parts, bones):
    sn = side_name(s)
    loc, nor = socket                     # head-local
    S0 = loc - nor * 0.012
    sdir = Vector((0.52 * s, -0.80, 0.20)).normalized()
    E = S0 + sdir * SCAPE_LEN
    d0 = Vector((0.22 * s, -0.90, -0.28)).normalized()
    d1 = Vector((0.30 * s, -0.80, -0.44)).normalized()
    pts = [E.copy()]
    for k, L in enumerate(FUNI_LEN):
        t = k / (len(FUNI_LEN) - 1)
        pts.append(pts[-1] + d0.slerp(d1, t) * L)
    local = []
    if LOD == 0:
        local.append(ellipsoid('radicle_' + sn, S0 + sdir * 0.015, (0.033, 0.04, 0.033), 'scape_' + sn,
                               M=frame_from_axis(Vector(), sdir).to_4x4(), nu=5, nv=7, mask=APP))
    sc = segment('scape_' + sn, S0 + sdir * 0.03, E,
                 lambda t: interp([(0, 0.011), (0.06, 0.021), (0.5, 0.025), (0.9, 0.032), (1.0, 0.015)], t),
                 'scape_' + sn, nv=8, nu=10, ext0=0.05 if LOD else 0.0, ext1=0.025,
                 bend=lambda t: (0.0, 0.025 * math.sin(math.pi * t)), mask=APP,
                 lod={1: (4, 3), 2: (3, 1)})
    local.append(sc)
    if LOD:      # one tube for the whole funiculus
        prof = [(0, 0.013), (0.04, 0.026), (0.5, 0.028), (0.85, 0.033), (0.95, 0.03), (1.0, 0.008)]
        local.append(segment('flagellomere_g1_' + sn, pts[0], pts[-1], lambda t: interp(prof, t), 'funiculus_' + sn,
                             nv=6, nu=8, ext0=0.015 if LOD == 1 else 0.04, ext1=0.0, mask=APP, lod={1: (4, 4), 2: (3, 1)}))
    for k in (range(0) if LOD else range(len(FUNI_LEN))):
        r = 0.025 + 0.012 * (k / 10.0)
        if k == 0:
            prof = [(0, 0.01), (0.15, 0.017), (0.7, 0.027), (0.92, 0.026), (1.0, 0.01)]
        elif k == len(FUNI_LEN) - 1:
            prof = [(0, 0.01), (0.12, r * 0.88), (0.5, r), (0.85, r * 0.75), (1.0, 0.005)]
        else:
            prof = [(0, 0.01), (0.12, r * 0.8), (0.6, r), (0.9, r * 0.95), (1.0, 0.01)]
        bi = [g for g, (a, b) in enumerate(FUNI_GROUPS) if a <= k < b][0]
        bone = 'funiculus%d_%s' % (bi + 1, sn)
        ext1 = 0.0 if k == len(FUNI_LEN) - 1 else 0.015
        local.append(segment('flagellomere%d_%s' % (k + 1, sn), pts[k], pts[k + 1],
                             lambda t, prof=prof: interp(prof, t), bone, nv=6, nu=5, ext0=0.015, ext1=ext1, mask=APP))
    # L. niger: scape with numerous standing setae (key character vs. L. platythorax)
    for i, t in enumerate(() if LOD else (0.22, 0.36, 0.5, 0.63, 0.76, 0.88)):
        p = S0.lerp(E, t)
        side = sdir.cross(Vector((0, 0, 1))).normalized()
        d = (Vector((0, 0, 1)) * 0.8 + sdir * 0.5 + side * (0.45 if i % 2 else -0.45)).normalized()
        local.append(seta('seta_scape', p + d * 0.022, d, 0.05, 0.0032, 'scape_' + sn, sink=0.015))
    for p in local:
        p.transform(M_HEAD)
    parts.extend(local)
    W = lambda v: M_HEAD @ v
    up = R_HEAD @ Vector((0, 0, 1))
    bones.append(dict(name='scape_' + sn, head=W(S0), tail=W(E), parent='head', up=up))
    prev = 'scape_' + sn
    if LOD:
        bones.append(dict(name='funiculus_' + sn, head=W(pts[0]), tail=W(pts[-1]), parent=prev, up=up))
    else:
        for g, (a, b) in enumerate(FUNI_GROUPS):
            nm = 'funiculus%d_%s' % (g + 1, sn)
            bones.append(dict(name=nm, head=W(pts[a]), tail=W(pts[b]), parent=prev, up=up))
            prev = nm
    return [W(p) for p in pts]


# ----------------------------------------------------------------------------- mesosoma
# worker mesosoma: pronotum, convex mesonotum, distinct metanotal groove, propodeum with a
# rounded dorsum and an oblique declivity (no scutum/scutellum, no wing articulation)
MESO_Y0, MESO_Y1 = -1.18, 0.14
ZTOP = [(-1.18, 0.78), (-1.12, 0.87), (-1.02, 0.95), (-0.90, 1.00), (-0.75, 1.035), (-0.60, 1.05),
        (-0.48, 1.035), (-0.38, 0.99), (-0.30, 0.92), (-0.24, 0.85), (-0.20, 0.815), (-0.16, 0.82),
        (-0.10, 0.86), (-0.04, 0.875), (0.02, 0.855), (0.07, 0.79), (0.11, 0.69), (0.14, 0.61)]
ZBOT = [(-1.18, 0.66), (-1.10, 0.57), (-0.95, 0.51), (-0.70, 0.48), (-0.40, 0.47), (-0.15, 0.49),
        (0.02, 0.51), (0.10, 0.54), (0.14, 0.57)]
HW = [(-1.18, 0.16), (-1.10, 0.23), (-1.00, 0.285), (-0.88, 0.305), (-0.75, 0.295), (-0.60, 0.26),
      (-0.45, 0.235), (-0.32, 0.205), (-0.20, 0.18), (-0.08, 0.20), (0.04, 0.20), (0.14, 0.13)]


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

    y0 = MESO_Y0 - (0.12 if LOD == 2 else 0.0)     # LOD2 has no neck: the pronotum reaches into the head

    def f(u, v):
        y = y0 + u * (MESO_Y1 - y0)
        zt, zb, hw = meso_section(max(y, MESO_Y0))
        zm = zb + 0.45 * (zt - zb)
        c = cap(u)
        cv, sv = math.cos(v), math.sin(v)
        x = hw * c * se(cv, 2.4)
        z = zm + (zt - zm) * c * se(sv, 2.6) if sv >= 0 else zm + (zm - zb) * c * se(sv, 2.2)
        return Vector((x, y, z))

    us = uspace(32, ends=0.15)
    verts, faces, params = grid_solid(f, us, 26, lod={1: (10, 9), 2: (6, 4)})
    meso = Part('mesosoma', verts, faces, bone='mesosoma', kind='mesosoma').set_mask(BODY)
    parts.append(meso)
    surf = Surface(meso)
    if LOD < 2:
        parts.append(ellipsoid('neck', NECK + Vector((0, 0.01, -0.01)), (0.13, 0.12, 0.125), 'mesosoma', nu=7, nv=10,
                               mask=BODY, lod={1: (5, 2)}))
    if LOD == 0:
        # propodeal spiracle: small rimmed opening on the side of the propodeum
        for s in (1, -1):
            loc, nor = surf.hit((s * 1.0, -0.03, 0.75), (-s, 0, 0))
            sp = torus('spiracle_' + side_name(s), loc - nor * 0.004, nor, 0.017, 0.0065, 'mesosoma', nu=10, nv=4)
            sp.set_mask2((0, 0, 1, 0))
            parts.append(sp)
        # setae on the dorsum (L. niger: numerous, suberect, leaning backwards)
        for (x, y) in ((0.10, -1.05), (-0.10, -1.05), (0.20, -0.95), (-0.20, -0.95), (0.08, -0.82), (-0.08, -0.82),
                       (0.17, -0.70), (-0.17, -0.70), (0.0, -0.62), (0.10, -0.50), (-0.10, -0.50), (0.0, -0.38),
                       (0.08, -0.07), (-0.08, -0.07), (0.0, 0.0)):
            loc, nor = surf.hit((x, y, 3.0), (0, 0, -1))
            d = (nor + Vector((0, 0.7, 0))).normalized()
            parts.append(seta('seta_meso', loc, d, 0.075, 0.0038, 'mesosoma', sink=0.01))
    return meso, surf


# ----------------------------------------------------------------------------- petiole
PET_BONE = 'petiole'


def build_petiole(parts):
    bone = PET_BONE if LOD == 0 else 'mesosoma'
    if True:
        parts.append(segment('petiole_stalk', (0, 0.06, 0.565), (0, 0.42, 0.585),
                             lambda t: interp([(0, 0.025), (0.12, 0.075), (0.5, 0.085), (0.88, 0.075), (1, 0.025)], t),
                             bone, nv=10, nu=8, mask=BODY, lod={1: (5, 2), 2: (4, 1)}))
    zb, zt = 0.50, 0.91
    zc = (zb + zt) / 2
    Hh = (zt - zb) / 2
    lean = math.tan(math.radians(10))

    def f(u, v):
        th = math.pi * u
        zz = -math.cos(th)
        rs = math.sin(th) ** 0.85
        h = (zz + 1) / 2
        w = 0.13 + 0.065 * smoothstep(0.0, 0.8, h)
        t = 0.075 - 0.037 * smoothstep(0.1, 1.0, h)
        x = w * rs * se(math.cos(v), 2.6)
        y = t * rs * math.sin(v)
        z = zc + zz * Hh
        if h > 0.85:
            z -= 0.018 * math.exp(-(x / 0.06) ** 2) * smoothstep(0.85, 1.0, h)
        y += 0.22 - (z - zb) * lean
        return Vector((x, y, z))

    verts, faces, params = grid_solid(f, uspace(14, ends=0.3), 18, lod={1: (6, 4), 2: (4, 1)})
    scale = Part('petiole_scale', verts, faces, bone=bone, kind='petiole').set_mask(BODY)
    parts.append(scale)
    surf = Surface(scale)
    for x in (() if LOD else (-0.13, -0.045, 0.045, 0.13)):
        loc, nor = surf.hit((x, 0.15, 3.0), (0, 0, -1))
        d = (nor + Vector((0, 0.3, 0.4))).normalized()
        parts.append(seta('seta_petiole', loc, d, 0.06, 0.0034, bone, sink=0.008))


# ----------------------------------------------------------------------------- gaster
def gaster_profile(t):
    """radial factor: overlapping tergites, each posterior margin as a slight lip and the
    front of the next tergite tucked under it (no exposed membranes in a worker).
    returns (factor, pale-margin mask)"""
    g, m = 1.0, 0.0
    for b in GASTER_BOUNDS:
        d = t - b
        if -0.05 < d < 0.06:
            lip = 0.012 * math.exp(-((d + 0.006) / 0.010) ** 2)
            tuck = 0.022 * smoothstep(-0.002, 0.008, d) * (1 - smoothstep(0.008, 0.05, d))
            g += lip - tuck
            m = max(m, math.exp(-((d + 0.004) / 0.006) ** 2))
    return g, m


def gaster_shape(t):
    tm = 0.40
    if t < tm:
        e = (1 - ((tm - t) / tm) ** 2.6) ** (1 / 2.6)
    else:
        e = (1 - ((t - tm) / (1 - tm)) ** 1.9) ** (1 / 1.9)
    return max(e, 0.0)


def gaster_weights(y):
    a = smoothstep(0.80, 1.10, y)
    b = smoothstep(1.22, 1.50, y)
    w = {}
    for nm, val in (('gaster1', 1 - a), ('gaster2', a - b), ('gaster3', b)):
        if val > 1e-4:
            w[nm] = val
    return w


def build_gaster(parts):
    us = set(uspace(24, ends=0.25))
    for b in (() if LOD else GASTER_BOUNDS):
        for d in (-0.018, -0.008, -0.002, 0.006, 0.016, 0.03):
            us.add(b + d)
    if not LOD:
        us.update([0.985, 0.993])
    us = sorted(u for u in us if 0 <= u <= 1)

    def f(u, v):
        t = u
        e = gaster_shape(t)
        g, m = (1.0, 0.0) if LOD else gaster_profile(t)
        W = 0.525 * e * g
        Ht = 0.41 * e * g
        Hb = 0.395 * e * g
        zc = 0.74 - 0.05 * smoothstep(0.5, 1.0, t) - 0.04 * (1 - smoothstep(0.0, 0.25, t))
        y = GASTER_Y0 + t * GASTER_L
        if t >= 1.0:
            y -= 0.012           # acidopore: small pit at the tip
        cv, sv = math.cos(v), math.sin(v)
        x = W * se(cv, 2.15)
        z = zc + (Ht if sv > 0 else Hb) * se(sv, 2.15)
        y += 0.03 * sv * e       # tergite margins slightly oblique
        return Vector((x, y, z))

    verts, faces, params = grid_solid(f, us, 26, lod={1: (10, 8), 2: (6, 4)})
    mask, weights = [], []
    for (u, v), p in zip(params, verts):
        g, m = gaster_profile(u)
        mask.append((0.6 * m, 0, 0, 1.0))           # dense pubescence on the gaster
        weights.append(gaster_weights(p.y) if LOD == 0 else {'mesosoma': 1.0})
    gas = Part('gaster', verts, faces, weights=weights, mask=mask, kind='gaster')
    parts.append(gas)
    if LOD:
        return
    surf = Surface(gas)
    setae = []
    for bi, b in enumerate(GASTER_BOUNDS):
        y = GASTER_Y0 + (b - 0.035) * GASTER_L
        for x in (-0.30, -0.15, 0.0, 0.15, 0.30):
            loc, nor = surf.hit((x + RNG.uniform(-0.02, 0.02), y, 3.0), (0, 0, -1))
            d = (nor + Vector((0, 0.9, 0))).normalized()
            setae.append(seta('seta_gaster', loc, d, 0.075, 0.0038, None, sink=0.01))
    # scattered standing setae on the tergite discs and sternites
    for (x, t, top) in ((0.2, 0.15, 1), (-0.2, 0.15, 1), (0.0, 0.42, 1), (0.25, 0.62, 1), (-0.25, 0.62, 1),
                        (0.1, 0.80, 1), (-0.1, 0.80, 1), (0.15, 0.35, 0), (-0.15, 0.35, 0), (0.0, 0.60, 0),
                        (0.12, 0.80, 0), (-0.12, 0.80, 0)):
        y = GASTER_Y0 + t * GASTER_L
        loc, nor = surf.hit((x, y, 3.0 if top else -3.0), (0, 0, -1 if top else 1))
        d = (nor + Vector((0, 0.8, 0))).normalized()
        setae.append(seta('seta_gaster', loc, d, 0.07, 0.0036, None, sink=0.01))
    tip = Vector((0, GASTER_Y0 + GASTER_L, 0.65))
    for k in range(8):
        a = TAU * k / 8
        o = tip + Vector((0.03 * math.cos(a), 0.0, 0.03 * math.sin(a)))
        loc, nor = surf.nearest(o - Vector((0, 0.02, 0)))
        d = (Vector((0, 1, 0)) * 0.8 + Vector((math.cos(a), 0, math.sin(a))) * 0.5).normalized()
        setae.append(seta('seta_acidopore', loc, d, 0.045, 0.003, None, sink=0.012))
    for st in setae:
        st.weights = [gaster_weights(st.verts[0].y) for _ in st.verts]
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
    dz = A.z - 0.035
    horiz = math.sqrt(max(L['Lb'] ** 2 - dz ** 2, 0.01))
    A2 = A + td * horiz + Vector((0, 0, -dz))
    dz2 = A2.z - 0.022
    horiz2 = math.sqrt(max(L['Lr'] ** 2 - dz2 ** 2, 0.001))
    T = A2 + td * horiz2 + Vector((0, 0, -dz2))
    return dict(B=B, C=C, K=K, A=A, A2=A2, T=T, td=td)


def build_leg(i, s, parts, bones):
    L = LEGS[i]
    sn = '%s%d' % (side_name(s), i)
    g = leg_geometry(i, s)
    B, C, K, A, A2, T = g['B'], g['C'], g['K'], g['A'], g['A2'], g['T']
    rc = L['rc']
    up = Vector((0, 0, 1))
    fb = 'femur_' + sn                       # LOD1/2: coxa + trochanter + femur on one bone
    cb = 'coxa_' + sn if LOD == 0 else fb
    l2 = LOD == 2
    xo = {0: 0.0, 1: 0.03, 2: 0.04}[LOD]     # coarse LOD tubes: longer joint overlap (no gaps at the joints)
    if not l2:
        parts.append(segment('coxa_' + sn, B, C, lambda t: rc * interp([(0, 0.06), (0.12, 0.17), (0.35, 0.20), (0.8, 0.15), (1, 0.05)], t),
                             cb, nv=10, nu=8, ext0=0.03, ext1=0.02, mask=APP, lod={1: (4, 2)}))
    fdir = (K - C).normalized()
    Ptr = C + fdir * L['Ltr']
    if LOD == 0:
        parts.append(segment('trochanter_' + sn, C, Ptr, lambda t: interp([(0, 0.015), (0.2, 0.045), (0.7, 0.048), (1, 0.02)], t),
                             fb, nv=7, nu=5, ext0=0.035, ext1=0.02, mask=APP))
    side_up = (up + mirror((1, 0, 0), s) * 0.3).normalized()
    if l2:     # far LOD: coxa + femur as one bipyramid from the coxa base to the knee
        parts.append(segment('femur_' + sn, B, K, lambda t: interp([(0, 0.02), (0.3, 0.07), (1, 0.02)], t),
                             fb, nv=3, nu=2, ext0=0.06, ext1=0.02 + xo, mask=APP, us=[0, 0.3, 1], lod={2: (3, 1)}))
    else:
        parts.append(segment('femur_' + sn, Ptr - fdir * (0.03 if LOD == 0 else 0.10), K,
                             lambda t: interp([(0, 0.015), (0.08, 0.044), (0.35, 0.064), (0.75, 0.056), (0.93, 0.045), (1, 0.015)], t),
                             fb, nv=8, nu=10, ext1=0.03 + xo, flat=0.82, up=side_up, mask=APP, lod={1: (5, 3)}))
    tprof = [(0, 0.015), (0.07, 0.032), (0.5, 0.038), (0.92, 0.045), (1, 0.015)]
    if l2:
        parts.append(segment('tibia_' + sn, K, A, lambda t: interp([(0, 0.02), (0.5, 0.045), (1, 0.02)], t),
                             'tibia_' + sn, nv=3, nu=2, ext0=0.03 + xo, ext1=0.02, mask=APP, us=[0, 0.5, 1], lod={2: (3, 1)}))
    else:
        parts.append(segment('tibia_' + sn, K, A, lambda t: interp(tprof, t), 'tibia_' + sn, nv=8, nu=8,
                             ext0=0.025 + xo, ext1=0.015, mask=APP, bend=lambda t: (0, 0.015 * math.sin(math.pi * t)),
                             lod={1: (4, 3)}))
    if LOD:
        return lod_tarsus(i, s, sn, g, parts, bones)
    tdir = (A - K).normalized()
    inner = (tdir.cross(up)).normalized() * (-s)
    if inner.length < 0.5:
        inner = Vector((-s, 0, 0))
    post = (tdir.cross(inner)).normalized()
    spur_base = A - tdir * 0.025 + inner * 0.026
    if i == 1:
        # strigil: curved pectinate spur on the fore tibia + comb on the basitarsus (antenna cleaner)
        sdir = (tdir * 0.8 + inner * 0.25 - post * 0.3).normalized()
        parts.append(segment('strigil_spur_' + sn, spur_base, spur_base + sdir * 0.085,
                             lambda t: interp([(0, 0.006), (0.1, 0.012), (0.6, 0.008), (1, 0.0016)], t),
                             'tibia_' + sn, nv=5, nu=5, ext0=0.015, mask=APP,
                             bend=lambda t: (0.0, -0.012 * t * t)))
        spur_surf = Surface(parts[-1])
        for k in range(5):
            p = spur_base + sdir * (0.025 + 0.0125 * k)
            loc, nor = spur_surf.nearest(p - inner * 0.025)
            parts.append(seta('strigil_tooth', loc, (nor + sdir * 0.3).normalized(), 0.018, 0.0022, 'tibia_' + sn,
                              mask2=(0, 0, 0, 0.6), sink=0.004))
    else:
        sdir = (tdir * 0.85 + inner * 0.35).normalized()
        parts.append(segment('tibial_spur_' + sn, spur_base, spur_base + sdir * 0.07,
                             lambda t: interp([(0, 0.006), (0.1, 0.01), (1, 0.0016)], t),
                             'tibia_' + sn, nv=4, nu=4, ext0=0.015, mask=APP))
    # tibia setae: L. niger has numerous standing setae on the extensor side of the hind tibia
    for t in ((0.15, 0.3, 0.45, 0.6, 0.75, 0.88) if i == 3 else (0.3, 0.6, 0.85)):
        p = K.lerp(A, t)
        outer = (-inner + up * 0.5).normalized()
        d = (outer * 1.2 + tdir * 0.6).normalized()
        parts.append(seta('seta_tibia', p + outer * 0.03, d, 0.05 if i == 3 else 0.04, 0.003, 'tibia_' + sn, sink=0.015))
    parts.append(segment('basitarsus_' + sn, A, A2, lambda t: interp([(0, 0.012), (0.1, 0.025), (0.9, 0.027), (1, 0.012)], t),
                         'tarsus1_' + sn, nv=6, nu=6, ext0=0.025, ext1=0.015, mask=APP))
    if i == 1:
        bdir = (A2 - A).normalized()
        binner = bdir.cross(up).normalized() * (-s)
        for k in range(7):
            p = A + bdir * (0.03 + 0.02 * k) + binner * 0.019
            parts.append(seta('basitarsal_comb', p, (binner + bdir * 0.4 - up * 0.3).normalized(), 0.025, 0.002,
                              'tarsus1_' + sn, mask2=(0, 0, 0, 0.6), sink=0.01))
    p0 = A2
    seg_dir = (T - A2).normalized()
    total = (T - A2).length
    for k, fr in enumerate(TARSO_FRAC):
        p1 = p0 + seg_dir * (fr * total)
        r = 0.023 - 0.0015 * k
        last = k == 3
        prof = [(0, 0.011), (0.15, r), (0.8, r * (1.08 if last else 1.0)), (1, 0.01)]
        parts.append(segment('tarsomere%d_%s' % (k + 2, sn), p0, p1, lambda t, prof=prof: interp(prof, t),
                             'tarsus2_' + sn, nv=6, nu=4, ext0=0.015, ext1=0.01, mask=APP))
        p0 = p1
    side = seg_dir.cross(up).normalized()
    for c in (1, -1):
        cbp = T - seg_dir * 0.01 + side * 0.011 * c
        cdir2 = (seg_dir * 0.8 + side * 0.35 * c - up * 0.12).normalized()
        parts.append(segment('claw_%s_%d' % (sn, c), cbp, cbp + cdir2 * 0.055,
                             lambda t: interp([(0, 0.009), (0.2, 0.0085), (1, 0.0016)], t), 'tarsus2_' + sn,
                             nv=4, nu=5, ext0=0.015, mask=APP, bend=lambda t: (0, -0.014 * t * t)))
    sideX = mirror((1, 0, 0), s)
    bones.append(dict(name='coxa_' + sn, head=B, tail=C, parent='mesosoma', up=sideX))
    bones.append(dict(name='femur_' + sn, head=C, tail=K, parent='coxa_' + sn, up=up))
    bones.append(dict(name='tibia_' + sn, head=K, tail=A, parent='femur_' + sn, up=up))
    bones.append(dict(name='tarsus1_' + sn, head=A, tail=A2, parent='tibia_' + sn, up=up))
    bones.append(dict(name='tarsus2_' + sn, head=A2, tail=T, parent='tarsus1_' + sn, up=up))
    return g


def lod_tarsus(i, s, sn, g, parts, bones):
    """LOD1/2: basitarsus + tarsomeres 2-5 as one tube A -> T, bent at A2, one bone tarsus_XX;
    leg bones femur (coxa base -> knee), tibia, tarsus."""
    B, C, K, A, A2, T = g['B'], g['C'], g['K'], g['A'], g['A2'], g['T']
    up = Vector((0, 0, 1))
    if LOD == 2:
        parts.append(segment('tarsus_' + sn, A, T, lambda t: interp([(0, 0.015), (0.3, 0.03), (1, 0.012)], t),
                             'tarsus_' + sn, nv=3, nu=2, ext0=0.06, ext1=0.0, mask=APP, us=[0, 0.3, 1], lod={2: (3, 1)}))
    else:
        ext0, ext1 = 0.055, 0.01
        axis = T - A
        Lax = axis.length
        M = frame_from_axis(A, axis, up)
        xa, za = M.col[0].xyz, M.col[2].xyz
        l1, l2 = (A2 - A).length, (T - A2).length
        Ltot = Lax + ext0 + ext1

        def poly(y):
            t = max(0.0, min(1.0, y / Lax))
            q = t * (l1 + l2)
            return A.lerp(A2, q / l1) if q <= l1 else A2.lerp(T, (q - l1) / l2)

        def bend(u):
            y = -ext0 + u * Ltot
            off = poly(y) - (A + axis.normalized() * max(0.0, min(Lax, y)))
            return (off.dot(xa), off.dot(za))

        fbr = l1 / (l1 + l2)
        prof = [(0, 0.012), (0.06, 0.025), (fbr * 0.9, 0.027), (fbr + 0.03, 0.02), (fbr + 0.08, 0.023), (0.9, 0.021), (1, 0.01)]
        parts.append(segment('tarsus_' + sn, A, T, lambda t: interp(prof, t), 'tarsus_' + sn,
                             nv=6, nu=10, ext0=ext0, ext1=ext1, mask=APP, bend=bend, lod={1: (4, 4)}))
    bones.append(dict(name='femur_' + sn, head=B, tail=K, parent='mesosoma', up=up))
    bones.append(dict(name='tibia_' + sn, head=K, tail=A, parent='femur_' + sn, up=up))
    bones.append(dict(name='tarsus_' + sn, head=A, tail=T, parent='tibia_' + sn, up=up))
    return g


# ----------------------------------------------------------------------------- load socket
def load_socket():
    """grip point between the mandible tips (armature space, mm) and its frame:
    +Y_local of the socket = forward along the head axis, used to place carried objects"""
    apex = MAND_APEX.copy(); apex.x = 0.0
    p = M_HEAD @ (apex + Vector((0, -0.02, 0.01)))
    fwd = (R_HEAD @ Vector((0, -1, 0))).normalized()
    upv = (R_HEAD @ Vector((0, 0, 1))).normalized()
    return p, fwd, upv


# ----------------------------------------------------------------------------- assemble
def build():
    parts, bones = [], []
    up = Vector((0, 0, 1))
    bones.append(dict(name='mesosoma', head=Vector((0, -0.35, 0.76)), tail=Vector((0, -0.80, 0.76)), parent=None, up=up))
    bones.append(dict(name='head', head=NECK.copy(), tail=M_HEAD @ Vector((0, -0.5, 0)), parent='mesosoma', up=R_HEAD @ up))
    build_mesosoma(parts)
    info, cap = build_head(parts)
    if LOD == 0:
        for s in (1, -1):
            sn = side_name(s)
            art = M_HEAD @ info['mand_' + sn]
            ap = MAND_APEX.copy(); ap.x *= s
            bones.append(dict(name='mandible_' + sn, head=art, tail=M_HEAD @ ap, parent='head', up=R_HEAD @ up))
    for s in (1, -1):
        build_antenna(s, info['socket_' + side_name(s)], parts, bones)
    build_petiole(parts)
    build_gaster(parts)
    if LOD == 0:
        bones.append(dict(name='petiole', head=Vector((0, 0.08, 0.57)), tail=Vector((0, 0.36, 0.60)), parent='mesosoma', up=up))
        bones.append(dict(name='gaster1', head=Vector((0, 0.36, 0.60)), tail=Vector((0, 0.95, 0.76)), parent='petiole', up=up))
        bones.append(dict(name='gaster2', head=Vector((0, 0.95, 0.76)), tail=Vector((0, 1.35, 0.74)), parent='gaster1', up=up))
        bones.append(dict(name='gaster3', head=Vector((0, 1.35, 0.74)), tail=Vector((0, 1.70, 0.70)), parent='gaster2', up=up))
    legs = {}
    for i in (1, 2, 3):
        for s in (1, -1):
            legs['%s%d' % (side_name(s), i)] = build_leg(i, s, parts, bones)
    if LOD:
        mirror_right(parts)
    return parts, bones, legs


def mirror_right(parts):
    """LOD1/2: make every right-side part the exact mirror image of its left twin. The coarse
    3- and 4-sided tubes are otherwise not mirror-symmetric (cross-section orientation and quad
    diagonals follow the local frame), which left small gaps at some right-side joints."""
    by_name = {p.name: p for p in parts}
    for p in parts:
        if '_R' not in p.name:
            continue
        q = by_name.get(p.name.replace('_R', '_L'))
        if q is None or len(q.verts) != len(p.verts):
            continue
        p.verts = [Vector((-v.x, v.y, v.z)) for v in q.verts]
        p.faces = [tuple(reversed(f)) for f in q.faces]
        p.mask, p.mask2 = list(q.mask), list(q.mask2)
        p.fix_orientation()
