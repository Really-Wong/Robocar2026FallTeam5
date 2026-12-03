# UCSD RoboCar · Fall 2026 · Team 5

This ECE 148 team repository includes the car's Gaussian splat mapping workflow. An OAK-D records RGB footage on the Raspberry Pi. COLMAP estimates the camera path, then Splatfacto trains a 3D scene on the UCSD GPU cluster for viewing in SuperSplat.

**[Step-by-step command guide](mapping/COMMANDS.md)** · [I have an MP4](mapping/COMMANDS.md#upload-one-mp4) · [Training just finished](mapping/COMMANDS.md#export-the-trained-scene)

## LiDAR-only 2D mapping

Use the [LiDAR command guide](mapping/lidar/README.md) to copy MCAP recordings from the car, inspect the laser scans, and build a 2D occupancy map with Cartographer on a Mac. A simulated room is included for testing the workflow.

## Manual driving and recording

The team’s ROS 2 [launch file](manual_capture.launch.py) starts the F710 and teleoperation node. The [teleop script](robocar_manual_teleop.py) handles recording from the controller. The mapping guide covers direct MP4 recordings and previously captured ROS bags.

## Gaussian splat mapping

Start with the [mapping guide](mapping/README.md) for recording, transfer, reconstruction, training and export. For the real test clip, COLMAP model 1 recovered poses for **110 of 112 frames** and produced **8,013 sparse 3D points**.

| Directory | Contents |
| --- | --- |
| [Capture](mapping/capture/) | OAK-D recorder for the Raspberry Pi and automatic MP4 transfer to a Mac |
| [ROS bags](mapping/rosbag/) | Offline extraction of color images and timestamps from a ROS 2 bag |
| [Reconstruction](mapping/reconstruction/) | Video or image processing, COLMAP model inspection, Splatfacto training and PLY export |
| [Examples](mapping/examples/) | Reproducible colored-block practice scene and its known camera poses |
| [Results](mapping/results/) | Measured registration and reprojection statistics for both COLMAP models |
| [Setup notes](mapping/docs/) | Original Mac and Raspberry Pi setup guides |



How to use

Use the Logitech F710 to drive the RoboCar and record OAK-D Lite video. The record button starts and stops capture independently of the drive button. Each capture gets a numbered folder for later 3D reconstruction.

Set up the Pi and Docker

Start with the UCSD RoboCar ROS 2 Jazzy Docker workspace. The commands below use the course workspace at /home/projects/ros2_ws and the Team 5 container name robocar_team5.

Make the F710 receiver, OAK-D USB device, and VESC serial device available inside the container. Use ls -l /dev/serial/by-id/ on the Pi host to identify the VESC. At container creation, map the actual host port to /dev/ttyACM0 inside Docker. For example, if the host also sees it at /dev/ttyACM0, use --device=/dev/ttyACM0:/dev/ttyACM0.

MP4 mode requires DepthAI 3.x and FFmpeg inside Docker. Check them in the same shell you’ll use for launch.

python3 -c 'import depthai; print(depthai.__version__)'
ffmpeg -version

If FFmpeg is missing, run apt-get update && apt-get install -y ffmpeg as root inside Docker. If your tested DepthAI environment uses a separate interpreter, add record_python:=/absolute/path/to/venv/bin/python to the launch command.

Copy the project files and apply the patches

From the checkout on the Pi host, copy the project files into the Docker workspace. Use another container name in these commands if your setup differs.

cd ~/robocar-manual-capture
for file in manual_capture.launch.py robocar_manual_teleop.py record_rgb.py \
  vesc_command_timeout.patch robocar_calibration.patch; do
  docker cp "$file" "robocar_team5:/home/projects/ros2_ws/src/$file" || break
done

On a fresh course workspace, apply the patches from their matching submodules. The actuator patch adds the command timeout and the team's serial-client changes. The calibration patch supplies the YAML loaded by the launch file. On the Team 5 Pi, skip patch application if these changes are already installed.

Run the following inside Docker:

source_ros2
cd /home/projects/ros2_ws
src_dir="$PWD/src"
hub="$src_dir/ucsd_robocar_hub2"
actuator="$hub/ucsd_robocar_actuator2_pkg"
calibration="$hub/ucsd_robocar_lane_detection2_pkg"

git -C "$actuator" apply --check "$src_dir/vesc_command_timeout.patch" &&
git -C "$calibration" apply --check "$src_dir/robocar_calibration.patch" &&
git -C "$actuator" apply "$src_dir/vesc_command_timeout.patch" &&
git -C "$calibration" apply "$src_dir/robocar_calibration.patch" &&
colcon build --symlink-install --packages-select \
  ucsd_robocar_actuator2_pkg ucsd_robocar_lane_detection2_pkg &&
source install/setup.bash

If a patch check fails, compare the submodule with the course checkout used to make the patch before changing files. Verify that the actuator has the timeout implementation before testing live drive.

Record an MP4 while parked

Stop any camera or joystick nodes you started separately. In MP4 mode, the recorder opens the OAK-D directly when you press Record.

source_ros2
cd /home/projects/ros2_ws/src
ros2 launch manual_capture.launch.py capture_format:=mp4

This uses preview mode and leaves the VESC off. Press Record once, wait for the recorder to start, then press Record again. Wait for Recording saved: before ending the launch.

Drive and record together

Stop the preview launch, then run inside Docker:

source_ros2
cd /home/projects/ros2_ws/src
ros2 launch manual_capture.launch.py capture_format:=mp4 preview:=false

Test on a stand with the wheels free. Wait for VESC Connected, then verify that releasing the throttle, disarming, and losing controller input stop the wheels before a floor run. Drive starts disabled.

F710 input

Action

Right stick left or right

Steer

Right stick forward or back

Drive forward or reverse

Button index 1 (buttons[1])

Arm or disarm drive. Center the throttle before arming.

Button index 3 (buttons[3])

Start or stop recording independently of drive.

For a capture pass, start recording while parked, wait for the recorder to start, arm drive with the stick centered, and drive the route. At the end, stop and disarm, then stop recording. If the VESC node exits, teleop disarms and the recorder can keep running. Save the clip before restarting to restore drive.

Find your recording

The launch log prints the saved path. MP4 sessions are stored under /home/projects/recordings/run_NNN/rgb/ inside Docker. Use the MP4 for reconstruction and keep frames.csv if you need to inspect device timing.

find /home/projects/recordings -name video.mp4 -print | sort

To use ROS bags, omit capture_format:=mp4. Bag mode uses the course OAK-D driver and records /camera/color/image_0 under /home/projects/recordings/run_NNN/bag/. Use ros2 bag info /home/projects/recordings/run_NNN/bag to check a saved bag, replacing run_NNN with the actual folder name.
