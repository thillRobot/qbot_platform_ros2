"""Open RViz on the lab PC with the QBot Platform layout.

How to run:
  ros2 launch qbot_rviz qbot_rviz_launch.py
  ros2 launch qbot_rviz qbot_rviz_launch.py rviz_config:=/full/path/to/other.rviz

To change the layout: adjust it in RViz, then use File > Save Config As and
save over rviz/qbot_platform.rviz in this package (in src/), and rebuild.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # 'rviz_config' argument: which RViz layout to open (defaults to the QBot one).
    config_arg = DeclareLaunchArgument(
        'rviz_config',
        default_value=os.path.join(
            get_package_share_directory('qbot_rviz'), 'rviz', 'qbot_platform.rviz'),
        description='Full path to the RViz config file')

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', LaunchConfiguration('rviz_config')])

    return LaunchDescription([config_arg, rviz])
