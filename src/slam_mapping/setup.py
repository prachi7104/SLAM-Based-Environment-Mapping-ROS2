import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'slam_mapping'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Prachi Agarwalla',
    maintainer_email='183184428+prachi7104@users.noreply.github.com',
    description='SLAM-based environment mapping with TurtleBot3, ROS 2 and Gazebo.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'map_monitor = slam_mapping.map_monitor:main',
        ],
    },
)
