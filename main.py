
"""XRP wireless drive and servo control with LED diagnostics."""

import time
from XRPLib.board import Board
from XRPLib.differential_drive import DifferentialDrive
from XRPLib.servo import Servo
from wireless_keyboard import WirelessKeyboard

# Hardware
keyboard = WirelessKeyboard(
    name='Wellington-XRP-01',
    timeout_ms=300,
    activity_led=False  # This loop owns the RGB diagnostic LED.
)

board = Board.get_default_board()
drive = DifferentialDrive.get_default_differential_drive()
servo1 = Servo.get_default_servo(index=1)

# Driving settings
DRIVE_SPEED = 0.8
TURN_SPEED = 0.7

# Servo settings
servo_angle = 40
SERVO_MIN = 40
SERVO_MAX = 80
SERVO_STEP = 3

# Bluetooth message diagnostic
last_message_count = keyboard.messages_received
last_message_time = time.ticks_ms()
MESSAGE_TIMEOUT = 250

HEARTBEAT_INTERVAL = 1000
SERVO_REPORT_INTERVAL = 200
last_heartbeat = None
last_servo_report = None
reported_angle = None

last_color = None

drive.set_effort(0, 0)
servo1.set_angle(servo_angle)


def set_led(color):
    global last_color

    if color != last_color:
        board.set_rgb_led(*color)
        last_color = color


try:
    while True:
        # Read incoming keyboard messages
        keyboard.update()

        now = time.ticks_ms()

        # Track arrival of new messages
        if keyboard.messages_received != last_message_count:
            last_message_count = keyboard.messages_received
            last_message_time = now

        recent_message = (
            time.ticks_diff(now, last_message_time)
            < MESSAGE_TIMEOUT
        )

        connected = (
            keyboard.is_connected()
            and recent_message
        )

        keys = (
            keyboard.get_pressed_keys()
            if connected else set()
        )

        # -----------------------
        # Drive controls
        # -----------------------
        forward = 0
        turn = 0

        if 'w' in keys and 's' not in keys:
            forward = DRIVE_SPEED
        elif 's' in keys and 'w' not in keys:
            forward = -DRIVE_SPEED

        if 'a' in keys and 'd' not in keys:
            turn = TURN_SPEED
        elif 'd' in keys and 'a' not in keys:
            turn = -TURN_SPEED

        if 'space' in keys:
            forward = 0
            turn = 0

        drive.arcade(forward, turn)

        # -----------------------
        # Servo controls
        # -----------------------
        old_angle = servo_angle

        if 'q' in keys and 'e' not in keys:
            servo_angle += SERVO_STEP

        elif 'e' in keys and 'q' not in keys:
            servo_angle -= SERVO_STEP

        servo_angle = max(
            SERVO_MIN,
            min(SERVO_MAX, servo_angle)
        )

        if servo_angle != old_angle:
            servo1.set_angle(servo_angle)

        # -----------------------
        # LED diagnostics
        # -----------------------
        if not connected:
            color = (0, 0, 0)       # Off

        elif 'w' in keys:
            color = (0, 0, 50)      # Blue

        elif 's' in keys:
            color = (50, 0, 0)      # Red

        elif 'a' in keys:
            color = (40, 30, 0)     # Yellow

        elif 'd' in keys:
            color = (35, 0, 35)     # Purple

        elif 'q' in keys or 'e' in keys:
            color = (0, 30, 30)     # Cyan

        else:
            color = (0, 30, 0)      # Green

        set_led(color)

        # A fresh command stream gets a heartbeat and the current setpoint.
        # Coalesce servo updates while a key is held and report the final angle.
        if not connected:
            last_heartbeat = None
            last_servo_report = None
            reported_angle = None
        elif (last_heartbeat is None
              or time.ticks_diff(now, last_heartbeat) >= HEARTBEAT_INTERVAL):
            if keyboard.send_telemetry('Heartbeat | Servo 1: {} deg'.format(servo_angle)):
                last_heartbeat = now
                last_servo_report = now
                reported_angle = servo_angle
        elif (servo_angle != reported_angle
              and time.ticks_diff(now, last_servo_report) >= SERVO_REPORT_INTERVAL):
            if keyboard.send_telemetry('Servo 1: {} deg'.format(servo_angle)):
                last_servo_report = now
                reported_angle = servo_angle

        time.sleep_ms(20)

finally:
    drive.set_effort(0, 0)
    board.set_rgb_led(0, 0, 0)
