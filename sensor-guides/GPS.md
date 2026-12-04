# Connect and check the GPS receiver

Use a Pi host terminal. The GPS setup on the team car uses a Silicon Labs CP2105 dual serial adapter. Camera and LiDAR mapping can run independently of GPS.

1. Connect the GPS receiver and antenna. For a position fix, take the antenna outside with a clear view of the sky.
2. Identify the two receiver ports. Compare the listing before and after connecting the adapter.

   ```bash
   ls -l /dev/serial/by-id/ | grep -i CP2105
   ```

3. Use the primary data UART specified for your receiver. The `if00` and `if01` links identify its two interfaces; the numeric ttyUSB suffix can change. From the installed Point One host-tools checkout with its Python environment active, enter the selected stable device path when prompted:

   ```bash
   printf 'GPS /dev/serial/by-id/ path: ' && read -r gps_port
   python3 bin/runner.py --help
   python3 bin/runner.py --device-port "$gps_port"
   ```

4. Confirm that the runner receives navigation messages and reports a valid position outdoors. Stop it with Ctrl+C before opening the same serial port in another program. If you see no messages, check the selected UART and receiver configuration.

Follow the upstream installation and receiver-specific logging instructions for your hardware. The portable car launcher currently records video and LiDAR; GPS logging uses the separate runner. [Point One host tools](https://github.com/PointOneNav/p1-host-tools)
