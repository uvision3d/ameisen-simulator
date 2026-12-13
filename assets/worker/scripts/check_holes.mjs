import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder': MeshoptDecoder});
for (const f of process.argv.slice(2)) {
  const doc = await io.read(f);
  for (const mesh of doc.getRoot().listMeshes()) for (const prim of mesh.listPrimitives()) {
    const pos = prim.getAttribute('POSITION'), idx = prim.getIndices();
    const n = pos.getCount(), key = new Map(), id = new Int32Array(n), v=[0,0,0];
    for (let i=0;i<n;i++){ pos.getElement(i,v); const k=v.map(x=>Math.round(x*1e7)).join(','); if(!key.has(k)) key.set(k,key.size); id[i]=key.get(k);}
    const edges = new Map(); const tri = idx.getCount()/3; let degen=0;
    for (let t=0;t<tri;t++){ const a=id[idx.getScalar(3*t)],b=id[idx.getScalar(3*t+1)],c=id[idx.getScalar(3*t+2)];
      if(a===b||b===c||a===c){degen++;continue;}
      for (const [p,q] of [[a,b],[b,c],[c,a]]){ const k=p<q?p+'_'+q:q+'_'+p; edges.set(k,(edges.get(k)||0)+1);} }
    let bnd=0, nm=0; for (const c of edges.values()){ if(c===1)bnd++; else if(c>2)nm++; }
    console.log(f.split('/').pop(), 'tris',tri,'welded verts',key.size,'boundary edges',bnd,'non-manifold edges',nm,'degenerate',degen);
  }
}
