// Worker VAT (vertex animation texture) for many ants in ONE draw call: InstancedMesh + RGBA16UI texture.
// three.js r169 (WebGL2). Data: worker_lod1_vat.bin / .json, baked by scripts/bake_vat.mjs from worker_lod1.glb.
//
//   import * as THREE from 'three';
//   import { createWorkerVAT } from './worker_vat.js';
//   const gltf = await loader.loadAsync('worker_lod1.glb');                      // GLTFLoader + MeshoptDecoder
//   const meta = await (await fetch('vat/worker_lod1_vat.json')).json();
//   const bin  = await (await fetch('vat/worker_lod1_vat.bin')).arrayBuffer();
//   const vat  = createWorkerVAT(THREE, gltf, bin, meta, 500);                    // up to 500 ants
//   scene.add(vat.mesh);
//   vat.setInstance(i, matrix4, 'walk', { speed: v_mm_s / 3.5, phase: Math.random() * 10 });
//   vat.count = n;                                                                // ants actually drawn
//   // every frame:  vat.update(clock.getElapsedTime());
//   // load in the mandibles:  vat.socket(i, time, targetMatrix4)  (model matrix of the load_socket)
//
// Units: the model is in metres at real size (+Y up, +Z forward, origin on the ground). The app uses
// 1 unit = 120 mm, so scale instance matrices by 1/0.12 (or put the InstancedMesh in a scaled group).
// Clips per instance: walk, idle, dig, carry (looping). walk at speed 1 = 3.5 mm/s.

export function createWorkerVAT(THREE, gltf, bin, meta, maxCount = 256) {
  let src = null;
  gltf.scene.traverse(o => { if (o.isSkinnedMesh && !src) src = o; });
  if (!src) throw new Error('worker VAT: no skinned mesh in gltf');
  if (src.geometry.attributes.position.count !== meta.vertexCount)
    throw new Error('worker VAT: vertex count mismatch (bake the VAT from this very glb)');

  // geometry: same vertex order as the glb, without skinning; tangents dropped (normal map then uses
  // screen-space derivatives, because the VAT normals rotate per frame)
  const geo = src.geometry.clone();
  for (const k of ['skinIndex', 'skinWeight', 'tangent']) geo.deleteAttribute(k);
  geo.boundingBox = new THREE.Box3(new THREE.Vector3(...meta.bboxMin), new THREE.Vector3(...meta.bboxMax));
  geo.boundingSphere = geo.boundingBox.getBoundingSphere(new THREE.Sphere());

  const tex = new THREE.DataTexture(new Uint16Array(bin), meta.width, meta.height,
    THREE.RGBAIntegerFormat, THREE.UnsignedShortType);
  tex.internalFormat = 'RGBA16UI';
  tex.minFilter = tex.magFilter = THREE.NearestFilter;
  tex.generateMipmaps = false; tex.flipY = false; tex.needsUpdate = true;

  const uniforms = {
    uVat: { value: tex },
    uVatMin: { value: new THREE.Vector3(...meta.bboxMin) },
    uVatMax: { value: new THREE.Vector3(...meta.bboxMax) },
    uVatTime: { value: 0 },
  };

  const VAT_HEAD = /* glsl */`
    uniform highp usampler2D uVat;
    uniform vec3 uVatMin, uVatMax;
    uniform float uVatTime;
    attribute vec4 vatAnim;               // rowStart, frames, fps * speed, phase (s)
    vec3 vatPos(int row) {
      uvec4 t = texelFetch(uVat, ivec2(gl_VertexID, row), 0);
      return uVatMin + vec3(t.xyz) / 65535.0 * (uVatMax - uVatMin);
    }
    vec3 vatNrm(int row) {
      uint a = texelFetch(uVat, ivec2(gl_VertexID, row), 0).w;
      vec2 e = vec2(float(a >> 8u), float(a & 255u)) / 255.0 * 2.0 - 1.0;
      vec3 n = vec3(e, 1.0 - abs(e.x) - abs(e.y));
      if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.y >= 0.0 ? 1.0 : -1.0);
      return normalize(n);
    }
    void vatFrame(out int r0, out int r1, out float a) {
      float frames = vatAnim.y;
      float f = mod((uVatTime + vatAnim.w) * vatAnim.z, frames);
      float i0 = floor(f);
      a = f - i0;
      r0 = int(vatAnim.x + i0);
      r1 = int(vatAnim.x + mod(i0 + 1.0, frames));
    }
  `;
  const patchPos = (sh) => {
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\n' + VAT_HEAD)
      .replace('#include <begin_vertex>', `
        int vr0, vr1; float va; vatFrame(vr0, vr1, va);
        vec3 transformed = mix(vatPos(vr0), vatPos(vr1), va);
        #ifdef USE_ALPHAHASH
          vPosition = vec3(position);
        #endif`);
  };
  const onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, uniforms);
    patchPos(sh);
    sh.vertexShader = sh.vertexShader.replace('#include <beginnormal_vertex>', `
        int nr0, nr1; float na; vatFrame(nr0, nr1, na);
        vec3 objectNormal = normalize(mix(vatNrm(nr0), vatNrm(nr1), na));`);
  };

  const material = src.material.clone();
  material.onBeforeCompile = onBeforeCompile;
  material.customProgramCacheKey = () => 'worker-vat';
  const depthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
  depthMaterial.onBeforeCompile = (sh) => { Object.assign(sh.uniforms, uniforms); patchPos(sh); };
  depthMaterial.customProgramCacheKey = () => 'worker-vat-depth';

  const anim = new THREE.InstancedBufferAttribute(new Float32Array(4 * maxCount), 4);
  anim.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('vatAnim', anim);
  const mesh = new THREE.InstancedMesh(geo, material, maxCount);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.customDepthMaterial = depthMaterial;
  mesh.frustumCulled = false;          // instances move: either this, or call mesh.computeBoundingSphere()
  mesh.name = 'WorkerVAT';

  const clips = meta.clips;
  const vat = {
    mesh, material, depthMaterial, texture: tex, meta,
    get count() { return mesh.count; },
    set count(n) { mesh.count = Math.min(n, maxCount); },
    clipNames: Object.keys(clips),
    setInstance(i, matrix, clip = 'idle', { speed = 1, phase = 0 } = {}) {
      const c = clips[clip];
      if (!c) throw new Error('worker VAT: unknown clip ' + clip);
      if (matrix) { mesh.setMatrixAt(i, matrix); mesh.instanceMatrix.needsUpdate = true; }
      anim.setXYZW(i, c.rowStart, c.frames, c.fps * speed, phase);
      anim.needsUpdate = true;
    },
    update(time) { uniforms.uVatTime.value = time; },
    // load_socket of instance i at `time` (same timing as the shader) -> model matrix in target
    socket(i, time, target = new THREE.Matrix4()) {
      const rowStart = anim.getX(i), frames = anim.getY(i), rate = anim.getZ(i), phase = anim.getW(i);
      let f = ((time + phase) * rate) % frames; if (f < 0) f += frames;
      const i0 = Math.floor(f), a = f - i0, rows = meta.socket.rows;
      const s0 = rows[rowStart + i0], s1 = rows[rowStart + (i0 + 1) % frames];
      const p = new THREE.Vector3(s0[0], s0[1], s0[2]).lerp(new THREE.Vector3(s1[0], s1[1], s1[2]), a);
      const q = new THREE.Quaternion(s0[3], s0[4], s0[5], s0[6]).slerp(new THREE.Quaternion(s1[3], s1[4], s1[5], s1[6]), a);
      const m = new THREE.Matrix4(); mesh.getMatrixAt(i, m);
      return target.compose(p, q, new THREE.Vector3(1, 1, 1)).premultiply(m);
    },
    dispose() { geo.dispose(); material.dispose(); depthMaterial.dispose(); tex.dispose(); },
  };
  return vat;
}
