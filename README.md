# Wellington XRP Driver Station

The Wellington XRP Driver Station connects a laptop to a SparkFun XRP over Bluetooth Low Energy (BLE). Use it to drive the robot with the keyboard, inspect live measurements, tune parameters declared by a robot program, and record experiment data to CSV.

**Writing an XRP program?** Start with the [Wellington XRP Python API guide](docs/wellington_xrp_api.md). It covers keyboard input, telemetry, tunable parameters, and a complete motor-free example.

## Requirements

- SparkFun XRP with an RP2350 controller, Bluetooth-enabled MicroPython, and XRPLib.
- A Windows or macOS laptop with Bluetooth enabled, Python 3, Tkinter, and Bleak.
- Thonny for copying files to the XRP and running robot programs.

Install Bleak in the Python interpreter you use to run the driver station:

```sh
python -m pip install bleak
```

On macOS, use `python3` if that is how you launch Python.

## Set up the XRP

1. In Thonny, copy the contents of [`On_XRP/lib`](robot/lib) into `/lib` on the **robot**. Keep the `wellington_xrp` folder directly under `/lib`, alongside the `wireless_keyboard.py` compatibility module.
2. Copy the robot program you want to run to the robot's filesystem root. Keep a backup of its existing `main.py`. Stop any running robot program before launching a different one from Thonny.
3. Give each robot a unique advertised name beginning with `Wellington-XRP-`. Names can use up to 26 UTF-8 bytes.
4. For a first connection test, run the motor-free example in the [API guide](docs/wellington_xrp_api.md#complete-example-you-can-run-without-motors). For a powered program, raise the wheels before testing the controls.

New robot programs can import directly from the library:

```python
from wellington_xrp import TunableParameters, WirelessKeyboard
```

If a repository program imports `wireless_keyboard_backup`, copy that file alongside the program or change the import to `from wellington_xrp import WirelessKeyboard`. For older programs that import `wireless_keyboard`, the copy in `/lib` forwards the import to the library. Rename any old copy at the robot filesystem root if you want to use that forwarding module.

## Run the laptop driver station

From the repository root, choose the mode that matches your robot program:

| Command | Use |
|---|---|
| `python xrp_controller.py` | Standard driving and the original fixed-format telemetry display. |
| `python xrp_controller.py --communication-demo` | Named numerical channels, selectable graphs, tunable parameters, and selective CSV recording. Use this for the API example and the one-meter experiment. |

In PyCharm, create a **Python** run configuration with `xrp_controller.py` as the script, the repository root as the working directory, and `--communication-demo` in **Parameters** when you want named telemetry. Use the interpreter where you installed Bleak.

Click **Scan**, select the intended robot, and click **Connect**. Click the driver station window before using keyboard controls. The regular drive program uses **WASD** for driving, **Q/E** for the servo, and **Space** to stop drive effort.

## Graph, tune, and record

1. For each named measurement, open its **Graph** dropdown and choose **Off**, **Graph 1**, **Graph 2**, or **Graph 3**. Measurements assigned to the same graph share its vertical scale. Use **Time window** to choose 10, 30, or 60 seconds of robot sample time.
2. If the robot program exposes `TunableParameters`, choose a parameter from the **Tunable parameters** dropdown, enter a value, and click **Apply**. Wait for the robot's confirmation. An experiment can restrict edits to the time between trials. Accepted values last until the robot program restarts.
3. Check **Save** beside the measurements you want, then click **Record CSV…**. Graph selections are independent of CSV selections. **Include tunable parameters** is checked by default and adds the robot's declared parameters as columns. Missing measurements leave blank cells. Stop the recording before changing its columns.

## One-meter experiment

Run [`On_XRP/one_meter.py`](examples/one_meter.py) in Thonny with the regular driving program stopped. Set `CALIBRATION_ONLY = True` before the first run. Press **R** to zero the readings, roll the XRP straight over a measured meter, and check both wheel distances.

For a supervised powered trial, set `CALIBRATION_ONLY = False`, restart the experiment, and connect from the laptop in `--communication-demo` mode. With the laptop window in focus, **Enter** starts one trial and **Space** cuts effort. The distance controller can reverse after overshooting and the trial ends when the XRP settles near 100 cm or reaches the independent time limit.

Plot `target_cm` and `distance_cm` together. Plot `left_effort` and `right_effort` on a second graph to see the steering correction. Live gain editing requires a version of `one_meter.py` that registers gains using `TunableParameters`.

## BLE and safety

- The laptop sends the complete keyboard state about every 50 ms through the write characteristic ending in `def1`. Robot telemetry returns through the notification characteristic ending in `def2` on the same BLE connection. Robot programs call `keyboard.update()` frequently to process commands and send queued telemetry.
- The library defaults to a 500 ms keyboard timeout. Individual programs can set a shorter timeout. Powered robot programs should check link freshness each loop, stop when commands become stale, and zero motor effort on exit.
- With the wheels raised, verify **Space**, disconnect, and Bluetooth-loss behavior before running on the floor. Keep a physical way to cut motor power.
- The receiver accepts commands from the first connected laptop. BLE device names identify robots for discovery. Keep track of which laptop is connected to each XRP during classroom use.
