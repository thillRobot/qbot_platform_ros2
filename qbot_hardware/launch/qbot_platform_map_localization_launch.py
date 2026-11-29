"""Run the QBot Platform on a saved map: localize and navigate (no mapping).

What this starts:
  1. The robot driver and lidar        (from qbot_platform_launch.py)
  2. The lidar's position on the robot (static transform base_link -> base_scan)
  3. odom_to_tf                        (odom -> base_link transform, and odometry on /odom)
  4. map_server                        (publishes the saved map on /map)
  5. amcl                              (finds the robot on the map, publishes map -> odom)
  6. lifecycle_manager                 (switches map_server and amcl on)
  7. Nav2 navigation                   (plans a path to a goal and drives the robot there)

How to run:
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py map:=/full/path/to/map.yaml

In RViz:
  - Set Fixed Frame to 'map'.
  - '2D Pose Estimate': show AMCL where the robot is (do this first).
  - '2D Goal Pose': send the robot to a point on the map. THE ROBOT WILL MOVE.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # Folder where this package's launch, config and maps files are installed.
    share = get_package_share_directory('qbot_hardware')

    # Settings file for map_server, amcl and the lifecycle manager.
    params_file = os.path.join(share, 'config', 'qbot_platform_localization.yaml')

    # 'map' argument: which saved map to load (defaults to maps/my_map.yaml).
    map_arg = DeclareLaunchArgument(
        'map',
        default_value=os.path.join(share, 'maps', 'my_map.yaml'),
        description='Full path to the map .yaml file')

    # 1. Robot driver and lidar.
    robot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'qbot_platform_launch.py')))

    # 2. Where the lidar sits on the robot: 0.22 m forward, 0.2 m up, turned 90 degrees.
    #    Keep this the same as in qbot_platform_cartographer_launch.py.
    lidar_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=['--x', '0.22', '--z', '0.2', '--yaw', '1.57',
                   '--frame-id', 'base_link', '--child-frame-id', 'base_scan'])

    # 3. odom -> base_link transform from the wheel odometry.
    odom_tf = Node(
        package='qbot_hardware',
        executable='odom_to_tf.py')

    # 4. Saved map server. The map file comes from the 'map' argument.
    map_server = Node(
        package='nav2_map_server',
        executable='map_server',
        name='map_server',
        parameters=[params_file, {'yaml_filename': LaunchConfiguration('map')}])

    # 5. AMCL localization.
    amcl = Node(
        package='nav2_amcl',
        executable='amcl',
        name='amcl',
        parameters=[params_file])

    # 6. Lifecycle manager: activates map_server, then amcl.
    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_localization',
        parameters=[params_file])

    # 7. Nav2 navigation: planner, controller, behaviours and the navigator that
    #    responds to '2D Goal Pose'. Uses Nav2's standard launch file with the
    #    QBot's navigation settings. That settings file says use_sim_time: True
    #    (for simulation), so we override it to false for the real robot.
    navigation = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('nav2_bringup'), 'launch', 'navigation_launch.py')),
        launch_arguments={
            'params_file': os.path.join(share, 'config', 'qbot_platform_slam_and_nav.yaml'),
            'use_sim_time': 'false',
        }.items())

    return LaunchDescription([
        map_arg,
        robot,
        lidar_tf,
        odom_tf,
        map_server,
        amcl,
        lifecycle_manager,
        navigation,
    ])
