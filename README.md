# Wellington XRP Driver Station

Drive a SparkFun XRP with a laptop keyboard, graph live measurements, tune robot parameters, and record experiments to CSV over Bluetooth.

## First run with a stationary XRP

You’ll need a Bluetooth-enabled laptop with Python 3, Tkinter, and Thonny, plus an XRP with an RP2350 controller, Bluetooth-enabled MicroPython, and XRPLib. The first example generates simulated data and leaves the motors idle.

1. **Prepare the laptop.** Download and extract the project, or clone it. Open a terminal in the folder containing `driver_station.py` and run `python -m pip install -r requirements.txt`. If your Python command is `python3`, use it throughout these instructions.
2. **Copy the library to the XRP.** Connect the XRP by USB and select its MicroPython interpreter in Thonny. Stop any running robot program. Using Thonny’s Files pane, upload the [wellington_xrp folder](robot/wellington_xrp) into the robot’s `/lib` directory. Check that `/lib/wellington_xrp/__init__.py` exists on the robot.
3. **Start the example on the XRP.** Copy [01_numerical_telemetry.py](examples/01_numerical_telemetry.py) to the robot’s root directory alongside any existing `main.py`. Open the uploaded example in Thonny, click **Run**, and leave it running.
4. **Connect from the laptop.** In the same terminal, run `python driver_station.py`. Click **Scan**, then double-click **Wellington-XRP-Demo** in the list. You can also select its row and click **Connect**.
5. **Check both directions.** Within a few seconds of connecting, `count` should start increasing about every 0.4 seconds. With the driver station in focus, hold **W** for a second. Watch `key_mask` change to **1**, then return to **0** when you release W. The robot should stay still.

For your first graph, choose **Graph 1** beside both `sin` and `cos`. Two waves should appear on the same axes.

## First-run troubleshooting

| What you see | What to check |
|---|---|
| The laptop app won’t open | Launch it from a terminal so you can read the error. If Python cannot find `driver_station.py`, open the folder containing that file. If it cannot import `bleak`, repeat the install command in step 1 using the same interpreter. Run `python -m tkinter` to check Tkinter. If no test window opens, use a Python installation with Tk support. |
| The robot doesn’t appear in Scan | Enable Bluetooth on the laptop. Check the Thonny shell for an error and confirm the example is still running. If the XRP cannot import `wellington_xrp`, check the library path in step 2. Disconnect any other laptop using the robot, then scan again. The scanner looks for names beginning with `Wellington-XRP-`. |
| The driver station connects but no readings appear | Confirm that Thonny is running `01_numerical_telemetry.py` and that you connected to the intended XRP. Launch the laptop app without `--legacy` so it displays named channels. If the robot program stopped or reset, rerun it and reconnect. Look for `count` in the data table even if no graph is selected. |

## Running other programs

Explore the [numbered examples](examples/README.md) or use the [Wellington XRP API guide](docs/wellington_xrp_api.md) to write a robot program. For classroom use, give each XRP a unique name beginning with `Wellington-XRP-` and keep the full name within 26 UTF-8 bytes.

In PyCharm, run `driver_station.py` with the repository root as the working directory, the interpreter from step 1, and **Parameters** empty. For programs that send the original fixed-format telemetry, launch `python driver_station.py --legacy`.

Older robot programs importing `wireless_keyboard_backup` or `wireless_keyboard` need `from wellington_xrp import WirelessKeyboard` with this library layout. Back up the robot’s existing `main.py` before replacing it. For the regular drive program, raise the wheels before testing **WASD** for driving, **Q/E** for the servo, and **Space** to stop drive effort.

## Graph, tune, and record

1. For each named measurement, open its **Graph** dropdown and choose **Off**, **Graph 1**, **Graph 2**, or **Graph 3**. Measurements assigned to the same graph share its vertical scale. Use **Time window** to choose 10, 30, or 60 seconds of robot sample time.
2. In **Data channels**, click **Edit** beside a tunable reading, enter a value within the displayed range, and click **Apply** or press **Enter**. Press **Esc** to cancel. Wait for the robot's confirmation. An experiment can restrict edits to the time between trials. Accepted values last until the robot program restarts.
3. Check **Save** beside the measurements you want, then click **Record CSV…**. Graph selections are independent of CSV selections. Check **Save** on a tunable row to include its value once in the CSV. Robot time is always included. Missing measurements leave blank cells. Stop the recording before changing its columns.

## One-meter experiment

Choose the [bang-bang, P, or PD example](examples/README.md#compare-one-meter-runs) and upload the entire `examples` folder to `/examples` on the XRP. You can also upload the numbered file and [`one_meter.py`](examples/one_meter.py) directly to the XRP root (`/`). Run the numbered file in Thonny with the regular driving program stopped. Connect from the Driver Station. The experiment starts with `calibration_only` set to `1` (motors off). Press **R** to zero the readings, roll the XRP straight over a measured meter, and check both wheel distances.

For a supervised powered trial, click **Edit** beside `calibration_only`, apply `0`, and wait for `trial_can_start` to show `1` with Enter released. Set `calibration_only` back to `1` while stopped to calibrate again without restarting. With the laptop window in focus, **Enter** starts one trial and **Space** cuts effort. The distance controller can reverse after overshooting and the trial ends when the XRP settles near 100 cm or reaches the independent time limit.

Plot `target_cm` and `distance_cm` together. Plot `left_effort` and `right_effort` on a second graph to see the steering correction. Between trials, use **Edit** beside a gain in the data table. Check **Save** beside each gain you want in the CSV before recording.

## BLE and safety

- The laptop sends the complete keyboard state about every 50 ms through the write characteristic ending in `def1`. Robot telemetry returns through the notification characteristic ending in `def2` on the same BLE connection. Robot programs call `keyboard.update()` frequently to process commands and send queued telemetry.
- The library defaults to a 500 ms keyboard timeout. Individual programs can set a shorter timeout. Powered robot programs should check link freshness each loop, stop when commands become stale, and zero motor effort on exit.
- With the wheels raised, verify **Space**, disconnect, and Bluetooth-loss behavior before running on the floor. Keep a physical way to cut motor power.
- The receiver accepts commands from the first connected laptop. BLE device names identify robots for discovery. Keep track of which laptop is connected to each XRP during classroom use.


## Automated tests

From the repository root, run:

```sh
python -m unittest discover -s tests -v
```

The tests simulate keyboard writes, BLE notifications, time, and robot hardware. The channel tests use Tkinter's Python modules without opening a window. Use the [example guide](examples/README.md#test-and-deployment-status) for the checks that still need a physical XRP.
