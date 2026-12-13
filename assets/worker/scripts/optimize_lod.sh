#!/usr/bin/env bash
# LOD1/LOD2 post-process: prune (keep the empty load_socket node), drop redundant animation keys
# (resample, tolerance 2e-5: keys that linear interpolation reproduces within 0.00002 are removed),
# then meshopt level high (KHR_mesh_quantization + EXT_meshopt_compression with filters: octahedral
# normals, quaternion filter for rotation tracks).
# Needs MeshoptDecoder in three.js.
# Usage: optimize_lod.sh raw.glb out.glb
set -euo pipefail
IN="$1"; OUT="$2"; TMP="$(mktemp -d)"
GT="npx --yes @gltf-transform/cli@4"
$GT prune --keep-leaves true "$IN" "$TMP/p.glb"
$GT resample --tolerance 0.00002 "$TMP/p.glb" "$TMP/r.glb"
$GT meshopt "$TMP/r.glb" "$OUT" --level high
rm -rf "$TMP"
ls -l "$OUT"
