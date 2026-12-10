# Wellington XRP robot programming API

`wellington_xrp` is the MicroPython library that links an XRP to the laptop driver station. A robot program can read keyboard input, send text and numerical measurements, and let the laptop edit a set of numeric parameters chosen by the experiment designer.

## Install and import

Copy the library's `lib` contents into `/lib` on the XRP using Thonny. Keep `main.py` and experiment programs at the robot filesystem root. Run only one robot program that uses Bluetooth at a time.

```python
from wellington_xrp import TunableParameters, WirelessKeyboard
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
| `update()` | Call once each loop, before reading keys. Processes the latest keyboard packet, updates key transitions and the activity LED, and attempts to send one queued telemetry fragment. |
| `is_connected()` | Returns `True` while a laptop is connected and valid keyboard packets are still arriving within the timeout. An empty key-state packet counts as valid traffic. |
| `is_pressed(key)` | Returns `True` for a key that is currently held while commands are fresh. |
| `just_pressed(key)` | Returns `True` when the key became pressed on the most recent `update()`. Calling it twice in one loop returns the same result. |
| `just_released(key)` | Returns `True` when the key became released on the most recent `update()`. |
| `get_pressed_keys()` | Returns a copy of the current key set, or an empty set if commands have timed out. It can contain multiple keys. |
| `messages_received` | Read-only by convention. Counts valid keyboard packets processed since this object was created. Useful for communication diagnostics. |

Use names such as `'w'`, `'space'`, `'enter'`, and `'esc'`. The query methods accept upper- or lowercase spellings. Use `is_pressed('w')` for hold-to-drive behavior and `just_pressed('enter')` for a one-time action. Brief taps can fall between updates. For a powered experiment, check `is_connected()` and Space each loop and explicitly set motor effort to zero on a stop, timeout, or exception.

### Send text and numerical samples

```python
keyboard.send_telemetry('Beginning the trial')

keyboard.send_data('distance_cm', 23.4)

keyboard.send_data({
    'target_cm': 100,
    'distance_cm': 23.4,
    'error_cm': 76.6,
})
```

- `send_telemetry(message)` sends debug text to the laptop console. The message is a string.
- `send_data(name, value)` sends one named measurement. `send_data(mapping)` sends a dictionary of measurements with **one shared robot timestamp**. Use one dictionary for readings taken together.
- A sample supports 1–32 fields. Names must be 1–48 UTF-8 bytes. Values can be finite floats or integers from `-(2**53 - 1)` through `2**53 - 1`. Use `int(flag)` to send a Boolean state as `0` or `1`. Reserve `tune_*` names for the tuning protocol.
- Both methods return `True` when the message is queued, or `False` when the command stream is stale, the queue is full, or the encoded message exceeds 1,024 bytes. The queue holds four messages. Invalid numerical samples raise `ValueError` when the sender reaches validation.
- A queued message can still be dropped in transit. Keep the robot loop quick and publish telemetry less often than you read controls. A 20 ms control loop with a 400 ms sample interval is a reasonable starting point for the example below.

The laptop can display a named sample in the channel table, plot it against robot time, or record it to CSV. Robot timestamps are elapsed milliseconds since `WirelessKeyboard` was initialized and continue through tick-counter rollover.

## `TunableParameters`

```python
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

Use the laptop's **Tunable parameters** dropdown, enter a value, and click **Apply**. Wait for the XRP's confirmation. Edits stay in memory until the robot program restarts. When **Include tunable parameters** is checked in the driver station, CSV rows include the accepted parameter values alongside the selected measurement columns.

## Complete example you can run without motors

This program counts Enter presses, resets the count with R, and reports a simulated distance. The laptop can tune the distance added per step while the program runs.

```python
import time

from wellington_xrp import TunableParameters, WirelessKeyboard

keyboard = WirelessKeyboard(name='Wellington-XRP-Example', timeout_ms=250)
tuning = TunableParameters()
tuning.add('Centimeters per step', 2.5, 0.0, 20.0, decimals=1)

steps = 0
last_sample = time.ticks_add(time.ticks_ms(), -400)

while True:
    keyboard.update()
    tuning.update(keyboard)

    if keyboard.is_connected():
        if keyboard.just_pressed('enter'):
            steps += 1
        if keyboard.just_pressed('r'):
            steps = 0
            keyboard.send_telemetry('Step count reset')

        now = time.ticks_ms()
        if time.ticks_diff(now, last_sample) >= 400:
            last_sample = now
            step_cm = tuning['Centimeters per step']
            keyboard.send_data({
                'steps': steps,
                'distance_cm': round(steps * step_cm, 1),
            })

    time.sleep_ms(20)
```

Run this file in Thonny. On the laptop, run `python driver_station.py` from the repository root, scan for **Wellington-XRP-Example**, and connect. Select `distance_cm` in the channel table, press Enter a few times with the driver station in focus, then change **Centimeters per step** and observe the updated distance. This example recalculates the simulated distance from the total step count and the current step size.

`TelemetryTransmitter` in `wellington_xrp.telemetry` is an internal implementation class. Robot programs use the telemetry methods on `WirelessKeyboard`.
