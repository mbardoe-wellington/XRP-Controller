"""Adds a derivative term that responds to changing error."""
import sys

# Thonny can run this file from the Shell without adding its folder.
for folder in ('/examples', '/'):
    if folder not in sys.path:
        sys.path.append(folder)

try:
    from one_meter import run_experiment
except ImportError as error:
    # Keep the original traceback if a dependency inside one_meter failed.
    if str(error).lower() != "no module named 'one_meter'":
        raise
    raise ImportError(
        "Missing one_meter.py. In Thonny, open View > Files and upload "
        "examples/one_meter.py to /examples/ or / on the XRP. "
        "Then run this numbered example again."
    )

# Start in calibration. In the driver station, edit calibration_only to 0
# for powered trials or 1 to return to hand rolling. No restart needed.
CALIBRATION_ONLY = True

# Edit straight_kp, distance_kp and distance_kd in the driver station between trials.
if __name__ == '__main__':
    run_experiment(
        mode='pd', calibration_only=CALIBRATION_ONLY,
        distance_kp=0.04, distance_kd=0.005, max_effort=0.35,
    )

