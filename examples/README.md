# XRP examples

Work through the numbered programs in order. The first examples introduce one API at a time. Examples 06–08 compare controllers over the same distance. Example 09 measures each wheel's response to constant effort.

## Make a personal copy

In the driver station, use **Tools → Browse Examples**. Select a program,
preview it with **View Source**, then **Open in Thonny** to name and edit a
copy. See [Edit a student program](../README.md#edit-a-student-program) for
the individual upload steps. The whole-folder upload below is optional.

For 06–08, the driver station copies `one_meter.py` alongside your launcher.
An identical helper is reused. If you edited the helper, choose another
student folder to keep both versions. Upload both files to the same XRP
location (`/` or `/examples`). Avoid stale copies in the other location.
Run your named launcher, not the helper.

For contributors, the browser reads the first line of each Python module
docstring as its description. An optional `Category: Sensors` line in the
docstring provides a category. New examples appear when the browser reopens.

## Installation

1. Install the laptop dependencies from the repository root with `python -m pip install -r requirements.txt`. Use a Python installation that includes Tkinter. Set up Thonny for the XRP's MicroPython interpreter.
2. Follow [Install the library with Thonny](../README.md#install-the-library-with-thonny) to upload `robot/wellington_xrp` to `/lib` and verify the import. If you already uploaded it to `/`, the guide shows how to move it in the XRP Shell. The board also needs the XRP firmware and XRPLib.
3. In Thonny, open **View > Files**. With the XRP root (`/`) open in the device pane, right-click the local `examples` folder and upload it. For examples 06-08, check that [one_meter.py](one_meter.py) appears at `/examples/one_meter.py`. If you upload individual files instead, put the numbered example and `one_meter.py` at the XRP root. Stop the current robot program before running the numbered example in Thonny. Keep the normal `main.py` for regular driving.
4. On the laptop, run `python driver_station.py` from the repository root. Click **Scan**, select the robot, and click **Connect**. Click the driver station before pressing keys. For classroom use, give each robot a distinct `Wellington-XRP-` name within the 26 UTF-8 byte limit.

Use the [Wellington XRP API guide](../docs/wellington_xrp_api.md) for the keyboard, telemetry, and tuning APIs.

## Choose an example

| Program | What to try | XRP dependencies |
|---|---|---|
| [01 Numerical telemetry](01_numerical_telemetry.py) | **Primary dashboard demo.** Overlay sine and cosine, graph the counter or simulated sensor, and use W+A to observe `key_mask = 3`. Click **Edit** beside **Signal scale**, enter `0.25`, and press **Enter**. Watch the new sine and cosine peaks shrink to ±0.25. Check **Save** beside **Signal scale** and **sin**, then record a CSV. The program never initializes motors. | Wellington library, MicroPython math |
| [02 Servo control](02_servo_control.py) | Tap **Q** or **E** to change the servo setpoint one step. **Space** releases servo torque. Support the linkage if it could fall when torque is released. | Wellington library, XRPLib servo API, servo on port 1 |
| [03 Text telemetry](03_text_telemetry.py) | Press **Enter** and look for the response in the text console. | Wellington library |
| [04 Keyboard drive](04_keyboard_drive.py) | Hold **WASD**. Try W+A, then release all keys or press **Space**. The program waits for neutral drive keys before arming. | Wellington library, XRPLib drivetrain, drive motors |
| [05 Encoder telemetry](05_encoder_telemetry.py) | Press **R** to zero both wheel readings, then roll the XRP by hand over a measured distance. Compare the left, right, and mean encoder distances in centimeters. Motor effort stays at zero. | Wellington library, XRPLib drivetrain, wheel encoders |
| [06 One meter: bang-bang](06_one_meter_bang_bang.py) | Compare a fixed signed drive effort with the changing effort of the next two examples. | Wellington library, XRPLib drivetrain and PID, [one_meter.py](one_meter.py) |
| [07 One meter: P](07_one_meter_p.py) | Compare remaining distance and drive effort. The distance controller uses proportional gain, with integral and derivative gains at zero. | Same as 06 |
| [08 One meter: PD](08_one_meter_pd.py) | Repeat the P trial with a derivative gain. Compare overshoot and settling on the same floor. | Same as 06 |
| [09 Motor characterization](09_motor_characterization.py) | Record one signed effort step, then estimate kS, kV and kA separately for each wheel. Read the [floor test and analysis guide](../docs/motor_characterization.md) first. | Wellington library, XRPLib drivetrain and wheel encoders |

## Compare one-meter runs

The numbered experiments start in calibration mode. In that mode press **R** to zero the readings and roll the robot by hand. The editable `calibration_only` row starts at `1` (motors off).

After checking the encoder signs and distances, raise the wheels for the first powered check. Click **Edit** beside `calibration_only`, enter `0`, and click **Apply**. Release Enter and wait for `trial_can_start` to show `1`. Switching modes does not start a trial. Set `calibration_only` back to `1` while stopped to return to calibration without reconnecting. During a trial, use **Space** to stop before changing modes. With a clear floor and a way to cut motor power, press **Enter** to start one trial. **Space**, stale keyboard packets, and the six-second trial limit cut motor effort. Releasing Enter does not cancel an active trial. After a stop, release Enter before attempting another run.

The three controllers share the trial loop, launch ramp, effort cap, and wheel-distance steering correction. They permit signed correction outside the target tolerance and coast within it. Use the same robot, surface, direction, and starting line for comparisons. Encoder-estimated distance can differ from actual travel whenever the wheels slip.

Save the same columns for every run:

- `target_cm`, `distance_cm`, `error_cm`, `left_cm`, `right_cm`, and `wheel_error_cm`
- `motor_effort`, `left_effort`, and `right_effort`
- `trial_state` for calibration (0), ready (1), driving (2), settled (3), Space (4), timeout (6), or link loss (7)
- `trial_can_start` for the current start interlock state

CSV already includes the XRP sample timestamp. Start a separate file for each controller and label it with the controller type. Check **Save** beside each gain you want in the CSV before recording.

### Tune between trials

With the XRP stopped, click **Edit** in the data table, apply one change, and wait for the updated reading before pressing **Enter**. The XRP rejects edits during a trial. Repeat runs without restarting to keep your edits. Restarting the robot program restores the defaults.

| Gain | Examples | Default | Allowed range |
| --- | --- | --- | --- |
| `straight_kp` corrects unequal wheel travel | 06, 07, 08 | 0.12 | 0–1 |
| `distance_kp` responds to remaining distance | 07, 08 | 0.04 | 0–1 |
| `distance_kd` responds to how fast the error changes | 08 | 0.005 | 0–0.1 |

Example 06 uses fixed distance effort. For a first comparison in 08, set `distance_kd` to zero, run a trial, then restore 0.005 and compare overshoot. Keep the other gains and starting position the same.

## Characterize the drivetrain

Start with the [synthetic practice data](../docs/motor_characterization.md#try-the-analysis-before-driving).
For physical tests, use a clear floor lane and the [setup and stop checks](../docs/motor_characterization.md#set-up-on-the-floor).
Hold **G** and tap **Enter** for one trial. Keep G held through the coast
phase. Release **G** or press **Space** to abort. Wait for the console
summary before ending CSV recording. Keep the analysis script on the laptop.

## Test and deployment status

From the repository root, use `python -m unittest discover -s tests -v`. The automated tests simulate the robot, clock, and BLE link. Physical checks still include servo travel, encoder direction and calibration, stop timing, and controller behavior on the floor.

