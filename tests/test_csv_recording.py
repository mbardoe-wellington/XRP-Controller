import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from laptop.xrp_telemetry import NamedCsvRecorder


class NamedCsvRecorderTests(unittest.TestCase):
    def test_tuning_change_appears_only_in_later_rows(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "trial.csv"
            recorder = NamedCsvRecorder(
                channels=("distance_cm",),
                parameters=("Distance Kp",),
            )

            # Give the recorder a predictable laptop start time.
            with patch("laptop.xrp_telemetry.time.monotonic", return_value=10.0):
                recorder.start(path)


            try:
                recorder.record(
                    10.1, 100,
                    {"distance_cm": 23.5, "motor_effort": 0.2},
                    {"Distance Kp": "0.4000"},
                )
                recorder.record(
                    10.2, 200,
                    {"motor_effort": 0.1},
                    {"Distance Kp": "0.3200"},
                )
            finally:
                recorder.close()

            with path.open(encoding="utf-8", newline="") as file:
                rows = list(csv.reader(file))

            self.assertEqual(rows, [
                ["robot_time_ms", "distance_cm", "Parameter: Distance Kp"],
                ["100", "23.5", "0.4000"],
                ["200", "", "0.3200"],
            ])