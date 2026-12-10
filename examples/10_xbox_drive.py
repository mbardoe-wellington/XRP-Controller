"""Drive with the left stick. Center it to stop. B or keyboard Space also stops."""
import time

from XRPLib.differential_drive import DifferentialDrive
from wellington_xrp import WirelessKeyboard

MAX_EFFORT = 0.35
DEAD_ZONE = 12  # Ignore the small drift of a released stick (percent).


def axis_effort(percent):
    magnitude = max(0, abs(percent) - DEAD_ZONE) / (100 - DEAD_ZONE)
    return -magnitude if percent < 0 else magnitude


FACE_BUTTONS = {'xa', 'xb', 'xx', 'xy'}


def read_stick(keys):
    keys = keys - FACE_BUTTONS
    # Drive mode sends one token, jXXYY. Each hex byte is a percentage plus 100.
    if len(keys) != 1:
        return None
    token = next(iter(keys))
    if len(token) != 5 or token[0] != 'j':
        return None
    try:
        x = int(token[1:3], 16) - 100
        y = int(token[3:5], 16) - 100
    except ValueError:
        return None
    if abs(x) <= 100 and abs(y) <= 100:
        return axis_effort(x), axis_effort(y)
    return None


def main():
    drive = DifferentialDrive.get_default_differential_drive()
    drive.set_effort(0, 0)
    try:
        keyboard = WirelessKeyboard(name='Wellington-XRP-XboxDrive', timeout_ms=250)
        stick_armed = keyboard_armed = False
        while True:
            keyboard.update()
            connected = keyboard.is_connected()
            keys = keyboard.get_pressed_keys()
            stick = read_stick(keys)
            forward = steer = 0
            if not connected or 'space' in keys:
                stick_armed = keyboard_armed = False
            elif stick is not None:
                keyboard_armed = False
                if stick == (0, 0):
                    stick_armed = True
                if stick_armed:
                    steer, forward = stick
            else:
                # An empty packet also means the controller was unplugged.
                # Only an actual centered stick packet can arm Xbox drive again.
                stick_armed = False
                if not keys:
                    keyboard_armed = True
                elif keyboard_armed and keys.issubset(('w', 'a', 's', 'd')):
                    forward = int('w' in keys) - int('s' in keys)
                    steer = int('d' in keys) - int('a' in keys)

            # A right turn speeds up the left wheel. Scale both together on diagonals.
            left, right = forward + steer, forward - steer
            scale = MAX_EFFORT / max(1, abs(left), abs(right))
            drive.set_effort(left * scale, right * scale)
            time.sleep_ms(20)
    finally:
        drive.set_effort(0, 0)


if __name__ == '__main__':
    main()
