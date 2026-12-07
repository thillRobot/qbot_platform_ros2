# Mapping test: wheel odometry vs EKF odometry

Cartographer can take its odometry from one of two sources, chosen with the `odom_source` argument of `qbot_platform_cartographer_launch.py`:

| `odom_source` | Odometry topic | Comes from |
|---|---|---|
| `wheel` (default) | `/qbot_platform_odometry` | `qbot_platform_driver_interface`, integrated wheel speeds |
| `ekf` | `/ekf_odom` | `qbot_localization`'s `ekf_localization_node` and the `ekf_scan_match` RT model (lidar scan match fused with wheel speeds and gyro) |

Everything else is the same in both modes: the Cartographer config (`qbot_platform_2d.lua`, which also uses `/qbot_imu`), the lidar TF (x = 0.22 m) and the IMU TF. With `odom_source:=ekf` the EKF only publishes the `/ekf_odom` topic, not a TF, because Cartographer publishes `map -> base_link` itself.

To compare the two fairly, record one drive and replay the same bag through both modes. Two separate live drives differ in the path and speed as well as the odometry.

All commands run on the robot unless they say otherwise.

## 1. Record a drive

Mark the start position and heading on the floor with tape. Start Cartographer as usual (wheel mode) so you can watch the map in RViz on the PC while you drive:

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py
```

In a second robot terminal, start recording:

```
  mkdir -p ~/ekf_test && cd ~/ekf_test
  ros2 bag record -o drive1 /scan /qbot_imu /qbot_speed_feedback /qbot_platform_odometry
```

In a third robot terminal, drive with the keyboard (`k` stops):

```
  ros2 run qbot_hardware qbot_teleop_keyboard.py
```

Drive slowly around the room, go around it twice if you can, and stop exactly on the tape at the start, facing the same way. Stop the recording with `Ctrl+C`, then stop the keyboard node and Cartographer.

`/tf_static` is not recorded on purpose: the launch file publishes the lidar and IMU TFs during replay, so a changed offset applies to the old bag too.

## 2. Replay through each mode

Run each mode once with the same bag. The robot stays still; nothing drives it.

Wheel odometry:

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py replay:=true odom_source:=wheel
```

In a second terminal, play the bag:

```
  ros2 bag play ~/ekf_test/drive1 --clock
```

When playback ends, with Cartographer still running, save the map and the final pose:

```
  ros2 run nav2_map_server map_saver_cli -f ~/ekf_test/map_wheel --occ 0.65 --free 0.19
  ros2 topic echo --once /tracked_pose > ~/ekf_test/final_pose_wheel.txt
```

Stop Cartographer, then repeat with the EKF:

```
  ros2 launch qbot_hardware qbot_platform_cartographer_launch.py replay:=true odom_source:=ekf
```

Wait for `RT model stream connected.` before you start `ros2 bag play ~/ekf_test/drive1 --clock`. The EKF RT model runs live and is fed from the bag. Save the results under `map_ekf` and `final_pose_ekf.txt`.

Save the maps in `~/ekf_test`, not in `qbot_hardware/maps`, so the navigation map is not overwritten.

## 3. Compare

- **Return-to-start error:** the robot ended on the tape where it started, so the final `/tracked_pose` should be close to (0, 0, 0). The mode with the smaller position and heading error drifted less.
- **The maps:** open `map_wheel.pgm` and `map_ekf.pgm` side by side. Look for doubled or thick walls and for corners that do not close where the loop meets itself.
- **The odometry inputs on their own:** play the bag in EKF mode and run `ros2 topic echo /ekf_odom` and `ros2 topic echo /qbot_platform_odometry` near the end. These are the poses before Cartographer corrects them, so the one closer to (0, 0) at the end is the better odometry.

Because the EKF does its own lidar scan matching, Cartographer in EKF mode gets odometry that already uses the lidar. Part of any improvement can come from that, not only from fusing the gyro and wheels.
