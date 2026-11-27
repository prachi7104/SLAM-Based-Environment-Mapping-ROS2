"""Bring up online SLAM for the TurtleBot3 mapping experiment.

Starts SLAM Toolbox in asynchronous online mapping mode, the custom
map_monitor metrics node, and optionally RViz2. The Gazebo simulation is
started separately (see scripts/start_mapping.sh) so the simulator can run
headless on a low-memory machine without changing this file.

Note on SLAM Toolbox: under ROS 2 Jazzy, async_slam_toolbox_node is a
*lifecycle* node. Launching it as a plain Node starts the process but leaves
it in the unconfigured state, where it creates no subscriptions and no
publishers and logs nothing after start-up -- it silently does nothing. The
node must be configured and activated. Rather than re-implement those
transitions here, this file includes slam_toolbox's own
online_async_launch.py, which performs them, and passes our parameter file
through to it.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('slam_mapping')
    slam_toolbox_share = get_package_share_directory('slam_toolbox')

    default_params = os.path.join(pkg_share, 'config', 'slam_toolbox_params.yaml')
    default_rviz = os.path.join(pkg_share, 'rviz', 'slam_mapping.rviz')

    use_sim_time = LaunchConfiguration('use_sim_time')
    launch_rviz = LaunchConfiguration('launch_rviz')
    params_file = LaunchConfiguration('params_file')
    csv_path = LaunchConfiguration('csv_path')
    rviz_config = LaunchConfiguration('rviz_config')

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time', default_value='true',
            description='Use /clock from Gazebo. Must be true for simulation.'),
        DeclareLaunchArgument(
            'launch_rviz', default_value='true',
            description='Set false to save memory on constrained machines.'),
        DeclareLaunchArgument(
            'params_file', default_value=default_params,
            description='SLAM Toolbox parameter file.'),
        DeclareLaunchArgument(
            'rviz_config', default_value=default_rviz,
            description='RViz2 configuration file.'),
        DeclareLaunchArgument(
            'csv_path', default_value='results/mapping_metrics.csv',
            description='Where map_monitor writes its metrics CSV.'),

        # Upstream launch: creates the LifecycleNode and drives it through
        # configure -> activate. autostart defaults to true.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(slam_toolbox_share, 'launch',
                             'online_async_launch.py')
            ),
            launch_arguments={
                'slam_params_file': params_file,
                'use_sim_time': use_sim_time,
                'autostart': 'true',
            }.items()
        ),

        # Custom metrics node: the individually written part of this project.
        Node(
            package='slam_mapping',
            executable='map_monitor',
            name='map_monitor',
            output='screen',
            parameters=[{
                'use_sim_time': use_sim_time,
                'csv_path': csv_path,
                'map_topic': '/map',
            }],
        ),

        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            arguments=['-d', rviz_config],
            parameters=[{'use_sim_time': use_sim_time}],
            condition=IfCondition(launch_rviz),
            output='screen',
        ),
    ])
