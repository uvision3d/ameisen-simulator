"""Geometry helpers for the Lasius niger worker (copied from the queen's qlib.py; LOD levels 0/1/2).

All modelling coordinates are in MILLIMETRES (Blender axes: X = animal's left,
-Y = forward, Z = up). They are converted to metres (factor S) only when the
final mesh / armature is written, so the .blend and the glb are in real metres.
"""
import math
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

S = 0.001          # mm -> m
TAU = 2.0 * math.pi


def se(c, n):
    """signed superellipse power: sign(c)*|c|^(2/n)"""
    return math.copysign(abs(c) ** (2.0 / n), c) if c != 0 else 0.0


def smoothstep(e0, e1, x):
    if e0 == e1:
        return 0.0 if x < e0 else 1.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def interp(table, x):
    """piecewise-linear interpolation in a sorted list of (x, y); clamps."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0) if x1 != x0 else 0
            return y0 + (y1 - y0) * t
    return table[-1][1]


def interp_smooth(table, x):
    """piecewise cubic (smoothstep-blended) interpolation."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0) if x1 != x0 else 0
            t = t * t * (3 - 2 * t)
            return y0 + (y1 - y0) * t
    return table[-1][1]


def catmull(table, x):
    """Catmull-Rom spline through (x, y) points (x sorted), clamped ends."""
    n = len(table)
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]
    for i in range(n - 1):
        if x <= table[i + 1][0]:
            break
    x0, y0 = table[max(i - 1, 0)]
    x1, y1 = table[i]
    x2, y2 = table[i + 1]
    x3, y3 = table[min(i + 2, n - 1)]
    t = (x - x1) / (x2 - x1)
    m1 = (y2 - y0) / (x2 - x0) * (x2 - x1) if x2 != x0 else 0
    m2 = (y3 - y1) / (x3 - x1) * (x2 - x1) if x3 != x1 else 0
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * y1 + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * y2 + (t3 - t2) * m2


class Part:
    """One closed mesh island, rigidly or smoothly bound to bones."""

    def __init__(self, name, verts, faces, bone=None, weights=None, mask=None, mask2=None, kind=''):
        self.name = name
        self.verts = [Vector(v) for v in verts]
        self.faces = [tuple(f) for f in faces]
        self.bone = bone                  # rigid binding
        self.weights = weights            # optional list of {bone: w} per vertex
        n = len(self.verts)
        self.mask = mask if mask is not None else [(0, 0, 0, 0)] * n
        self.mask2 = mask2 if mask2 is not None else [(0, 0, 0, 0)] * n
        self.kind = kind
        self.fix_orientation()

    def signed_volume(self):
        vol = 0.0
        for f in self.faces:
            a = self.verts[f[0]]
            for i in range(1, len(f) - 1):
                b, c = self.verts[f[i]], self.verts[f[i + 1]]
                vol += a.dot(b.cross(c)) / 6.0
        return vol

    def fix_orientation(self):
        if self.signed_volume() < 0:
            self.faces = [tuple(reversed(f)) for f in self.faces]

    def transform(self, M):
        self.verts = [M @ v for v in self.verts]
        self.fix_orientation()
        return self

    def set_mask(self, m):
        self.mask = [tuple(m)] * len(self.verts)
        return self

    def set_mask2(self, m):
        self.mask2 = [tuple(m)] * len(self.verts)
        return self

    def bvh(self):
        return BVHTree.FromPolygons(self.verts, self.faces)

    def bbox(self):
        xs = [v.x for v in self.verts]; ys = [v.y for v in self.verts]; zs = [v.z for v in self.verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


LOD_ON = False      # set by the LOD builds: grid resolutions come from the per-part 'lod' argument
LOD_LEVEL = 0       # 1 = game asset (LOD1), 2 = far LOD (LOD2)


def lod_us(us, nr):
    """pick nr interior rings (plus both poles) evenly by index from the list us"""
    n = len(us) - 1
    if nr + 1 >= n:
        return list(us)
    idx = sorted(set(round(i * n / (nr + 1)) for i in range(nr + 2)))
    return [us[i] for i in idx]


def grid_solid(f, us, nv, v_offset=0.0, lod=None):
    """Closed surface from a function f(u, v)->Vector, u in [0,1] pole..pole,
    v in [0, 2pi). us: increasing list incl. 0 and 1. Returns verts, faces, params.
    lod=(nv, rings) replaces the resolution when LOD_ON is set (low-poly build)."""
    if LOD_ON:
        if isinstance(lod, dict):
            lod = lod.get(LOD_LEVEL, lod.get(1))
        if lod is None:
            lod = (max(4, round(nv * 0.5)), max(2, round((len(us) - 2) * 0.4)))
        nv = lod[0]
        us = lod_us(us, lod[1])
    verts, params = [], []
    verts.append(Vector(f(us[0], 0.0))); params.append((us[0], 0.0))
    rings = us[1:-1]
    for u in rings:
        for j in range(nv):
            v = TAU * j / nv + v_offset
            verts.append(Vector(f(u, v))); params.append((u, v))
    verts.append(Vector(f(us[-1], 0.0))); params.append((us[-1], 0.0))
    faces = []
    nr = len(rings)
    for j in range(nv):
        faces.append((0, 1 + (j + 1) % nv, 1 + j))
    for i in range(nr - 1):
        for j in range(nv):
            a = 1 + i * nv + j
            b = 1 + i * nv + (j + 1) % nv
            c = 1 + (i + 1) * nv + (j + 1) % nv
            d = 1 + (i + 1) * nv + j
            faces.append((a, b, c, d))
    last = len(verts) - 1
    for j in range(nv):
        faces.append((last, 1 + (nr - 1) * nv + j, 1 + (nr - 1) * nv + (j + 1) % nv))
    return verts, faces, params


def uspace(n, power=1.0, ends=0.0):
    """n+1 values 0..1; ends>0 concentrates rings near the poles (rounder caps)."""
    out = []
    for i in range(n + 1):
        t = i / n
        if ends > 0:
            t = (1 - math.cos(math.pi * t)) / 2 * ends + t * (1 - ends)
        out.append(t ** power)
    return out


def frame_from_axis(origin, axis, up=Vector((0, 0, 1))):
    """Matrix whose local Y = axis direction, local Z ~ up, origin at origin."""
    y = Vector(axis).normalized()
    up = Vector(up)
    if abs(y.dot(up.normalized())) > 0.98:
        up = Vector((1, 0, 0)) if abs(y.x) < 0.9 else Vector((0, 1, 0))
    x = y.cross(up).normalized()
    z = x.cross(y).normalized()
    M = Matrix((
        (x.x, y.x, z.x, origin[0]),
        (x.y, y.y, z.y, origin[1]),
        (x.z, y.z, z.z, origin[2]),
        (0, 0, 0, 1)))
    return M


def segment(name, p0, p1, radius_fn, bone, nv=10, nu=10, up=Vector((0, 0, 1)), flat=1.0,
            ext0=0.0, ext1=0.0, bend=None, mask=(0, 0, 0, 0), sq=2.0, us=None, lod=None):
    """Lofted closed tube from p0 to p1 (mm). radius_fn(t)->r for t in [0,1] along
    the extended length (ext0 before p0, ext1 after p1). flat: ratio of the
    'up' radius to the side radius. bend(t)->(dx, dz) local offsets (mm)."""
    p0 = Vector(p0); p1 = Vector(p1)
    axis = p1 - p0
    L = axis.length
    M = frame_from_axis(p0, axis, up)
    Ltot = L + ext0 + ext1

    def f(u, v):
        y = -ext0 + u * Ltot
        r = radius_fn(u)
        x = r * se(math.cos(v), sq)
        z = r * flat * se(math.sin(v), sq)
        if bend:
            dx, dz = bend(u)
            x += dx; z += dz
        return Vector((x, y, z))

    if us is None:
        us = uspace(nu, ends=0.35)
    verts, faces, params = grid_solid(f, us, nv, lod=lod)
    verts = [M @ v for v in verts]
    return Part(name, verts, faces, bone=bone, kind='segment').set_mask(mask)


def ellipsoid(name, center, radii, bone, M=None, nu=10, nv=12, noise=None, mask=(0, 0, 0, 0), lod=None):
    """Ellipsoid, local axes x,y,z with radii; optional rotation matrix M (3x3)."""
    rx, ry, rz = radii

    def f(u, v):
        th = math.pi * u
        p = Vector((rx * math.sin(th) * math.cos(v), -ry * math.cos(th), rz * math.sin(th) * math.sin(v)))
        if noise:
            p = noise(p, u, v)
        return p

    verts, faces, params = grid_solid(f, uspace(nu), nv, lod=lod)
    R = M.to_3x3() if M is not None else Matrix.Identity(3)
    c = Vector(center)
    verts = [c + R @ v for v in verts]
    return Part(name, verts, faces, bone=bone, kind='ellipsoid').set_mask(mask)


def seta(name, root, direction, length, radius, bone, mask2=(0, 0, 0, 1), sink=0.02):
    """A single bristle: thin closed tetrahedron-like cone (3 sides + base)."""
    d = Vector(direction).normalized()
    root = Vector(root) - d * sink
    M = frame_from_axis(root, d)
    pts = []
    for k in range(3):
        a = TAU * k / 3
        pts.append(M @ Vector((radius * math.cos(a), 0, radius * math.sin(a))))
    tip = Vector(root) + d * (length + sink)
    verts = pts + [tip]
    faces = [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)]
    return Part(name, verts, faces, bone=bone, kind='seta').set_mask2(mask2)


def two_bone_knee(C, A, a, b, pole):
    """Analytic knee position for a 2-bone chain C->K->A with lengths a,b."""
    C = Vector(C); A = Vector(A)
    d_vec = A - C
    d = d_vec.length
    d = min(d, (a + b) * 0.999)
    dirv = d_vec.normalized()
    x = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - x * x, 0.0))
    P = Vector(pole)
    perp = (P - dirv * P.dot(dirv)).normalized()
    return C + dirv * x + perp * h


class Surface:
    """Raycast helper on a Part (for placing eyes, ocelli, setae ...)."""

    def __init__(self, part):
        self.part = part
        self.tree = part.bvh()

    def hit(self, origin, direction):
        loc, nor, idx, dist = self.tree.ray_cast(Vector(origin), Vector(direction).normalized())
        if loc is None:
            raise RuntimeError('ray missed %s from %s dir %s' % (self.part.name, tuple(origin), tuple(direction)))
        # make sure normal faces outward relative to ray (ray comes from outside)
        if nor.dot(Vector(direction)) > 0:
            nor = -nor
        return loc, nor.normalized()

    def nearest(self, p):
        loc, nor, idx, dist = self.tree.find_nearest(Vector(p))
        return loc, nor.normalized()


def torus(name, center, normal, R, r, bone, nu=12, nv=6, mask=(0, 0, 0, 0.2)):
    """closed torus ring (manifold), axis along normal"""
    M = frame_from_axis(Vector(center), normal)
    verts, faces = [], []
    for i in range(nu):
        a = TAU * i / nu
        for j in range(nv):
            b = TAU * j / nv
            p = Vector(((R + r * math.cos(b)) * math.cos(a), r * math.sin(b), (R + r * math.cos(b)) * math.sin(a)))
            verts.append(M @ p)
    for i in range(nu):
        for j in range(nv):
            a = i * nv + j
            b = ((i + 1) % nu) * nv + j
            c = ((i + 1) % nu) * nv + (j + 1) % nv
            d = i * nv + (j + 1) % nv
            faces.append((a, b, c, d))
    return Part(name, verts, faces, bone=bone, kind='torus').set_mask(mask)
