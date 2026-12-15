"""Primary dashboard demo. All readings are simulated. No motors are used."""
import math
import time

from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-Demo'
SAMPLE_INTERVAL_MS = 400


def main():
    keyboard = WirelessKeyboard(name=ROBOT_NAME)
    keyboard.set_telemetry_interval(SAMPLE_INTERVAL_MS)
    count = 0
    elapsed_ms = 0
    previous_tick = time.ticks_ms()
    last_sample = None
    greeted = False
    while True:
        keyboard.update()
        now = time.ticks_ms()
        elapsed_ms += time.ticks_diff(now, previous_tick)
        previous_tick = now

        if not keyboard.is_connected():
            last_sample = None
            greeted = False
        elif last_sample is None or time.ticks_diff(now, last_sample) >= SAMPLE_INTERVAL_MS:
            last_sample = now
            phase = elapsed_ms / 1000
            # Edit this row in the driver station. The return value follows confirmed edits.
            scale = keyboard.data('Signal scale', 1.0, tunable=True,
                                  minimum=0.1, maximum=2.0, decimals=2)
            # Positive bits show that W and A can arrive together (1 + 2 = 3).
            key_mask = int(keyboard.is_pressed('w')) + 2 * int(keyboard.is_pressed('a'))
            # The library groups these read-only values with the scale in one sample.
            keyboard.data('sin', round(scale * math.sin(phase), 3))
            keyboard.data('cos', round(scale * math.cos(phase), 3))
            keyboard.data('count', count)
            keyboard.data('simulated_sensor_cm', round(50 + 25 * math.sin(phase / 2), 2))
            keyboard.data('key_mask', key_mask)
            count += 1
            if not greeted:
                greeted = keyboard.send_telemetry('Dashboard demo: all readings are simulated.')
        time.sleep_ms(20)


if __name__ == '__main__':
    main()

