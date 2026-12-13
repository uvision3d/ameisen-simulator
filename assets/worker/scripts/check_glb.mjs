// Check a worker glb with the Khronos glTF validator and three.js r169 (GLTFLoader + MeshoptDecoder + AnimationMixer) in Node.
// (copied from the queen's check_glb.mjs; worker clips, load_socket, LOD1/2 without mandible/gaster bones)
// Usage: node check_glb.mjs <worker_lodN.glb> [node_modules dir containing three + gltf-validator] [max bytes, default 2 MiB] [maps, default all4]
// Meshopt-compressed files are decoded with three's MeshoptDecoder.
// (packages: npm i three@0.169.0 gltf-validator  -- in any folder, pass its node_modules path)
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const file = process.argv[2] || 'worker_lod0.glb';
const nm = process.argv[3] || path.resolve('node_modules');
const imp = (p) => import(pathToFileURL(path.join(nm, p)).href);
const THREE = await imp('three/build/three.module.js');
const { GLTFLoader } = await imp('three/examples/jsm/loaders/GLTFLoader.js');
const { MeshoptDecoder } = await imp('three/examples/jsm/libs/meshopt_decoder.module.js');
const maxBytes = +(process.argv[4] || 2 * 1024 * 1024);
const vmod = await imp('gltf-validator/index.js');
const validator = vmod.default ?? vmod;

const buf = fs.readFileSync(file);
const out = { file, bytes: buf.length, errors: [], warnings: [] };
const fail = (m) => { out.errors.push(m); console.log('ERROR', m); };

// ---- Khronos validator
const rep = await validator.validateBytes(new Uint8Array(buf), { maxIssues: 50 });
out.validator = { errors: rep.issues.numErrors, warnings: rep.issues.numWarnings, infos: rep.issues.numInfos,
  messages: rep.issues.messages.filter(m => m.severity <= 1).map(m => `${m.code}: ${m.message} @ ${m.pointer}`) };
if (rep.issues.numErrors) fail('glTF validator errors: ' + rep.issues.numErrors);

// ---- raw glTF JSON: material textures, images, extensions
const jlen = buf.readUInt32LE(12);
const gj = JSON.parse(buf.subarray(20, 20 + jlen).toString('utf8'));
const m0 = gj.materials[0], pbr = m0.pbrMetallicRoughness || {};
out.gltf_material = { name: m0.name, baseColorTexture: !!pbr.baseColorTexture, metallicRoughnessTexture: !!pbr.metallicRoughnessTexture,
  normalTexture: !!m0.normalTexture, occlusionTexture: !!m0.occlusionTexture,
  images: (gj.images || []).map(i => `${i.name} (${i.mimeType}, ${gj.bufferViews[i.bufferView].byteLength} B)`) };
out.extensionsUsed = gj.extensionsUsed || [];
const needMaps = (process.argv[5] || 'baseColorTexture,metallicRoughnessTexture,normalTexture,occlusionTexture').split(',');
for (const k of needMaps)
  if (!out.gltf_material[k]) fail('material lacks ' + k);

// ---- three.js
globalThis.self = globalThis;   // GLTFLoader expects a browser-ish global; textures are skipped in Node
// EXT_texture_webp support probe: pretend the (browser) decoder works; image decoding itself is skipped in Node
if (!globalThis.Image) globalThis.Image = class { set src(v) { setTimeout(() => { this.height = 1; this.onload && this.onload(); }); } };
const origErr = console.error; let texErr = 0;
console.error = (...a) => { if (String(a[0]).includes('texture')) { texErr++; return; } origErr(...a); };
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);
const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
const gltf = await new Promise((res, rej) => loader.parse(ab, '', res, rej));
console.error = origErr;
const scene = gltf.scene;
let skinned = null, tris = 0, verts = 0;
scene.traverse(o => { if (o.isSkinnedMesh) { skinned = o; } if (o.isMesh) { tris += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3; verts += o.geometry.attributes.position.count; } });
out.triangles = tris; out.vertices = verts;
out.bones = skinned ? skinned.skeleton.bones.map(b => b.name) : [];
out.clips = gltf.animations.map(c => ({ name: c.name, duration: +c.duration.toFixed(4), tracks: c.tracks.length }));
out.material = skinned && { name: skinned.material.name, type: skinned.material.type,
  maps: ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap'].filter(k => skinned.material[k] !== null && skinned.material[k] !== undefined) };
out.attributes = skinned && Object.fromEntries(Object.entries(skinned.geometry.attributes).map(([k, a]) => [k, a.array.constructor.name + (a.normalized ? ' (normalized)' : '')]));
if (!skinned) fail('no skinned mesh');

scene.updateMatrixWorld(true);
const v = new THREE.Vector3();
let lowest = null;
function skinnedBox() {
  scene.updateMatrixWorld(true);
  skinned.skeleton.update();
  const box = new THREE.Box3();
  lowest = null;
  const pos = skinned.geometry.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    skinned.applyBoneTransform(i, v);
    v.applyMatrix4(skinned.matrixWorld);
    if (!lowest || v.y < lowest.y) lowest = { i, y: v.y, p: v.toArray().map(mm) };
    box.expandByPoint(v);
  }
  return box;
}
const mm = (x) => +(x * 1000).toFixed(3);
const rest = skinnedBox();
out.bind_box_mm = { min: rest.min.toArray().map(mm), max: rest.max.toArray().map(mm) };
// orientation: mandibles in front (+Z), gaster behind (-Z), up = +Y
const bone = (n) => skinned.skeleton.bones.find(b => b.name === n);
const wp = (n) => bone(n).getWorldPosition(new THREE.Vector3());
const headZ = wp('head').z, backZ = wp('mesosoma').z;
out.forward_axis = headZ > backZ ? '+Z' : '-Z';
if (headZ <= backZ) fail('head does not point to +Z');
// load socket: node 'load_socket', child of the head joint, between the mandible tips
const sock = scene.getObjectByName('load_socket');
if (!sock) fail('no load_socket node');
else {
  out.load_socket = { parent: sock.parent && sock.parent.name, rest_pos_mm: sock.getWorldPosition(new THREE.Vector3()).toArray().map(mm),
    forward_world: new THREE.Vector3(0, 0, 1).applyQuaternion(sock.getWorldQuaternion(new THREE.Quaternion())).toArray().map(x => +x.toFixed(3)) };
  if (!sock.parent || sock.parent.name !== 'head') fail('load_socket is not a child of the head bone');
}
if (wp('scape_L').x <= 0) fail('left antenna is not on +X');
const len = rest.max.z - rest.min.z;
if (rest.min.y < -0.000005) fail('bind pose below ground: ' + mm(rest.min.y));
if (buf.length > maxBytes) fail(`file larger than ${maxBytes} bytes`);
out.max_bytes = maxBytes;

// ---- animations: ground, loop seam, finite values
const mixer = new THREE.AnimationMixer(scene);
out.anim = {};
const allTracks = new Set(gltf.animations.flatMap(c => c.tracks.map(t => t.name)));
for (const clip of gltf.animations) {
  mixer.stopAllAction();
  const act = mixer.clipAction(clip); act.reset().play();
  let minY = 1e9, finite = true, low = null;
  const N = Math.max(8, Math.round(clip.duration * 30));
  const sample = (t) => { mixer.setTime(t); return skinnedBox(); };
  for (let k = 0; k <= N; k++) {
    const b = sample(clip.duration * k / N);
    if (b.min.y < minY) { minY = b.min.y; low = { t: +(clip.duration * k / N).toFixed(3), vertex: lowest.i, pos_mm: lowest.p }; }
    if (![b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z].every(Number.isFinite)) finite = false;
  }
  // seam: compare bone quaternions at t=0 and t=duration (normalised: quantised keys are not exactly unit length)
  mixer.setTime(0); scene.updateMatrixWorld(true);
  const q0 = skinned.skeleton.bones.map(b => b.quaternion.clone().normalize()), p0 = skinned.skeleton.bones.map(b => b.position.clone());
  mixer.setTime(clip.duration - 1e-6); scene.updateMatrixWorld(true);
  let seam = 0, seamP = 0;
  skinned.skeleton.bones.forEach((b, i) => { seam = Math.max(seam, 2 * Math.acos(Math.min(1, Math.abs(b.quaternion.clone().normalize().dot(q0[i])))) * 180 / Math.PI); seamP = Math.max(seamP, b.position.distanceTo(p0[i])); });
  let sockPos = null;
  if (sock) { mixer.setTime(clip.duration * 0.25); scene.updateMatrixWorld(true); sockPos = sock.getWorldPosition(new THREE.Vector3()).toArray().map(mm); }
  out.anim[clip.name] = { duration: clip.duration, tracks: clip.tracks.length, min_y_mm: mm(minY), lowest: low, loop_seam_deg: +seam.toFixed(3), loop_seam_mm: mm(seamP), finite, socket_at_quarter_mm: sockPos };
  // self-contained: every bone property animated in ANY clip must have a track in this clip too
  // (a property that no clip animates stays at its rest value and needs no track)
  const tb = new Set(clip.tracks.map(t => t.name));
  const missing = [...allTracks].filter(n => !tb.has(n));
  if (missing.length) fail(`${clip.name}: tracks missing (not self-contained): ${missing.slice(0, 6)}`);
  if (minY < -0.000005) fail(`${clip.name}: below ground ${mm(minY)} mm`);
  if (seam > 0.5 || seamP > 0.00001) fail(`${clip.name}: loop seam ${seam.toFixed(3)} deg / ${mm(seamP)} mm`);
  if (!finite) fail(`${clip.name}: non-finite values`);
}
for (const n of ['idle', 'walk', 'dig', 'carry', 'groom', 'antennate']) if (!gltf.animations.find(c => c.name === n)) fail('missing clip ' + n);
out.length_mm = mm(len);
console.log(JSON.stringify(out, null, 1));
console.log(out.errors.length ? `FAILED (${out.errors.length} errors)` : 'OK');
process.exit(out.errors.length ? 1 : 0);
