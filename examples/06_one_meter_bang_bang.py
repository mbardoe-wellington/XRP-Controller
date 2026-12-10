"""Uses fixed effort in the direction of the target. Upload one_meter.py alongside this file."""
from one_meter import run_experiment

# Start by rolling the robot by hand. Enable motion after calibration.
CALIBRATION_ONLY = True

if __name__ == '__main__':
    run_experiment(
        mode='bang_bang', calibration_only=CALIBRATION_ONLY,
        distance_kp=0.04, distance_kd=0, max_effort=0.35,
    )

