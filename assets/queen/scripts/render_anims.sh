#!/bin/sh
# One contact sheet per clip: renders/anim_<clip>.png (Workbench, fast).
# Single frames go to a temporary folder and are deleted afterwards.
# usage (from assets/queen/): sh scripts/render_anims.sh   [RES=480]
set -e
cd "$(dirname "$0")/.."
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
B="blender -b queen.blend --factory-startup -P scripts/render_views.py --"
seq() {  # clip views frames cols
  $B engine=WORKBENCH anim=$1 views=$2 frames=$3 res=${RES:-480} out="$T" | grep -c RENDERED || true
  python3 scripts/sheet.py "$T" $1 $2 $3 renders/anim_$1.png $4
}
seq walk side,top 0,2,4,6,8,10,12,14 4
seq idle q34 0,25,50,75,100,125,150 4
seq groom groomcam,groomtop 0,10,20,30,40,50,60,70,80,90 4
seq lay side 0,20,40,60,80,100,120 4
