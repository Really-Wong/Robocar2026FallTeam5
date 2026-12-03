# RoboCar mapping command guide

Use this guide to take an OAK-D recording from Team 5’s car to a Gaussian splat you can open on a Mac. Copy one code block at a time. Each block names the machine where it runs. Enter just the commands inside the box. A line ending in `\` continues on the next line. A line ending in `&&` runs the next command only after the previous one succeeds.

| What you have now | Where to start |
| --- | --- |
| A LiDAR MCAP from the car | [Inspect the LaserScan recording and build a 2D occupancy map](lidar/README.md) |
| An MP4 in `~/Documents/RoboCar/recordings/` | [Set the Mac paths](#set-the-mac-paths), then [upload one MP4](#upload-one-mp4) |
| A terminal that says **Training Finished** | [Export the trained scene](#export-the-trained-scene), then [download it to the Mac](#download-and-open-the-splat) |
| A finished run still on the Pi | [Copy recordings to the Mac](#copy-recordings-to-the-mac) |
| An assembled car and a Mac | [Prepare the Pi and test the camera](#prepare-the-pi-and-test-the-camera), then [record with the controller](#record-with-the-controller) |
| An older MCAP bag or the colored-block example | [Extract images from a ROS bag](#extract-images-from-a-ros-bag) or [train the practice scene](#train-the-practice-scene) |

| Terminal | How to recognize it | What runs there |
| --- | --- | --- |
| Mac | An ordinary Terminal tab. `uname -s` prints `Darwin`. | `scp`, QuickTime, Finder and the MP4 downloader |
| Pi host | `pi@ucsdrobocar-148-05` | USB checks, the standalone camera environment and `docker` |
| Car container | `Docker_Container@…:/home/projects` | The F710 controller, ROS 2 and the team recorder |
| DSMLP login | Your UCSD username followed by `@dsmlp-login` | Course storage, GPU requests and pod status |
| GPU pod | A user or numeric ID followed by `@robocar-splats` | COLMAP, Splatfacto and PLY export |

**⌘T** opens another Mac Terminal tab with the usual Terminal settings. Check its prompt. `exit` leaves one remote shell. **Control-C** cancels the command currently in the foreground. Variables such as `run` live in the tab where you set them. The Mac and GPU steps below set their own paths.

## Set the Mac paths

**Mac.** Run the following line by itself. Type your own UCSD login name and press Return when asked.

```sh
printf 'UCSD username: ' && read -r ucsd_user
```

**Mac.** These assignments name the login server, your Fall 2026 course workspace and your local RoboCar folder. `mkdir -p` creates the local folders and also works if they already exist. Keep this tab open for transfers. In a fresh tab, repeat these two blocks.

```sh
cluster="${ucsd_user}@dsmlp-login.ucsd.edu"
project="/dsmlp/workspaces-fs05/ECE148_FA26_001/home/${ucsd_user}/robocar-splats"
local_car="$HOME/Documents/RoboCar"
mkdir -p "$local_car/recordings" "$local_car/sessions" "$local_car/exports"
```

**Mac, once for the team scripts.** This downloads the repository into its own folder alongside your recordings. If you already cloned it here, use `git -C "$local_car/Robocar2026FallTeam5" pull --ff-only` to bring in updates. The MP4-to-splat commands below can run directly with the tools in the GPU image.

```sh
git clone https://github.com/Really-Wong/Robocar2026FallTeam5.git "$local_car/Robocar2026FallTeam5"
```

## Upload one MP4

**Mac.** Set a unique name for this recording and select its local file. For `run_006`, change only `run=run_007` to `run=run_006`. The folder name distinguishes clips that are all called `video.mp4`.

```sh
run=run_007
clip="$local_car/recordings/$run/rgb/video.mp4"
```

**Mac, for a timestamped MP4 instead.** Use these two assignments in place of the preceding pair when the file is directly under `recordings/`.

```sh
run=20261129_211458
clip="$local_car/recordings/$run.mp4"
```

**Mac.** `ls -lh` confirms the input exists and shows its size. `ssh` creates your project folder on DSMLP. `scp` copies the file to that folder as, for example, `run_007.mp4`. If you already uploaded this clip, go straight to the GPU. Choose a new run name for different footage.

```sh
ls -lh "$clip" &&
ssh "$cluster" "mkdir -p '$project'" &&
scp "$clip" "${cluster}:${project}/${run}.mp4"
```

When `scp` reaches **100%**, the upload is complete. To view the original at any time, `open -a "QuickTime Player" "$clip"` opens the selected MP4 on the Mac.

## Enter the GPU pod

**Mac.** Open a second local tab and log in to DSMLP. This line asks for your username in that tab, then connects. Complete the usual UCSD password and Duo prompts.

```sh
printf 'UCSD username: ' && read -r ucsd_user && ssh "${ucsd_user}@dsmlp-login.ucsd.edu"
```

**DSMLP login.** The first command lists your courses and storage paths. The certificate setting tells the course utility to use the system’s trusted certificates. The second command lists your pods and their status.

```bash
REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt workspace --list
kubectl get pods --show-labels
```

If `robocar-splats` is **Running** and ready, this opens a shell inside it. If your current prompt already ends in `@robocar-splats`, continue to the GPU checks.

```bash
kubesh robocar-splats
```

**DSMLP login, only if the pod is absent.** This is the launch request used for the team’s GPU runs. It requests one A5000, four CPU cores and 32 GB of RAM in the ECE 148 workspace. `-s` requests a command-line session. `/bin/sleep infinity` keeps the Nerfstudio container running so a shell can attach to it.

```bash
REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
launch.sh -W ECE148_FA26_001 -N robocar-splats \
  -g 1 -c 4 -m 32 -l gpu-class=medium -v a5000 -s \
  -i ghcr.io/nerfstudio-project/nerfstudio:latest -- /bin/sleep infinity
```

**DSMLP login, if it is Pending.** In another login shell, `kubectl get events` shows recent scheduler and image-pull messages. `launch.sh -h` lists the options installed on this cluster. A scheduling warning reports why the pod cannot start yet. Repeated `Pulling image` lines can be normal during download. Neither gives an ETA. If the launcher says the pod immediately succeeded and was deleted, use the launch command above with the keep-alive argument. A `launch.sh: command not found` at the GPU prompt means you are already in the pod.

```bash
kubectl get events --sort-by=.lastTimestamp | tail -n 20
launch.sh -h
```

**GPU pod.** `pwd` shows your current directory, `nvidia-smi` identifies the allocated GPU, Python checks that PyTorch can use CUDA, and `command -v` locates the programs in the image. The team’s working session reported an RTX A5000 and `CUDA available: True`.

```bash
pwd
nvidia-smi
python -c 'import torch; print("PyTorch:", torch.__version__); print("CUDA available:", torch.cuda.is_available())'
command -v ns-process-data ns-train ns-export colmap ffmpeg
```

If a command mentions a refused connection to `localhost:8080`, reconnect to the DSMLP login host in an interactive SSH session and run `kubectl get pods` there.

## Process video and estimate camera poses

**GPU pod.** `cd` enters the course project. Set `run` to the same name used for the upload. This example selects `run_007.mp4` and names its first dataset. `ls` verifies the clip is visible in the pod.

```bash
cd ~/robocar-splats
run=run_007
dataset="$PWD/data/$run"
ls -lh "$run.mp4"
```

**GPU pod, first pass.** Nerfstudio samples video frames into `images/`. COLMAP matches visual features and estimates camera poses and sparse 3D points. `--num-frames-target` is approximate. `exhaustive` compares all pairs of sampled images. Use a fresh output folder for each pass. If the folder already exists from a completed run, go straight to inspecting the models.

```bash
if [ -e "$dataset" ]; then
  printf 'Already exists. Inspect the models in %s or choose a fresh output folder.\n' "$dataset"
else
  ns-process-data video --data "$run.mp4" --output-dir "$dataset" \
    --num-frames-target 100 --sfm-tool colmap --matching-method exhaustive
fi
```

### Inspect every COLMAP model

**GPU pod.** This loop prints the folder number, registered image count, point count and mean reprojection error for each reconstruction. A **registered image** is a frame for which COLMAP estimated a camera pose. The number in `Model 0` or `Model 1` names a folder under `colmap/sparse/`. The model number applies only to this dataset.

```bash
for dir in "$dataset"/colmap/sparse/*; do
  [ -d "$dir" ] || continue
  echo "Model ${dir##*/}"
  colmap model_analyzer --path "$dir" 2>&1 |
    grep -E 'Registered images:|Points:|Mean reprojection error:'
done
```

Start with the model that registers the most sampled views and check that those views cover the route you want. If nothing prints, check the processing output for errors. If only a few views registered, try the denser pass below or inspect the original video for blur, repeated frames, or a long stationary stretch.

| Team run | Frames in MP4 | Sampled images | Model | Registered images | Sparse points |
| --- | ---: | ---: | ---: | ---: | ---: |
| earlier_clip_01, exhaustive | 448 | 112 | 0 | 5 | 144 |
| earlier_clip_01, exhaustive | 448 | 112 | **1** | **110** | **8,013** |
| run_007, exhaustive, target 100 | 1,177 | 107 | 0 | 2 | 104 |
| run_007, sequential, target 300 | 1,177 | 393 | 0 | 4 | 914 |

On the earlier clip the initial summary showed five registered images. Inspecting all models revealed the 110-view reconstruction. On `run_007`, the four-view model was used for an exploratory training run. Its coverage is too limited to assess a map of the full drive. [Measurements for the earlier clip](results/colmap_models.csv)

### Retry with closer video frames

**GPU pod, optional.** Change the dataset path before processing so both reconstructions stay available. This pass samples more frames and uses sequential matching to compare nearby views. Run the model-inspection loop above again with this new value of `dataset`.

```bash
dataset="$PWD/data/${run}_seq300"
if [ -e "$dataset" ]; then
  printf 'The retry folder already exists. Inspect %s before starting another pass.\n' "$dataset"
else
  ns-process-data video --data "$run.mp4" --output-dir "$dataset" \
    --num-frames-target 300 --sfm-tool colmap --matching-method sequential
fi
```

## Train the selected model

**GPU pod.** Set the dataset and model number explicitly. These lines reproduce the `run_007` exploratory choice. For the earlier successful run, set `dataset="$PWD/data/earlier_clip_01"` and `model=1`. For another recording use the directory and model you just inspected.

```bash
cd ~/robocar-splats
dataset="$PWD/data/run_007_seq300"
model=0
```

**GPU pod.** `experiment` gives the output a recognizable name. `ns-train splatfacto` starts Gaussian splat training. The trailing `colmap` arguments load poses and sparse points from the selected numbered folder. `--vis tensorboard` selects the training logger. Keep the session open while the iteration count increases.

```bash
experiment="${dataset##*/}_model${model}"
ns-train splatfacto --data "$dataset" \
  --experiment-name "$experiment" --vis tensorboard \
  colmap --colmap-path "colmap/sparse/$model"
```

If you used the earlier interactive command and see `Model number to train:`, enter just the number from the model-inspection step and press Return. Control-C at that question returns to the shell before training begins. When **Training Finished** appears, copy the entire **Config File** path ending in `config.yml`.

## Export the trained scene

**GPU pod, after Training Finished.** From the project directory, paste this block and then enter the exact config path when prompted. The config determines which saved run gets exported. For example, a path containing `outputs/run_007_seq300_model0/splatfacto/` belongs to the denser model-0 experiment. If you lost the printed path, `find outputs -type f -name config.yml | sort` lists saved configurations so you can match the experiment and timestamp.

```bash
cd ~/robocar-splats && read -rp "Paste the Config File path: " config
```

**GPU pod.** The first two lines extract the experiment name from the usual `outputs/EXPERIMENT/splatfacto/TIMESTAMP/config.yml` layout. `ns-export gaussian-splat` reads the checkpoint named by that config and writes `splat.ply`. The checks catch a mistyped config and flag an existing export. For a fresh export of a different training timestamp under the same experiment, add a suffix to `out` before running the conditional.

```bash
experiment_dir=${config%/splatfacto/*}
experiment=${experiment_dir##*/}
out="exports/$experiment"
if [ ! -s "$config" ]; then
  printf 'Config file not found at %s\n' "$config"
elif [ -e "$out/splat.ply" ]; then
  ls -lh "$out/splat.ply"
else
  ns-export gaussian-splat --load-config "$config" --output-dir "$out" &&
  ls -lh "$out/splat.ply"
fi
```

## Download and open the splat

**Mac.** Return to the local transfer tab from [Set the Mac paths](#set-the-mac-paths). Set `export_name` to the folder shown by the GPU export. The command copies just the trained PLY from course storage and gives it a recognizable local filename. `open -R` highlights the downloaded file in Finder.

```sh
export_name=run_007_seq300_model0
dest="$local_car/exports/$export_name.ply"
scp "${cluster}:${project}/exports/${export_name}/splat.ply" "$dest" &&
open -R "$dest"
```

Open the editor on the Mac with the command below. Drag the highlighted PLY into the editor or choose **File → Import**. Orbit the scene to see where the reconstructed coverage ends. The practice dataset’s `points.ply` contains its starting point cloud. The trained splat comes from the export in this step. [SuperSplat import instructions](https://developer.playcanvas.com/user-manual/supersplat/editor/import-export/)

```sh
open "https://superspl.at/editor"
```

**Mac, optional backup.** This saves the original MP4, the processed dataset with poses and the experiment’s configs and checkpoints. Set the three names for the same run. Large dataset and checkpoint transfers can take longer than copying the PLY alone.

```sh
run=run_007
dataset_name=run_007_seq300
export_name=run_007_seq300_model0
backup="$local_car/cluster-backup"
mkdir -p "$backup/data" "$backup/outputs" &&
scp "${cluster}:${project}/${run}.mp4" "$backup/" &&
scp -r "${cluster}:${project}/data/${dataset_name}" "$backup/data/" &&
scp -r "${cluster}:${project}/outputs/${export_name}" "$backup/outputs/"
```

When the files you need are on course storage and the run has finished, `exit` leaves the pod shell. On the **DSMLP login host**, run `kubectl get pods` to check whether the allocation is still running. If you are finished with your own `robocar-splats` pod, `kubectl delete pod robocar-splats` releases its GPU and ends processes in that pod. [UCSD course cluster instructions](https://ucsd-silberman-classes-and-projects.github.io/Markdown-Instructions/donkeysim.html#s8)

## Prepare the Pi and test the camera

**Mac.** Power the car and connect the Mac to a network that can reach the Pi. Run the [Mac path and clone commands](#set-the-mac-paths) once. This opens a login shell on Team 5’s Pi. SSH password entry is invisible as you type.

```sh
ssh pi@ucsdrobocar-148-05.local
```

**Pi host.** These commands identify the machine, OS, CPU architecture, active Python and system Python, in that order. Team 5 saw Debian 12, `aarch64`, a Miniforge Python in `(base)` and Debian Python 3.11.2 at `/usr/bin/python3`.

```bash
hostname
cat /etc/os-release
uname -m
command -v python3
python3 --version
/usr/bin/python3 --version
```

**Pi host, first-time setup.** If the prompt starts with `(base)`, run `conda deactivate` to leave that environment. `apt update` refreshes the package list. `apt install` adds virtual-environment support, USB tools and FFmpeg. The remaining commands make a project folder, create a virtual environment with **system Python**, activate it, install DepthAI v3 and print the installed version. For an existing environment, just change directory and run `source .venv/bin/activate`.

```bash
sudo apt update &&
sudo apt install -y python3-venv libusb-1.0-0 usbutils ffmpeg &&
mkdir -p ~/robocar-splats/sessions &&
cd ~/robocar-splats &&
/usr/bin/python3 -m venv .venv &&
source .venv/bin/activate &&
python -m pip install --upgrade pip &&
python -m pip install 'depthai>=3,<4' &&
python -c 'import depthai as dai; print("DepthAI version:", dai.__version__)'
```

**Pi host, camera idle.** `lsusb` lists the physical USB devices. The first Python command asks DepthAI to discover the OAK-D. The next opens it, reads the negotiated USB speed and connected camera sockets, and releases it when the block ends. Team 5 saw `03e7:2485`, `UsbSpeed.HIGH`, and sockets `CAM_A`, `CAM_B`, `CAM_C`. Run the test while the camera is free.

```bash
lsusb
python -c 'import depthai as dai; print(dai.Device.getAllAvailableDevices())'
python - <<'PY'
import depthai as dai
with dai.Device() as device:
    print("Camera opened successfully")
    print("USB speed:", device.getUsbSpeed())
    print("Camera sensors:", device.getConnectedCameras())
PY
```

**Mac, standalone 30-second test.** From the local transfer tab, this copies the [standalone recorder](capture/record_rgb.py) to the Pi’s project folder. It records through the OAK-D directly.

```sh
scp "$local_car/Robocar2026FallTeam5/mapping/capture/record_rgb.py" \
  pi@ucsdrobocar-148-05.local:/home/pi/robocar-splats/record_rgb.py
```

**Pi host.** Set a new session name, record 30 seconds at 15 fps, then wrap the H.264 stream in an MP4 with FFmpeg’s stream-copy mode. `-n` protects an existing output. The temporary MP4 is renamed when FFmpeg finishes so the downloader can recognize completed clips. For a redo, use `take="map_$(date +%Y%m%d_%H%M%S)"` in place of `take=camera_test_01`.

```bash
cd ~/robocar-splats
take=camera_test_01
.venv/bin/python record_rgb.py --output "sessions/$take" --seconds 30 --fps 15 &&
ffmpeg -nostdin -n -loglevel error -framerate 15 -i "sessions/$take/video.h264" \
  -c:v copy "sessions/$take/video.partial.mp4" &&
mv -n "sessions/$take/video.partial.mp4" "sessions/$take/video.mp4"
```

**Pi host.** `cat` displays the recording’s measured timing. `ffprobe` decodes and counts the stored video frames. Team 5’s original test reported 448 encoded frames, 14.98 fps and a 0.067-second longest gap. The standalone recorder also keeps `frames.csv` with timestamps.

```bash
cat "sessions/$take/summary.json"
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=codec_name,width,height,nb_read_frames \
  -of default=noprint_wrappers=1 "sessions/$take/video.mp4"
```

**Mac.** This copies the whole test session, including timing files, then opens the MP4 in QuickTime. If you used a new session name, set `take` to that name here too. Playback commands belong in the Mac tab.

```sh
take=camera_test_01
scp -r "pi@ucsdrobocar-148-05.local:/home/pi/robocar-splats/sessions/$take" "$local_car/sessions/" &&
open -a "QuickTime Player" "$local_car/sessions/$take/video.mp4"
```

**Mac, alternative one-command capture.** This is the version used when the standalone recorder was on the Mac. `take` generates a fresh session name. SSH runs Python in the Pi environment, the trailing input redirection sends the local recorder as the program, and FFmpeg wraps the encoded stream in MP4. If you originally downloaded `record_rgb.py` into Downloads, the same command accepts `"$HOME/Downloads/record_rgb.py"` in place of the repository path.

```sh
take="map_$(date +%Y%m%d_%H%M%S)"
ssh pi@ucsdrobocar-148-05.local "
  cd /home/pi/robocar-splats &&
  .venv/bin/python -u - --output sessions/$take --seconds 30 --fps 15 &&
  cd sessions/$take &&
  ffmpeg -nostdin -n -loglevel error -framerate 15 -i video.h264 -c:v copy video.partial.mp4 &&
  mv -n video.partial.mp4 video.mp4
" < "$local_car/Robocar2026FallTeam5/mapping/capture/record_rgb.py"
```

## Record with the controller

**Pi host.** `docker ps -a` lists container names, images and status. The two `ls` commands check the Logitech F710 joystick and the serial-device symlink for the motor controller. Enter the existing team container when its status is **Up**.

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
ls -l /dev/input/js*
ls -l /dev/serial/by-id/
docker exec -it robocar_team5 bash
```

**Car container.** `printenv` shows the ROS distribution and domain. Team 5 saw `jazzy` and `96`. `type` checks for the class workspace shortcut, `source_ros2` loads it, and `ls` confirms the device paths are visible *inside* Docker. If the VESC serial device is missing here but present on the Pi, check the container’s device mapping before enabling drive.

```bash
printenv ROS_DISTRO
printenv ROS_DOMAIN_ID
type source_ros2
source_ros2
ls -l /dev/input/js0 /dev/ttyACM0
```

**Car container, to inspect the class configuration.** The first file lists enabled ROS launch components and the second lists configured hardware. For the original inspection the car config had `oakd: 1` and `vesc_without_odom: 1`.

```bash
nav_config=/home/projects/ros2_ws/src/ucsd_robocar_hub2/ucsd_robocar_nav2_pkg/config
cat "$nav_config/node_config.yaml"
cat "$nav_config/car_config.yaml"
```

### Install the team launcher on a fresh course workspace

On Team 5’s configured car, skip the copy and patch steps. Go directly to **Open the installed launcher folder** below.

**Pi host, first installation.** The team keeps the controller source at `~/robocar-manual-capture`. If it is missing, `git clone https://github.com/Really-Wong/Robocar2026FallTeam5.git ~/robocar-manual-capture` creates a checkout. In the block below, `cd` enters that folder. The loop copies each file into the container’s shared ROS workspace and stops on a copy error. The controller uses the **repository-root** `record_rgb.py` with `--until-stopped --mp4`. The earlier standalone test used the recorder in `mapping/capture/`. [Controller launcher](../manual_capture.launch.py) · [Teleop](../robocar_manual_teleop.py) · [Controller recorder](../record_rgb.py)

```bash
cd ~/robocar-manual-capture &&
for file in manual_capture.launch.py robocar_manual_teleop.py record_rgb.py \
  vesc_command_timeout.patch robocar_calibration.patch; do
  docker cp "$file" "robocar_team5:/home/projects/ros2_ws/src/$file" || break
done
```

**Car container, fresh compatible course checkout only.** The first four assignments identify the ROS source tree and its two affected submodules. Each `git apply --check` tests whether its patch fits the installed revision. Both checks must succeed before either change is applied. The actuator patch supplies the team’s VESC timeout and serial-client changes. The calibration patch supplies the settings loaded by the launcher. `colcon build` rebuilds those two packages and `source` loads the result. If a check fails, inspect the installed revision and whether the changes already exist before continuing. [Actuator patch](../vesc_command_timeout.patch) · [Calibration patch](../robocar_calibration.patch)

```bash
source_ros2
cd /home/projects/ros2_ws &&
src_dir="$PWD/src" &&
hub="$src_dir/ucsd_robocar_hub2" &&
actuator="$hub/ucsd_robocar_actuator2_pkg" &&
calibration="$hub/ucsd_robocar_lane_detection2_pkg" &&
git -C "$actuator" apply --check "$src_dir/vesc_command_timeout.patch" &&
git -C "$calibration" apply --check "$src_dir/robocar_calibration.patch" &&
git -C "$actuator" apply "$src_dir/vesc_command_timeout.patch" &&
git -C "$calibration" apply "$src_dir/robocar_calibration.patch" &&
colcon build --symlink-install --packages-select \
  ucsd_robocar_actuator2_pkg ucsd_robocar_lane_detection2_pkg &&
source install/setup.bash
```

**Car container. Open the installed launcher folder.** `cd` selects the team’s actual deployment directory. `ls` verifies that the three adjacent scripts the launcher needs are present.

```bash
cd /home/projects/ros2_ws/src &&
ls manual_capture.launch.py robocar_manual_teleop.py record_rgb.py
```

**Car container.** Choose a **container-local** Python interpreter with DepthAI v3, then check its version and FFmpeg. If your team uses a dedicated interpreter, set `capture_python` to that interpreter’s absolute path. If no container interpreter has v3 yet, use the optional installation below.

```bash
capture_python=$(command -v python3)
"$capture_python" -c 'import depthai as dai; print(dai.__version__)'
command -v ffmpeg
```

**Car container, only if needed.** Create a dedicated environment in `/home/projects`, install DepthAI v3 and select it for the recorder subprocess. The ROS launch shell keeps using its sourced workspace. This block needs the container’s Python venv support. If `command -v ffmpeg` was empty or the container lacks venv support, run `apt-get update && apt-get install -y ffmpeg python3-venv` from a package-admin shell in this Debian/Ubuntu-based container, then repeat the checks.

```bash
python3 -m venv /home/projects/.venv-capture &&
/home/projects/.venv-capture/bin/python -m pip install 'depthai>=3,<4' &&
capture_python=/home/projects/.venv-capture/bin/python
```

**Car container.** This starts the F710 and recorder in preview mode. `capture_format:=mp4` selects direct OAK-D recording. The default capture format in the launcher is `bag`. `record_python` supplies the chosen interpreter. Use one program at a time to own the camera.

```bash
ros2 launch "$PWD/manual_capture.launch.py" preview:=true \
  capture_format:=mp4 record_python:="$capture_python"
```

Tap the controller’s **record button** (ROS button index `3`) to start, then tap it again to finish. Wait for **Recording saved**. The path is `/home/projects/recordings/run_NNN/rgb/video.mp4`. The script chooses the next run number. Preview leaves the VESC off. For the team’s configured driving session, end the preview with Control-C, use the same launch command with `preview:=false`, and center the throttle before toggling drive (ROS button index `1`). Follow the team’s stand checks in the [driving instructions](../README.md) before a floor run.

**Car container, older ROS bag mode.** After ending the previous launcher, this starts the ROS OAK-D driver and records the launcher’s RGB topic when you tap the same record button. The second tap finalizes `run_NNN/bag/`. In a sourced container shell, `ros2 bag info /home/projects/recordings/run_002/bag` shows that bag’s storage type, topics and message counts.

```bash
ros2 launch "$PWD/manual_capture.launch.py" preview:=true capture_format:=bag
```

**Car container, after capture or in a second container shell.** `find` lists finished MP4s with their complete paths. `ros2 topic list -t` shows active topics and types, useful for identifying the RGB topic in bag mode. In MP4 mode the recorder reads the camera directly.

```bash
find /home/projects/recordings -type f -name 'video.mp4' | sort
ros2 topic list -t
```

## Copy recordings to the Mac

**Mac, automatic.** From the transfer tab, run the [downloader](capture/pull_videos.py) on the same network as the car. It looks in `/home/projects/recordings` inside `robocar_team5`, copies finished MP4s, and preserves the nested folder names. Omitting `--watch` performs one scan. With `--watch` it checks every 30 seconds until Control-C. A new clip may need the next scan to appear.

```sh
python3 "$local_car/Robocar2026FallTeam5/mapping/capture/pull_videos.py" \
  --container robocar_team5 --watch
```

For the standalone Pi-host sessions, use `python3 "$local_car/Robocar2026FallTeam5/mapping/capture/pull_videos.py" --watch`. That reads `/home/pi/robocar-splats/sessions` and writes to `~/Documents/RoboCar/sessions`. To point at a different recording folder, add `--source` and its absolute path. [All downloader options](capture/README.md)

**Mac, manual alternative for a whole run.** Set the run printed by the recorder. Use `run_005` or `run_006` in the first line to select those recordings. The SSH command creates a staging folder on the Pi and uses `docker cp` to copy the container directory’s contents into it. `scp -r` then copies that directory to your Mac. `open` opens it in Finder. For the old `run_002` bag, set `run=run_002` and use the same block.

```sh
run=run_007
pi_host=pi@ucsdrobocar-148-05.local
ssh "$pi_host" "mkdir -p '/home/pi/robocar-exports/$run' && docker cp 'robocar_team5:/home/projects/recordings/$run/.' '/home/pi/robocar-exports/$run/'" &&
mkdir -p "$local_car/recordings" &&
scp -r "${pi_host}:/home/pi/robocar-exports/${run}" "$local_car/recordings/" &&
open "$local_car/recordings/$run"
```

For an MP4, return to [Upload one MP4](#upload-one-mp4). For a run containing `bag/metadata.yaml` and a `.mcap` file, follow the next section.

## Extract images from a ROS bag

**Mac, older runs such as run_002.** First copy the complete run with the manual transfer above. Keep `metadata.yaml` and all MCAP segments together. The extractor requires Python 3.10 or newer. Check with `python3 --version`. `cd` selects the mapping tools, `venv` creates a separate Python environment, and `pip` installs the ROS bag reader and Pillow. Calling the extractor with only the bag path lists image topics and message counts.

```sh
cd "$local_car/Robocar2026FallTeam5/mapping" &&
python3 -m venv .venv-bag &&
.venv-bag/bin/python -m pip install -r rosbag/requirements-bag.txt &&
bag="$local_car/recordings/run_002/bag" &&
.venv-bag/bin/python rosbag/export_bag_images.py "$bag"
```

**Mac.** Run this line by itself and enter the exact RGB topic name printed above.

```sh
printf 'RGB topic: ' && read -r topic
```

**Mac.** The extractor writes numbered JPEGs and `frames.csv` to a new directory. Add `--stride 4` if you want every fourth image message. `scp -r` uploads the extracted folder to the course project. Set the Mac path variables first if you opened another tab.

```sh
frames="$local_car/recordings/run_002_frames"
.venv-bag/bin/python rosbag/export_bag_images.py "$bag" --topic "$topic" --output "$frames" &&
ssh "$cluster" "mkdir -p '$project'" &&
scp -r "$frames" "${cluster}:${project}/"
```

**GPU pod.** With a fresh `data/run_002` output directory, this reconstructs poses from the JPEGs. Continue at [Inspect every COLMAP model](#inspect-every-colmap-model), using this dataset. Direct MP4 recordings go through `ns-process-data video` instead.

```bash
cd ~/robocar-splats
dataset="$PWD/data/run_002"
if [ -e "$dataset" ]; then
  printf 'Dataset already exists. Inspect %s or select a new output directory.\n' "$dataset"
else
  ns-process-data images --data run_002_frames/images --output-dir "$dataset" \
    --sfm-tool colmap --matching-method exhaustive
fi
```

## Train the practice scene

**Mac.** `ssh` makes the project folder. `scp` copies the repository’s helper script and example generator to your course storage. You can also run this block to install just the mapping tools for an existing project.

```sh
mapping="$local_car/Robocar2026FallTeam5/mapping"
ssh "$cluster" "mkdir -p '$project'" &&
scp -r "$mapping/reconstruction/splat_pipeline.sh" "$mapping/examples" "${cluster}:${project}/"
```

**GPU pod.** `mkdir` creates a practice directory. The generator creates a ZIP with the original 32 colored-block images, their known camera poses, and 6,500 colored seed points. Python’s `zipfile` extracts it. If already generated and extracted, continue with the training command alone. These known poses let the practice scene go straight to training.

```bash
cd ~/robocar-splats &&
mkdir -p data/practice &&
python3 examples/splat_test_scene/generate.py data/practice/colored_blocks.zip &&
python3 -m zipfile -e data/practice/colored_blocks.zip data/practice
```

**GPU pod.** This trains for 1,000 iterations, a short test of the GPU and export pipeline. To see the result, use [Export the trained scene](#export-the-trained-scene) with the config it prints, then set `export_name=splat_test_scene` in the Mac download command.

```bash
ns-train splatfacto --data "$PWD/data/practice/splat_test_scene" \
  --experiment-name splat_test_scene --max-num-iterations 1000 --vis tensorboard
```

## Shortcuts for the same commands

**GPU pod, in `~/robocar-splats` after copying the helper above.** Use these in place of the corresponding longer commands. The example shows the earlier clip and its measured model number. Run each command when its input is ready.

| Command | What it does |
| --- | --- |
| `bash splat_pipeline.sh --help` | Prints the supported commands and argument order. |
| `bash splat_pipeline.sh process earlier_clip_01.mp4 data/earlier_clip_01` | Extracts frames from a video and runs exhaustive matching in a fresh directory. It also accepts a folder of images. |
| `bash splat_pipeline.sh models data/earlier_clip_01` | Lists the statistics from every COLMAP model in this dataset. |
| `bash splat_pipeline.sh train data/earlier_clip_01 1 earlier_clip_01_model1` | Trains using model 1 from the earlier clip and names the experiment. |
| `bash splat_pipeline.sh export "$config" exports/earlier_clip_01_model1` | Exports the run identified by the config path you supplied. An existing `splat.ply` prompts you to choose another export directory. |

[Team mapping overview](README.md) · [Nerfstudio video processing](https://docs.nerf.studio/quickstart/custom_dataset.html) · [COLMAP matching and camera registration](https://colmap.github.io/tutorial.html) · [Splatfacto training and export](https://docs.nerf.studio/nerfology/methods/splat.html)
