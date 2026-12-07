# This is the launch file that starts up the basic QBot Platform nodes,
# plus the TF node. Then start the cartographer.
#
# odom_source:=wheel (default)  Cartographer uses the driver's wheel odometry (/qbot_platform_odometry).
# odom_source:=ekf              Cartographer uses the pose from qbot_localization's ekf_localization_node
#                               (ekf_scan_match RT model), published on /ekf_odom. Everything else,
#                               including the Cartographer config, is the same, so the two runs differ
#                               only in the odometry source.
# replay:=true                  Do not start the robot (driver, lidar, driver RT model). Play a bag of
#                               /scan, /qbot_imu, /qbot_speed_feedback and /qbot_platform_odometry with
#                               `ros2 bag play --clock` instead. Sets use_sim_time.

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
import subprocess

from launch.actions import (IncludeLaunchDescription, DeclareLaunchArgument, ExecuteProcess, LogInfo,
                            OpaqueFunction, RegisterEventHandler, TimerAction)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import (OnProcessExit, OnProcessStart)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (PathJoinSubstitution, LaunchConfiguration, PythonExpression)

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

def exit_ekf_scan_match_cb(context):
    # Same as qbot_localization_launch.py: stop the EKF RT model when the EKF node exits.
    subprocess.run('quarc_run -q -t tcpip://localhost:17000 ekf_scan_match', shell=True, capture_output=True)


def generate_launch_description():
    odom_source = LaunchConfiguration('odom_source')
    replay = LaunchConfiguration('replay')
    use_ekf = PythonExpression(["'", odom_source, "' == 'ekf'"])
    # In replay mode the bag's /clock drives every node.
    use_sim = PythonExpression(["'true' if '", replay, "' == 'true' or '", LaunchConfiguration('use_sim'), "' == 'true' else 'false'"])
    odom_topic = PythonExpression(["'/ekf_odom' if '", odom_source, "' == 'ekf' else '/qbot_platform_odometry'"])

    cartographer_config_dir = PathJoinSubstitution(
        [
            FindPackageShare('qbot_hardware'),
            'config',
        ]
    )
    configuration_basename = LaunchConfiguration('configuration_basename')
    resolution = LaunchConfiguration('resolution')
    publish_period_sec = LaunchConfiguration('publish_period_sec', default='1.0')

    qbot_platform_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([os.path.join(
            get_package_share_directory('qbot_hardware'), 'launch', 'qbot_platform_launch.py')]
        ),
        condition=UnlessCondition(replay),
    )

    # EKF odometry (odom_source:=ekf). The RT model runs live in replay too, fed from the bag.
    ekf_scan_match_rt_executable = PathJoinSubstitution(
        [FindPackageShare('qbot_localization'), 'rt_models', 'ekf_scan_match.rt-linux_qbot_platform'])
    ekf_rt_model_start = ExecuteProcess(
            cmd=['quarc_run', '-r -t tcpip://localhost:17000', ekf_scan_match_rt_executable, '-d %d -uri tcpip://%m:17002'],
            name='EkfScanMatchModelStart',
            shell=True,
            condition=IfCondition(use_ekf),
        )
    ekf_localization_node = Node(
            package='qbot_localization',
            executable='ekf_localization_node',
            name='ekf_localization_node',
            output='screen',
            parameters=[{
                'use_sim_time': use_sim,
                'imu_topic': 'qbot_imu',
                'speed_topic': '/qbot_speed_feedback',
                'odom_pub': True,
                'odom_topic': '/ekf_odom',
                # Cartographer publishes map -> base_link itself (published_frame = base_link),
                # so the EKF must not also publish odom -> base_link.
                'tf_pub': False,
            }],
        )
    start_ekf_after_rt_model = RegisterEventHandler(
        OnProcessStart(
            target_action=ekf_rt_model_start,
            on_start=[
                LogInfo(msg='EKF model started. Waiting 2 seconds before starting ekf_localization_node.'),
                TimerAction(period=2.0, actions=[ekf_localization_node]),
            ],
        ),
        condition=IfCondition(use_ekf),
    )
    stop_ekf_model_on_exit = RegisterEventHandler(
        OnProcessExit(
            target_action=ekf_localization_node,
            on_exit=[
                OpaqueFunction(function=exit_ekf_scan_match_cb),
                LogInfo(msg='ekf_localization_node exited; stopping ekf_scan_match RT model.'),
            ],
        ),
        condition=IfCondition(use_ekf),
    )

    odom_source_la = DeclareLaunchArgument(
            'odom_source',
            default_value='wheel',
            choices=['wheel', 'ekf'],
            description="Odometry for Cartographer: 'wheel' (/qbot_platform_odometry) or 'ekf' (ekf_localization_node on /ekf_odom)")

    replay_la = DeclareLaunchArgument(
            'replay',
            default_value='false',
            description='true: do not start the robot; play a bag with --clock instead')


#    qbot_platform_to_lidar_tf_node = Node(
#            package='qbot_hardware',
#            executable='fixed_lidar_frame',
#            name='fixed_lidar_frame')
# Use a static transform publisher instead:
    qbot_platform_to_lidar_tf_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_lidar_tf',
        parameters=[{'use_sim_time': use_sim}],
        arguments=['--x', '0.22',  # measured from on-the-spot turns 2026-11-25
                   '--y', '0.0', '--z', '0.2',
                   '--roll', '0.0', '--pitch', '0.0', '--yaw', '1.57',
                   '--frame-id', 'base_link', '--child-frame-id', 'base_scan'])


    # IMU frame: Cartographer requires it to coincide with the tracking frame (base_link).
    # The IMU reads +g on z at rest, so identity rotation; zero translation.
    qbot_platform_to_imu_tf_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_imu_tf',
        parameters=[{'use_sim_time': use_sim}],
        arguments=['--frame-id', 'base_link', '--child-frame-id', 'imu'])

    configuration_basename_la = DeclareLaunchArgument(
            'configuration_basename',
            default_value='qbot_platform_2d.lua',
            description='Name of LUA file for cartographer')

    use_sim_la = DeclareLaunchArgument(
            'use_sim',
            default_value='false',
            description='Start robot in Gazebo simulation')

    resolution_la = DeclareLaunchArgument(
            'resolution',
            default_value='0.05',
            description='Resolution of a grid cell of occupancy grid')

    publish_period_sec_la = DeclareLaunchArgument(
            'publish_period_sec',
            default_value='1.0',
            description='Publishing period')

   # cartographer_node = Node(
   #         package='cartographer_ros',
   #         executable='cartographer_node',
   #         output='screen',
   #         parameters=[{'use_sim_time': use_sim}],
   #         arguments=['-configuration_directory', cartographer_config_dir,
   #                    '-configuration_basename', configuration_basename])

    cartographer_node = Node(
            package='cartographer_ros',
            executable='cartographer_node',
            output='screen',
            parameters=[{'use_sim_time': use_sim}],
            arguments=['-configuration_directory', cartographer_config_dir,
                       '-configuration_basename', configuration_basename],
            remappings=[('odom', odom_topic),
                        ('imu', '/qbot_imu')])

    cartographer_occupancy_grid_node = Node(
            package='cartographer_ros',
            executable='cartographer_occupancy_grid_node',
            output='screen',
            parameters=[{'use_sim_time': use_sim}],
            arguments=['-resolution', resolution, '-publish_period_sec', publish_period_sec])

    return LaunchDescription([
        odom_source_la,
        replay_la,
        qbot_platform_launch,
        ekf_rt_model_start,
        start_ekf_after_rt_model,
        stop_ekf_model_on_exit,
        configuration_basename_la,
        use_sim_la,
        resolution_la,
        publish_period_sec_la,
        cartographer_node,
        cartographer_occupancy_grid_node,
        qbot_platform_to_lidar_tf_node,
        qbot_platform_to_imu_tf_node,
    ])
