# Wellington XRP Driver Station

Drive a SparkFun XRP with a laptop keyboard, graph live measurements, tune robot parameters, and record experiments to CSV over Bluetooth.

## First run with a stationary XRP

You’ll need a Bluetooth-enabled laptop with Python 3, Tkinter, and Thonny, plus an XRP with an RP2350 controller, Bluetooth-enabled MicroPython, and XRPLib. The first example generates simulated data and leaves the motors idle.

1. **Prepare the laptop.** Download and extract the project, or clone it. Follow [Laptop setup](#laptop-setup) once. Close the test launch and keep the terminal open.
2. **Copy the library to the XRP.** Follow [Install the library with Thonny](#install-the-library-with-thonny) below, then return to step 3.
3. **Start the example on the XRP.** Copy [01_numerical_telemetry.py](examples/01_numerical_telemetry.py) to the robot’s root directory alongside any existing `main.py`. Open the uploaded example in Thonny, click **Run**, and leave it running.
4. **Connect from the laptop.** In the same terminal, run `python driver_station.py`. Click **Scan**, then double-click **Wellington-XRP-Demo** in the list. You can also select its row and click **Connect**.
5. **Check both directions.** Within a few seconds of connecting, `count` should start increasing about every 0.4 seconds. With the driver station in focus, hold **W** for a second. Watch `key_mask` change to **1**, then return to **0** when you release W. The robot should stay still.

For your first graph, choose **Graph 1** beside both `sin` and `cos`. Two waves should appear on the same axes.

## Laptop setup

Use **Python 3.12** with Tkinter and **both Tcl and Tk 8.6 or newer**.
The laptop code uses Python 3.8+ (including `importlib.metadata`). Older Python
releases may need older Bleak versions and compatible platform wheels. Prefer
3.12 for a new installation. These commands are for your laptop terminal only.
The XRP runs MicroPython and uses the separate Thonny steps below.

Download the [Python 3.12 installer](https://www.python.org/downloads/release/python-31210/)
for your system if needed. On Windows include the launcher and Tcl/Tk.
On macOS use the universal2 installer. Open the folder containing
`driver_station.py` in your terminal and create a project environment.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python driver_station.py
```

If PowerShell blocks activation, skip that line and use
`.\.venv\Scripts\python.exe` in place of `python` in the last two commands.

### macOS Terminal

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python driver_station.py
```

For later sessions, repeat activation and launch. No robot is needed to open
**Help → System Diagnostics**. Check the Python and Tcl/Tk versions there.
Use **Copy Diagnostics** to share the report with your teacher after reviewing it.
If the window never opens, share the terminal error instead.

- **Wrong interpreter or missing Bleak?** Run `python --version` and
  `python -m pip show bleak`. Compare the package location with the environment
  in diagnostics. Activate the project environment, repeat the install command
  and select that same interpreter in your IDE.
- **Missing Tkinter or old Tcl/Tk?** Try `python -m tkinter` from a graphical
  desktop. If it fails or shows a version below 8.6, install Python with Tk
  support and create a fresh virtual environment using that interpreter.
  Installing Tkinter with pip will not fix the Python installation.
- **Mac architecture?** Check About This Mac for the chip. Run
  `python -c "import platform, sys; print(sys.executable, platform.machine())"`.
  Expect `arm64` on Apple Silicon and `x86_64` on Intel. If Apple Silicon
  shows `x86_64`, reopen Terminal without Rosetta and recreate the environment
  with native Python.

## Edit a student program

The driver station runs in **CPython on your laptop**. Thonny edits local
files and transfers them to **MicroPython on the XRP**. You can use the
driver station without installing Thonny.

1. Download [Thonny](https://thonny.org/) for Windows or macOS. Run the
   Windows installer or install the Mac app in Applications. Open it once
   to finish setup. You do not need to install it in the project environment.
2. Start `python driver_station.py`. Use **Open Thonny** for the editor or
   **Tools → Browse Examples** to choose a program. **View Source** gives
   a read-only preview. Start with 01 Numerical Telemetry.
3. Choose **Open in Thonny** and name a personal copy, such as
   `my_signals.py`. **Create Student Copy** also lets you save without
   opening. Existing files are never overwritten by the driver station.
   **Open Examples Folder** shows the originals. Leave those unchanged.
4. Edit and save locally in Thonny. Opening a file does not run or upload
   it. Connect the XRP by USB, select its MicroPython interpreter and
   [install the library](#install-the-library-with-thonny) once. Stop the
   running robot program. In **View → Files**, open the device root
   (`/`), then right-click the local copy and choose **Upload to /**.
   Check the destination before replacing a robot file. For examples
   06–08 upload the accompanying `one_meter.py` too.
5. Open the uploaded program in Thonny and choose **Run** when ready.
   Return to the driver station, **Scan**, **Connect**, then click the
   dashboard before using the keyboard. Follow the [example guide](examples/README.md)
   for the controls and precautions specific to your program.

**Stop a powered trial before switching windows.** For the one-meter
examples press Space with the dashboard focused and confirm the robot has
stopped. Leaving the dashboard clears keyboard commands. An autonomous
trial can continue even with no keys pressed.

### Find your programs or fix a launch problem

- Copies default to `Documents/XRP Programs` under your home directory.
  Use **Tools → Open Student Programs Folder** or **Open Student Program
  in Thonny** to return to a saved file. **Choose Student Programs Folder**
  changes the destination for future copies. It does not move existing files.
- The driver station checks your saved choice, standard installation
  folders and PATH. If it cannot find Thonny, use **Tools → Configure
  Thonny Location** and select `thonny.exe` or `Thonny.app`. For a
  moved or broken installation, try starting Thonny directly first.
  Thonny's single-instance preference controls reuse of an existing window.
- Preferences live in `~/.wellington-xrp/settings.json` in your laptop
  account. If a folder is missing or read-only, select a writable folder.
  For missing examples, extract the whole project, including `examples/`.

## Install the library with Thonny

The folder is named `wellington_xrp` with an **underscore**. On your laptop it is inside the extracted project's [robot folder](robot). On the XRP it belongs inside `/lib`. The slash `/` by itself means the top level of the XRP's storage.

### Upload directly to /lib

1. Connect the XRP by USB. In Thonny select the XRP's MicroPython interpreter and stop any running program.
2. Choose **View > Files**. In the upper pane (**This computer**), open the extracted project and then `robot`. Locate the entire `wellington_xrp` folder.
3. In the lower pane (the XRP), **double-click `lib` to open it**. Check that the device path shows `/lib`. If the folder is missing, see the Shell instructions below.
4. Back in the upper pane, right-click **`wellington_xrp`** and choose **Upload to /lib**. If the menu says **Upload to /**, cancel and reopen `lib` in the lower pane. If you already uploaded to `/`, use the next section.
5. Wait for the transfer to finish, then skip to [Verify the installation](#verify-the-installation).

For an update, open `/lib/wellington_xrp` on the XRP and upload the four files from inside the laptop's `robot/wellington_xrp` folder. Back up any local edits first. Uploading the whole folder into itself creates an extra directory level.

### If you already uploaded to /

Open **View > Shell**. At the XRP's `>>>` prompt, run these lines one at a time. If `lib` already exists, the second line leaves it alone. If Thonny shows `...`, press Enter on a blank line to return to `>>>`.

```python
import os
if 'lib' not in os.listdir('/'): os.mkdir('/lib')
print(os.listdir('/'))
print(os.listdir('/lib'))
```

If you only needed to create `lib`, refresh the device pane and resume the direct upload at step 3.

If `wellington_xrp` appears in the **first** list only, move the whole folder with this command. It moves the files already on the XRP, so you do not need to upload them again.

```python
os.rename('/wellington_xrp', '/lib/wellington_xrp')
```

If it appears in the **second** list only, it is already in place. If it appears in **both**, skip the move. A copy at the root can hide the one in `/lib`. Back up the root copy to your laptop, rename it to an unused name such as `wellington_xrp_backup` in Thonny, then update the files in `/lib/wellington_xrp` as described above.

### Verify the installation

Refresh the device pane. Check that the four files are directly inside the package folder.

```text
/lib/wellington_xrp/
    __init__.py
    keyboard.py
    telemetry.py
    tuning.py
```

Restart the MicroPython interpreter to clear any previously imported copy. Stop any running program and try this in the XRP Shell.

```python
import wellington_xrp
print(wellington_xrp.__file__)
from wellington_xrp import WirelessKeyboard
```

The path should point to `/lib/wellington_xrp/__init__.py` and the final line should return to the prompt without an error. Return to [first run](#first-run-with-a-stationary-xrp), step 3. Open `/` in the XRP pane before uploading the example.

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
