"""Start the QBot's RealSense D435 camera (color + depth) for RViz and RTAB-Map.

This uses Intel's realsense2_camera driver, not Quanser's rgbd node, because it
also publishes camera_info and depth aligned to the color image.

Run it next to a robot launch (cartographer or map_localization), which
provides base_link:
  ros2 launch qbot_hardware qbot_platform_camera_launch.py

Main topics:
  /camera/color/image_raw                   color image
  /camera/aligned_depth_to_color/image_raw  depth, lined up with the color image
  /camera/color/camera_info                 camera calibration
  /camera/depth/color/points                colored point cloud (pointcloud:=true)
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # 'pointcloud' argument: also publish a colored point cloud (heavy over Wi-Fi).
    pointcloud_arg = DeclareLaunchArgument(
        'pointcloud', default_value='false',
        description='true: also publish /camera/depth/color/points')

    # 1. The RealSense driver. 640x480 at 15 fps keeps the Jetson and Wi-Fi load low.
    realsense = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('realsense2_camera'), 'launch', 'rs_launch.py')),
        launch_arguments={
            'camera_name': 'camera',
            'rgb_camera.profile': '640,480,15',
            'depth_module.profile': '640,480,15',
            'align_depth.enable': 'true',        # depth lined up with the color image
            'pointcloud.enable': LaunchConfiguration('pointcloud'),
            'initial_reset': 'true',             # recovers a camera left in a bad state
        }.items())

    # 2. Where the camera sits on the robot: under the lidar, 0.22 m forward,
    #    0.125 m above the floor, facing forward (measured 2026-12-07).
    camera_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_camera_tf',
        arguments=['--x', '0.22', '--y', '0.0', '--z', '0.125',
                   '--frame-id', 'base_link', '--child-frame-id', 'camera_link'])

    return LaunchDescription([pointcloud_arg, realsense, camera_tf])
