#!/usr/bin/env bash
# LOD1/LOD2 post-process: prune (keep the empty load_socket node), then meshopt level high
# (KHR_mesh_quantization + EXT_meshopt_compression with filters: octahedral 8-bit normals/tangents,
# 16-bit quaternion filter for rotation keys (max. deviation 0.005 deg), exponential translation).
# Animation keys are already reduced in Blender (anim.reduce_keys, every dropped frame checked);
# gltf-transform 'resample' is NOT used: it only compares each key with its neighbours, so the
# error accumulates along long runs (feet sank 0.008 mm).
# Needs MeshoptDecoder in three.js.
# Usage: optimize_lod.sh raw.glb out.glb
set -euo pipefail
IN="$1"; OUT="$2"; TMP="$(mktemp -d)"
GT="npx --yes @gltf-transform/cli@4"
$GT prune --keep-leaves true "$IN" "$TMP/p.glb"
$GT meshopt "$TMP/p.glb" "$OUT" --level high
rm -rf "$TMP"
ls -l "$OUT"
