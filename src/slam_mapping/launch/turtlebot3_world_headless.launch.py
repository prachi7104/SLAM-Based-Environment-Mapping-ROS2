"""Launch turtlebot3_world with the Gazebo server only, no GUI client.

This mirrors turtlebot3_gazebo/launch/turtlebot3_world.launch.py exactly,
except that the gzclient action is omitted. That upstream file declares only
use_sim_time, x_pose and y_pose and starts the server (-r -s) and the GUI
client (-g) unconditionally; it has no gui argument, so a headless run needs
its own launch file rather than an argument.

Running server-only roughly halves memory and removes the 3D rendering load,
which matters on a machine with limited RAM and integrated graphics. The
physics and the sensors still run, so /scan carries real measurements and
mapping is unaffected. Only the on-screen view of the simulator is lost;
RViz2 still shows the robot, the laser and the map.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import AppendEnvironmentVariable, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    tb3_share = get_package_share_directory('turtlebot3_gazebo')
    launch_file_dir = os.path.join(tb3_share, 'launch')
    ros_gz_sim = get_package_share_directory('ros_gz_sim')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    x_pose = LaunchConfiguration('x_pose', default='-2.0')
    y_pose = LaunchConfiguration('y_pose', default='-0.5')

    world = os.path.join(tb3_share, 'worlds', 'turtlebot3_world.world')

    # Server only: -s. The GUI client (-g) is deliberately not started.
    gzserver_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': ['-r -s -v2 ', world],
                          'on_exit_shutdown': 'true'}.items()
    )

    robot_state_publisher_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_file_dir, 'robot_state_publisher.launch.py')
        ),
        launch_arguments={'use_sim_time': use_sim_time}.items()
    )

    spawn_turtlebot_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_file_dir, 'spawn_turtlebot3.launch.py')
        ),
        launch_arguments={'x_pose': x_pose, 'y_pose': y_pose}.items()
    )

    set_env_vars_resources = AppendEnvironmentVariable(
        'GZ_SIM_RESOURCE_PATH',
        os.path.join(tb3_share, 'models'))

    ld = LaunchDescription()
    ld.add_action(set_env_vars_resources)
    ld.add_action(gzserver_cmd)
    ld.add_action(spawn_turtlebot_cmd)
    ld.add_action(robot_state_publisher_cmd)
    return ld
