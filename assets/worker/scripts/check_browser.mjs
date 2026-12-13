// Browser check in Chromium (headless, SwiftShader WebGL2): three.js r169 GLTFLoader + MeshoptDecoder load
// worker_lod0/1/2.glb (textures decoded by the browser), every clip is played and rendered, and the VAT
// example (vat/example.html) runs with many instances and in the compare mode (VAT next to skinned LOD1).
// The three.js CDN URLs of the pages are answered from a local node_modules (no network needed).
//
// Usage (from assets/worker/):
//   node scripts/check_browser.mjs <node_modules dir with three@0.169.0 + puppeteer-core> [chrome path]
// Writes checks/check_browser.json and screenshots renders/browser_*.png. A local HTTP server is
// started on a free port and stopped at the end.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { pathToFileURL, fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const nm = process.argv[2] || path.resolve('node_modules');
const chrome = process.argv[3] || '/usr/bin/google-chrome';
const puppeteer = (await import(pathToFileURL(path.join(nm, 'puppeteer-core/lib/puppeteer/puppeteer-core.js')).href)).default;
const THREE_DIR = path.join(nm, 'three');
const CDN = 'https://cdn.jsdelivr.net/npm/three@0.169.0/';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
  '.glb': 'model/gltf-binary', '.bin': 'application/octet-stream', '.webp': 'image/webp', '.png': 'image/png' };

const TEST_PAGE = `<!DOCTYPE html><html><head><meta charset="utf-8">
<script type="importmap">{ "imports": { "three": "${CDN}build/three.module.js", "three/addons/": "${CDN}examples/jsm/" } }</script>
</head><body style="margin:0;background:#888"><script type="module">
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
const st = window.__status = { ready: false, errors: [], files: {} };
addEventListener('error', e => st.errors.push(String(e.message)));
const r = new THREE.WebGLRenderer({ antialias: true }); r.setSize(900, 360); document.body.appendChild(r.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x9a9590);
scene.add(new THREE.HemisphereLight(0xffffff, 0x554433, 1.5));
const sun = new THREE.DirectionalLight(0xffffff, 2.5); sun.position.set(1, 3, 2); scene.add(sun);
const cam = new THREE.PerspectiveCamera(30, 900 / 360, 0.0005, 1); cam.position.set(0.004, 0.006, 0.014); cam.lookAt(0, 0.0005, 0);
const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
const mixers = [];
for (const [i, f] of ['worker_lod0.glb', 'worker_lod1.glb', 'worker_lod2.glb'].entries()) {
  try {
    const g = await loader.loadAsync('/' + f);
    let sk = null, tris = 0, sock = null; g.scene.traverse(o => { if (o.isSkinnedMesh) sk = o; if (o.name === 'load_socket') sock = o; });
    tris = sk.geometry.index.count / 3;
    const maps = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap'].filter(k => sk.material[k]);
    const imgs = maps.map(k => sk.material[k].image && (sk.material[k].image.width + 'x' + sk.material[k].image.height));
    g.scene.position.x = (i - 1) * 0.0055; scene.add(g.scene);
    const mx = new THREE.AnimationMixer(g.scene); mixers.push(mx);
    const clips = {};
    for (const c of g.animations) {          // play every clip once, render a few frames, check for NaN
      mx.stopAllAction(); mx.clipAction(c).play();
      let finite = true, minY = 1;
      for (let k = 0; k <= 8; k++) {
        mx.setTime(c.duration * k / 8); g.scene.updateMatrixWorld(true);
        const p = new THREE.Vector3();
        for (let v = 0; v < sk.geometry.attributes.position.count; v += 7) {
          p.fromBufferAttribute(sk.geometry.attributes.position, v); sk.applyBoneTransform(v, p); p.applyMatrix4(sk.matrixWorld);
          if (!Number.isFinite(p.x + p.y + p.z)) finite = false; minY = Math.min(minY, p.y);
        }
        r.render(scene, cam);
      }
      clips[c.name] = { duration: +c.duration.toFixed(3), tracks: c.tracks.length, finite, minY_mm: +(minY * 1000).toFixed(4) };
    }
    mx.stopAllAction(); mx.clipAction(g.animations.find(c => c.name === 'walk')).play(); mx.setTime(0.1);
    st.files[f] = { triangles: tris, bones: sk.skeleton.bones.length, maps, images: imgs, socket: !!sock, clips };
  } catch (e) { st.errors.push(f + ': ' + e.message); }
}
r.render(scene, cam);
const gl = r.getContext();
st.gl = { version: gl.getParameter(gl.VERSION), renderer: gl.getParameter(gl.RENDERER), glError: gl.getError() };
st.ready = true;
</script></body></html>`;

// ---- static server: assets/worker, the test page, three from node_modules
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (u === '/favicon.ico') { res.writeHead(204); return res.end(); }
  if (u === '/__test.html') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(TEST_PAGE); }
  const f = path.join(ROOT, path.normalize(u).replace(/^([/\\])+/, ''));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await puppeteer.launch({ executablePath: chrome, headless: 'new',
  args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const out = { pages: {} };
async function run(name, url, shot, wait = 60000) {
  const page = await browser.newPage();
  await page.setViewport({ width: 900, height: 600 });
  const logs = [];
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', e => logs.push('pageerror: ' + e.message));
  await page.setRequestInterception(true);
  page.on('request', rq => {
    const u = rq.url();
    if (u.startsWith(CDN)) {
      const f = path.join(THREE_DIR, u.slice(CDN.length));
      if (fs.existsSync(f)) return rq.respond({ status: 200, contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' }, body: fs.readFileSync(f) });
      return rq.respond({ status: 404, headers: { 'access-control-allow-origin': '*' }, body: '' });
    }
    rq.continue();
  });
  await page.goto(base + url);
  try { await page.waitForFunction('window.__status && window.__status.ready', { timeout: wait }); }
  catch (e) { logs.push('timeout waiting for page'); }
  await new Promise(r => setTimeout(r, 1500));
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => r())));
  const st = await page.evaluate(() => window.__status);
  await page.screenshot({ path: path.join(ROOT, 'renders', shot) });
  out.pages[name] = { url, status: st, console: logs.filter(l => !/GPU stall|Automatic fallback to software WebGL|SwiftShader/.test(l)) };
  await page.close();
}
try {
  await run('glb_load', '/__test.html', 'browser_glb_lods.png');
  await run('vat_300', '/vat/example.html?n=300', 'browser_vat_300.png');
  for (const c of ['walk', 'dig', 'carry', 'idle'])
    await run('vat_compare_' + c, `/vat/example.html?compare=1&clip=${c}&t=0.13`, `browser_vat_compare_${c}.png`);
} finally {
  await browser.close();
  server.close();
}
const errs = [];
for (const [k, p] of Object.entries(out.pages)) {
  if (!p.status || !p.status.ready) errs.push(k + ': not ready');
  if (p.status && p.status.errors && p.status.errors.length) errs.push(k + ': ' + p.status.errors.join('; '));
  if (p.console.some(l => /^(error|pageerror)/.test(l))) errs.push(k + ': console errors');
}
out.errors = errs;
fs.writeFileSync(path.join(ROOT, 'checks', 'check_browser.json'), JSON.stringify(out, null, 1));
console.log(JSON.stringify(out, null, 1));
console.log(errs.length ? 'ERRORS ' + errs.join(' | ') : 'OK');
