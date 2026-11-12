# Wellington XRP Wireless Keyboard — prototype v0.1

## Requirements
- XRP SparkFun RP2350 with MicroPython Bluetooth and XRPLib (verified on one XRP with MicroPython 1.28.0)
- Laptop: Python 3, `bleak` (`python -m pip install bleak`), and Tkinter
- Mac or Windows with Bluetooth enabled

## Setup
1. In Thonny, upload `wireless_keyboard.py` and `example_drive.py` to the XRP. **Do not overwrite existing `main.py` yet.**
2. Edit the `name=` in `example_drive.py` to a unique name for each robot (e.g. `Wellington-XRP-02`). Keep names under 27 UTF-8 bytes.
3. Power the XRP motors with its battery supply. Raise wheels off the floor.
4. Run `example_drive.py` from Thonny. Leave it running.
5. On the laptop, install Bleak, then run `python xrp_controller.py` (or `python3 ...` on Mac).
6. Click **Scan**, select the intended robot, then **Connect**. Click the window and use WASD. Space overrides motion.
7. Test releasing keys, moving focus away, disconnecting, and stopping the laptop application. Verify the robot stops within the 500 ms failsafe interval.

## Protocol
- One BLE writable characteristic UUID `12345678-1234-5678-1234-56789abcdef1` in service `...def0`.
- Every 50 ms laptop sends ASCII comma-separated **complete key state**, e.g. `w,a,space`; empty packet = no keys.
- XRP processes the latest packet on `keyboard.update()` and treats stale packets as no keys after 500 ms.
- `just_pressed`/`just_released` compare the most recent update snapshots; very brief presses shorter than the packet interval can be missed. This is a polling prototype, not a guaranteed event queue.

## Safety / limitations
- BLE names and single active connection are **not secure authentication**. This prototype does not pair/bond or verify authorized controllers.
- The receiver only honors the first active connection; an unwanted first connection can prevent the intended laptop from controlling the robot until it disconnects. Test with multiple robots before classroom deployment.
- Never rely on wireless stop as an emergency-stop mechanism. Keep a physical way to cut motor power.
- Tkinter key auto-repeat and focus behavior may differ across macOS versions; test with student Macs.
- If Thonny resets the XRP, rerun `example_drive.py` and reconnect.
- This is source code, **not yet a packaged double-click app**. Packaging and signing are later steps.
