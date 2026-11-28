#!/usr/bin/env bash
# Independent verification that a saved map can be served again.
#
#   ./scripts/reload_map.sh [name]        default: turtlebot3_world_map
#
# This must be run with SLAM NOT running, otherwise the publisher found on
# /map could be slam_toolbox rather than the reloaded map_server and the
# check would prove nothing. The script refuses to run if slam_toolbox is up.
#
# Exits non-zero unless all of the following hold:
#   - both lifecycle transitions (configure, activate) succeed
#   - map_server is a publisher on /map
#   - an actual OccupancyGrid message is received from it

set -o pipefail
NAME=${1:-turtlebot3_world_map}
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/jazzy/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"
YAML="$WS/maps/$NAME.yaml"

[ -f "$YAML" ] || { echo "no such map: $YAML"; exit 1; }

if pgrep -f async_slam_toolbox_node >/dev/null 2>&1; then
  echo "ERROR: slam_toolbox is running."
  echo "Stop it first, or this check cannot distinguish the reloaded map"
  echo "from the live SLAM map."
  exit 1
fi

echo "serving $YAML with SLAM stopped ..."
LOG=$(mktemp)
ros2 run nav2_map_server map_server --ros-args     -p yaml_filename:="$YAML" -p use_sim_time:=false > "$LOG" 2>&1 &
SRV=$!
cleanup() { kill $SRV 2>/dev/null; sleep 1; pkill -f map_server 2>/dev/null; }
trap cleanup EXIT
sleep 4

FAIL=0

echo
echo "--- lifecycle transitions ---"
CONF=$(ros2 lifecycle set /map_server configure 2>&1); echo "  configure: $CONF"
ACT=$(ros2 lifecycle set /map_server activate  2>&1); echo "  activate : $ACT"
echo "$CONF" | grep -q "Transitioning successful" || { echo "  FAIL configure"; FAIL=1; }
echo "$ACT"  | grep -q "Transitioning successful" || { echo "  FAIL activate";  FAIL=1; }
sleep 2

echo
echo "--- publisher on /map ---"
INFO=$(ros2 topic info /map --verbose 2>&1)
PUBS=$(echo "$INFO" | awk '/Publisher count:/ {print $3}')
echo "  publisher count: ${PUBS:-0}"
if [ "${PUBS:-0}" -ge 1 ] && echo "$INFO" | grep -q "map_server"; then
  echo "  OK   map_server is publishing"
else
  echo "  FAIL no map_server publisher"; FAIL=1
fi

echo
echo "--- actually receive a map message ---"
MSG=$(timeout 20 ros2 topic echo /map --once --field info 2>/dev/null)
if [ -n "$MSG" ]; then
  echo "$MSG" | sed 's/^/    /'
  W=$(echo "$MSG" | awk '/^width:/{print $2}')
  H=$(echo "$MSG" | awk '/^height:/{print $2}')
  if [ -n "$W" ] && [ -n "$H" ] && [ "$W" -gt 0 ] && [ "$H" -gt 0 ]; then
    echo "  OK   received a ${W}x${H} occupancy grid"
  else
    echo "  FAIL message received but dimensions invalid"; FAIL=1
  fi
else
  echo "  FAIL no OccupancyGrid message received on /map"; FAIL=1
fi

echo
echo "--- map_server log ---"
grep -E "Read map|resolution|origin|Configuring|Activating" "$LOG" | sed 's/^/    /'
rm -f "$LOG"

echo
if [ "$FAIL" -eq 0 ]; then
  echo "RELOAD VERIFIED: saved map loaded and republished by a separate map_server"
else
  echo "RELOAD FAILED"
fi
exit $FAIL
