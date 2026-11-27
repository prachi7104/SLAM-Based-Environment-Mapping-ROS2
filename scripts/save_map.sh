#!/usr/bin/env bash
# Save the current occupancy grid to maps/<name>.pgm and maps/<name>.yaml,
# then verify both files and re-read the metadata.
#
#   ./scripts/save_map.sh [name]       default name: turtlebot3_world_map

set -e
NAME=${1:-turtlebot3_world_map}   # pass e.g. trial1_map
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/jazzy/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"
mkdir -p "$WS/maps"
OUT="$WS/maps/$NAME"

echo "saving map to $OUT ..."
ros2 run nav2_map_server map_saver_cli -f "$OUT" --ros-args -p save_map_timeout:=20.0

echo
echo "=== verification ==="
FAIL=0
for ext in pgm yaml; do
  if [ -s "$OUT.$ext" ]; then
    echo "  [ OK ] $OUT.$ext  ($(stat -c%s "$OUT.$ext") bytes)"
  else
    echo "  [FAIL] $OUT.$ext missing or empty"; FAIL=1
  fi
done

if [ -s "$OUT.yaml" ]; then
  echo "  --- yaml ---"
  sed 's/^/    /' "$OUT.yaml"
  IMG=$(grep -E "^image:" "$OUT.yaml" | awk '{print $2}')
  if [ -f "$WS/maps/$(basename "$IMG")" ] || [ -f "$IMG" ]; then
    echo "  [ OK ] yaml image reference resolves: $IMG"
  else
    echo "  [FAIL] yaml references missing image: $IMG"; FAIL=1
  fi
fi

if [ -s "$OUT.pgm" ]; then
  HEAD=$(head -c 2 "$OUT.pgm")
  if [ "$HEAD" = "P5" ] || [ "$HEAD" = "P2" ]; then
    echo "  [ OK ] PGM magic number $HEAD"
  else
    echo "  [FAIL] not a PGM file (magic '$HEAD')"; FAIL=1
  fi
fi

exit $FAIL
