#!/bin/sh
# One contact sheet per clip: renders/<prefix>anim_<clip>.png (Workbench, fast).
# Single frames go to a temporary folder and are deleted afterwards.
# usage (from assets/worker/): sh scripts/render_anims.sh [file.blend] [prefix] [clips]   [RES=420]
#   sh scripts/render_anims.sh                              -> worker.blend, renders/anim_<clip>.png
#   sh scripts/render_anims.sh worker_lod1.blend lod1_      -> renders/lod1_anim_<clip>.png
set -e
cd "$(dirname "$0")/.."
BLEND="${1:-worker.blend}"; P="${2:-}"; CLIPS="${3:-walk,carry,dig,idle,groom,antennate}"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
B="blender -b $BLEND --factory-startup -P scripts/render_views.py --"
seq() {  # clip views frames cols [extra]
  case ",$CLIPS," in *",$1,"*) ;; *) return 0 ;; esac
  $B engine=WORKBENCH anim=$1 views=$2 frames=$3 res=${RES:-420} out="$T" $5 | grep -c RENDERED || true
  python3 scripts/sheet.py "$T" $1 $2 $3 renders/${P}anim_$1.png $4
}
seq walk side,top 0,2,4,6,8,10,12 4
seq carry side,q34 0,2,4,6,8,10,12 4 load=1
seq dig digcam,side 0,5,10,15,20,25,30,35,40,45,50,55,60 4
seq idle q34 0,20,40,60,80,100,120 4
seq groom groomcam,groomtop 0,10,20,30,40,50,60,70,80,90 4
seq antennate antcam,side 0,5,10,15,20,25,30,45,60,75,90 4
