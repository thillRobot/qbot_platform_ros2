cmake_minimum_required(VERSION 3.8)
project(qbot_nav_goals)

# Packages this code uses.
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(action_msgs REQUIRED)

# Build the goal_sender node from src/goal_sender.cpp.
add_executable(goal_sender src/goal_sender.cpp)
ament_target_dependencies(goal_sender rclcpp geometry_msgs action_msgs)

# Install it so "ros2 run qbot_nav_goals goal_sender" can find it.
install(TARGETS goal_sender
  DESTINATION lib/${PROJECT_NAME})

ament_package()
