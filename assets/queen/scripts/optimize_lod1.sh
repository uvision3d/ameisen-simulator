#!/usr/bin/env bash
# LOD1 post-process: prune, then meshopt (quantization KHR_mesh_quantization + EXT_meshopt_compression
# for geometry and animation). Needs MeshoptDecoder in three.js.
# Usage: optimize_lod1.sh raw.glb queen_lod1.glb
set -euo pipefail
IN="$1"; OUT="$2"; TMP="$(mktemp -d)"
GT="npx --yes @gltf-transform/cli@4"
$GT prune "$IN" "$TMP/p.glb"
$GT meshopt "$TMP/p.glb" "$OUT" --level medium
rm -rf "$TMP"
ls -l "$OUT"
