#!/usr/bin/env python3
"""Drive the QBot with the keyboard, at speeds that are safe for mapping.

Keys (same layout as teleop_twist_keyboard):
        i
    j   k   l        i = forward    , = backward
        ,            j = turn left  l = turn right
                     k = stop       q = quit

The robot keeps doing the last command until another key is pressed.

Run:
  ros2 run qbot_hardware qbot_teleop_keyboard.py
Change the speeds (m/s and rad/s):
  ros2 run qbot_hardware qbot_teleop_keyboard.py --ros-args -p speed:=0.15 -p turn:=0.3
"""
import select
import sys
import termios
import tty

import rclpy
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import Twist

# For each key: (forward speed direction, turning direction)
KEYS = {
    'i': (1, 0),    # forward
    ',': (-1, 0),   # backward
    'j': (0, 1),    # turn left
    'l': (0, -1),   # turn right
    'k': (0, 0),    # stop
}


def get_key(timeout):
    """Return the key pressed within 'timeout' seconds, or '' if none."""
    ready, _, _ = select.select([sys.stdin], [], [], timeout)
    return sys.stdin.read(1) if ready else ''


def main():
    # Let this program handle Ctrl+C itself, so it can still send a
    # stop command to the robot before shutting down.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('qbot_teleop_keyboard')
    pub = node.create_publisher(Twist, 'cmd_vel', 10)

    # Speeds, which can be changed with --ros-args -p speed:=... -p turn:=...
    speed = node.declare_parameter('speed', 0.2).value   # forward speed (m/s)
    turn = node.declare_parameter('turn', 0.4).value     # turning speed (rad/s)

    print(__doc__.split('The robot')[0])
    print(f'speed {speed} m/s, turn {turn} rad/s')

    # Read single key presses without waiting for Enter.
    old_settings = termios.tcgetattr(sys.stdin)
    tty.setcbreak(sys.stdin.fileno())

    cmd = Twist()
    try:
        while rclpy.ok():
            key = get_key(0.1)       # wait up to 0.1 s for a key
            if key == 'q' or key == '\x03':   # q or Ctrl+C
                break
            if key in KEYS:
                forward, turning = KEYS[key]
                cmd.linear.x = forward * speed
                cmd.angular.z = turning * turn
            pub.publish(cmd)         # send the command 10 times per second
    except KeyboardInterrupt:        # Ctrl+C
        pass
    finally:
        # Always stop the robot and restore the terminal when leaving.
        pub.publish(Twist())
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
