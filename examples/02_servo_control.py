"""Tap Q/E to step servo 1. Space or link loss releases servo torque."""
import time

from XRPLib.servo import Servo
from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-Servo'
MIN_DEG = 40
MAX_DEG = 80
STEP_DEG = 5


def main():
    keyboard = WirelessKeyboard(name=ROBOT_NAME, timeout_ms=250)
    servo = Servo.get_default_servo(index=1)
    angle = 60
    armed = False
    try:
        while True:
            keyboard.update()
            if not keyboard.is_connected() or keyboard.is_pressed('space'):
                servo.free()
                armed = False
            elif not armed:
                # Require neutral servo keys after a stop or reconnect.
                armed = not (keyboard.is_pressed('q') or keyboard.is_pressed('e'))
            else:
                # Edge detection gives one step per tap instead of one per loop.
                step = int(keyboard.just_pressed('q')) - int(keyboard.just_pressed('e'))
                if step:
                    angle = max(MIN_DEG, min(MAX_DEG, angle + STEP_DEG * step))
                    servo.set_angle(angle)
                    keyboard.send_telemetry('Servo setpoint: {} degrees'.format(angle))
            time.sleep_ms(20)
    finally:
        servo.free()


if __name__ == '__main__':
    main()

