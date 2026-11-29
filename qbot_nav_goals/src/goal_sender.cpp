// goal_sender: drive the QBot through a list of goal points on the map.
//
// How it works:
//   - A goal is sent by publishing a PoseStamped on /goal_pose.
//     Nav2 listens to this topic (like move_base_simple/goal in ROS 1)
//     and drives the robot there.
//   - Nav2 reports how each goal is going on /navigate_to_pose/_action/status
//     (like /move_base/status in ROS 1). When it says the goal SUCCEEDED,
//     we send the next one.
//
// Run this after qbot_platform_map_localization_launch.py is running and the
// robot is localized ("2D Pose Estimate" in RViz):
//   ros2 run qbot_nav_goals goal_sender

#include <cmath>
#include <iostream>
#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "action_msgs/msg/goal_status.hpp"
#include "action_msgs/msg/goal_status_array.hpp"

// ===== EDIT YOUR GOALS HERE =====
// Each goal is {x, y, yaw}: position on the map in metres, heading in radians
// (0 = along the map's x axis, 1.57 = along y, 3.14 = along -x, -1.57 = along -y).
// To find a point: in RViz use the "Publish Point" tool and click the map,
// while running:  ros2 topic echo /clicked_point
const int NUM_GOALS = 4;
double goals[NUM_GOALS][3] = {
  // a 2 m square centred on the map origin, driving anticlockwise.
  // Each heading points along the next side of the square.
  { 1.0, -1.0,  1.57},
  { 1.0,  1.0,  3.14},
  {-1.0,  1.0, -1.57},
  {-1.0, -1.0,  0.0},
};
// ================================

// Latest news from Nav2 about the newest goal. The callback fills these in.
int nav_status = 0;           // a GoalStatus code, e.g. STATUS_SUCCEEDED
double nav_goal_time = 0.0;   // when Nav2 accepted that goal (seconds)

// Called every time Nav2 publishes the status of its goals.
// The list can hold several recent goals; we keep the newest one.
void status_callback(const action_msgs::msg::GoalStatusArray & msg)
{
  for (const auto & goal : msg.status_list) {
    double accepted_time = rclcpp::Time(goal.goal_info.stamp).seconds();
    if (accepted_time >= nav_goal_time) {
      nav_goal_time = accepted_time;
      nav_status = goal.status;
    }
  }
}

int main(int argc, char * argv[])
{
  // initialize ros2 node
  rclcpp::init(argc, argv);
  rclcpp::Node::SharedPtr node = rclcpp::Node::make_shared("goal_sender");

  // publisher for goals: Nav2 drives to each pose published here
  auto goal_pub = node->create_publisher<geometry_msgs::msg::PoseStamped>("/goal_pose", 10);

  // subscriber for Nav2's goal status.
  // Nav2 keeps its last status for late subscribers ("transient local"
  // durability, like a latched topic in ROS 1), so we ask for that too.
  auto status_sub = node->create_subscription<action_msgs::msg::GoalStatusArray>(
    "/navigate_to_pose/_action/status", rclcpp::QoS(10).transient_local(), status_callback);

  int current = 0;         // index of the goal we are working on
  bool goal_sent = false;  // true once the current goal has been published
  double sent_time = 0.0;  // when we published the current goal (seconds)

  rclcpp::WallRate loop_rate(2);  // run the loop twice per second
  while (rclcpp::ok() && current < NUM_GOALS) {
    rclcpp::spin_some(node);  // let ROS run callbacks (updates nav_status)

    if (goal_pub->get_subscription_count() == 0) {
      // Nav2 is not listening yet; a goal published now would be lost
      std::cout << "Waiting for Nav2 to listen on /goal_pose..." << std::endl;
    } else if (!goal_sent) {
      // send the current goal (only once: re-sending restarts navigation)
      geometry_msgs::msg::PoseStamped msg;
      msg.header.stamp = node->get_clock()->now();
      msg.header.frame_id = "map";  // goal is a position on the map
      msg.pose.position.x = goals[current][0];
      msg.pose.position.y = goals[current][1];
      // heading (yaw) as a quaternion; for a turn about the vertical axis
      // only z and w are needed
      double yaw = goals[current][2];
      msg.pose.orientation.z = std::sin(yaw / 2.0);
      msg.pose.orientation.w = std::cos(yaw / 2.0);

      goal_pub->publish(msg);
      goal_sent = true;
      sent_time = node->get_clock()->now().seconds();
      std::cout << "Sent goal " << current + 1 << " of " << NUM_GOALS
                << ": x=" << goals[current][0] << " y=" << goals[current][1] << std::endl;
    } else if (nav_goal_time >= sent_time) {
      // Nav2 has accepted our goal; check how it is going
      if (nav_status == action_msgs::msg::GoalStatus::STATUS_SUCCEEDED) {
        std::cout << "Reached goal " << current + 1 << std::endl;
        current++;          // move on to the next goal
        goal_sent = false;  // it will be sent next time round the loop
      } else if (nav_status == action_msgs::msg::GoalStatus::STATUS_ABORTED ||
        nav_status == action_msgs::msg::GoalStatus::STATUS_CANCELED)
      {
        std::cout << "Nav2 could not reach goal " << current + 1 << ", skipping it" << std::endl;
        current++;
        goal_sent = false;
      }
      // otherwise Nav2 is still driving: keep waiting
    }

    loop_rate.sleep();  // wait until it is time for the next loop
  }

  std::cout << "Finished all goals." << std::endl;
  rclcpp::shutdown();
  return 0;
}
