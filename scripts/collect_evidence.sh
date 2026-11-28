#!/usr/bin/env bash
# Capture machine-readable evidence from the RUNNING system into results/.
# Everything written here is recorded from the live ROS graph; nothing is
# synthesised. Run while the simulation and SLAM are up.

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/jazzy/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"
TRIAL="${1:-trial1}"
OUT="$WS/results/$TRIAL"
mkdir -p "$OUT"
echo "collecting evidence for trial: $TRIAL  ->  $OUT"

say() { echo; echo "--- $* ---"; }

say "software versions -> versions.txt"
{
  echo "captured: $(date -Is)"
  echo
  echo "## OS"
  . /etc/os-release && echo "$PRETTY_NAME"
  uname -r
  echo
  echo "## ROS"
  echo "ROS_DISTRO=$ROS_DISTRO"
  echo "python: $(python3 --version)"
  echo
  echo "## Gazebo"
  # gz --version prints CLI help, not a version. gz sim --versions gives the
  # Gazebo Sim major.minor.patch (8.x = Harmonic).
  GZV=$(gz sim --versions 2>/dev/null | head -1)
  if [ -n "$GZV" ]; then
    echo "Gazebo Sim $GZV (Harmonic)"
  else
    echo "gz sim not found"
  fi
  echo
  echo "## key package versions"
  for p in ros-jazzy-desktop ros-jazzy-slam-toolbox ros-jazzy-nav2-map-server \
           ros-jazzy-turtlebot3-gazebo ros-jazzy-ros-gz gz-harmonic; do
    V=$(dpkg-query -W -f='${Version}' "$p" 2>/dev/null)
    [ -n "$V" ] && printf '%-34s %s\n' "$p" "$V"
  done
} > "$OUT/versions.txt"
cat "$OUT/versions.txt"

say "topic list -> topics.txt"
ros2 topic list -t > "$OUT/topics.txt" 2>&1
cat "$OUT/topics.txt"

say "QoS of /map -> qos_map.txt"
ros2 topic info /map --verbose > "$OUT/qos_map.txt" 2>&1
sed -n '1,40p' "$OUT/qos_map.txt"

say "QoS of /scan -> qos_scan.txt"
ros2 topic info /scan --verbose > "$OUT/qos_scan.txt" 2>&1
sed -n '1,25p' "$OUT/qos_scan.txt"

say "publication rates -> rates.txt"
{
  for t in /scan /odom /map /clock; do
    echo "## $t"
    timeout 12 ros2 topic hz "$t" 2>&1 | grep -m2 -E "average rate|no new messages" || echo "  (no data)"
    echo
  done
} > "$OUT/rates.txt"
cat "$OUT/rates.txt"

say "LaserScan sample -> scan_sample.txt"
# --full-length: without it ros2 topic echo truncates the ranges array
timeout 15 ros2 topic echo /scan --once --full-length > "$OUT/scan_sample_full.txt" 2>&1
{
  grep -m1 -A3 "header:" "$OUT/scan_sample_full.txt"
  grep -m1 "frame_id:" "$OUT/scan_sample_full.txt"
  for f in angle_min angle_max angle_increment time_increment scan_time range_min range_max; do
    grep -m1 "^$f:" "$OUT/scan_sample_full.txt"
  done
  echo "ranges: $(grep -m1 '^ranges:' "$OUT/scan_sample_full.txt" | cut -c1-200)"
} > "$OUT/scan_sample.txt" 2>&1
cat "$OUT/scan_sample.txt"

say "valid LiDAR return check"
python3 - "$OUT/scan_sample_full.txt" <<'PY'
import re, sys, math
text = open(sys.argv[1]).read()
m = re.search(r"^ranges:\s*\n?(.*?)^intensities:", text, re.S | re.M)
block = m.group(1) if m else (text.split("ranges:",1)[1] if "ranges:" in text else "")
vals = [float(v) for v in re.findall(r"-?\d+\.?\d*(?:e[+-]?\d+)?", block)]
finite = [v for v in vals if math.isfinite(v) and 0.0 < v < 100.0]
print(f"  total range entries : {len(vals)}")
print(f"  finite in-range     : {len(finite)}")
if finite:
    print(f"  min / max           : {min(finite):.3f} / {max(finite):.3f} m")
    print("  VERDICT: /scan contains valid measurements")
else:
    print("  VERDICT: NO valid measurements in /scan")
PY

say "odometry sample -> odom_sample.txt"
timeout 10 ros2 topic echo /odom --once > "$OUT/odom_sample.txt" 2>&1
grep -m1 -A12 "pose:" "$OUT/odom_sample.txt" | head -16

say "TF frames -> tf_frames.txt"
{
  for pair in "odom base_footprint" "base_footprint base_scan" "map odom"; do
    set -- $pair
    echo "## $1 -> $2"
    timeout 6 ros2 run tf2_ros tf2_echo "$1" "$2" 2>&1 | head -12
    echo
  done
} > "$OUT/tf_frames.txt" 2>&1
cat "$OUT/tf_frames.txt"

say "simulation time check"
{
  echo "use_sim_time on slam_toolbox:"
  ros2 param get /slam_toolbox use_sim_time 2>&1
  echo "use_sim_time on map_monitor:"
  ros2 param get /map_monitor use_sim_time 2>&1
  echo "clock sample:"
  timeout 6 ros2 topic echo /clock --once 2>&1 | head -5
} > "$OUT/sim_time.txt" 2>&1
cat "$OUT/sim_time.txt"

say "node list -> nodes.txt"
ros2 node list > "$OUT/nodes.txt" 2>&1
cat "$OUT/nodes.txt"

echo
echo "evidence written to $OUT"
ls -la "$OUT"
