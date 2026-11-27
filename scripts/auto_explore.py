#!/usr/bin/env python3
"""Reproducible exploration driver for the mapping trials.

Publishes geometry_msgs/msg/TwistStamped on /cmd_vel. Note the message type:
under ROS 2 Jazzy with Gazebo Harmonic the TurtleBot3 bridge expects
TwistStamped, not Twist, which is why teleop_twist_keyboard needs
stamped:=true to drive this robot.

The behaviour is a deliberately simple reactive wander: drive forward while
the way ahead is clear, turn away when it is not. It is not a planner and is
not intended to be one. Its purpose is to move the robot over the environment
in a way that can be repeated exactly, so that the two mapping trials differ
only by their seed rather than by how someone happened to steer.

    python3 scripts/auto_explore.py --seconds 180 --seed 1
"""

import argparse
import math
import random
import sys

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import LaserScan

FORWARD_SPEED = 0.15      # m/s
TURN_SPEED = 0.7          # rad/s
STOP_DISTANCE = 0.55      # m, start turning closer than this
CLEAR_DISTANCE = 0.75     # m, resume forward beyond this (hysteresis)
FRONT_HALF_ANGLE = 0.35   # rad, half-width of the forward sector


class AutoExplorer(Node):
    def __init__(self, seconds, seed):
        super().__init__("auto_explore")
        self.deadline = seconds
        self.rng = random.Random(seed)
        self.blocked = None
        self.turn_sign = 1.0
        self.nearest = float("inf")
        self.start = None
        self.sent = 0

        self.pub = self.create_publisher(TwistStamped, "/cmd_vel", 10)
        self.create_subscription(
            LaserScan, "/scan", self.on_scan,
            QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_timer(0.1, self.tick)   # 10 Hz
        self.get_logger().info(
            f"auto_explore: {seconds}s, seed {seed}, "
            f"stop<{STOP_DISTANCE}m resume>{CLEAR_DISTANCE}m")

    def on_scan(self, msg: LaserScan):
        """Nearest valid return within the forward sector."""
        best = float("inf")
        angle = msg.angle_min
        for r in msg.ranges:
            if math.isfinite(r) and msg.range_min <= r <= msg.range_max:
                a = math.atan2(math.sin(angle), math.cos(angle))
                if abs(a) <= FRONT_HALF_ANGLE:
                    best = min(best, r)
            angle += msg.angle_increment
        self.nearest = best

    def tick(self):
        now = self.get_clock().now().nanoseconds / 1e9
        if self.start is None:
            self.start = now
        elapsed = now - self.start

        cmd = TwistStamped()
        cmd.header.stamp = self.get_clock().now().to_msg()
        cmd.header.frame_id = "base_link"

        if elapsed >= self.deadline:
            self.pub.publish(cmd)          # zero velocity
            self.get_logger().info(
                f"finished after {elapsed:.1f}s, {self.sent} commands")
            raise SystemExit(0)

        # hysteresis so the robot does not chatter at the threshold
        if self.nearest < STOP_DISTANCE:
            if not self.blocked:
                # commit to one direction for the whole avoidance manoeuvre
                self.turn_sign = self.rng.choice([-1.0, 1.0])
            self.blocked = True
        elif self.nearest > CLEAR_DISTANCE:
            self.blocked = False

        if self.blocked:
            cmd.twist.angular.z = TURN_SPEED * self.turn_sign
        else:
            cmd.twist.linear.x = FORWARD_SPEED

        self.pub.publish(cmd)
        self.sent += 1

        if self.sent % 100 == 0:
            state = "turning" if self.blocked else "forward"
            self.get_logger().info(
                f"t={elapsed:6.1f}s  {state:8s}  nearest={self.nearest:.2f} m")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--seed", type=int, default=1)
    args, ros_args = ap.parse_known_args()

    rclpy.init(args=ros_args)
    node = AutoExplorer(args.seconds, args.seed)
    code = 0
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        # always leave the robot stopped
        try:
            stop = TwistStamped()
            stop.header.stamp = node.get_clock().now().to_msg()
            for _ in range(5):
                node.pub.publish(stop)
        except Exception:
            pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return code


if __name__ == "__main__":
    sys.exit(main())
