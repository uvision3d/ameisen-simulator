#!/bin/sh
# Image sequences of every clip into renders/anim/<clip>/ plus a contact sheet renders/anim_<clip>.png
# usage: sh scripts/render_anims.sh   (from assets/queen/)
set -e
cd "$(dirname "$0")/.."
B="blender -b queen.blend --factory-startup -P scripts/render_views.py --"
seq() {  # clip views frames cols
  mkdir -p renders/anim/$1
  $B anim=$1 views=$2 frames=$3 res=${RES:-900} samples=24 out=renders/anim/$1 | grep RENDERED || true
  python3 scripts/sheet.py renders/anim/$1 $1 $2 $3 renders/anim_$1.png $4
}
seq walk side,top 0,2,4,6,8,10,12,14 2
seq idle q34 0,25,50,75,100,125,150 4
seq groom groomcam 0,10,20,30,40,50,60,70,80,90 5
seq lay side 0,20,40,60,80,100,120 2
