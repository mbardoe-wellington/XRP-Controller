# Wellington XRP Driver Station v0.2.0

## Previously tested configuration (v0.1.2)

- Test date: December 9, 2026
- Windows version and build: Windows 11 26H2
- Windows Python: 3.13.7
- Windows Bleak: 3.1.0
- XRP board: 3.4.0
- MicroPython: 1.28.0
- XRPLib: 2026.10.1
- Mac test configuration: macOS, Python, and Bleak versions were not recorded.

## Previous verification (v0.1.2)

- Development hardware checks: Drive stopping and rearming, servo travel
  and torque release, encoder readings and reset, all three one-meter
  controllers, and CSV recording passed on the project XRP.
- Mac hardware check: The driver station connected to the XRP running
  `01_numerical_telemetry.py`, displayed live sine and cosine readings, and
  applied a Signal scale change that changed the amplitude of both waves.
- Automated tests from the extracted release ZIP: Pending.
- First connection and CSV recording from the extracted release ZIP: Done.

## Changelog:

### v0.1.*
  
- updated `xrp_ble.py` and `xrp_controller.py` to work on a mac with slightly different 
  approach to `asyncio`.
- changed drivers station to show the current version number.

### v0.2.0

- Added Xbox controller support through `pygame-ce` 2.5.8. Launch the driver station normally and choose **Keyboard** or **Xbox** from the **Input** menu. A live diagram shows controller inputs when Xbox is selected.
- Added [09 Xbox input](examples/09_xbox_input.py), a motor-free example that sends face-button presses over BLE and shows the states received by the XRP.
- Added [10 Xbox drive](examples/10_xbox_drive.py) for proportional driving and steering with the left stick or keyboard driving with WASD. In Xbox mode, **B** or keyboard **Space** stops the drive. Center the stick to rearm.

### v0.2.1

- Made fixes so that the controller will work with Macs.
