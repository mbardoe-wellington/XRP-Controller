
"""XRP encoder calibration and supervised one-meter experiment.

Run this file on the XRP with the regular drive program stopped.
CALIBRATION_ONLY keeps motor effort at zero. In drive mode, press
Enter with the laptop driver station in focus. Space stops a running trial.
"""

import time

from XRPLib.differential_drive import DifferentialDrive
from XRPLib.pid import PID
from wellington_xrp import WirelessKeyboard

ROBOT_NAME = 'Wellington-XRP-OneMeter'
CALIBRATION_ONLY = False

TARGET_CM = 100.0
LEFT_DISTANCE_SCALE = 1.0
RIGHT_DISTANCE_SCALE = 1.0

# Starting gains use P control. Tune I and D after checking real runs.
DISTANCE_KP = 0.25
DISTANCE_KI = 0.0
DISTANCE_KD = 0.05
DISTANCE_INTEGRAL_LIMIT = 20.0  # cm-seconds
STRAIGHT_KP = 0.12
DISTANCE_TOLERANCE_CM = 1.0
SETTLE_UPDATES = 15  # About 300 ms inside tolerance at a 20 ms loop.
MIN_DRIVE_EFFORT = 0.13
MAX_EFFORT = 0.6
MAX_STEERING = 0.3
RAMP_MS = 500
RUN_TIMEOUT_MS = 6000
KEYBOARD_TIMEOUT_MS = 250
CONTROL_INTERVAL_MS = 20
SAMPLE_INTERVAL_MS = 400
START_KEY = 'enter'

CALIBRATING = 0
READY = 1
DRIVING = 2
TARGET_REACHED = 3
STOPPED_BY_SPACE = 4
TIMED_OUT = 6
LINK_LOST = 7

STOP_MESSAGES = {
    TARGET_REACHED: 'Settled near one meter. Motor effort is zero.',
    STOPPED_BY_SPACE: 'Stopped by Space.',
    TIMED_OUT: 'Stopped at the trial time limit.',
    LINK_LOST: 'Stopped because keyboard messages timed out.',
}


def drive_efforts(distance_output, steering_output, elapsed_ms):
    """Mix signed distance effort and steering while preserving the effort cap."""
    if distance_output == 0:
        return 0.0, 0.0

    # Apply the low-speed effort floor in either direction, then ramp at launch.
    ramp_limit = MAX_EFFORT * min(1.0, elapsed_ms / RAMP_MS)
    magnitude = min(ramp_limit, max(MIN_DRIVE_EFFORT, abs(distance_output)))
    base = -magnitude if distance_output < 0 else magnitude
    trim_limit = min(MAX_STEERING, magnitude * 0.5)
    trim = max(-trim_limit, min(steering_output, trim_limit))
    left = max(-MAX_EFFORT, min(MAX_EFFORT, base - trim))
    right = max(-MAX_EFFORT, min(MAX_EFFORT, base + trim))
    return left, right


def run_experiment():
    drive = DifferentialDrive.get_default_differential_drive()
    drive.set_effort(0, 0)
    try:
        # Coasting at zero allows hand-rolling and makes overshoot observable.
        drive.set_zero_effort_behavior(False)
        keyboard = WirelessKeyboard(name=ROBOT_NAME, timeout_ms=KEYBOARD_TIMEOUT_MS)
        distance_pid = PID(
            kp=DISTANCE_KP, ki=DISTANCE_KI, kd=DISTANCE_KD,
            max_output=MAX_EFFORT, max_integral=DISTANCE_INTEGRAL_LIMIT,
            tolerance=DISTANCE_TOLERANCE_CM, tolerance_count=SETTLE_UPDATES
        )
        steering_pid = PID(kp=STRAIGHT_KP, max_output=MAX_STEERING)
        left_start = drive.get_left_encoder_position()
        right_start = drive.get_right_encoder_position()
        state = CALIBRATING if CALIBRATION_ONLY else READY
        started_at = None
        last_sample = None
        was_connected = False
        armed = False
        status = None

        while True:
            keyboard.update()
            now = time.ticks_ms()
            connected = keyboard.is_connected()
            keys = keyboard.get_pressed_keys()
            left_position = drive.get_left_encoder_position()
            right_position = drive.get_right_encoder_position()
            left_cm = (left_position - left_start) * LEFT_DISTANCE_SCALE
            right_cm = (right_position - right_start) * RIGHT_DISTANCE_SCALE
            distance_cm = (left_cm + right_cm) / 2

            if connected and not was_connected:
                if state == LINK_LOST:
                    status = STOP_MESSAGES[LINK_LOST] + ' Press Enter when ready.'
                elif CALIBRATION_ONLY:
                    status = 'Calibration: press R to zero, then roll the XRP by hand.'
                else:
                    status = 'Press Enter to drive. Press Space to stop.'
                last_sample = None
            was_connected = connected

            if CALIBRATION_ONLY:
                if connected and keyboard.just_pressed('r'):
                    left_start = left_position
                    right_start = right_position
                    left_cm = right_cm = distance_cm = 0.0
                    last_sample = None
                    status = 'Encoder distances zeroed.'
            elif started_at is not None:
                if not connected:
                    state = LINK_LOST
                elif 'space' in keys:
                    state = STOPPED_BY_SPACE
                elif time.ticks_diff(now, started_at) >= RUN_TIMEOUT_MS:
                    state = TIMED_OUT

            elif not connected or 'space' in keys:
                armed = False
            elif START_KEY not in keys:
                armed = True
            elif armed:
                left_start = left_position
                right_start = right_position
                left_cm = right_cm = distance_cm = 0.0
                distance_pid.clear_history()
                steering_pid.clear_history()
                started_at = now
                state = DRIVING
                armed = False
                last_sample = None
                status = 'One-meter trial started.'

            # Apply stop decisions before encoding telemetry or queuing status.
            distance_error = TARGET_CM - distance_cm
            heading_error = left_cm - right_cm
            left_effort = right_effort = 0.0
            if started_at is not None:
                if state == DRIVING:
                    distance_output = distance_pid.update(distance_error)
                    if distance_pid.is_done():
                        state = TARGET_REACHED
                    elif abs(distance_error) >= DISTANCE_TOLERANCE_CM:
                        left_effort, right_effort = drive_efforts(
                            distance_output, steering_pid.update(heading_error),
                            time.ticks_diff(now, started_at)
                        )
                    # Coast through the tolerance band. If the robot drifts out,
                    # keep the trial active and let the PID correct the new error.

                if state != DRIVING:
                    started_at = None
                    armed = False
                    last_sample = None
                    status = STOP_MESSAGES[state]
            drive.set_effort(left_effort, right_effort)

            if connected:
                if status is not None and keyboard.send_telemetry(status):
                    status = None
                if last_sample is None or time.ticks_diff(now, last_sample) >= SAMPLE_INTERVAL_MS:
                    last_sample = now
                    keyboard.send_data({
                        'target_cm': TARGET_CM,
                        'left_cm': round(left_cm, 2),
                        'right_cm': round(right_cm, 2),
                        'distance_cm': round(distance_cm, 2),
                        'error_cm': round(distance_error, 2),
                        'wheel_error_cm': round(heading_error, 2),
                        'motor_effort': round((left_effort + right_effort) / 2, 3),
                        'left_effort': round(left_effort, 3),
                        'right_effort': round(right_effort, 3),
                        'trial_state': state,
                        'trial_can_start': int(not CALIBRATION_ONLY and armed and started_at is None),
                    })
            time.sleep_ms(CONTROL_INTERVAL_MS)
    finally:
        drive.set_effort(0, 0)


if __name__ == '__main__':
    run_experiment()



