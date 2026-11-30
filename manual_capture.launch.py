"""Launch the F710, manual teleop, and optionally the RoboCar VESC."""

import sys
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, Shutdown
from launch.conditions import UnlessCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    teleop_script = Path(__file__).resolve().with_name("robocar_manual_teleop.py")
    if not teleop_script.is_file():
        raise FileNotFoundError(f"Place robocar_manual_teleop.py next to this launch file: {teleop_script}")

    preview = LaunchConfiguration("preview")
    calibration = PathJoinSubstitution([
        FindPackageShare("ucsd_robocar_lane_detection2_pkg"),
        "config",
        "ros_racer_calibration.yaml",
    ])

    joystick = Node(
        package="joy",
        executable="joy_node",
        parameters=[{"autorepeat_rate": 20.0}],
        output="screen",
        on_exit=[Shutdown(reason="Joystick node exited")],
    )

    actuator = Node(
        package="ucsd_robocar_actuator2_pkg",
        executable="vesc_twist_node",
        parameters=[calibration, {"cmd_timeout_sec": 0.25}],
        remappings=[("/cmd_vel", "/manual/cmd_vel")],
        condition=UnlessCondition(preview),
        output="screen",
        on_exit=[Shutdown(reason="VESC node exited")],
    )

    teleop = ExecuteProcess(
        cmd=[
            sys.executable, "-u", str(teleop_script),
            "--ros-args", "-p", ["preview:=", preview],
        ],
        output="screen",
        on_exit=[Shutdown(reason="Manual teleop exited")],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            "preview",
            default_value="true",
            choices=["true", "false"],
            description="Publish preview commands with the VESC off.",
        ),
        joystick,
        actuator,
        teleop,
    ])
