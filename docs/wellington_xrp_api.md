# Wellington XRP robot programming API

`wellington_xrp` is the MicroPython library that links an XRP to the laptop driver station. A robot program can read keyboard input, send text and numerical measurements, and let the laptop edit a set of numeric parameters chosen by the experiment designer.

## Install and import

Follow [Install the library with Thonny](../README.md#install-the-library-with-thonny) to upload the package or move an existing copy from `/` into `/lib`. Verify that `/lib/wellington_xrp/__init__.py` imports successfully. Run only one robot program that uses Bluetooth at a time.

```python
from wellington_xrp import WirelessKeyboard
```

Older programs can still import `WirelessKeyboard` from `wireless_keyboard` through the compatibility module in `/lib`. If you have an older `/wireless_keyboard.py` at the robot filesystem root, rename it so MicroPython can load the compatibility module in `/lib`.

## `WirelessKeyboard`

```python
keyboard = WirelessKeyboard(
    name='Wellington-XRP-01',
    timeout_ms=500,
    activity_led=True,
)
```

| Argument | What it does |
|---|---|
| `name` | The advertised Bluetooth name, up to 26 UTF-8 bytes. Keep the `Wellington-XRP-` prefix so the driver station's scan finds it. Give each classroom robot a unique name. |
| `timeout_ms` | How long the XRP continues accepting the last key state after its last valid keyboard packet. The default is 500 ms. |
| `activity_led` | Shows recent keyboard traffic on the board's RGB LED. Set it to `False` if your program controls that LED. |

### Read keyboard input

| Method or attribute | Behavior |
|---|---|
| `update(allow_changes=True)` | Call once each loop, before reading keys. Pass `False` to reject edits to tunable readings during a trial. Processes the latest keyboard packet, updates key transitions and the activity LED, and attempts to send one queued telemetry fragment. |
| `is_connected()` | Returns `True` while a laptop is connected and valid keyboard packets are still arriving within the timeout. An empty key-state packet counts as valid traffic. |
| `is_pressed(key)` | Returns `True` for a key that is currently held while commands are fresh. |
| `just_pressed(key)` | Returns `True` when the key became pressed on the most recent `update()`. Calling it twice in one loop returns the same result. |
| `just_released(key)` | Returns `True` when the key became released on the most recent `update()`. |
| `get_pressed_keys()` | Returns a copy of the current key set, or an empty set if commands have timed out. It can contain multiple keys. |
| `messages_received` | Read-only by convention. Counts valid keyboard packets processed since this object was created. Useful for communication diagnostics. |

Use names such as `'w'`, `'space'`, `'enter'`, and `'esc'`. The query methods accept upper- or lowercase spellings. Use `is_pressed('w')` for hold-to-drive behavior and `just_pressed('enter')` for a one-time action. Brief taps can fall between updates. For a powered experiment, check `is_connected()` and Space each loop and explicitly set motor effort to zero on a stop, timeout, or exception.

## Numerical telemetry

**The default interval is 100 ms (up to 10 batches per second).** No setup call is required. Call `keyboard.update()` every loop, then report your readings with `keyboard.data()`. For example, after calculating your drive commands, use these two lines in the same loop iteration.

```python
keyboard.data("forward", forward)
keyboard.data("turn", turn)
```

The XRP groups both readings into one sample. If your loop runs every 20 ms, it can report several values for each name before the next batch. Only the latest value for each name is kept. A name you stop reporting disappears from subsequent batches.

### Change the interval

Optionally call `keyboard.set_telemetry_interval(interval_ms)` once after creating the keyboard. The argument must be a nonnegative integer in milliseconds.

```python
keyboard = WirelessKeyboard(name="Wellington-XRP-Demo")
keyboard.set_telemetry_interval(200)  # Up to five numerical batches per second.
```

Use `100` to restore the default or `0` to queue each call separately. Zero disables batching and can fill the queue quickly. The interval applies to both `data()` and `send_data()`. It does not change keyboard polling, the communication timeout, or the rate of console messages. Keep calling `update()` frequently so the library can transmit queued fragments. Actual delivery can be slower than the selected rate.

### Choose a telemetry method

| Method | Purpose | Returns |
|---|---|---|
| `data(name, value)` | Report one read-only number. | The supplied number. |
| `data(name, value, tunable=True, minimum=..., maximum=..., decimals=3)` | Report a setting the driver can edit within inclusive bounds. | The latest accepted value, initially the supplied default. |
| `send_data(name, value)` or `send_data(mapping)` | Report one reading or a dictionary of readings together. | Whether the library accepted the data for delivery. |
| `send_telemetry(message)` | Queue a text string for the console, such as `keyboard.send_telemetry("Trial started")`. | Whether the library queued the message. |

### Timing and limits

The first batch is eligible on the next `update()`. Later batches wait for the interval and an available queue slot. The shared timestamp records the most recent accepted reading in the batch. Use one dictionary when readings must come from the same iteration. Short-lived changes between batches can be missed.

A batch accepts 1–32 fields and up to 1,024 encoded bytes. Names must be 1–48 UTF-8 bytes. Values can be finite floats or integers from `-(2**53 - 1)` through `2**53 - 1`. Use `int(flag)` for Boolean values. Reserve `tune_*` names for tuning messages, which bypass batching along with console text.

For `send_data()`, `True` means accepted for best-effort delivery. While the four-message queue is full, one pending batch continues to collect updates. A stale connection or an oversized combined batch returns `False`. Invalid names and numbers raise `ValueError`. Disconnecting or timing out clears pending data. Each `update()` sends at most one 16-byte fragment, so large samples can arrive more slowly than the configured interval.

The laptop can display a named sample in the channel table, plot it against robot time, or record it to CSV. Robot timestamps are elapsed milliseconds since `WirelessKeyboard` was initialized and continue through tick-counter rollover.

## Read-only and tunable data with one method

Call `keyboard.data()` once per field in your loop. Both kinds appear in the numerical display and can be graphed or saved. Fields declared with `tunable=True` show **Edit** beside the reading. Click it, enter a value, then press **Enter** or click **Apply**. Press **Esc** to cancel.

```python
import time
from wellington_xrp import WirelessKeyboard

keyboard = WirelessKeyboard(name="Wellington-XRP-Demo")
count = 0
while True:
    keyboard.update()
    scale = keyboard.data("scale", 1.0, tunable=True, minimum=0.1, maximum=2.0, decimals=2)
    keyboard.data("count", count)
    keyboard.data("scaled_count", count * scale)
    count += 1
    time.sleep_ms(20)
```

For a reading, the method returns the supplied number. For a setting, it registers the default once and returns the current accepted value even when disconnected. Assign that result to the variable your program uses. Restarting the program restores the default. Keep each name, its tunability, bounds and precision consistent. Use `keyboard.update(allow_changes=False)` during a trial to reject edits.

The same batching and size limits apply. Use `send_data()` when you need the acceptance flag. Avoid mixing tunable `data()` calls with the deprecated `TunableParameters` class because they use the same numbered tuning slots. Each checked **Save** box adds one CSV column, including for tunable values.

## `TunableParameters` (deprecated)

> **Deprecated.** Existing programs can still use this class. We plan to remove it from the public API in a future release. No removal date has been set. Use `keyboard.data()` for new programs.

### Migrate an existing program

Remove the `TunableParameters` import, the `tuning` object and its `add()` calls. Replace `tuning.update(keyboard)` and the two parameter lookups with the following code inside your loop. Keep just one `keyboard.update()` call per iteration.

```python
keyboard.update()
target_cm = keyboard.data('Target cm', 100, tunable=True,
                          minimum=50, maximum=150, decimals=1)
distance_kp = keyboard.data('Distance Kp', 0.40, tunable=True,
                            minimum=0.0, maximum=1.0, decimals=4)
```

Use `target_cm` and `distance_kp` in your calculations. If your program locks edits during a trial, pass the same condition to `keyboard.update(allow_changes=not trial_active)`. Migrate all tunable settings together.

### Legacy reference for existing programs

```python
from wellington_xrp import TunableParameters

tuning = TunableParameters()
tuning.add('Target cm', 100, 50, 150, decimals=1)
tuning.add('Distance Kp', 0.40, 0.0, 1.0, decimals=4)
```

| Method or expression | Behavior |
|---|---|
| `TunableParameters()` | Creates an empty registry. Use one registry per robot program. |
| `add(name, initial, minimum, maximum, decimals=3)` | Call during setup. Registers a numeric value with inclusive bounds and the chosen precision. The name is what the driver station displays. |
| `update(keyboard, allow_changes=True)` | Call once each loop after `keyboard.update()`, before sending normal numerical telemetry. Advertises parameters, handles edit requests, and queues acknowledgments. With `allow_changes=False`, the robot still advertises the parameters but rejects edits. |
| `tuning[name]` | Reads the latest accepted value using the exact registered name. An unknown name raises `KeyError`. |

Register up to 16 parameters with unique names of 1–30 UTF-8 bytes. Choose `decimals` from `0` to `5`. The library stores values as integers scaled by `10 ** decimals`, so the scaled minimum and maximum must fit between `-524288` and `524287`. For example, a target of 100 cm fits at one decimal place. Higher precision reduces the supported numerical range.

Registering a value does not update a variable or controller setting on its own. Read `tuning[name]` where your program needs it. For a PID experiment, read and apply the accepted gains before starting each trial, and pass `allow_changes=not trial_active` to reject changes while the motors are running.

Click **Edit** on the parameter row, enter a value, and click **Apply**. Wait for the XRP's confirmation. Edits stay in memory until the robot program restarts. Check **Save** beside each setting you want recorded. If a sample omits a selected setting, the recorder uses its last confirmed value.

## Complete example you can run without motors

This program counts Enter presses, resets the count with R, and reports a simulated distance. The laptop can tune the distance added per step while the program runs.

```python
import time

from wellington_xrp import WirelessKeyboard

keyboard = WirelessKeyboard(name='Wellington-XRP-Example', timeout_ms=250)
# Optional. Remove this line to use the default 100 ms interval.
keyboard.set_telemetry_interval(400)
steps = 0

while True:
    keyboard.update()
    if keyboard.just_pressed('enter'):
        steps += 1
    if keyboard.just_pressed('r'):
        steps = 0
        keyboard.send_telemetry('Step count reset')

    # Use the returned setting so an accepted edit changes the calculation.
    step_cm = keyboard.data('Centimeters per step', 2.5, tunable=True,
                            minimum=0.0, maximum=20.0, decimals=1)
    keyboard.data('steps', steps)
    keyboard.data('distance_cm', round(steps * step_cm, 1))

    time.sleep_ms(20)
```

Run this file in Thonny. On the laptop, run `python driver_station.py` from the repository root, scan for **Wellington-XRP-Example**, and connect. Select `distance_cm` in the channel table, press Enter a few times with the driver station in focus, then change **Centimeters per step** and observe the updated distance. This example recalculates the simulated distance from the total step count and the current step size.

`TelemetryTransmitter` in `wellington_xrp.telemetry` is an internal implementation class. Robot programs use the telemetry methods on `WirelessKeyboard`.
