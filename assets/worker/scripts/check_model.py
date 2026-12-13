"""Worker mesh / rig / animation checks (copied from the queen's check_model.py; worker
sizes, LOD0/1/2, worker clips). Run on worker.blend, worker_lod1.blend or worker_lod2.blend.
Options after "--": anim joints step=2 jstep=5 clips=walk,dig
Mesh / rig / animation checks.
  blender -b queen.blend -P scripts/check_model.py -- [anim] [step=2]
Prints a report and writes renders/../checks/check_report.json (in the asset folder).
Checks: closed manifold islands, outward normals (signed volume), degenerate faces,
loose geometry, floating islands (island contact graph connected), weights (every
vertex weighted, sums = 1), proportions, ground clearance; with 'anim': per clip and
sampled frame new island intersections (penetrations), ground penetration, loop seam.
"""
import bpy, bmesh, sys, os, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OPT = {a.split('=')[0]: (a.split('=')[1] if '=' in a else True) for a in argv}
mm = 1000.0
obj = bpy.data.objects['Worker']
rig = bpy.data.objects['Worker_Rig']
meta = json.loads(obj['parts'])
report = {'errors': [], 'warnings': [], 'info': {}}


def err(msg):
    report['errors'].append(msg); print('ERROR', msg)


def warn(msg):
    report['warnings'].append(msg); print('WARN', msg)


def info(k, v):
    report['info'][k] = v; print('INFO', k, v)


me = obj.data
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
isl = np.zeros(len(me.vertices), np.int32)
me.attributes['island'].data.foreach_get('value', isl)

# ---------------------------------------------------------------- topology
nonman = [e for e in bm.edges if not e.is_manifold]
boundary = [e for e in bm.edges if e.is_boundary]
wire = [e for e in bm.edges if e.is_wire]
loose_v = [v for v in bm.verts if not v.link_faces]
degenerate = [f for f in bm.faces if f.calc_area() < 1e-16]
info('verts', len(bm.verts)); info('faces', len(bm.faces))
info('triangles', sum(len(f.verts) - 2 for f in bm.faces))
if nonman: err('%d non-manifold edges' % len(nonman))
if boundary: err('%d boundary (open) edges' % len(boundary))
if wire or loose_v: err('%d wire edges, %d loose verts' % (len(wire), len(loose_v)))
if degenerate: err('%d degenerate faces (area < 1e-10 mm2)' % len(degenerate))
# islands from topology must match parts
vis = [False] * len(bm.verts)
topo_islands = 0
for v in bm.verts:
    if vis[v.index]:
        continue
    topo_islands += 1
    stack = [v]; vis[v.index] = True
    while stack:
        a = stack.pop()
        for e in a.link_edges:
            b = e.other_vert(a)
            if not vis[b.index]:
                vis[b.index] = True; stack.append(b)
info('islands', topo_islands)
if topo_islands != len(meta):
    err('topological islands %d != parts %d' % (topo_islands, len(meta)))
# orientation per island: signed volume must be positive and normals consistent
vol = np.zeros(len(meta))
for f in bm.faces:
    i = isl[f.verts[0].index]
    a = f.verts[0].co
    for k in range(1, len(f.verts) - 1):
        vol[i] += a.dot(f.verts[k].co.cross(f.verts[k + 1].co)) / 6.0
flipped = [meta[i]['name'] for i in range(len(meta)) if vol[i] <= 0]
if flipped: err('inward normals / zero volume: %s' % flipped[:10])
inconsistent = 0
bad_islands = set()
for e in bm.edges:
    if len(e.link_faces) == 2:
        f1, f2 = e.link_faces
        # consistent winding: the edge is traversed in opposite directions
        def dirn(f):
            for l in f.loops:
                if l.edge == e:
                    return l.vert
        if dirn(f1) == dirn(f2):
            inconsistent += 1
            bad_islands.add(meta[isl[e.verts[0].index]]['name'])
if inconsistent: err('%d edges with inconsistent face winding in %s' % (inconsistent, sorted(bad_islands)[:10]))
info('flipped_islands', len(flipped))

# ---------------------------------------------------------------- weights
dvert_groups = {g.index: g.name for g in obj.vertex_groups}
bone_names = {b.name for b in rig.data.bones}
bad_w = 0
for v in me.vertices:
    s = sum(g.weight for g in v.groups)
    if abs(s - 1.0) > 1e-3 or any(dvert_groups[g.group] not in bone_names for g in v.groups):
        bad_w += 1
if bad_w: err('%d vertices with weight sum != 1 or unknown group' % bad_w)
info('bones', len(rig.data.bones))


# ---------------------------------------------------------------- island geometry
def island_coords(coords):
    out = {}
    for i, m in enumerate(meta):
        out[i] = coords[m['start']:m['start'] + m['count']]
    return out


faces_by_island = {i: [] for i in range(len(meta))}
for f in me.polygons:
    i = isl[f.vertices[0]]
    s = meta[i]['start']
    faces_by_island[i].append([vi - s for vi in f.vertices])


def build_trees(coords):
    trees, boxes = {}, {}
    for i, m in enumerate(meta):
        c = coords[m['start']:m['start'] + m['count']]
        trees[i] = BVHTree.FromPolygons([Vector(p) for p in c], faces_by_island[i])
        boxes[i] = (c.min(0), c.max(0))
    return trees, boxes


def overlaps(trees, boxes, pad=0.0):
    pairs = set()
    n = len(meta)
    keys = list(range(n))
    mins = np.array([boxes[i][0] for i in keys]); maxs = np.array([boxes[i][1] for i in keys])
    for a in range(n):
        cand = np.where(np.all(mins[a + 1:] <= maxs[a] + pad, 1) & np.all(maxs[a + 1:] >= mins[a] - pad, 1))[0] + a + 1
        for b in cand:
            if trees[a].overlap(trees[b]):
                pairs.add((a, int(b)))
    return pairs


co = np.zeros(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3).astype(np.float64)
trees, boxes = build_trees(co)
rest_pairs = overlaps(trees, boxes)
# contact graph: islands touching (overlap) or nearly touching (< 2 um)
adj = {i: set() for i in range(len(meta))}
for a, b in rest_pairs:
    adj[a].add(b); adj[b].add(a)
for i in range(len(meta)):
    if not adj[i]:
        # check near contact
        c = co[meta[i]['start']:meta[i]['start'] + meta[i]['count']]
        best = 1e9
        for j in range(len(meta)):
            if j == i:
                continue
            for p in c[::max(1, len(c) // 30)]:
                r = trees[j].find_nearest(Vector(p))
                if r[0] is not None:
                    best = min(best, r[3])
        if best > 2e-6:
            err('floating island %s (gap %.4f mm)' % (meta[i]['name'], best * mm))
seen = {0}; stack = [0]
while stack:
    a = stack.pop()
    for b in adj[a]:
        if b not in seen:
            seen.add(b); stack.append(b)
if len(seen) != len(meta):
    err('contact graph not connected: %d of %d islands reachable: %s' % (len(seen), len(meta),
        [meta[i]['name'] for i in range(len(meta)) if i not in seen][:12]))
info('rest_contact_pairs', len(rest_pairs))


# ---------------------------------------------------------------- proportions
def bbox_of(prefixes):
    idx = [i for i, m in enumerate(meta) if m['name'].startswith(prefixes)]
    c = np.concatenate([co[meta[i]['start']:meta[i]['start'] + meta[i]['count']] for i in idx])
    return c.min(0) * mm, c.max(0) * mm


LOD1 = any(m['name'].startswith('tarsus_') for m in meta)     # low-poly game assets (LOD1 or LOD2)
LOD2 = LOD1 and not any(m['name'].startswith('coxa_') for m in meta)
LODN = 2 if LOD2 else 1 if LOD1 else 0
info('lod', LODN)
hmin, hmax = bbox_of(('head_capsule',))
emin, emax = bbox_of(('eye_',)) if LODN < 2 else (hmin, hmax)
mmin, mmax = bbox_of(('mesosoma',))
gmin, gmax = bbox_of(('gaster',))
amin, amax = bbox_of(('mandible',))
allmin, allmax = co.min(0) * mm, co.max(0) * mm
body_len = gmax[1] - amin[1]
info('head_width_mm(with eyes)', round(emax[0] - emin[0], 3))
info('head_capsule_width_mm', round(hmax[0] - hmin[0], 3))
info('head_length_mm', round(hmax[1] - hmin[1], 3))
info('mesosoma_length_mm', round(mmax[1] - mmin[1], 3))
info('mesosoma_width_mm', round(mmax[0] - mmin[0], 3))
info('mesosoma_height_mm', round(mmax[2] - mmin[2], 3))
info('gaster_length_mm', round(gmax[1] - gmin[1], 3))
info('gaster_width_mm', round(gmax[0] - gmin[0], 3))
info('gaster_height_mm', round(gmax[2] - gmin[2], 3))
info('total_length_mandible_to_gaster_mm', round(body_len, 3))
info('overall_bbox_mm', [round(x, 2) for x in list(allmin) + list(allmax)])
info('min_z_mm', round(allmin[2], 4))
# Lasius niger worker (Seifert 2018): CW ~0.8-0.95 mm, CL/CW ~1.07, Weber length ~1.2-1.4 mm, TL 3.5-4.5 mm
for nm, lo, hi, val in (('head width', 0.80, 0.97, emax[0] - emin[0]), ('mesosoma length', 1.20, 1.45, mmax[1] - mmin[1]),
                        ('gaster length', 1.20, 1.65, gmax[1] - gmin[1]), ('gaster width', 0.9, 1.2, gmax[0] - gmin[0]),
                        ('total length', 3.6, 4.4, body_len), ('mesosoma width', 0.5, 0.7, mmax[0] - mmin[0])):
    if not lo <= val <= hi:
        err('%s %.2f mm outside %.2f..%.2f' % (nm, val, lo, hi))
# ground: claws touch (z ~ 0), nothing below ground, body clear of ground
if allmin[2] < -0.005:   # claws touch the ground (tolerance 5 um)
    err('geometry below ground: min z %.3f mm' % allmin[2])
for prefix, minclear in (('gaster', 0.15), ('mesosoma', 0.3), ('head_capsule', 0.2), ('flagellomere', 0.04)):
    lo, hi = bbox_of((prefix,))
    if lo[2] < minclear:
        err('%s too low: %.3f mm < %.2f' % (prefix, lo[2], minclear))
    info('min_z_' + prefix, round(lo[2], 3))
for leg in ('L1', 'L2', 'L3', 'R1', 'R2', 'R3'):
    lo, hi = bbox_of(('tarsus_' + leg,) if LOD1 else ('claw_' + leg,))
    if lo[2] > (0.03 if LOD1 else 0.012):    # LOD1/2 have no claws: the tarsus tube must be near the ground
        err('leg %s foot does not reach the ground (%.3f mm)' % (leg, lo[2]))
    info('foot_min_z_' + leg, round(lo[2], 4))
# support polygon: centre of mass (approx: volume-weighted island centroids) inside the feet hull
tot = 0; cm = np.zeros(3)
for i, m in enumerate(meta):
    c = co[m['start']:m['start'] + m['count']]
    cm += c.mean(0) * max(vol[i], 0); tot += max(vol[i], 0)
cm /= tot
feet = []
for leg in ('L1', 'L2', 'L3', 'R3', 'R2', 'R1'):
    lo, hi = bbox_of(('tarsus_' + leg,) if LOD1 else ('tarsomere5_' + leg,))
    if LOD1:
        idx = [i for i, m in enumerate(meta) if m['name'] == 'tarsus_' + leg][0]
        c = co[meta[idx]['start']:meta[idx]['start'] + meta[idx]['count']]
        tip = c[np.argmax(np.linalg.norm(c[:, :2], axis=1))] * mm      # outermost point = tip
        lo = hi = tip
    feet.append(((lo + hi) / 2)[:2])
info('centre_of_mass_mm', [round(x, 3) for x in cm * mm])


def inside(p, poly):
    n = len(poly); c = False
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


if not inside(cm[:2] * mm, feet):
    err('centre of mass outside the support polygon')

# ---------------------------------------------------------------- animation
def bone_of(i):
    return meta[i]['bone']


parent = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}


def related(a, b):
    ba, bb = bone_of(a), bone_of(b)
    if 'blend' in (ba, bb):
        other = bb if ba == 'blend' else ba
        return other in ('petiole', 'gaster1', 'gaster2', 'gaster3', 'blend')
    return ba == bb or parent.get(ba) == bb or parent.get(bb) == ba


def eval_coords():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    m = ev.to_mesh()
    c = np.zeros(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get('co', c)
    ev.to_mesh_clear()
    return (np.array(obj.matrix_world)[:3, :3] @ c.reshape(-1, 3).T).T + np.array(obj.matrix_world)[:3, 3]


DIRS = [Vector((0.5773, 0.5774, 0.5773)), Vector((-0.31, 0.83, -0.46)).normalized(), Vector((0.72, -0.41, -0.56)).normalized()]


def _parity(o, d, tree):
    hits = 0
    for _ in range(64):
        loc, nor, idx, dist = tree.ray_cast(o, d)
        if loc is None:
            break
        hits += 1
        o = loc + d * 1e-9
    return hits % 2 == 1


def is_inside(p, tree):
    """ray parity test (closed island), majority of 3 directions"""
    o = Vector(p)
    return sum(_parity(o, d, tree) for d in DIRS) >= 2


def depth(c, i, tree_other):
    """max depth (m) of island i's vertices inside the other island"""
    best = 0.0
    for p in c[meta[i]['start']:meta[i]['start'] + meta[i]['count']]:
        loc, nor, idx, dist = tree_other.find_nearest(Vector(p))
        if loc is not None and (Vector(p) - loc).dot(nor) > 0:
            continue                      # clearly outside (in front of the nearest face)
        if loc is not None and dist > best and is_inside(p, tree_other):
            best = dist
    return best


CONTACT_OK = 0.0
rest_depth = {}
if OPT.get('joints'):
    for (a, b) in rest_pairs:
        rest_depth[(a, b)] = max(depth(co, a, trees[b]), depth(co, b, trees[a]))          # contact tolerance (mm) for pairs declared as intended contact
if OPT.get('anim'):
    step = int(OPT.get('step', 2))
    sc = bpy.context.scene
    rig.animation_data_create()
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    res = {}
    allowed_extra = OPT.get('allow', '')
    for act in bpy.data.actions:
        if act.name.startswith(('Worker_Procedural',)) or (OPT.get('clips') and act.name not in OPT['clips'].split(',')):
            continue
        rig.animation_data.action = act
        f0, f1 = [int(x) for x in act.frame_range]
        new_pen = {}
        minz = 1e9
        low_part = ''
        for f in list(range(f0, f1 + 1, step)) + [f1]:
            sc.frame_set(f)
            c = eval_coords()
            zi = int(np.argmin(c[:, 2]))
            if c[zi, 2] * mm < minz:
                minz = c[zi, 2] * mm
                low_part = meta[int(isl[zi])]['name'] + '@%d' % f
            tr, bx = build_trees(c)
            pairs = overlaps(tr, bx)
            for a, b in pairs - rest_pairs:
                if related(a, b):
                    continue
                key = '%s x %s' % (meta[a]['name'], meta[b]['name'])
                dep = max(depth(c, a, tr[b]), depth(c, b, tr[a]))
                new_pen.setdefault(key, []).append((f, round(dep * mm, 4)))
        # joints: islands that already touch at rest must not sink deeper into each other
        if OPT.get('joints'):
            jw = {}
            for f in list(range(f0, f1 + 1, int(OPT.get('jstep', 5)))):
                sc.frame_set(f)
                c = eval_coords()
                tr, bx = build_trees(c)
                for (a, b) in rest_pairs:
                    if meta[a]['kind'] == 'seta' or meta[b]['kind'] == 'seta':
                        continue
                    d = max(depth(c, a, tr[b]), depth(c, b, tr[a]))
                    extra = d - rest_depth[(a, b)]
                    if extra > jw.get((a, b), (0, 0))[0]:
                        jw[(a, b)] = (extra, f)
            worst = sorted(jw.items(), key=lambda kv: -kv[1][0])[:6]
            print('   joint sink worst:', [(meta[a]['name'], meta[b]['name'], round(e * mm, 4), f) for (a, b), (e, f) in worst])
            res[act.name + '_joints'] = [(meta[a]['name'], meta[b]['name'], round(e * mm, 4), f) for (a, b), (e, f) in worst]
            for (a, b), (e, f) in worst:
                if e * mm > 0.06:
                    err('%s: joint %s/%s sinks %.3f mm deeper than at rest (frame %d)' % (act.name, meta[a]['name'], meta[b]['name'], e * mm, f))
        # loop seam: first and last frame poses equal
        sc.frame_set(f0); c0 = eval_coords()
        sc.frame_set(f1); c1 = eval_coords()
        seam = float(np.abs(c0 - c1).max() * mm)
        res[act.name] = dict(frames=[f0, f1], min_z_mm=round(minz, 4), lowest=low_part, loop_seam_mm=round(seam, 5))
        print('ANIM', act.name, f0, f1, 'minz %.3f (%s)' % (minz, low_part), 'seam %.5f mm' % seam, 'penetrations', len(new_pen))
        for k, v in list(new_pen.items())[:60]:
            print('   PEN', k, 'frames', [f for f, _ in v][:6], 'max depth %.4f mm' % max(d for _, d in v))
        maxdep = max([d for v in new_pen.values() for (_, d) in v] or [0])
        res_pen = {k: max(d for _, d in v) for k, v in new_pen.items()}
        contact = {k: d for k, d in res_pen.items() if act.name == 'groom' and 'flagellomere' in k and k.endswith(('_L1', 'strigil_tooth', 'basitarsal_comb', 'strigil_spur_L1')) }
        hard = {k: d for k, d in res_pen.items() if k not in contact}
        print('   max depth %.4f mm, intended strigil contacts %d (max %.4f mm)' % (maxdep, len(contact), max(contact.values() or [0])))
        if hard:
            err('%s: %d intersecting island pairs (max depth %.4f mm)' % (act.name, len(hard), max(hard.values())))
        # intended contact antenna <-> strigil; LOD1 (straight merged funiculus tube, hexagonal leg) 0.03 mm
        clim = 0.02 if LOD1 else 0.012
        if contact and max(contact.values()) > clim:
            err('%s: antenna/strigil contact deeper than %.2f mm (%.4f)' % (act.name, clim, max(contact.values())))
        res[act.name]['contact_depth_mm'] = contact
        res[act.name]['penetrations'] = hard
        if minz < -0.005:
            err('%s: geometry below ground (%.3f mm)' % (act.name, minz))
        if seam > 0.001:
            err('%s: loop not seamless (%.4f mm)' % (act.name, seam))
    report['animations'] = res

os.makedirs(os.path.join(ROOT, 'checks'), exist_ok=True)
with open(os.path.join(ROOT, 'checks', 'check_report_lod%d%s.json' % (LODN, '_anim' if OPT.get('anim') else '')), 'w') as fh:
    json.dump(report, fh, indent=1)
print('SUMMARY errors=%d warnings=%d' % (len(report['errors']), len(report['warnings'])))
