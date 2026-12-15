"""Adds a derivative term that responds to changing error. Upload one_meter.py alongside this file."""
from one_meter import run_experiment

# Start by rolling the robot by hand. Enable motion after calibration.
CALIBRATION_ONLY = True

# Edit straight_kp, distance_kp and distance_kd in the driver station between trials.
if __name__ == '__main__':
    run_experiment(
        mode='pd', calibration_only=CALIBRATION_ONLY,
        distance_kp=0.04, distance_kd=0.005, max_effort=0.35,
    )

