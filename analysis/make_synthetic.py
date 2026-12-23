"""Generate example CSVs from a known first-order motor model, independently of the fitter."""
import csv
import math
from pathlib import Path

# kS, kV, kA in normalized effort, cm and seconds
TRUTH = {"left": (.06, .008, .0012), "right": (.08, .009, .0018)}


def generate(path, efforts):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = None
        for number, effort in enumerate(efforts, 1):
            for i in range(61):
                t = i * .05
                phase = 1 if i < 20 else 2 if i < 48 else 3 if i < 60 else 4
                row = dict(robot_time_ms=number*5000 + i*50, sample_index=i, trial_number=number,
                           trial_time_s=round(t, 3), trial_phase=phase, battery_voltage=6.0)
                for side, (ks, kv, ka) in TRUTH.items():
                    # Analytic integral of v(t) = v_final * (1 - exp(-t/tau)).
                    speed = math.copysign(max(0, abs(effort) - ks) / kv, effort)
                    tau = ka / kv
                    powered = min(1.4, max(0, t - 1))
                    ramp = 1 - math.exp(-powered/tau)
                    distance = speed * (powered - tau*ramp)
                    # Coast uses a deliberately different model.
                    coast = max(0, t - 2.4)
                    distance += speed * ramp * .09 * (1 - math.exp(-coast/.09))
                    row[side + "_effort"] = effort if phase == 2 else 0
                    row[side + "_distance_cm"] = round(distance, 6)
                    row[side + "_encoder"] = round(distance * 32)  # illustrative counts only
                if writer is None:
                    writer = csv.DictWriter(stream, list(row), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    folder = Path(__file__).parent / "synthetic"
    folder.mkdir(exist_ok=True)
    generate(folder / "training.csv", [.16, .24, .32, .40, -.16, -.24, -.32, -.40])
    generate(folder / "validation.csv", [.21, -.29, .36, -.18])
