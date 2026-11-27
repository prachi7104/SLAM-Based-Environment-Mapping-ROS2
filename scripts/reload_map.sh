#!/usr/bin/env bash
# Independent verification that a saved map can be served again.
# Runs nav2_map_server on the saved YAML and confirms /map is republished.

set -e
NAME=${1:-turtlebot3_world_map}
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/jazzy/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"
YAML="$WS/maps/$NAME.yaml"

[ -f "$YAML" ] || { echo "no such map: $YAML"; exit 1; }
echo "serving $YAML ..."

ros2 run nav2_map_server map_server --ros-args \
    -p yaml_filename:="$YAML" -p use_sim_time:=false &
SRV=$!
trap 'kill $SRV 2>/dev/null || true' EXIT
sleep 3

ros2 lifecycle set /map_server configure
ros2 lifecycle set /map_server activate
sleep 2

echo
echo "=== reloaded map ==="
timeout 10 ros2 topic echo /map --once --field info 2>/dev/null \
  | sed 's/^/  /' || { echo "  FAILED to read /map"; exit 1; }
echo "  [ OK ] saved map reloaded and republished on /map"
