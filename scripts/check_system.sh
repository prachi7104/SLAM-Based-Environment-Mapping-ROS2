#!/usr/bin/env bash
# Read-only health check for the SLAM mapping environment.
# Verifies versions, packages, topics, message types and TF frames.
# Exits non-zero if anything essential is missing.

PASS=0
FAIL=0

ok()   { echo "  [ OK ] $*"; PASS=$((PASS+1)); }
bad()  { echo "  [FAIL] $*"; FAIL=$((FAIL+1)); }
info() { echo "  [INFO] $*"; }
hdr()  { echo; echo "=== $* ==="; }

hdr "Versions"
if [ -n "$ROS_DISTRO" ]; then ok "ROS_DISTRO = $ROS_DISTRO"; else bad "ROS_DISTRO not set (source /opt/ros/jazzy/setup.bash)"; fi
command -v ros2 >/dev/null && ok "ros2 : $(command -v ros2)" || bad "ros2 not found"
command -v gz   >/dev/null && ok "gz   : $(gz --version 2>/dev/null | head -1)" || bad "gz not found"
command -v rviz2 >/dev/null && ok "rviz2 present" || bad "rviz2 not found"
info "Ubuntu: $(. /etc/os-release && echo "$PRETTY_NAME")"
info "Python: $(python3 --version)"

hdr "Required ROS packages"
for p in slam_toolbox nav2_map_server turtlebot3_gazebo ros_gz_bridge slam_mapping; do
  if ros2 pkg prefix "$p" >/dev/null 2>&1; then ok "$p"; else bad "$p MISSING"; fi
done

hdr "Environment"
[ -n "$TURTLEBOT3_MODEL" ] && ok "TURTLEBOT3_MODEL = $TURTLEBOT3_MODEL" || bad "TURTLEBOT3_MODEL not set"
info "RMW: ${RMW_IMPLEMENTATION:-default}"

hdr "Live topics (requires simulation running)"
TOPICS=$(ros2 topic list 2>/dev/null)
if [ -z "$TOPICS" ]; then
  info "no ROS graph visible - start the simulation first"
else
  for t in /scan /odom /cmd_vel /clock /tf /tf_static; do
    if echo "$TOPICS" | grep -qx "$t"; then
      ok "$t  ($(ros2 topic type "$t" 2>/dev/null | head -1))"
    else
      bad "$t missing"
    fi
  done
  if echo "$TOPICS" | grep -qx /map; then
    ok "/map  ($(ros2 topic type /map 2>/dev/null | head -1))"
  else
    info "/map not present yet - SLAM may not be started"
  fi

  hdr "Sensor sanity"
  echo "  measuring /scan rate for 5 s..."
  RATE=$(timeout 8 ros2 topic hz /scan 2>/dev/null | grep -m1 "average rate" | awk '{print $3}')
  [ -n "$RATE" ] && ok "/scan average rate ${RATE} Hz" || bad "no /scan messages"

  SAMPLE=$(timeout 8 ros2 topic echo /scan --once 2>/dev/null)
  if [ -n "$SAMPLE" ]; then
    RMIN=$(echo "$SAMPLE" | grep -m1 "range_min:" | awk '{print $2}')
    RMAX=$(echo "$SAMPLE" | grep -m1 "range_max:" | awk '{print $2}')
    FRAME=$(echo "$SAMPLE" | grep -m1 "frame_id:" | awk '{print $2}')
    ok "LaserScan frame=$FRAME range=[$RMIN, $RMAX]"
  else
    bad "could not read a LaserScan sample"
  fi

  hdr "TF frames"
  for pair in "odom base_footprint" "base_footprint base_scan"; do
    set -- $pair
    if timeout 6 ros2 run tf2_ros tf2_echo "$1" "$2" >/dev/null 2>&1; then
      ok "transform $1 -> $2"
    else
      bad "transform $1 -> $2 unavailable"
    fi
  done
  if timeout 6 ros2 run tf2_ros tf2_echo map odom >/dev/null 2>&1; then
    ok "transform map -> odom (SLAM is publishing)"
  else
    info "map -> odom not available (expected until SLAM starts)"
  fi
fi

hdr "Summary"
echo "  passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ] || exit 1
