"""Push the XRP by hand. Tap R to zero the encoder distances."""
import time

from XRPLib.differential_drive import DifferentialDrive
from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-Encoders'


def main():
    drive = DifferentialDrive.get_default_differential_drive()
    drive.set_effort(0, 0)
    try:
        drive.set_zero_effort_behavior(False)
        keyboard = WirelessKeyboard(name=ROBOT_NAME)
        left_zero = drive.get_left_encoder_position()
        right_zero = drive.get_right_encoder_position()
        last_sample = None
        while True:
            keyboard.update()
            if keyboard.is_connected():
                # XRPLib already converts the encoder position to centimeters.
                left = drive.get_left_encoder_position()
                right = drive.get_right_encoder_position()
                if keyboard.just_pressed('r'):
                    left_zero, right_zero = left, right
                    keyboard.send_telemetry('Encoder distances zeroed.')
                now = time.ticks_ms()
                if last_sample is None or time.ticks_diff(now, last_sample) >= 250:
                    last_sample = now
                    keyboard.send_data({
                        'left_cm': round(left - left_zero, 2),
                        'right_cm': round(right - right_zero, 2),
                        'distance_cm': round(((left - left_zero) + (right - right_zero)) / 2, 2),
                    })
            else:
                last_sample = None
            time.sleep_ms(20)
    finally:
        drive.set_effort(0, 0)


if __name__ == '__main__':
    main()

