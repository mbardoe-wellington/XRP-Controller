"""Hold WASD to drive. Release the keys or press Space to stop."""
import time

from XRPLib.differential_drive import DifferentialDrive
from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-Drive'
FORWARD_EFFORT = 0.25
TURN_EFFORT = 0.18
MAX_EFFORT = 0.35
LOOP_MS = 20


def main():
    drive = DifferentialDrive.get_default_differential_drive()
    drive.set_effort(0, 0)
    try:
        keyboard = WirelessKeyboard(name=ROBOT_NAME, timeout_ms=250)
        armed = False
        while True:
            keyboard.update()
            if not keyboard.is_connected():
                armed = False
            keys = keyboard.get_pressed_keys()
            drive_keys = keys.intersection(('w', 'a', 's', 'd'))
            # Wait for released drive keys after connecting or pressing Space.
            if 'space' in keys:
                armed = False
            elif not drive_keys and keyboard.is_connected():
                armed = True

            left = right = 0
            if armed and 'space' not in keys:
                # Opposite keys cancel. Mixing forward and turn drives an arc.
                forward = FORWARD_EFFORT * (int('w' in keys) - int('s' in keys))
                turn = TURN_EFFORT * (int('a' in keys) - int('d' in keys))
                left = max(-MAX_EFFORT, min(MAX_EFFORT, forward - turn))
                right = max(-MAX_EFFORT, min(MAX_EFFORT, forward + turn))
            drive.set_effort(left, right)
            time.sleep_ms(LOOP_MS)
    finally:
        drive.set_effort(0, 0)


if __name__ == '__main__':
    main()

