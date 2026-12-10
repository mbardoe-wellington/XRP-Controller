# XRP examples

Work through the numbered programs in order. The first examples introduce one API at a time. Examples 06–08 use the same measured-distance trial so you can compare controller behavior.

## Installation

Start in the extracted project folder containing `driver_station.py`, `robot`, and `examples`. Install the laptop dependencies there with `python -m pip install -r requirements.txt`. Use Python with Tkinter on the laptop and Bluetooth-enabled MicroPython with XRPLib on the XRP. The [main README has the full Thonny setup walkthrough](../README.md#copy-the-unzipped-project-files-to-the-xrp-with-thonny).

1. Connect the XRP by USB, select its MicroPython interpreter and port in Thonny, click **Stop**, and open **View → Files**. The upper **This computer** pane shows the laptop. The lower **MicroPython device** pane shows the XRP.
2. In the lower pane, open `/lib` (create it at the device root if needed). In the upper pane, open `robot`, right-click the `wellington_xrp` folder, and choose **Upload to /lib**. Verify that `/lib/wellington_xrp/__init__.py` appears on the XRP.
3. In the lower pane, return to the device root (`/`). In the upper pane, return to the extracted project folder, right-click the **examples folder itself**, and choose **Upload to /**. All numbered programs and the shared `one_meter.py` helper will be together in `/examples` on the XRP.
4. In the lower pane, open `/examples/01_numerical_telemetry.py` and press **F5**. Leave it running. On the laptop, run `python driver_station.py` from the extracted project folder. Click **Scan** and double-click **Wellington-XRP-Demo**. Within a few seconds, `count` should increase while the robot stays still.

To switch examples, click **Stop** in Thonny, open the next program from the XRP’s `/examples` folder, and press **F5**. To update one edited example, open `/examples` in the lower pane and upload the saved laptop file there. For classroom use, give each robot a distinct `Wellington-XRP-` name within the 26 UTF-8 byte limit.

Use the [Wellington XRP API guide](../docs/wellington_xrp_api.md) for the keyboard, telemetry, and tuning APIs.

## Choose an example

| Program | What to try | XRP dependencies |
|---|---|---|
| [01 Numerical telemetry](01_numerical_telemetry.py) | **Primary dashboard demo.** Overlay sine and cosine, graph the counter or simulated sensor, and use W+A to observe `key_mask = 3`. Change **Signal scale** from the tuning panel. Record a CSV with a measurement and the tunable parameter. The program never initializes motors. | Wellington library, MicroPython math |
| [02 Servo control](02_servo_control.py) | Tap **Q** or **E** to change the servo setpoint one step. **Space** releases servo torque. Support the linkage if it could fall when torque is released. | Wellington library, XRPLib servo API, servo on port 1 |
| [03 Text telemetry](03_text_telemetry.py) | Press **Enter** and look for the response in the text console. | Wellington library |
| [04 Keyboard drive](04_keyboard_drive.py) | Hold **WASD**. Try W+A, then release all keys or press **Space**. The program waits for neutral drive keys before arming. | Wellington library, XRPLib drivetrain, drive motors |
| [05 Encoder telemetry](05_encoder_telemetry.py) | Press **R** to zero both wheel readings, then roll the XRP by hand over a measured distance. Compare the left, right, and mean encoder distances in centimeters. Motor effort stays at zero. | Wellington library, XRPLib drivetrain, wheel encoders |
| [06 One meter: bang-bang](06_one_meter_bang_bang.py) | Compare a fixed signed drive effort with the changing effort of the next two examples. | Wellington library, XRPLib drivetrain and PID, [one_meter.py](one_meter.py) |
| [07 One meter: P](07_one_meter_p.py) | Compare remaining distance and drive effort. The distance controller uses proportional gain, with integral and derivative gains at zero. | Same as 06 |
| [08 One meter: PD](08_one_meter_pd.py) | Repeat the P trial with a derivative gain. Compare overshoot and settling on the same floor. | Same as 06 |
| [09 Xbox input](09_xbox_input.py) | Select **Xbox** and hold **A**. Watch the XRP report `xbox_a = 1`, then release it and check for `0`. The robot stays still. | Wellington library |
| [10 Xbox drive](10_xbox_drive.py) | Raise the wheels, select **Xbox**, and center the left stick to arm. Move the stick to drive and steer. Press **B** or keyboard **Space** to stop. | Wellington library, XRPLib drivetrain, drive motors |

## Compare one-meter runs

The numbered experiments start in calibration mode. In that mode press **R** to zero the readings and roll the robot by hand. After checking the encoder signs and distances, change `CALIBRATION_ONLY` to `False` in the numbered example and rerun it. Raise the wheels for the first powered check. With a clear floor and a way to cut motor power, press **Enter** to start one trial. **Space**, stale keyboard packets, and the six-second trial limit cut motor effort. Releasing Enter does not cancel an active trial. After a stop, release Enter before attempting another run.

The three controllers share the trial loop, launch ramp, effort cap, and wheel-distance steering correction. They permit signed correction outside the target tolerance and coast within it. Use the same robot, surface, direction, and starting line for comparisons. Encoder-estimated distance can differ from actual travel whenever the wheels slip.

Save the same columns for every run:

- `target_cm`, `distance_cm`, `error_cm`, `left_cm`, `right_cm`, and `wheel_error_cm`
- `motor_effort`, `left_effort`, and `right_effort`
- `trial_state` for calibration (0), ready (1), driving (2), settled (3), Space (4), timeout (6), or link loss (7)
- `trial_can_start` for the current start interlock state

CSV already includes the XRP sample timestamp. Start a separate file for each controller and label it with the controller type. The numbered examples set their gains in source so each experiment starts from repeatable defaults. The dashboard tuning sample is example 01.

## Test and deployment status

From the repository root, use `python -m unittest discover -s tests -v`. The automated tests simulate the robot, clock, and BLE link. Physical checks still include servo travel, encoder direction and calibration, stop timing, and controller behavior on the floor.


## Xbox controller communication test

1. Connect an Xbox controller to the laptop by USB or pair it in the laptop Bluetooth settings. For this test, attach one gamepad.
2. Run [09_xbox_input.py](09_xbox_input.py) on the XRP in Thonny with the usual Wellington library installed. This example only reports button states.
3. The standard installation includes `pygame-ce`. For an existing installation, run `python -m pip install -r requirements.txt` in the driver station environment. From the repository root, launch `python driver_station.py` and select **Input → Xbox**. In PyCharm, leave Parameters empty.
4. Scan and double-click **Wellington-XRP-Xbox**. Hold **A** for one second. The **A** button on the local controller diagram should light up, and the XRP's **xbox_a** channel should read **1**. Release it and check for **0**. Repeat with B, X, Y and two buttons together. Keep the driver station in focus during the test.
5. Unplug or turn off the controller while holding a button. With the laptop still connected to the XRP, the local label should return to waiting and the robot channels should return to zero.

## Drive with the Xbox left stick

Run [10_xbox_drive.py](10_xbox_drive.py) on the XRP with its wheels raised. With the gamepad connected to the laptop and pygame-ce installed, launch `python driver_station.py` and choose **Xbox** from the **Input** menu. Choose **Keyboard** to drive this same example with WASD. You can switch inputs while connected. Scan and double-click **Wellington-XRP-XboxDrive**. Keep the driver station in focus.

Center the left stick once to arm the drive. Push forward or backward for speed and left or right to steer. Small movements near center are ignored. Centering the stick cuts motor effort. Press **B** or keyboard **Space** to stop. After a stop, controller unplug, or BLE reconnect, center the stick again before driving. Test those stops with raised wheels before a floor run. Maximum motor effort defaults to 0.35.
