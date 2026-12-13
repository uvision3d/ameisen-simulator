#!/usr/bin/env bash
# Post-process the raw Blender export: remove unused data and quantize vertex attributes
# (KHR_mesh_quantization, natively supported by three.js GLTFLoader - no decoder needed).
# Animations are NOT resampled (exact baked keys, the planted feet stay on the ground).
# Usage: optimize_glb.sh raw.glb out.glb
set -euo pipefail
IN="$1"; OUT="$2"; TMP="$(mktemp -d)"
GT="npx --yes @gltf-transform/cli@4"
$GT prune --keep-leaves true "$IN" "$TMP/p.glb"   # keep the empty load_socket node
$GT quantize "$TMP/p.glb" "$OUT"
rm -rf "$TMP"
ls -l "$OUT"
