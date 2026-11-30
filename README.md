# UCSD RoboCar · Fall 2026 · Team 5

This ECE 148 team repository includes the car's Gaussian splat mapping workflow. An OAK-D records RGB footage on the Raspberry Pi. COLMAP estimates the camera path, then Splatfacto trains a 3D scene on the UCSD GPU cluster for viewing in SuperSplat.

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
