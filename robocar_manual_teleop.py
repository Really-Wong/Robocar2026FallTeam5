#!/usr/bin/env python3
"""Run F710 teleoperation and toggle camera capture from the gamepad."""

import math
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Joy

STEERING_AXIS = 3
THROTTLE_AXIS = 4
DRIVE_BUTTON = 1
RECORD_BUTTON = 3
DEADZONE = 0.05
MIN_THROTTLE = 0.25
MAX_THROTTLE = 0.30
JOY_TIMEOUT = 0.25


class ManualTeleop(Node):
    def __init__(self):
        super().__init__("robocar_manual_teleop")
        self.preview = self.declare_parameter("preview", True).value
        self.camera_topic = self.declare_parameter(
            "camera_topic", "/camera/color/image_raw"
        ).value
        self.capture_format = self.declare_parameter("capture_format", "bag").value
        self.record_python = self.declare_parameter("record_python", sys.executable).value
        self.recordings_dir = Path(
            self.declare_parameter("recordings_dir", "/home/projects/recordings").value
        ).expanduser()
        self.command_topic = (
            "/manual/preview_cmd_vel" if self.preview else "/manual/cmd_vel"
        )
        self.publisher = self.create_publisher(Twist, self.command_topic, 1)
        self.create_subscription(Joy, "/joy", self.on_joy, qos_profile_sensor_data)
        self.create_timer(0.05, self.tick)

        self.drive_enabled = False
        self.armed_endpoint = None
        self.last_joy_time = None
        self.previous_buttons = None
        self.steering = 0.0
        self.throttle = 0.0
        self.recorder = None
        self.recording_path = None
        self.recording_stopping = False
        self.get_logger().info(f"Drive disabled. Publishing to {self.command_topic}.")

    def actuator_endpoint(self):
        endpoints = [
            tuple(info.endpoint_gid)
            for info in self.get_subscriptions_info_by_topic(self.command_topic)
            if info.node_name == "vesc_twist_node"
            and info.topic_type == "geometry_msgs/msg/Twist"
        ]
        return endpoints[0] if len(endpoints) == 1 else None

    def disable_drive(self, reason):
        if self.drive_enabled:
            self.drive_enabled = False
            self.armed_endpoint = None
            self.publisher.publish(Twist())
            self.get_logger().info(f"Drive disabled: {reason}")

    def on_joy(self, msg):
        if len(msg.axes) <= THROTTLE_AXIS or len(msg.buttons) <= RECORD_BUTTON:
            self.disable_drive("incomplete joystick message")
            self.last_joy_time = None
            self.previous_buttons = None
            return

        steering = msg.axes[STEERING_AXIS]
        throttle = msg.axes[THROTTLE_AXIS]
        if not math.isfinite(steering) or not math.isfinite(throttle):
            self.disable_drive("invalid joystick values")
            self.last_joy_time = None
            self.previous_buttons = None
            return

        now = time.monotonic()
        if self.last_joy_time is not None and now - self.last_joy_time >= JOY_TIMEOUT:
            self.disable_drive("joystick input went stale")
            self.previous_buttons = None
        self.last_joy_time = now
        self.steering = max(-1.0, min(1.0, -steering))
        self.throttle = max(-1.0, min(1.0, throttle))

        buttons = (bool(msg.buttons[DRIVE_BUTTON]), bool(msg.buttons[RECORD_BUTTON]))
        previous = self.previous_buttons
        self.previous_buttons = buttons
        if previous is None:
            return

        if buttons[0] and not previous[0]:
            if self.drive_enabled:
                self.disable_drive("drive button pressed")
            elif abs(self.throttle) > DEADZONE:
                self.get_logger().warn("Center throttle, then press the drive button again.")
            else:
                endpoint = None if self.preview else self.actuator_endpoint()
                if self.preview or endpoint is not None:
                    self.armed_endpoint = endpoint
                    self.drive_enabled = True
                    self.get_logger().info("Drive enabled.")
                else:
                    self.get_logger().warn("Expected one VESC subscriber on /manual/cmd_vel.")

        if buttons[1] and not previous[1]:
            self.toggle_recording()

    def tick(self):
        if self.last_joy_time is not None:
            if time.monotonic() - self.last_joy_time >= JOY_TIMEOUT:
                self.disable_drive("joystick input went stale")
                self.last_joy_time = None
                self.previous_buttons = None

        if self.drive_enabled and not self.preview:
            if self.actuator_endpoint() != self.armed_endpoint:
                self.disable_drive("VESC subscriber disappeared or changed")
                self.previous_buttons = None

        command = Twist()
        if self.drive_enabled:
            if abs(self.steering) > DEADZONE:
                command.angular.z = self.steering
            throttle_magnitude = abs(self.throttle)
            if throttle_magnitude > DEADZONE:
                fraction = (throttle_magnitude - DEADZONE) / (1.0 - DEADZONE)
                throttle_command = MIN_THROTTLE + fraction * (MAX_THROTTLE - MIN_THROTTLE)
                command.linear.x = math.copysign(throttle_command, self.throttle)
        self.publisher.publish(command)
        self.check_recorder()

    def check_recorder(self):
        if self.recorder is None:
            return
        status = self.recorder.poll()
        if status is None:
            return
        if self.capture_format == "mp4":
            output = self.recording_path / "video.mp4"
            saved = status == 0 and output.is_file()
        else:
            output = self.recording_path
            saved = self.recording_stopping and (output / "metadata.yaml").is_file()

        if saved:
            self.get_logger().info(f"Recording saved: {output}")
        else:
            self.get_logger().warn(
                f"Recorder exited with status {status}. Check {self.recording_path}."
            )
        self.recorder = None
        self.recording_path = None
        self.recording_stopping = False

    def reserve_recording_path(self):
        self.recordings_dir.mkdir(parents=True, exist_ok=True)
        next_number = 1
        for entry in self.recordings_dir.iterdir():
            match = re.fullmatch(r"run_([0-9]+)", entry.name)
            if match:
                next_number = max(next_number, int(match[1]) + 1)

        # Reserve the session number. The recorder creates its own child directory.
        while True:
            session = self.recordings_dir / f"run_{next_number:03d}"
            try:
                session.mkdir()
                return session
            except FileExistsError:
                next_number += 1

    def toggle_recording(self):
        self.check_recorder()
        if self.recorder is not None:
            if not self.recording_stopping:
                self.stop_recording()
            return

        if self.capture_format == "bag" and self.count_publishers(self.camera_topic) == 0:
            self.get_logger().warn(f"No camera publisher on {self.camera_topic}.")
            return

        try:
            session = self.reserve_recording_path()
            if self.capture_format == "mp4":
                path = session / "rgb"
                script = Path(__file__).resolve().with_name("record_rgb.py")
                command = [
                    self.record_python, str(script), "--output", str(path),
                    "--until-stopped", "--mp4",
                ]
            else:
                path = session / "bag"
                command = ["ros2", "bag", "record", "-o", str(path), "--topics", self.camera_topic]
            self.recorder = subprocess.Popen(command, start_new_session=True)
        except OSError as exc:
            self.get_logger().error(f"Could not start recording: {exc}")
            return
        self.recording_path = path
        self.get_logger().info(f"Starting recording: {path}")

    def stop_recording(self):
        self.recording_stopping = True
        self.get_logger().info("Stopping recorder and finalizing the recording.")
        try:
            os.killpg(self.recorder.pid, signal.SIGINT)
        except ProcessLookupError:
            pass

    def close(self):
        if rclpy.ok():
            self.disable_drive("teleop shutting down")
        if self.recorder is not None and self.recorder.poll() is None:
            if not self.recording_stopping:
                self.stop_recording()
            try:
                self.recorder.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.get_logger().error("Recorder is still finalizing. Check the recording directory.")


def main():
    rclpy.init()
    node = ManualTeleop()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
