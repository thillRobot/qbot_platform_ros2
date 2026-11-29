# tutorialN - qbot-platform-navigation - qbot_platform_ros2

## Overview

ROS Assignment N - Complete Tutorial N: QBot Platform Mapping and Navigation

## Tutorial

Follow the steps below to build a map of the room with the QBot Platform using Cartographer SLAM, then use the saved map to localize and navigate the robot with Nav2.

Each step uses a terminal on the robot. Connect to the robot from the lab PC with ssh. Use tmux so that several terminals can share the same ssh connection: `Ctrl+B` then `C` opens a new window, and `Ctrl+B` then `N` moves to the next one.

```
  ssh nvidia@<robot-ip>
```

Stop every ROS program with `Ctrl+C`. Do not use `Ctrl+Z`. It only pauses the program, and a paused driver keeps the next launch from starting.

### Part 1 - Map generation with Cartographer SLAM

Start the robot driver, the lidar and Cartographer SLAM.

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py
```

The robot's position when this command starts becomes the origin (0, 0) of the map. Start from a spot that is easy to find again, for example a tape mark on the floor.

On the lab PC, open RViz to watch the map being built.

```
  rviz2
```

Set the Fixed Frame to `map`. Add a Map display on the `/map` topic and a LaserScan display on the `/scan` topic. If the laser scan does not appear, expand the LaserScan display, then Topic, and set the Reliability Policy to Best Effort and the Durability Policy to Volatile.

Open a new terminal (or tmux window) on the robot, and start a keyboard node to drive the robot.

```
  ros2 run qbot_hardware qbot_teleop_keyboard.py
```

This is the standard `teleop_twist_keyboard` with slower default speeds (0.2 m/s and 0.4 rad/s instead of 0.5 m/s and 1.0 rad/s), which are slow enough to make a good map. The keys are the same: `i`, `j`, `l` and `,` drive forward, turn left, turn right and reverse, `u`, `o`, `m` and `.` drive in an arc, and `k` stops. `q`/`z` raise or lower both speeds by 10%, `w`/`x` only the forward speed, and `e`/`c` only the turning speed.

Drive slowly along the walls of the room. Fast turns make the walls in the map shift. Finish near the starting point so that the map closes up.

When the map looks complete in RViz, stop the robot with the `k` key. Open another terminal on the robot and save the map. Leave Cartographer running while the map is saved.

```
  ros2 run nav2_map_server map_saver_cli -f ~/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map
```

The map is now saved as two files in the `qbot_hardware/maps` folder. `my_map.pgm` is an image of the map, and `my_map.yaml` describes the map's resolution and origin.

Open `my_map.yaml` and change the line `free_thresh: 0.25` to `free_thresh: 0.19`. With 0.25, the unexplored (grey) parts of the map are loaded as free space.

```
  nano ~/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map.yaml
```

Stop the keyboard node and Cartographer with `Ctrl+C`.

### Part 2 - Navigation with generated map

Start the robot driver, the lidar, the saved map, AMCL localization and Nav2 navigation. The `map` argument gives the full path to the map saved in Part 1.

```
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py map:=$HOME/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map.yaml
```

The robot will move by itself in this part. Keep the area clear, and stay close to the robot. To stop the robot at any time, press `Ctrl+C` in the terminal running this launch file.

On the lab PC, open RViz.

```
  rviz2
```

Set the Fixed Frame to `map`. Add a Map display on the `/map` topic. The map is only sent once when the launch starts, so expand the Map display, then Topic, and set the Durability Policy to Transient Local. The saved map should now appear. Add a LaserScan display on the `/scan` topic with the Reliability Policy set to Best Effort.

Use the 2D Pose Estimate button at the top of RViz to show the robot where it is on the map. Click the robot's position on the map, and drag in the direction the robot is facing. The laser scan should now line up with the walls of the map. If the scan does not move after a 2D Pose Estimate, click it again.

To watch AMCL localize the robot, add a ParticleCloud display on the `/particle_cloud` topic with the Reliability Policy set to Best Effort. The particles start spread out and gather around the robot as it moves.

Use the 2D Goal Pose button to send the robot to a point on the map. Click the goal position, and drag in the direction the robot should face when it arrives. Nav2 plans a path around the obstacles and drives the robot there. Add a Path display on the `/plan` topic to see the planned path. The robot moves slowly (about 0.175 m/s) and turns slowly at the goal. As the robot moves, AMCL keeps correcting its position on the map.

To see how Nav2 keeps the robot away from obstacles, add two more Map displays, one on `/global_costmap/costmap` and one on `/local_costmap/costmap`, with the Color Scheme set to costmap and the Durability Policy set to Transient Local. The colored band around each obstacle is the area the robot's center must stay out of.

Next, send goals from a C++ node instead of RViz. The `goal_sender` node in the `qbot_nav_goals` package drives the robot through a list of goals. It publishes each goal on the `/goal_pose` topic, the same topic RViz uses, and waits for Nav2 to report that the goal was reached before it sends the next one.

The goals are listed near the top of `goal_sender.cpp`. Each goal is `{x, y, yaw}`: the position on the map in meters, and the heading in radians.

```
  nano ~/ros2_ws/src/qbot_platform_ros2/qbot_nav_goals/src/goal_sender.cpp
```

To find the coordinates of a point on the map, open a new terminal on the robot and print the points clicked in RViz.

```
  ros2 topic echo /clicked_point
```

Use the Publish Point button in RViz and click a point on the map. Its x and y are printed in the terminal. Pick goals in open space, at least 0.5 m away from walls and furniture. Edit the goal list in `goal_sender.cpp`, and set `NUM_GOALS` to the number of goals.

Rebuild the package after every change to the goals.

```
  cd ~/ros2_ws
```

```
  colcon build --packages-select qbot_nav_goals
```

Make sure the robot is localized (the laser scan lines up with the map), then start the goal sender.

```
  ros2 run qbot_nav_goals goal_sender
```

The node prints each goal as it is sent, and "Reached goal" as each one is reached. If Nav2 cannot reach a goal, the node skips it and moves on. Stopping the goal sender with `Ctrl+C` does not stop the robot, because Nav2 keeps driving to the last goal it was sent. To stop the robot, press `Ctrl+C` in the terminal running the launch file.

## Summary of commands

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py
```

```
  rviz2
```

```
  ros2 run qbot_hardware qbot_teleop_keyboard.py
```

```
  ros2 run nav2_map_server map_saver_cli -f ~/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map
```

```
  ros2 launch qbot_hardware qbot_platform_map_localization_launch.py map:=$HOME/ros2_ws/src/qbot_platform_ros2/qbot_hardware/maps/my_map.yaml
```

```
  ros2 topic echo /clicked_point
```

```
  cd ~/ros2_ws
```

```
  colcon build --packages-select qbot_nav_goals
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
