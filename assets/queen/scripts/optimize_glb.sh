#!/usr/bin/env bash
# Post-process the raw Blender export: remove unused data and quantize vertex attributes
# (KHR_mesh_quantization, natively supported by three.js GLTFLoader - no decoder needed).
# Animations are NOT resampled (resampling made the planted feet dip below the ground).
# Usage: optimize_glb.sh raw.glb queen.glb
set -euo pipefail
IN="$1"; OUT="$2"; TMP="$(mktemp -d)"
GT="npx --yes @gltf-transform/cli@4"
$GT prune "$IN" "$TMP/p.glb"
$GT quantize "$TMP/p.glb" "$OUT"
rm -rf "$TMP"
ls -l "$OUT"
