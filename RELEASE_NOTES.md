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
