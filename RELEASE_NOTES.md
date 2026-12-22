# Wellington XRP Driver Station (Unreleased)

## Laptop setup and startup

- We recommend Python 3.12 in a project virtual environment. See
  [Laptop setup](README.md#laptop-setup) for Windows and macOS instructions,
  including how to check for native ARM64 Python on Apple Silicon.
  Bleak remains the only direct dependency in `requirements.txt`.
- Launch with `python driver_station.py` or add `--legacy` for the
  fixed-format dashboard. The launcher now checks Python, opens the
  Tkinter window, and verifies that Bleak loads before starting the
  controller. No separate check script is needed.
- Both Tcl and Tk must be version 8.6 or newer. If either is too old,
  Tkinter cannot open a window, or Bleak fails to load, the terminal
  shows the problem and how to fix it.

## System Diagnostics

- Open **Help → System Diagnostics** to review the driver station version,
  Python interpreter, virtual environment, operating system, processor
  architecture, and Tcl, Tk, and Bleak versions. Select **Copy Diagnostics**
  to share the report with your teacher. No XRP connection is needed.
- Opening diagnostics clears held driving keys. Keystrokes in the dialog
  do not send driving commands.

## Thonny integration

- Select **Open Thonny** to launch the editor on Windows or macOS. If the
  driver station cannot find it, use **Tools → Configure Thonny Location**.
  Thonny is optional.
- In **Tools → Browse Examples**, preview the source or choose **Open in
  Thonny** to name and edit a personal copy. **Create Student Copy** lets
  you save without opening the editor. The driver station leaves originals
  untouched and never overwrites an existing student program.
- For examples 06–08, the driver station copies or reuses an identical
  `one_meter.py` alongside your program. Upload both files to the XRP.
  Opening a file in Thonny does not upload or run it.
- Use **Tools → Open Student Program in Thonny** to resume work. The
  driver station remembers your chosen programs folder and Thonny location.
  See [Edit a student program](README.md#edit-a-student-program).
- Opening Thonny clears held driving keys. **Stop an autonomous trial
  before switching windows.** Clearing keys may leave the trial running.

These changes are laptop-only. No update to the XRP library is needed.

## Verification

- All 55 automated tests passed on Windows with Python 3.10 and 3.13.
  Startup checks opened the standard dashboard on 3.10, the legacy
  dashboard on 3.13, and System Diagnostics in both.
- Windows checks covered the example browser and keyboard focus in both
  dashboards. Tests simulated Thonny launches.
- Launching the installed editor, Python 3.12, macOS, and physical XRP
  testing remain pending.

---

# Wellington XRP Driver Station v0.1.3

December 15, 2026

## Telemetry and controller tuning

- The XRP library groups multiple numerical readings into one sample.
  Use `keyboard.set_telemetry_interval(ms)` to set the minimum batch interval.
- Robot programs can mark a reading as editable with
  `keyboard.data(..., tunable=True, minimum=..., maximum=...)`.
  Example 01 shows how to use the returned value.
- Edit tunable values directly in the numerical data table. Select **Save**
  beside each reading or gain to include it in the CSV. The separate tuning
  panel and **Include tunable parameters** checkbox have been removed.
- Examples 06-08 start in calibration mode. Edit `calibration_only` while
  stopped to switch between hand rolling (`1`) and powered trials (`0`)
  without restarting. A separate Enter press starts the trial.
- Tune `straight_kp` in examples 06-08, `distance_kp` in 07-08 and
  `distance_kd` in 08. The XRP rejects changes during motion. Accepted
  changes apply to the next trial. Restarting restores the defaults.

## Deprecation

`TunableParameters` is deprecated as of v0.1.3. Existing programs can still
use it. We plan to remove it from the public API in a future release.
No removal date has been set. Use `keyboard.data()` for new programs.
See [Migrate an existing program](docs/wellington_xrp_api.md#migrate-an-existing-program).

## Upgrade

Use Thonny to refresh `/lib/wellington_xrp` from `robot/wellington_xrp`.
For the one-meter experiments, copy the updated numbered example and
`examples/one_meter.py` into the same folder on the XRP. Run the numbered
example first in calibration mode.

## Verification

- All 32 automated tests passed in the development checkout, including
  simulated gain changes between trials and rejection during a trial.
- Physical XRP checks for the updated examples and testing from an
  extracted v0.1.3 ZIP are pending.

---

# Wellington XRP Driver Station v0.1.2

## Tested configuration

- Test date: December 9, 2026
- Windows version and build: Windows 11 26H2
- Windows Python: 3.13.7
- Windows Bleak: 3.1.0
- XRP board: 3.4.0
- MicroPython: 1.28.0
- XRPLib: 2026.10.1
- Mac test configuration: macOS, Python, and Bleak versions were not recorded.

## Verification

- Development hardware checks: Drive stopping and rearming, servo travel
  and torque release, encoder readings and reset, all three one-meter
  controllers, and CSV recording passed on the project XRP.
- Mac hardware check: The driver station connected to the XRP running
  `01_numerical_telemetry.py`, displayed live sine and cosine readings, and
  applied a Signal scale change that changed the amplitude of both waves.
- Automated tests from the extracted release ZIP: Pending.
- First connection and CSV recording from the extracted release ZIP: Done.

## Changelog:

12/10/2026
- updated `xrp_ble.py` and `xrp_controller.py` to work on a mac with slightly different 
  approach to `asyncio`.
- changed drivers station to show the current version number.
