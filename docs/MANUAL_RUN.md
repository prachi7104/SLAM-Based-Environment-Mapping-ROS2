# Your manual run: screenshots and demonstration

Everything else is done. This is the part that needs you, because I cannot
capture a GUI window or record a video.

Allow about 25 minutes. Every command below has already been run and verified
on this machine, so nothing here is guesswork.

---

## Before you start

Open **three** WSL terminals on Ubuntu-24.04. From Windows:

```
wsl -d Ubuntu-24.04
```

Run this first line in **each** of the three:

```bash
cd ~/slam_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash && export TURTLEBOT3_MODEL=burger && export LIBGL_ALWAYS_SOFTWARE=1
```

`LIBGL_ALWAYS_SOFTWARE=1` is required. Without it RViz2's Map display fails to
link its palette shader under WSLg's default OpenGL path and the process exits
with `active samplers with a different type refer to the same texture image
unit`.

Create the screenshots folder once:

```bash
mkdir -p ~/slam_ws/screenshots
```

Save every screenshot into `~/slam_ws/screenshots/` using the exact filename
given. From Windows that folder is:

```
\\wsl.localhost\Ubuntu-24.04\home\prachi\slam_ws\screenshots
```

To capture a window on Windows: click the window, then **Alt + PrtScn**, and
paste into Paint and save as PNG. Crop to the window — no desktop, no taskbar.

---

## Step 1 — Launch the simulation with the GUI

**Terminal 1:**

```bash
./scripts/start_mapping.sh --trial faculty_demo
```

Two windows open: **Gazebo** showing `turtlebot3_world`, and **RViz2**. Give
it about 40 seconds. Gazebo will be slow on integrated graphics — that is
expected and does not affect the map.

> If it complains that `results/demo` exists, use `--trial faculty_demo2`.

**Screenshot 1 — `01_gazebo_world.png`**
The Gazebo window showing the TurtleBot3 Burger in `turtlebot3_world`. Try to
get the robot and several of the nine cylinders in frame.

**Screenshot 2 — `02_rviz_initial.png`**
The RViz2 window at the very start. The map should be almost entirely blank,
with just the orange laser points around the robot. This is your "before"
image and it matters — it is what makes the "after" meaningful.

---

## Step 2 — Verify the sensors

**Terminal 2:**

```bash
./scripts/check_system.sh
```

**Screenshot 3 — `03_system_check.png`**
The terminal output. It should show `/scan`, `/odom`, `/cmd_vel`, `/clock`,
`/tf` all present with their message types, the `/scan` rate near 5 Hz, and
the TF transforms marked OK.

Then, for the LiDAR evidence:

```bash
ros2 topic echo /scan --once --full-length | head -40
```

**Screenshot 4 — `04_lidar_scan.png`**
Shows `frame_id: base_scan`, `range_min: 0.12`, `range_max: 3.5`, and the
start of the ranges array. Some entries will read `.inf` — that is correct,
it means that beam saw nothing within 3.5 m.

---

## Step 3 — Drive the robot and watch the map build

**Terminal 3:**

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true
```

**The `stamped:=true` is essential.** This TurtleBot3 build subscribes to
`/cmd_vel` as `TwistStamped`. Without that parameter the teleop publishes the
wrong message type and the robot simply will not move.

Keys: `i` forward, `,` back, `j` turn left, `l` turn right, `k` stop.
Press `k` whenever you want to stop.

**Suggested route** — follow the inside of the outer wall:

1. `i` forward until you are about half a metre from the wall ahead
2. `j` to turn left roughly a quarter turn
3. Repeat, keeping the wall on your right
4. After one full lap, drive between the cylinders through the middle
5. Return to roughly where you started

Drive **slowly**. Short taps, not held keys. Scan matching needs consecutive
scans to overlap; spinning fast is the usual cause of a smeared map.

**Screenshot 5 — `05_rviz_partial.png`**
Take this about halfway round, while part of the map is built and part is
still grey. Watch RViz as you go — the walls appearing is the thing you are
demonstrating.

**Screenshot 6 — `06_rviz_final.png`**
After the lap and the middle pass. The outer wall should be a closed outline
and the nine cylinders should be visible as separate blobs.

**Screenshot 7 — `07_map_monitor.png`**
Switch to Terminal 1 and capture the `map_monitor` output lines. Each line
shows elapsed time, grid size and known area climbing. This is your own node
doing the measuring.

---

## Step 4 — Save the map and prove it reloads

Press `k` to stop the robot. **Terminal 2:**

```bash
./scripts/save_map.sh faculty_demo_map
```

**Screenshot 8 — `08_map_saved.png`**
The verification output: both files present with sizes, the PGM magic number,
and the YAML contents.

### Now stop SLAM before the reload check

The reload must be done with SLAM **not** running. Otherwise the publisher
found on `/map` could be `slam_toolbox` rather than the reloaded map server,
and the check would prove nothing. The script refuses to run if it detects
`slam_toolbox`, so this ordering is enforced, not just advised.

In **Terminal 1**, press **Ctrl+C** and wait for it to exit. Confirm:

```bash
ros2 node list
```

`/slam_toolbox` should be gone. Then in **Terminal 2**:

```bash
./scripts/reload_map.sh faculty_demo_map
```

**Screenshot 9 — `09_map_reload.png`**
Should end with `RELOAD VERIFIED`. It shows both lifecycle transitions
succeeding, `map_server` as the publisher on `/map`, and an actual
OccupancyGrid message received back with its dimensions.

---

## Step 5 — The progression graph

**Terminal 2:**

```bash
python3 scripts/plot_metrics.py results/faculty_demo/mapping_metrics.csv \
        -o results/faculty_demo/mapping_progression.png
xdg-open results/faculty_demo/mapping_progression.png
```

**Screenshot 10 — `10_progression_graph.png`**
The graph. Note the lower panel: the grid growing in cell count is exactly
why the report quotes area in m² and not a coverage percentage.

---

## Step 6 — Shut down

SLAM was already stopped in Step 4. Close Gazebo and RViz if still open, then
confirm with `ros2 node list` in Terminal 2 that nothing is left running.

---

## The demonstration video (3–5 minutes)

Record with **Win + G** (Xbox Game Bar) or OBS. Save as
`screenshots/demo_video.mp4`.

Follow `docs/VIVA.md` → "Demonstration script". The short version:

| Time | What to show and say |
|---|---|
| 0:00–0:20 | "Ubuntu 24.04 under WSL2, ROS 2 Jazzy, Gazebo Harmonic, TurtleBot3 Burger with a 360° LiDAR, 3.5 m range." |
| 0:20–1:00 | Run `start_mapping.sh`. Show Gazebo, then RViz with an empty map. |
| 1:00–1:30 | Run `check_system.sh`. Point out the `/scan` rate and the TF chain. |
| 1:30–3:00 | Drive. Narrate: orange points are the live scan, grey becomes known as the LiDAR sweeps it, black is the wall being recorded. |
| 3:00–3:30 | Drive back over mapped ground; point out the map stays consistent. |
| 3:30–4:10 | `save_map.sh`, then stop SLAM with Ctrl+C, then `reload_map.sh`. "With SLAM stopped, the saved map loads in a separate server and republishes." |
| 4:10–4:30 | Show the progression graph and explain the two panels. |

**Do not claim a loop closure was detected.** The automated trials recorded
zero loop-closure entries in the SLAM log. Say "the map stayed consistent
where the passes overlapped", which is what was observed.

---

## When you are done

Tell me, and I will fold the screenshots into the report's Results section
and rebuild both the DOCX and the PDF. The report is already complete and
submittable without them; the screenshots strengthen the evidence section.

## What already exists without you

For reference, these are done and in the report:

- Two scripted headless trials with full metrics (290 and 359 samples) and
  one interactive GUI session (665 samples)
- Saved maps for both, verified and reloaded
- Rendered occupancy grid showing the wall and all nine cylinders
- Mapping progression graph
- Architecture diagram
- All runtime evidence: topics, QoS, rates, LaserScan sample, TF, sim time
- 15 unit tests passing
