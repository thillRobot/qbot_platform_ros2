"""Map the room with RTAB-Map using the RealSense camera, the lidar and wheel odometry.

What this starts:
  1. The robot driver and lidar        (from qbot_platform_launch.py)
  2. The lidar's position on the robot (static transform base_link -> base_scan)
  3. odom_to_tf                        (odom -> base_link transform, and odometry on /odom)
  4. The RealSense camera              (from qbot_platform_camera_launch.py)
  5. RTAB-Map                          (builds the map, publishes map -> odom)

How to run (drive with the teleop keyboard in another terminal):
  ros2 launch qbot_hardware qbot_platform_rtabmap_launch.py
  ros2 launch qbot_hardware qbot_platform_rtabmap_launch.py new_map:=false   (keep adding to the last map)

What RTAB-Map publishes:
  /map                 2D occupancy grid (same topic as Cartographer)
  /rtabmap/cloud_map   3D colored point cloud of the room
The map database is saved in ~/.ros/rtabmap.db when you stop with Ctrl+C.

In RViz: the qbot_rviz layout already shows /map. Add PointCloud2 (/rtabmap/cloud_map)
for the 3D view.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory('qbot_hardware')

    # 'new_map' argument: true deletes the old map database and starts fresh.
    new_map_arg = DeclareLaunchArgument(
        'new_map', default_value='true',
        description='true: start a new map, false: continue the map in ~/.ros/rtabmap.db')

    # 1. Robot driver and lidar.
    robot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'qbot_platform_launch.py')))

    # 2. Where the lidar sits on the robot (same as the other launch files).
    lidar_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=['--x', '0.22', '--z', '0.2', '--yaw', '1.57',
                   '--frame-id', 'base_link', '--child-frame-id', 'base_scan'])

    # 3. odom -> base_link transform from the wheel odometry.
    odom_tf = Node(
        package='qbot_hardware',
        executable='odom_to_tf.py')

    # 4. RealSense camera and its position on the robot.
    camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'qbot_platform_camera_launch.py')))

    # 5. RTAB-Map settings. RTAB-Map's own settings are strings.
    rtabmap_params = {
        'frame_id': 'base_link',          # the robot body
        'map_frame_id': 'map',
        'odom_frame_id': 'odom',          # read wheel odometry from TF (odom -> base_link)
        'subscribe_depth': True,          # use the camera's color + depth images
        'subscribe_scan': True,           # and the lidar
        'approx_sync': True,              # camera and lidar are not time-synchronized
        'queue_size': 30,                 # room to match camera frames with lidar scans
        'qos_scan': 2,                    # the lidar publishes Best Effort
        'Reg/Strategy': '1',              # match lidar scans (ICP) between key frames
        'Reg/Force3DoF': 'true',          # the robot drives on a flat floor (x, y, yaw only)
        'RGBD/NeighborLinkRefining': 'true',  # correct wheel odometry with the lidar
        'RGBD/ProximityBySpace': 'true',  # look for loop closures near the robot
        'Grid/Sensor': '2',               # 2D map from lidar + camera (camera sees table tops)
        'Grid/RangeMax': '5.0',           # ignore camera points farther than 5 m
        'Grid/MaxObstacleHeight': '1.0',  # ignore things higher than 1 m
        'Icp/VoxelSize': '0.05',
        'Icp/MaxCorrespondenceDistance': '0.1',
    }

    # Camera and lidar topics RTAB-Map listens to (odometry comes from TF).
    rtabmap_remaps = [
        ('rgb/image', '/camera/color/image_raw'),
        ('rgb/camera_info', '/camera/color/camera_info'),
        ('depth/image', '/camera/aligned_depth_to_color/image_raw'),
        ('scan', '/scan'),
        ('map', '/map'),                  # publish the 2D map on /map, like Cartographer
    ]

    # Start RTAB-Map with a new map (deletes the old database) ...
    rtabmap_new = Node(
        package='rtabmap_slam', executable='rtabmap', namespace='rtabmap',
        parameters=[rtabmap_params], remappings=rtabmap_remaps,
        arguments=['--delete_db_on_start'],
        condition=IfCondition(LaunchConfiguration('new_map')))

    # ... or keep adding to the last map.
    rtabmap_continue = Node(
        package='rtabmap_slam', executable='rtabmap', namespace='rtabmap',
        parameters=[rtabmap_params], remappings=rtabmap_remaps,
        condition=UnlessCondition(LaunchConfiguration('new_map')))

    return LaunchDescription([
        new_map_arg, robot, lidar_tf, odom_tf, camera, rtabmap_new, rtabmap_continue])
