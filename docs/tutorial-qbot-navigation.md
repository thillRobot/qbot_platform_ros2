# tutorialN - qbot-platform-navigation - qbot_platform_ros2

## Overview

ROS Assignment N - Complete Tutorial N: QBot Platform Mapping and Navigation

## Tutorial

Build a map of the room with the QBot Platform, navigate on the saved map with Nav2, and send goals to Nav2 from a C++ node. RViz runs on the lab PC; everything else runs on the robot.

### Setup

**Until *Log in to the robot*, run every command in a terminal on the PC, not in an ssh window to the robot.** The robot is already set up; running these there breaks it.

#### Start clean

Log in to the lab PC as `student`. The account is shared, so first remove what the last group left: their workspaces, their Fast DDS profile and their `~/.bashrc` changes. Your files in Desktop, Documents and Pictures are not touched.

```
  rm -rf ~/ros2_ws ~/ros2_ws_* ~/fastdds_qbot.xml && cp /etc/skel/.bashrc ~/.bashrc
```

Close this terminal and open a new one.

#### Build RViz on the PC

Clone the repository and build the `qbot_rviz` package. Only `qbot_rviz` is built on the PC; the other packages need libraries that are only on the robot.

```
  source /opt/ros/humble/setup.bash
```

```
  mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
```

```
  git clone https://github.com/thillRobot/qbot_platform_ros2.git
```

```
  cd ~/ros2_ws && colcon build --packages-select qbot_rviz
```

#### Point the PC at your robot

These commands are for the PC only.

The lab Wi-Fi blocks the automatic discovery ROS 2 normally uses, so the PC needs the robot's IP address. Copy the Fast DDS profile and put your robot's IP in it.

```
  cp ~/ros2_ws/src/qbot_platform_ros2/qbot_rviz/config/fastdds_qbot.xml ~/fastdds_qbot.xml
```

```
  sed -i 's/ROBOT_IP/<robot-ip>/' ~/fastdds_qbot.xml
```

Check the profile. The second address must be your robot's IP, not `ROBOT_IP`.

```
  grep address ~/fastdds_qbot.xml
```

Add these settings to `~/.bashrc` so every new terminal has them.

```
  echo 'source /opt/ros/humble/setup.bash' >> ~/.bashrc
```

```
  echo 'export FASTRTPS_DEFAULT_PROFILES_FILE=$HOME/fastdds_qbot.xml' >> ~/.bashrc
```

Each robot has its own ROS domain ID so the robots do not mix. Use your robot's domain ID from your instructor.

```
  echo 'export ROS_DOMAIN_ID=<domain-id>' >> ~/.bashrc
```

```
  echo 'source ~/ros2_ws/install/setup.bash' >> ~/.bashrc
```

Open a new terminal so these settings take effect.

#### Switching robots

Only do this if you move to a different robot. Run the whole first command; it copies a fresh profile and puts the new robot's IP in it.

**Warning:** copying the profile without the `sed` part leaves `ROBOT_IP` in the profile, and the PC will not see any robot.

```
  cp ~/ros2_ws/src/qbot_platform_ros2/qbot_rviz/config/fastdds_qbot.xml ~/fastdds_qbot.xml && sed -i 's/ROBOT_IP/<robot-ip>/' ~/fastdds_qbot.xml
```

```
  sed -i 's/ROS_DOMAIN_ID=.*/ROS_DOMAIN_ID=<domain-id>/' ~/.bashrc
```

Check both, then open a new terminal and run `ros2 daemon stop`.

```
  grep address ~/fastdds_qbot.xml && grep ROS_DOMAIN_ID ~/.bashrc
```

#### Log in to the robot

Connect to the robot with ssh, using the password from your instructor. Use tmux on the robot to open more terminals: `Ctrl+B` then `C` opens a window, `Ctrl+B` then `N` switches windows.

```
  ssh nvidia@<robot-ip>
```

The first time you connect, ssh asks `Are you sure you want to continue connecting (yes/no/[fingerprint])?`. Type `yes` and press Enter.

Check that the robot uses the same domain ID as the PC.

```
  echo $ROS_DOMAIN_ID
```

Stop ROS programs with `Ctrl+C`, never `Ctrl+Z`. `Ctrl+Z` only pauses a program, and a paused driver blocks the next launch.

### Part 1 - Mapping (Cartographer SLAM)

On the robot, start the driver, lidar and Cartographer. Where the robot is now becomes the map origin (0, 0).

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py
```

Cartographer uses the wheel odometry, the IMU and lidar points up to 8 m away, with loop closure on (`qbot_hardware/config/qbot_platform_2d.lua`). Loop closure is what keeps walls from coming out doubled: when the robot comes back to a place it has already mapped, Cartographer matches the two and corrects the drift.

On the PC, open RViz.

```
  ros2 launch qbot_rviz qbot_rviz_launch.py
```

In a new robot terminal, start the keyboard node. This is `teleop_twist_keyboard` with slower default speeds (0.2 m/s, 0.4 rad/s). `i` `j` `l` `,` drive, `k` stops.

```
  ros2 run qbot_hardware qbot_teleop_keyboard.py
```

Drive slowly around the room, turning slowly. Go around the room twice, then finish where you started, facing the same way. The second lap gives loop closure places to match. In RViz the map may shift or straighten slightly when a loop closes; that is the correction, not an error.

When the map is complete, stop the robot (`k`) and wait until the map in RViz stops changing. Then save the map from another robot terminal, with Cartographer still running.

```
  ros2 run nav2_map_server map_saver_cli -f ~/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map --occ 0.65 --free 0.19 --ros-args -p save_map_timeout:=10.0
```

This saves `my_map.pgm` and `my_map.yaml`. Keep `--free` below 0.196; with the default 0.25, unexplored areas load as free space. `save_map_timeout` gives the saver 10 seconds to receive the map instead of 2.

Stop the keyboard node and Cartographer with `Ctrl+C`.

### Part 2 - Navigation (Nav2 with the saved map)

On the robot, start the driver, the saved map, AMCL and Nav2. The robot will move on its own in this part; stay close, and press `Ctrl+C` here to stop it.

```
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py map:=$HOME/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map.yaml
```

On the PC, open RViz. The saved map and the laser scan should appear.

```
  ros2 launch qbot_rviz qbot_rviz_launch.py
```

Click 2D Pose Estimate, then click and drag on the map to show where the robot is and which way it faces. The scan should line up with the walls; if not, try again.

Click 2D Goal Pose and set a goal. Nav2 plans a path and drives there slowly.

Optional displays (Add > By topic): `/plan` (Path), `/particle_cloud` (ParticleCloud, Reliability Best Effort), and `/global_costmap/costmap` and `/local_costmap/costmap` (Map, Color Scheme costmap, Durability Transient Local).

### Part 3 - Sending goals (goal_sender)

Keep Part 2 running with the robot localized. The `goal_sender` node in `qbot_nav_goals` drives the robot through a list of goals.

```
  nano ~/ros2_ws/src/qbot_platform_ros2/qbot_nav_goals/src/goal_sender.cpp
```

How it works:

 - `goals` holds `{x, y, yaw}` for each goal (meters, radians on the map). `NUM_GOALS` is how many.
 - Each goal is published once on `/goal_pose`, the topic 2D Goal Pose uses (like `move_base_simple/goal` in ROS 1).
 - Nav2 reports progress on `/navigate_to_pose/_action/status` (like `/move_base/status`). On SUCCEEDED the next goal is sent; on ABORTED or CANCELED the goal is skipped.

Run it with the provided goals, a 2 m square around the origin.

```
  ros2 run qbot_nav_goals goal_sender
```

`Ctrl+C` on `goal_sender` does not stop the robot; stop it from the launch terminal.

To pick your own goals, print clicked points, then use Publish Point in RViz. Choose open space at least 0.5 m from obstacles.

```
  ros2 topic echo /clicked_point
```

Edit the goal list, for example:

```
  const int NUM_GOALS = 3;
  double goals[NUM_GOALS][3] = {
    { 1.0, -1.0,  1.57},
    { 1.0,  1.0,  3.14},
    {-1.0,  1.0, -1.57},
  };
```

Rebuild and run again.

```
  cd ~/ros2_ws && colcon build --packages-select qbot_nav_goals
```

```
  ros2 run qbot_nav_goals goal_sender
```

## Summary of commands

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py
```

```
  ros2 launch qbot_rviz qbot_rviz_launch.py
```

```
  ros2 run qbot_hardware qbot_teleop_keyboard.py
```

```
  ros2 run nav2_map_server map_saver_cli -f ~/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map --occ 0.65 --free 0.19 --ros-args -p save_map_timeout:=10.0
```

```
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py map:=$HOME/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map.yaml
```

```
  ros2 topic echo /clicked_point
```

```
  cd ~/ros2_ws && colcon build --packages-select qbot_nav_goals
```

```
  ros2 run qbot_nav_goals goal_sender
```

## Deliverable

Write a short summary (1-2 paragraphs) of what you accomplished and what you struggled with. Include the following screenshots, and submit the summary and screenshots as a single PDF.

 - RViz showing the finished map from Part 1 with the laser scan
 - RViz showing the robot localized on the saved map, with the laser scan lined up with the walls
 - RViz showing the planned path to a 2D Goal Pose
 - The terminal output of `goal_sender` after it has reached all of your goals, and your goal list in `goal_sender.cpp`
