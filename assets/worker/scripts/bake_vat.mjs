// Bake a vertex animation texture (VAT) for the worker LOD1 from the FINAL worker_lod1.glb
// (so the vertex order is exactly the one the GPU sees after meshopt).
// Skinning is evaluated with three.js r169 itself (AnimationMixer + SkinnedMesh.applyBoneTransform).
//
// Usage (from assets/worker/):
//   node scripts/bake_vat.mjs [worker_lod1.glb] [node_modules dir with three@0.169.0] [clips, default walk,idle:15,dig,carry]
//   (name:fps = sample rate per clip; idle moves slowly and is stored at 15 fps to halve its rows)
// Writes vat/worker_lod1_vat.bin and vat/worker_lod1_vat.json (format: see vat/README section in ../README.md).
//
// Format of the .bin (little endian, no header):
//   width  = vertexCount (one texel per vertex, texel x = gl_VertexID)
//   height = sum of clip frames (one row per frame; the duplicate loop end frame is NOT stored, the shader wraps)
//   texel  = 4 x uint16 (RGBA16UI):  R,G,B = position quantised to the bbox (0..65535, model space, metres)
//                                    A     = normal, octahedral 8+8 bit (hi byte = u, lo byte = v)
// The .json holds vertexCount, rows, bbox, clips {rowStart, frames, fps, duration} and per-frame
// transforms of the empty 'load_socket' (model space) so a load can follow the mandibles.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const file = process.argv[2] || 'worker_lod1.glb';
const nm = process.argv[3] || path.resolve('node_modules');
const clipSpecs = (process.argv[4] || 'walk,idle:15,dig,carry').split(',').map(s => { const [n, f] = s.split(':'); return { name: n, fps: +(f || 30) }; });
const imp = (p) => import(pathToFileURL(path.join(nm, p)).href);
const THREE = await imp('three/build/three.module.js');
const { GLTFLoader } = await imp('three/examples/jsm/loaders/GLTFLoader.js');
const { MeshoptDecoder } = await imp('three/examples/jsm/libs/meshopt_decoder.module.js');

globalThis.self = globalThis;
if (!globalThis.Image) globalThis.Image = class { set src(v) { setTimeout(() => { this.height = 1; this.onload && this.onload(); }); } };
const origErr = console.error;
console.error = (...a) => { if (String(a[0]).includes('texture')) return; origErr(...a); };
const buf = fs.readFileSync(file);
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);
const gltf = await new Promise((res, rej) => loader.parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), '', res, rej));
console.error = origErr;

const scene = gltf.scene;
let mesh = null, socket = null;
scene.traverse(o => { if (o.isSkinnedMesh) mesh = o; if (o.name === 'load_socket') socket = o; });
const geo = mesh.geometry;
const N = geo.attributes.position.count;
const nrmAttr = geo.attributes.normal;
const mixer = new THREE.AnimationMixer(scene);

// ---- sample all frames
const clips = {};
let rows = 0;
const frames = [];          // [{pos Float32Array(3N), nrm Float32Array(3N)}]
const sockets = [];
const v = new THREE.Vector3(), n = new THREE.Vector3();
const skinM = new THREE.Matrix4(), tmpM = new THREE.Matrix4();
const bones = mesh.skeleton.bones, inv = mesh.skeleton.boneInverses;
const si = geo.attributes.skinIndex, sw = geo.attributes.skinWeight;
const nmat = new THREE.Matrix3();
for (const { name, fps: FPS } of clipSpecs) {
  const clip = gltf.animations.find(c => c.name === name);
  if (!clip) throw new Error('clip missing: ' + name);
  const count = Math.round(clip.duration * FPS);          // frames 0..count-1, frame count == frame 0
  clips[name] = { rowStart: rows, frames: count, fps: FPS, duration: +clip.duration.toFixed(6) };
  mixer.stopAllAction();
  const act = mixer.clipAction(clip); act.reset().play();
  for (let f = 0; f < count; f++) {
    mixer.setTime(f / FPS);
    scene.updateMatrixWorld(true);
    const pos = new Float32Array(3 * N), nrm = new Float32Array(3 * N);
    for (let i = 0; i < N; i++) {
      v.fromBufferAttribute(geo.attributes.position, i);
      mesh.applyBoneTransform(i, v);                         // skinned, mesh-local
      v.applyMatrix4(mesh.matrixWorld);                      // model space (gltf.scene root)
      pos.set([v.x, v.y, v.z], 3 * i);
      // normal: weighted bone matrices (same blend as the vertex shader), then mesh world rotation
      skinM.set(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
      for (let k = 0; k < 4; k++) {
        const w = sw.getComponent(i, k); if (!w) continue;
        const b = si.getComponent(i, k);
        tmpM.multiplyMatrices(bones[b].matrixWorld, inv[b]);
        for (let e = 0; e < 16; e++) skinM.elements[e] += w * tmpM.elements[e];
      }
      tmpM.multiplyMatrices(mesh.bindMatrixInverse, skinM).multiply(mesh.bindMatrix).premultiply(mesh.matrixWorld);
      nmat.getNormalMatrix(tmpM);
      n.fromBufferAttribute(nrmAttr, i).applyMatrix3(nmat).normalize();
      nrm.set([n.x, n.y, n.z], 3 * i);
    }
    frames.push({ pos, nrm });
    if (socket) {
      const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
      socket.matrixWorld.decompose(p, q, s);
      sockets.push([...p.toArray().map(x => +x.toFixed(7)), ...q.toArray().map(x => +x.toFixed(6))]);
    }
    rows++;
  }
}

// ---- quantise
const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
for (const fr of frames) for (let i = 0; i < N; i++) for (let c = 0; c < 3; c++) {
  const x = fr.pos[3 * i + c]; if (x < min[c]) min[c] = x; if (x > max[c]) max[c] = x;
}
const pad = 1e-6;
for (let c = 0; c < 3; c++) { min[c] -= pad; max[c] += pad; }
const tex = new Uint16Array(4 * N * rows);
const oct = (x, y, z) => {
  const l = Math.abs(x) + Math.abs(y) + Math.abs(z);
  let u = x / l, w = y / l;
  if (z < 0) { const ou = u; u = (1 - Math.abs(w)) * Math.sign(ou || 1); w = (1 - Math.abs(ou)) * Math.sign(w || 1); }
  return [Math.round((u * 0.5 + 0.5) * 255), Math.round((w * 0.5 + 0.5) * 255)];
};
const unoct = (a, b) => {
  let x = a / 255 * 2 - 1, y = b / 255 * 2 - 1; const z = 1 - Math.abs(x) - Math.abs(y);
  if (z < 0) { const ox = x; x = (1 - Math.abs(y)) * Math.sign(ox || 1); y = (1 - Math.abs(ox)) * Math.sign(y || 1); }
  const l = Math.hypot(x, y, z); return [x / l, y / l, z / l];
};
let errP = 0, errN = 0;
frames.forEach((fr, r) => {
  for (let i = 0; i < N; i++) {
    const o = 4 * (r * N + i);
    for (let c = 0; c < 3; c++) {
      const q = Math.round((fr.pos[3 * i + c] - min[c]) / (max[c] - min[c]) * 65535);
      tex[o + c] = q;
      errP = Math.max(errP, Math.abs(min[c] + q / 65535 * (max[c] - min[c]) - fr.pos[3 * i + c]));
    }
    const [a, b] = oct(fr.nrm[3 * i], fr.nrm[3 * i + 1], fr.nrm[3 * i + 2]);
    tex[o + 3] = (a << 8) | b;
    const d = unoct(a, b);
    errN = Math.max(errN, Math.acos(Math.min(1, d[0] * fr.nrm[3 * i] + d[1] * fr.nrm[3 * i + 1] + d[2] * fr.nrm[3 * i + 2])) * 180 / Math.PI);
  }
});

const outDir = path.join(path.dirname(path.resolve(file)), 'vat');
fs.mkdirSync(outDir, { recursive: true });
const base = path.basename(file, '.glb') + '_vat';
fs.writeFileSync(path.join(outDir, base + '.bin'), Buffer.from(tex.buffer));
const meta = {
  source: path.basename(file), format: 'RGBA16UI', width: N, height: rows, vertexCount: N, rows,
  position: 'RGB = uint16 quantised to bboxMin..bboxMax (model space of gltf.scene, metres, +Y up, +Z forward)',
  normal: 'A = octahedral normal, hi byte u, lo byte v (0..255 -> -1..1)',
  bboxMin: min.map(x => +x.toFixed(7)), bboxMax: max.map(x => +x.toFixed(7)),
  clips, loop: 'frame index wraps inside each clip (last stored frame -> first)',
  socket: socket ? { name: 'load_socket', perRow: '[px,py,pz, qx,qy,qz,qw] model space, local +Z = forward, +Y = up', rows: sockets } : null,
  quantisation_error: { position_mm: +(errP * 1000).toFixed(5), normal_deg: +errN.toFixed(3) },
};
fs.writeFileSync(path.join(outDir, base + '.json'), JSON.stringify(meta));
console.log(JSON.stringify({ vertexCount: N, rows, clips, bytes: tex.byteLength, quantisation_error: meta.quantisation_error }));
