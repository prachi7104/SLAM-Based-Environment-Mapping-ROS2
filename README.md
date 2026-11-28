# SLAM-Based Environment Mapping with TurtleBot3, ROS 2 and Gazebo

A simulated TurtleBot3 Burger is driven through an unknown environment while
SLAM Toolbox simultaneously estimates the robot's pose and builds a 2D
occupancy grid map. A custom ROS 2 node records how the map grows over time,
and the finished map is exported and independently reloaded to prove it is
reusable.

Individual project for **CSAI4014 — Algorithm for Intelligent Systems and
Robotics Lab**, Project No. 7.

---

## Software versions

| Component | Version | Purpose |
|---|---|---|
| Ubuntu | 24.04 LTS (WSL2) | Operating system |
| ROS 2 | Jazzy Jalisco | Middleware, nodes, topics, TF, launch |
| Gazebo | Harmonic (Gazebo Sim 8) | Physics, robot and LiDAR simulation |
| `ros_gz_bridge` | Jazzy build | Bridges Gazebo topics to ROS 2 |
| TurtleBot3 | Burger, `turtlebot3_world` | Differential-drive robot and test world |
| SLAM Toolbox | Jazzy build | Online asynchronous 2D SLAM |
| Nav2 map server | Jazzy build | Map saving and reload verification |
| RViz2 | Jazzy build | Visualisation |
| Python | 3.12 | Custom node, plotting, tests |

Exact installed versions are recorded in `results/versions.txt`.

Gazebo Harmonic is used rather than Gazebo Classic because Classic reached
end-of-life in January 2025, and Harmonic is the simulator officially paired
with ROS 2 Jazzy.

---

## What this project does

```
teleop_twist_keyboard ──/cmd_vel──┐
                                  ▼
                          ros_gz_bridge ◄──► Gazebo Harmonic
                                  │            turtlebot3_world
                      /scan /odom /clock /tf   Burger + 360° LDS-01 LiDAR
                                  ▼
                          slam_toolbox (async online mapping)
                      scan matching → pose graph → loop closure
                                  │
                    ┌─────────────┼───────────────┐
                 /map       /tf (map→odom)        │
                    │                             │
          ┌─────────┴────────┐                    ▼
          ▼                  ▼            nav2_map_server
       RViz2          map_monitor.py      (save + reload)
                            │
                   mapping_metrics.csv
                            │
                   plot_metrics.py → mapping_progression.png
```

Coordinate frames: `map → odom → base_footprint → base_scan`.
SLAM Toolbox publishes only `map → odom`; that transform is the accumulated
correction applied to drifting wheel odometry.

---

## Repository layout

```
.
├── src/slam_mapping/              ROS 2 Python package
│   ├── slam_mapping/
│   │   └── map_monitor.py         custom metrics node
│   ├── launch/slam_mapping.launch.py
│   ├── config/slam_toolbox_params.yaml
│   ├── rviz/slam_mapping.rviz
│   └── test/test_map_metrics.py
├── scripts/
│   ├── check_system.sh            read-only health check
│   ├── start_mapping.sh           launch simulation + SLAM + RViz
│   ├── save_map.sh                save map, then verify the files
│   ├── reload_map.sh              serve the saved map again
│   └── plot_metrics.py            CSV → progression graph
├── maps/                          exported .pgm / .yaml
├── results/                       CSV logs, graphs, versions
├── screenshots/                   simulation evidence
└── docs/VIVA.md                   viva questions and demo script
```

---

## Installation

Assumes Ubuntu 24.04. On Windows this runs under WSL2 with WSLg for the GUI.

```bash
# 1. ROS 2 Jazzy
sudo apt update && sudo apt install -y software-properties-common curl
sudo add-apt-repository -y universe
export ROS_APT_SOURCE_VERSION=$(curl -s \
  https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest \
  | grep -F '"tag_name"' | awk -F'"' '{print $4}')
curl -L -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo $VERSION_CODENAME)_all.deb"
sudo apt install -y /tmp/ros2-apt-source.deb
sudo apt update && sudo apt install -y ros-jazzy-desktop ros-dev-tools

# 2. Simulation, SLAM and map tooling
sudo apt install -y \
    ros-jazzy-ros-gz \
    ros-jazzy-turtlebot3 ros-jazzy-turtlebot3-msgs ros-jazzy-turtlebot3-gazebo \
    ros-jazzy-slam-toolbox ros-jazzy-nav2-map-server \
    ros-jazzy-teleop-twist-keyboard \
    python3-colcon-common-extensions

# 3. Environment
echo 'source /opt/ros/jazzy/setup.bash' >> ~/.bashrc
echo 'export TURTLEBOT3_MODEL=burger' >> ~/.bashrc
source ~/.bashrc
```

## Build

```bash
git clone https://github.com/prachi7104/SLAM-Based-Environment-Mapping-ROS2.git ~/slam_ws
cd ~/slam_ws
colcon build --symlink-install
source install/setup.bash
```

---

## Running a mapping session

**Terminal 1 — simulation, SLAM, RViz**

```bash
cd ~/slam_ws && source install/setup.bash
./scripts/start_mapping.sh              # GUI Gazebo + RViz
./scripts/start_mapping.sh --headless   # Gazebo server only (low memory)
```

**Terminal 2 — drive the robot**

```bash
source /opt/ros/jazzy/setup.bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard     --ros-args -p stamped:=true
```

Note the `stamped:=true`. Under ROS 2 Jazzy with Gazebo Harmonic the
TurtleBot3 bridge subscribes to `/cmd_vel` as
`geometry_msgs/msg/TwistStamped`, not `Twist`. Without this parameter
`teleop_twist_keyboard` publishes the wrong type and the robot silently does
not move.

Keys: `i` forward, `,` back, `j`/`l` rotate, `k` stop, `q`/`z` adjust speed.
Drive slowly. Scan matching needs overlap between consecutive scans, and
turning too fast is the usual cause of a smeared map.

**Terminal 3 — verify, then save**

```bash
./scripts/check_system.sh                 # topics, rates, TF
./scripts/save_map.sh turtlebot3_world_map
./scripts/reload_map.sh turtlebot3_world_map
python3 scripts/plot_metrics.py results/mapping_metrics.csv \
        -o results/mapping_progression.png
```

---

## Testing

```bash
cd ~/slam_ws
colcon test --packages-select slam_mapping
colcon test-result --verbose
```

Four distinct layers, which should not be conflated:

| Layer | What it proves | How |
|---|---|---|
| Unit tests | the metric arithmetic in `map_monitor` is correct | `colcon test` |
| Static validation | Python, YAML and XML files parse | CI workflow |
| ROS runtime checks | topics, types, rates and TF exist | `check_system.sh` |
| Simulation trials | the whole SLAM pipeline actually works | scripted Gazebo runs |

A passing unit suite is **not** evidence that the simulation works, and the
unit tests do not verify SLAM Toolbox's internal algorithms — those are
third-party and are assessed by the simulation trials instead.

---

## How the mapping monitor works

`map_monitor.py` subscribes to `/map` and classifies every cell of each
occupancy grid message:

| Classification | Occupancy value | Meaning |
|---|---|---|
| unknown | `-1` | never observed |
| free | `0 – 25` | observed, confidently clear |
| indeterminate | `26 – 64` | observed, inconclusive |
| occupied | `65 – 100` | observed, confidently blocked |

Area is `cells x resolution^2`.

The occupied threshold matches the `occupied_thresh: 0.65` the Nav2 map saver
writes into the exported YAML. The free threshold does **not** — the saver
writes `free_thresh: 0.196`. In the recorded runs this makes no difference:
SLAM Toolbox published a trinary grid of only `-1`, `0` and `100`, so
`indeterminate_cells` was 0 in every sample of both trials (290 and 359)
and the counts do not depend on
where the thresholds sit. That is confirmed independently: rendering the saved
PGM from disk gives free 7,835 cells / 19.59 m2 and occupied 764 / 1.91 m2,
matching the monitor's final CSV row exactly.

**Why area and not percentage coverage.** SLAM Toolbox grows the grid as the
robot explores, so the total cell count changes between messages. A percentage
of known cells therefore has a moving denominator and is not comparable across
mapping stages — the same known region yields a smaller percentage once the
grid expands. Absolute known area in m² is reported instead. `percent_known`
is still logged, but only to describe the grid at that instant. Known area is
also *not* a measure of how much of the real environment has been covered,
since no ground-truth map exists for comparison.

---

## QoS on `/map`

SLAM Toolbox publishes `/map` with `RELIABLE` reliability and
`TRANSIENT_LOCAL` durability, depth 1 — that is, it latches the current map.
`map_monitor` requests the same profile so that when it starts after SLAM is
already running it receives the retained grid immediately, rather than waiting
for the next periodic publish.

A `VOLATILE` subscriber is *compatible* with a `TRANSIENT_LOCAL` publisher and
would still receive every subsequently published map; it would only miss the
retained one. Durability compatibility fails in the other direction — a
`TRANSIENT_LOCAL` subscriber against a `VOLATILE` publisher gets nothing.
Matching here is therefore about not missing the first message, not about
whether the connection forms at all.

The publisher's actual QoS is read at runtime with
`ros2 topic info /map --verbose` and recorded in `results/qos_map.txt`.

---

## Limitations

- Simulation only. The simulated LiDAR was not noise-characterised here, so
  how far it departs from a physical LDS-01 is not quantified by this work.
- Exploration is a reactive wander, not a coverage planner. A region becomes
  known when the LiDAR sees it, not merely where the robot drove: the sensor
  reaches 3.5 m, so open space away from the path is mapped, while a corner
  behind an obstacle can stay unknown. The seed fixes the explorer's turn
  choices, but simulator timing still varies, so runs repeat closely rather
  than exactly.
- Only regions the robot was driven past become known; the rest stays unknown.
- Scan matching reduces odometry drift but does not eliminate it.
- No ground-truth occupancy grid exists for `turtlebot3_world`, so map quality
  is assessed qualitatively against the simulated world rather than with a
  numerical accuracy figure.
- Run inside WSL2 on integrated graphics with limited RAM, so the simulator
  runs below real time; this affects timing measurements but not map geometry.

---

## Open-source attribution

Built entirely on open-source software, used through its public interfaces.
No third-party source was modified.

| Project | Used for | Licence |
|---|---|---|
| [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/) | Middleware, rclpy, launch, messages | Apache-2.0 |
| [Gazebo Harmonic](https://gazebosim.org/docs/harmonic/) | Physics, LiDAR and drive simulation | Apache-2.0 |
| [ros_gz](https://github.com/gazebosim/ros_gz) | Gazebo ↔ ROS 2 bridge | Apache-2.0 |
| [TurtleBot3](https://github.com/ROBOTIS-GIT/turtlebot3) (ROBOTIS) | Burger model, `turtlebot3_world` | Apache-2.0 |
| [SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox) | Online 2D SLAM | LGPL-2.1 |
| [Navigation2](https://github.com/ros-navigation/navigation2) | `map_saver_cli`, `map_server` | Apache-2.0 |
| [RViz2](https://github.com/ros2/rviz) | Visualisation | BSD-3-Clause |
| [NumPy](https://numpy.org) / [Matplotlib](https://matplotlib.org) | Metrics and plotting | BSD / PSF-style |

ROS is a trademark of Open Robotics. TurtleBot is a trademark of Open
Robotics. ROBOTIS is a trademark of ROBOTIS Co., Ltd.

Files written for this project — `map_monitor.py`, the launch file, the
parameter and RViz configurations, the shell scripts, the plotting script and
the tests — are released under Apache-2.0.

---

## References

1. ROS 2 Jazzy documentation — https://docs.ros.org/en/jazzy/
2. Gazebo Harmonic documentation — https://gazebosim.org/docs/harmonic/
3. TurtleBot3 e-Manual — https://emanual.robotis.com/docs/en/platform/turtlebot3/
4. SLAM Toolbox — https://github.com/SteveMacenski/slam_toolbox
5. Nav2 documentation — https://docs.nav2.org/
6. REP 105, Coordinate Frames for Mobile Platforms — https://www.ros.org/reps/rep-0105.html
7. `nav_msgs/msg/OccupancyGrid` — https://docs.ros.org/en/jazzy/p/nav_msgs/msg/OccupancyGrid.html
