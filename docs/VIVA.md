# Viva preparation — SLAM-Based Environment Mapping

Answers refer to this project's actual implementation. Numbers marked
`[measured]` come from the recorded experimental runs in `results/`.

---

## Concepts

**1. What is SLAM?**
Simultaneous Localization and Mapping. The robot builds a map of an unknown
environment while at the same time working out where it is inside that map.
The two tasks are solved together because neither can be solved first.

**2. Why is SLAM necessary? Why not map first, then localise?**
To build a map you must know where the robot was when each measurement was
taken. To know where the robot is you need a map to compare measurements
against. The problem is circular, so both are estimated jointly. Odometry
alone cannot substitute, because wheel odometry drifts without bound.

**3. Why is odometry not enough on its own?**
Odometry integrates wheel rotation over time. Every small error — wheel slip,
tyre radius error, uneven floor — is added to the total and never removed, so
position error grows without limit. SLAM corrects this by matching what the
LiDAR currently sees against what was previously mapped.

**4. What is LiDAR and what does it measure?**
A rotating laser rangefinder. The TurtleBot3 Burger carries an LDS-01: 360
measurements per revolution, one per degree, range 0.12 m to 3.5 m. Each
measurement is the distance to the nearest surface along that ray. It is
published as a `sensor_msgs/msg/LaserScan`.

**5. What is scan matching?**
Taking the current laser scan and finding the robot pose that makes it line up
best with scans already recorded. The pose that produces the best overlap is
taken as the corrected position. This is how SLAM corrects odometry drift.

**6. What is a pose graph?**
A graph whose nodes are robot poses where scans were taken and whose edges are
measured spatial constraints between those poses. When a new constraint is
added, the whole graph is optimised so that all constraints are satisfied as
well as possible. SLAM Toolbox uses Ceres to do this optimisation.

**7. What is loop closure?**
Recognising that the robot has returned to a place it has already mapped. This
adds an edge between two poses that are far apart in time, and optimising the
graph with that edge pulls the accumulated drift out of the whole trajectory.
Visually, a map that was drifting apart snaps back into alignment.

**8. What is an occupancy grid?**
The environment divided into square cells, each holding the probability that
the cell is blocked. Published as `nav_msgs/msg/OccupancyGrid`. This project
uses 0.05 m cells.

**9. What do the occupancy values mean?**
- `-1` unknown — never observed by any scan
- `0` to `100` — percentage probability the cell is occupied

This project classifies them as free `0..25`, occupied `>= 65`, and `26..64`
as *indeterminate* — observed, but not conclusive either way. Indeterminate
cells are counted separately and still count as known, because being observed
is what "known" means.

If asked whether these match the map saver: the occupied threshold does
(`occupied_thresh: 0.65` in the exported YAML), the free threshold does not
(the saver writes `free_thresh: 0.196`). It made no difference to the results,
because SLAM Toolbox published a trinary grid of only -1, 0 and 100 —
`indeterminate_cells` was 0 in every sample of both trials (290 and 359)
— so the counts are independent
of the threshold positions. The saved PGM read back from disk gives exactly
the same free and occupied counts as the monitor computed live, which confirms
it.

---

## This system

**10. Why ROS 2?**
It gives a standard message and transport layer, so the simulator, the SLAM
package, the visualiser and my own node all exchange data without any custom
glue. It is also what the lab specifies.

**11. Why TurtleBot3 Burger?**
It is the reference differential-drive platform for ROS 2 education, with a
maintained simulation model carrying a 360 degree LiDAR. Using it means the
sensor and robot model are known-good, so the project can be about SLAM rather
than about modelling a robot.

**12. Why Gazebo?**
It simulates the physics, the robot's drive and the LiDAR returns, so the whole
pipeline can be exercised without hardware. The assignment is explicitly
simulation-based.

**13. Why SLAM Toolbox rather than writing my own SLAM?**
SLAM Toolbox is the maintained default 2D SLAM package for ROS 2 and the
assignment asks for an appropriately scoped project. Writing a pose-graph
optimiser from scratch in two weeks would produce something worse and would
not demonstrate integration skill. My contribution is the integration,
configuration, the metrics node, the experimental method and the analysis.

**14. What exactly did you implement yourself?**
- `map_monitor.py` — subscribes to `/map`, classifies every cell, computes
  areas, and logs a time series to CSV.
- `slam_toolbox_params.yaml` — parameters tuned for the Burger's 3.5 m LiDAR.
- `slam_mapping.launch.py` — brings up SLAM, the monitor and RViz together.
- `scripts/` — system check, launch, map save with verification, map reload.
- `plot_metrics.py` — turns the CSV into the progression figure.
- The unit tests, the experimental procedure and the analysis.

**15. What are the important topics?**

| Topic | Type | Direction |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/msg/Twist` | teleop publishes, Gazebo drives the robot |
| `/scan` | `sensor_msgs/msg/LaserScan` | Gazebo publishes, SLAM consumes |
| `/odom` | `nav_msgs/msg/Odometry` | Gazebo publishes |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | frame tree |
| `/clock` | `rosgraph_msgs/msg/Clock` | simulation time |
| `/map` | `nav_msgs/msg/OccupancyGrid` | SLAM publishes, RViz and map_monitor consume |

**16. What is the difference between the `map` and `odom` frames?**
`odom` is continuous but drifts — it is pure dead reckoning, smooth with no
jumps. `map` is globally consistent (drift corrected) but discontinuous — when SLAM corrects
itself the robot's pose in `map` can jump. The full chain here is
`map -> odom -> base_footprint -> base_scan`. SLAM Toolbox publishes only the
`map -> odom` transform; that transform *is* the accumulated correction to
odometry. Controllers use `odom` because it is smooth; planners use `map`
because that is where the map lives and where drift has been corrected. Note
this is global *consistency*, not verified accuracy: nothing external checks
the estimate against ground truth.

**17. Why does simulation time matter?**
Gazebo publishes `/clock`, and every node must set `use_sim_time: true` so
they all share the simulator's clock. If one node uses wall-clock time, its
timestamps disagree with the rest and TF lookups fail with extrapolation
errors. On a slow machine the simulator runs below real time, which makes the
mismatch worse.

**18. Why does `map_monitor` use Transient Local QoS?**
SLAM Toolbox latches `/map`: it publishes `RELIABLE` + `TRANSIENT_LOCAL` with
depth 1, so the current map is retained for late subscribers. `map_monitor`
requests the same profile so that if it starts after SLAM is already running
it gets the current grid at once instead of waiting for the next publish.

Be careful with the common misconception here. A `VOLATILE` subscriber **is**
compatible with a `TRANSIENT_LOCAL` publisher — it receives every map
published from then on, and only misses the retained one. The incompatible
direction is the opposite: a `TRANSIENT_LOCAL` subscriber against a `VOLATILE`
publisher, because the subscriber is requesting a stronger guarantee than the
publisher offers, and then no connection forms. The actual publisher QoS was
confirmed at runtime with `ros2 topic info /map --verbose`.

**19. How is the map saved?**
`ros2 run nav2_map_server map_saver_cli -f maps/<name>`, which writes a `.pgm`
image and a `.yaml` metadata file giving resolution, origin and the free and
occupied thresholds. `scripts/save_map.sh` wraps this and then verifies both
files exist, the PGM magic number is valid, and the YAML image reference
resolves.

**20. What is the difference between the saved map and the pose graph?**
The `.pgm`/`.yaml` pair is the rendered occupancy grid — a picture of the
final result, suitable for navigation. The serialised pose graph
(`.posegraph`/`.data`, written by SLAM Toolbox's own serialisation service) is
the internal graph of poses and constraints, which can be loaded back to
*continue* mapping. They are not interchangeable.

**21. How could this map be used for navigation?**
Load it with `nav2_map_server`, localise against it with AMCL, and plan on it
with Nav2. Free cells are traversable, occupied cells are obstacles, unknown
cells are usually treated as unsafe. `scripts/reload_map.sh` demonstrates the
first step by serving the saved map and confirming it republishes on `/map`.

---

## Experiment and results

**22. How did you test it?**
Four separate layers, deliberately not conflated:
- *Unit tests* on the metric arithmetic in `map_monitor` — these test my code
  only, and say nothing about whether SLAM Toolbox is correct.
- *Static validation* of Python, YAML and XML syntax.
- *ROS runtime checks* — topic presence, message types, publication rates and
  TF availability, via `check_system.sh`.
- *Simulation trials* — actual mapping runs in Gazebo.

A passing unit test suite is not evidence that the simulation works; only the
trials are.

**23. What do the experimental results show?** `[measured]`
See `results/` and the report's Results section for the recorded figures:
mapping duration, grid dimensions, known/free/occupied areas and cell counts
for each trial, plus the progression graph.

**24. Why report area in square metres rather than percentage coverage?**
Because SLAM Toolbox grows the occupancy grid as the robot explores, the total
cell count changes between messages. A percentage of known cells therefore has
a moving denominator and cannot be compared between mapping stages — the same
known region gives a smaller percentage once the grid grows. Absolute known
area in square metres has a fixed meaning throughout.

**25. Did you verify loop closure?**
Revisiting an already-mapped region is not by itself proof that a loop closure
was detected. Claiming loop closure requires evidence from SLAM Toolbox — a
log entry or an observed correction in the map. The report states only what
was actually observed.

**26. What is the accuracy of your map?**
No percentage accuracy is claimed. There is no ground-truth occupancy grid for
the Gazebo world to compare against, so a numerical accuracy figure would not
be defensible. The map is assessed qualitatively: the walls and cylindrical
obstacles present in `turtlebot3_world` are compared against the features in
the generated map.

**27. What are the limitations?**
Simulation only. The simulated LiDAR was not noise-characterised in this
work, so the gap to a physical LDS-01 is not quantified. Mapping only covers what the robot was driven past, so unexplored
regions remain unknown. Exploration is a reactive wander rather than a
coverage planner, so which regions get mapped depends on the route that
behaviour takes; runs are reproducible from their seed but coverage is not
guaranteed to be complete. Odometry drift is corrected by
scan matching but not eliminated. No independent ground-truth accuracy
evaluation. Performance was constrained by running inside WSL2 on integrated
graphics with limited RAM.

**28. What would you do next?**
Frontier-based exploration instead of a reactive wander, Nav2 navigation on
the saved map, and a quantitative comparison against the Gazebo world model to
replace the qualitative assessment.

---

## Demonstration script (3–5 minutes)

1. **Setup (20 s).** "Ubuntu 24.04 under WSL2, ROS 2 Jazzy, Gazebo Harmonic,
   TurtleBot3 Burger. The robot has a 360 degree LiDAR with 3.5 m range."
2. **Launch (40 s).** Run `./scripts/start_mapping.sh`. Show Gazebo with the
   robot in `turtlebot3_world`, then RViz with an almost entirely unknown map.
3. **Sensors (30 s).** In a second terminal run `./scripts/check_system.sh`.
   Point out `/scan` rate, the LaserScan frame and range, and the TF chain.
4. **Mapping (90 s).** Drive with `teleop_twist_keyboard`. Narrate: "the orange
   points are the live scan; the grey area is becoming known as the LiDAR
   sweeps it; the black outline is the walls being recorded."
5. **Metrics (30 s).** Show the `map_monitor` terminal printing known area
   growing, and explain that this is the custom node writing the CSV.
6. **Loop (30 s).** Drive back to the start and point out that the map stays
   consistent where it overlaps.
7. **Save and reload (40 s).** `./scripts/save_map.sh`, show the PGM and YAML,
   then `./scripts/reload_map.sh` to prove the saved map can be served again.
8. **Graph (20 s).** Show `results/mapping_progression.png` and explain the
   two panels.
