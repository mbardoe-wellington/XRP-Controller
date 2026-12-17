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
                channels=("distance_cm", "Distance Kp"),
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
                ["robot_time_ms", "distance_cm", "Distance Kp"],
                ["100", "23.5", "0.4000"],
                ["200", "", "0.3200"],
            ])

    def test_tunable_only_once_and_sample_wins_over_cached_setting(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scale.csv"
            recorder = NamedCsvRecorder(("scale",))
            with patch("laptop.xrp_telemetry.time.monotonic", return_value=0):
                recorder.start(path)
            try:
                recorder.record(1, 100, {"scale": 0, "sin": 1}, {"scale": "1.00", "gain": "2"})
                recorder.record(2, 200, {"sin": 0}, {"scale": "0.25", "gain": "3"})
            finally:
                recorder.close()
            with path.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(list(csv.reader(stream)), [
                    ["robot_time_ms", "scale"], ["100", "0"], ["200", "0.25"]])

    def test_recording_filters_old_samples_and_resets_on_next_file(self):
        with TemporaryDirectory() as folder:
            first = Path(folder) / 'first.csv'
            second = Path(folder) / 'second.csv'
            recorder = NamedCsvRecorder(('distance_cm',))

            self.assertFalse(recorder.active)
            self.assertFalse(recorder.record(10, 0, {'distance_cm': 1}))
            with patch('laptop.xrp_telemetry.time.monotonic', return_value=10.0):
                recorder.start(first)
            try:
                self.assertFalse(recorder.record(9.9, 1, {'distance_cm': 2}))
                self.assertTrue(recorder.record(10.0, 2, {'distance_cm': 3}))
                self.assertEqual(recorder.sample_count, 1)
            finally:
                recorder.close()
            self.assertFalse(recorder.record(11, 3, {'distance_cm': 4}))
            recorder.close()  # A second stop should be harmless.

            with patch('laptop.xrp_telemetry.time.monotonic', return_value=20.0):
                recorder.start(second)
            try:
                self.assertEqual(recorder.sample_count, 0)
                self.assertTrue(recorder.record(20.1, 5, {'distance_cm': 6}))
            finally:
                recorder.close()
            with first.open(encoding='utf-8', newline='') as stream:
                self.assertEqual(list(csv.reader(stream)), [['robot_time_ms', 'distance_cm'], ['2', '3']])
            with second.open(encoding='utf-8', newline='') as stream:
                self.assertEqual(list(csv.reader(stream)), [['robot_time_ms', 'distance_cm'], ['5', '6']])

    def test_csv_quotes_channel_names_and_excludes_unselected_parameters(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'quoted.csv'
            name = 'radius, measured "now"'
            recorder = NamedCsvRecorder((name,))
            with patch('laptop.xrp_telemetry.time.monotonic', return_value=0):
                recorder.start(path)
            try:
                recorder.record(1, 2, {name: 0, 'other': 99}, {'Kp': '0.40'})
            finally:
                recorder.close()
            with path.open(encoding='utf-8', newline='') as stream:
                self.assertEqual(list(csv.reader(stream)), [['robot_time_ms', name], ['2', '0']])

