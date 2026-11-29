cmake_minimum_required(VERSION 3.8)
project(qbot_rviz)

# This package has no code, only an RViz config and a launch file, so it
# builds on any PC with ROS 2 (unlike qbot_hardware, which needs the
# Quanser libraries that are only on the robot).
find_package(ament_cmake REQUIRED)

# Install the RViz config, launch file and Fast DDS profile template.
install(DIRECTORY launch rviz config
  DESTINATION share/${PROJECT_NAME}/
)

ament_package()
