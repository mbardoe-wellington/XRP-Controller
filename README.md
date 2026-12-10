# Wellington XRP Driver Station

Drive a SparkFun XRP with a laptop keyboard or Xbox controller, graph live measurements, tune robot parameters, and record experiments to CSV over Bluetooth.

## First run with a stationary XRP

You’ll need a Bluetooth-enabled laptop with Python 3, Tkinter, and Thonny, plus an XRP with an RP2350 controller, Bluetooth-enabled MicroPython, and XRPLib. The first example generates simulated data and leaves the motors idle.

### Copy the unzipped project files to the XRP with Thonny

1. **Find the extracted project on your laptop.** On Windows, right-click the downloaded ZIP and choose **Extract All**. On macOS, double-click the ZIP in Finder. Open the extracted folder and go one level deeper if needed until you see `driver_station.py`, `robot`, and `examples` together. If you cloned the project, start in that same folder. Open a terminal there and run `python -m pip install -r requirements.txt`. Use `python3` throughout if that is your Python command.
2. **Set up Thonny's two file panes.** Connect the XRP by USB, select its MicroPython interpreter and port in the lower-right corner of Thonny, click **Stop**, and choose **View → Files**. In the upper **This computer** pane, browse to the extracted project folder you found in step 1. The lower **MicroPython device** pane shows the XRP. For each upload below, open the destination in the lower pane first, then right-click the source folder in the upper pane.
3. **Copy the robot library.** Use the first row below. If the XRP has no `lib` directory, create it at the device root (`/`) first.
4. **Copy all the examples together.** Use the second row. Right-click the folder itself to transfer its contents in one operation.

| In **This computer** (extracted project) | Open on **MicroPython device** | Right-click action on laptop folder | Verify on the XRP |
|---|---|---|---|
| Open `robot`, then select `wellington_xrp` | `/lib` | **Upload to /lib** | `/lib/wellington_xrp/__init__.py` |
| Go back up to the project folder and select `examples` | `/` | **Upload to /** | `/examples/01_numerical_telemetry.py` and `/examples/one_meter.py` |

Those two uploads complete the robot setup. Keep `driver_station.py` and the `laptop` folder on your computer.

### Test the connection

5. **Run the stationary example.** In the lower pane, double-click `/examples/01_numerical_telemetry.py`, then choose **Run → Run current script** (F5). Leave the script running on the XRP while you connect from the laptop.
6. **Connect from the laptop.** In the same terminal, run `python driver_station.py`. Click **Scan**, then double-click **Wellington-XRP-Demo** in the list. You can also select its row and click **Connect**.
7. **Check both directions.** Within a few seconds of connecting, `count` should start increasing about every 0.4 seconds. With the driver station in focus, hold **W** for a second. Watch `key_mask` change to **1**, then return to **0** when you release W. The robot should stay still.

For your first graph, choose **Graph 1** beside both `sin` and `cos`. Two waves should appear on the same axes.

## Choose Keyboard or Xbox input

Launch `python driver_station.py` normally. In PyCharm, leave **Parameters** empty. The **Input** menu starts on **Keyboard**. You can switch inputs while connected. Selecting **Xbox** shows a live controller diagram, and selecting **Keyboard** hides it.

### Set up and test an Xbox controller

1. Connect one controller to the **laptop** by USB, or pair a Bluetooth-capable controller in the laptop’s Bluetooth settings. The laptop sends the controls to the XRP over its existing BLE connection.
2. The standard installation includes `pygame-ce` for Xbox input. For an existing installation, run `python -m pip install -r requirements.txt` in the driver station environment.
3. Select **Input → Xbox** and press **A**. The A indicator on the diagram should light up even before you connect to an XRP. This checks the controller-to-laptop connection.
4. In Thonny’s device pane, open `/examples/09_xbox_input.py` and press **F5**. In the driver station, scan and double-click **Wellington-XRP-Xbox**. With the window in focus, hold **A** for a second. The robot’s `xbox_a` reading should show **1**, then return to **0** on release. This checks the full connection while the motors stay idle.

### Diagnose gamepad detection

Select **Input → Xbox**, then open **Gamepad diagnostics**. You can use the panel without connecting to a robot. It shows the Pygame and SDL versions, raw joystick and SDL GameController counts, each device's name and GUID, and live axes, buttons, and hats. Plug or unplug the controller while the panel is open to check detection. Return focus to the main window to drive.

If the panel shows **Raw joystick • no SDL mapping**, Pygame can see the device and read its input. Drive requires an SDL mapping so the left stick and stop button have known bindings. Find a mapping for the displayed GUID, platform, and controller mode in the [SDL GameController database](https://github.com/mdqinc/SDL_GameControllerDB), or create one from the raw values. Pass the mapping line in quotes when launching from Terminal or PowerShell:

```sh
python driver_station.py --xbox --gamepad-mapping "GUID,Name,SDL bindings"
```

Replace the quoted text with the actual mapping line. Confirm that the panel reports **Raw joystick • custom mapping • active** and that the stick and A/B/X/Y respond as expected before driving. This launch uses the matching raw joystick directly. The mapping must include full left-stick axes and a raw B button for stop. A normal launch continues to use built-in SDL GameController mappings.

### Drive with either input

Raise the wheels, stop Example 09 in Thonny, and run `/examples/10_xbox_drive.py`. Scan and connect to **Wellington-XRP-XboxDrive**. Keep the driver station in focus.

| Input | How to drive Example 10 | How to stop |
|---|---|---|
| **Keyboard** | Release the keys, then use **W/S** for forward/reverse and **A/D** to steer. | Release the keys or press **Space**. |
| **Xbox** | Center the left stick to arm. Move it forward/backward for speed and left/right to steer. | Center the stick, press **B**, or press keyboard **Space**. |

Switching inputs briefly stops the drive. After switching to Xbox or reconnecting, center the stick before driving again. [Xbox examples and bench checks](examples/README.md#xbox-controller-communication-test)

## First-run troubleshooting

| What you see | What to check |
|---|---|
| The laptop app won’t open | Launch it from a terminal so you can read the error. If Python cannot find `driver_station.py`, open the folder containing that file. If it cannot import `bleak`, repeat the install command in step 1 using the same interpreter. Run `python -m tkinter` to check Tkinter. If no test window opens, use a Python installation with Tk support. |
| The robot doesn’t appear in Scan | Enable Bluetooth on the laptop. Check the Thonny shell for an error and confirm the example is still running. If the XRP cannot import `wellington_xrp`, check the library path in step 3. Disconnect any other laptop using the robot, then scan again. The scanner looks for names beginning with `Wellington-XRP-`. |
| The driver station connects but no readings appear | Confirm that Thonny is running `01_numerical_telemetry.py` and that you connected to the intended XRP. Launch the laptop app without `--legacy` so it displays named channels. If the robot program stopped or reset, rerun it and reconnect. Look for `count` in the data table even if no graph is selected. |

## Writing robot code in Thonny

For a new robot program, choose **File → New** and save it to **This computer** with a descriptive name such as `my_drive.py`. Pick a working folder on the laptop for your own programs so you can refresh the supplied examples later.

For each edit, save the laptop file, stop the running XRP program, and open the intended destination in the lower Files pane. Right-click the saved file in the upper pane and upload it. Open the uploaded copy from the lower pane and press **F5** to run it. Return to the laptop copy for your next edit. If you edit a device file directly, download a copy to the laptop before uploading over it.

To refresh all supplied examples later, repeat step 4. To refresh just one, open `/examples` on the XRP and upload the changed file there. [Thonny's MicroPython file-transfer guide](https://github.com/thonny/thonny/wiki/MicroPython)

## Running other programs

Explore the [numbered examples](examples/README.md) or use the [Wellington XRP API guide](docs/wellington_xrp_api.md) to write a robot program. For classroom use, give each XRP a unique name beginning with `Wellington-XRP-` and keep the full name within 26 UTF-8 bytes.

In PyCharm, run `driver_station.py` with the repository root as the working directory, the interpreter from step 1, and **Parameters** empty. For programs that send the original fixed-format telemetry, launch `python driver_station.py --legacy`.

Older robot programs importing `wireless_keyboard_backup` or `wireless_keyboard` need `from wellington_xrp import WirelessKeyboard` with this library layout. Back up the robot’s existing `main.py` before replacing it. For the regular drive program, raise the wheels before testing **WASD** for driving, **Q/E** for the servo, and **Space** to stop drive effort.

## Graph, tune, and record

1. For each named measurement, open its **Graph** dropdown and choose **Off**, **Graph 1**, **Graph 2**, or **Graph 3**. Measurements assigned to the same graph share its vertical scale. Use **Time window** to choose 10, 30, or 60 seconds of robot sample time.
2. If the robot program exposes `TunableParameters`, choose a parameter from the **Tunable parameters** dropdown, enter a value, and click **Apply**. Wait for the robot's confirmation. An experiment can restrict edits to the time between trials. Accepted values last until the robot program restarts.
3. Check **Save** beside the measurements you want, then click **Record CSV…**. Graph selections are independent of CSV selections. **Include tunable parameters** is checked by default and adds the robot's declared parameters as columns. Missing measurements leave blank cells. Stop the recording before changing its columns.

## One-meter experiment

Choose the [bang-bang, P, or PD example](examples/README.md#compare-one-meter-runs) in the XRP’s `/examples` folder. The folder upload places the shared [`one_meter.py`](examples/one_meter.py) beside all three programs. Run the numbered file in Thonny with the regular driving program stopped. Set `CALIBRATION_ONLY = True` before the first run. Press **R** to zero the readings, roll the XRP straight over a measured meter, and check both wheel distances.

For a supervised powered trial, set `CALIBRATION_ONLY = False`, restart the experiment, and connect from the laptop using the default dashboard. With the laptop window in focus, **Enter** starts one trial and **Space** cuts effort. The distance controller can reverse after overshooting and the trial ends when the XRP settles near 100 cm or reaches the independent time limit.

Plot `target_cm` and `distance_cm` together. Plot `left_effort` and `right_effort` on a second graph to see the steering correction. The numbered examples set gains in source for repeatable comparisons. Example 01 demonstrates live parameter tuning.

## BLE and safety

- The laptop sends the selected input state about every 50 ms through the write characteristic ending in `def1`. Robot telemetry returns through the notification characteristic ending in `def2` on the same BLE connection. Robot programs call `keyboard.update()` frequently to process commands and send queued telemetry.
- The library defaults to a 500 ms keyboard timeout. Individual programs can set a shorter timeout. Powered robot programs should check link freshness each loop, stop when commands become stale, and zero motor effort on exit.
- With the wheels raised, verify **Space**, disconnect, and Bluetooth-loss behavior before running on the floor. Keep a physical way to cut motor power.
- The receiver accepts commands from the first connected laptop. BLE device names identify robots for discovery. Keep track of which laptop is connected to each XRP during classroom use.


## Automated tests

From the repository root, run:

```sh
python -m unittest discover -s tests -v
```

The tests simulate keyboard writes, BLE notifications, time, and robot hardware. The channel tests use Tkinter's Python modules without opening a window. Use the [example guide](examples/README.md#test-and-deployment-status) for the checks that still need a physical XRP.
