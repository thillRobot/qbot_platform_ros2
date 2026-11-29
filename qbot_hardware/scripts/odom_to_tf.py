#!/usr/bin/env python3
"""Share the QBot's wheel odometry with Nav2.

Why this node exists:
  The QBot driver publishes its wheel odometry on /qbot_platform_odometry,
  but Nav2 expects two things the driver does not provide:
    1. the odom -> base_link transform (TF), used by AMCL and the costmaps
    2. odometry on the /odom topic, used by the Nav2 controller
  This node copies each odometry message into both.
"""
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster


class OdomToTf(Node):
    def __init__(self):
        super().__init__('odom_to_tf')
        # The broadcaster sends transforms on the /tf topic.
        self.broadcaster = TransformBroadcaster(self)
        # Republisher for the /odom topic that Nav2 listens to.
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        # Call on_odom() every time a new odometry message arrives.
        self.create_subscription(Odometry, '/qbot_platform_odometry', self.on_odom, 10)

    def on_odom(self, msg):
        # 1. Publish the transform odom -> base_link.
        t = TransformStamped()
        t.header.stamp = msg.header.stamp      # same time as the odometry reading
        t.header.frame_id = 'odom'             # parent frame
        t.child_frame_id = 'base_link'         # child frame (the robot body)
        # Copy the robot's position and heading from the odometry message.
        t.transform.translation.x = msg.pose.pose.position.x
        t.transform.translation.y = msg.pose.pose.position.y
        t.transform.translation.z = msg.pose.pose.position.z
        t.transform.rotation = msg.pose.pose.orientation
        self.broadcaster.sendTransform(t)

        # 2. Republish the same odometry message on /odom.
        self.odom_pub.publish(msg)


def main():
    rclpy.init()
    rclpy.spin(OdomToTf())


if __name__ == '__main__':
    main()
