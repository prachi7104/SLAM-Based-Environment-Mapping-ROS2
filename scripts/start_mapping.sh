#!/usr/bin/env bash
# Start the SLAM mapping session.
#
#   ./scripts/start_mapping.sh --trial trial1
#   ./scripts/start_mapping.sh --trial trial2 --headless
#   ./scripts/start_mapping.sh --trial trial1 --no-rviz
#
# Each trial writes to its own results/<trial>/ directory so that evidence
# from separate runs is never mixed.
#
# Gazebo is started here rather than from the launch file so that the
# simulator can be run headless on a low-memory machine without editing
# any ROS launch code.

set -e
HEADLESS=0
RVIZ=true
TRIAL=trial1
while [ $# -gt 0 ]; do
  case "$1" in
    --headless) HEADLESS=1 ;;
    --no-rviz)  RVIZ=false ;;
    --trial)    shift; TRIAL="${1:?--trial needs a name}" ;;
    *) echo "unknown option: $1"; exit 2 ;;
  esac
  shift
done

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/jazzy/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"
export TURTLEBOT3_MODEL=${TURTLEBOT3_MODEL:-burger}

RESDIR="$WS/results/$TRIAL"
if [ -e "$RESDIR" ]; then
  echo "ERROR: $RESDIR already exists."
  echo "Pick a new --trial name, or remove it first, so runs are not mixed."
  exit 1
fi
mkdir -p "$RESDIR" "$WS/maps"

echo "trial         : $TRIAL"
echo "results dir   : $RESDIR"
echo "workspace     : $WS"
echo "TURTLEBOT3    : $TURTLEBOT3_MODEL"
echo "gazebo mode   : $([ $HEADLESS -eq 1 ] && echo 'server only (headless)' || echo 'GUI')"
echo "rviz          : $RVIZ"
echo

# turtlebot3_world.launch.py declares only use_sim_time, x_pose and y_pose,
# and unconditionally starts both the Gazebo server (-r -s) and the GUI
# client (-g). It has no gui argument, so the headless path uses our own
# launch file, which starts the server, robot_state_publisher and the spawn
# but not the client.
if [ $HEADLESS -eq 1 ]; then
  ros2 launch slam_mapping turtlebot3_world_headless.launch.py       use_sim_time:=true &
else
  ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py &
fi
GZ_PID=$!
echo "gazebo pid $GZ_PID"

cleanup() { echo; echo "stopping..."; kill $GZ_PID 2>/dev/null || true; }
trap cleanup EXIT INT TERM

echo "waiting for /scan ..."
for i in $(seq 1 60); do
  if ros2 topic list 2>/dev/null | grep -qx /scan; then echo "  /scan is up"; break; fi
  sleep 2
  [ "$i" -eq 60 ] && { echo "  TIMEOUT waiting for /scan"; exit 1; }
done

ros2 launch slam_mapping slam_mapping.launch.py \
    use_sim_time:=true \
    launch_rviz:=$RVIZ \
    csv_path:="$RESDIR/mapping_metrics.csv"
