"""Exercise the robot state machine, real CSV format and independent analysis."""
import importlib.util
import runpy
from pathlib import Path
import time
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from analysis import characterize as fit
from analysis.make_synthetic import TRUTH
from laptop.xrp_telemetry import NamedCsvRecorder, TelemetryReceiver, parse_named_sample

ROOT = Path(__file__).resolve().parents[1]
TelemetryTransmitter = runpy.run_path(str(ROOT / "robot/wellington_xrp/telemetry.py"))["TelemetryTransmitter"]
DATA = ROOT / "analysis" / "synthetic"
spec = importlib.util.spec_from_file_location("motor", ROOT / "examples" / "09_motor_characterization.py")
motor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(motor)


class RobotTests(unittest.TestCase):
    def setUp(self):
        # Start near rollover, with a period longer than two full trials.
        self.ms = 0
        clock = patch.object(time, "ticks_diff", lambda a, b: (a-b+8192) % 16384-8192, create=True)
        clock.start()
        self.addCleanup(clock.stop)
        self.drive = Mock(wheel_track=15.5)
        self.left = self.right = 0
        self.drive.get_left_encoder_position.side_effect = lambda: self.left
        self.drive.get_right_encoder_position.side_effect = lambda: self.right
        self.drive.left_motor.get_position_counts.side_effect = lambda: round(32*self.left)
        self.drive.right_motor.get_position_counts.side_effect = lambda: round(32*self.right)
        self.p = {name: initial for name, initial, *_ in motor.SETTINGS}
        self.trial = motor.Trial(self.drive, lambda: 5.9)

    def step(self, ms, keys=("g", "enter"), link=True):
        self.ms = ms
        self.trial.step((16000 + ms) % 16384, link, keys, self.p)
        self.trial.index = len(self.trial.rows)  # Simulate successful delivery.

    def power(self):
        self.step(-10, ())
        for tick in range(0, 1001, 50):
            self.step(tick)
        self.assertEqual(self.trial.phase, motor.POWERED)

    def test_limits(self):
        self.assertTrue(motor.valid(self.p))
        for key, value in (("power_ms", 2201), ("post_ms", 0), ("sample_ms", 2),
                           ("limit_cm", 105), ("left_set", -.2), ("right_set", .5),
                           ("left_set", float("nan")), ("tail_ms", 300.2)):
            self.assertFalse(motor.valid(dict(self.p, **{key: value})))
        self.p.update(left_set=0, right_set=0)
        self.step(-5, ())
        self.step(0)
        self.assertEqual(self.trial.number, 0)

    def test_irregular_reverse_rates(self):
        v, a = motor.rates(-.4, .04, 0, 0)
        self.assertEqual((v, a), (-10, 0))
        v, a = motor.rates(-1.2, .06, v, .04)
        self.assertAlmostEqual(v, -20)
        self.assertAlmostEqual(a, -200)

    def test_rollover_snapshot_coast_and_repeat(self):
        self.power()
        self.p["power_ms"] = 2000
        self.p["left_set"] = .25
        for t in range(1050, 1801, 50):
            self.left += 1
            self.right += .9
            self.step(t)
        self.assertEqual(self.trial.phase, motor.STOPPING)
        self.drive.set_effort.assert_called_with(0, 0)
        for t in range(1850, 2701, 50):
            self.left += .1
            self.right += .1
            self.step(t)
        self.assertEqual(self.trial.phase, motor.COMPLETE)
        self.assertIn("20.00/18.00/19.00", self.trial.messages[-1])
        self.assertIn("Powered 15.20 cm, coast 1.80 cm", self.trial.messages[-1])
        for i, row in enumerate(self.trial.rows):
            self.assertEqual(row["left_set"], .2)
            self.assertEqual(row["left_effort"], .2 if row["trial_phase"] == 2 else 0)
            self.assertEqual(row["sample_index"], i)
            packet = TelemetryTransmitter._encode_sample(i, row)
            self.assertLessEqual(len(packet), 1024)
            self.assertIsNotNone(parse_named_sample(packet.decode()))
        self.step(2750)
        self.assertEqual(self.trial.number, 1)
        self.step(2800, ())
        self.step(2850)
        self.assertEqual(self.trial.number, 2)
        self.assertEqual(self.trial.rows[0]["left_distance_cm"], 0)

    def test_reverse_and_wheel_distance(self):
        self.p.update(left_set=-.2, right_set=-.2)
        self.power()
        self.drive.set_effort.assert_called_with(-.2, -.2)
        self.left = -45
        self.step(1050)
        self.assertEqual(self.trial.phase, motor.ABORTED)
        self.drive.set_effort.assert_called_with(0, 0)

    def test_stop_conditions(self):
        for keys, connected, delay in [(("g", "space"), True, 1), ((), True, 1),
                                       (("g",), False, 1), (("g",), True, 101)]:
            self.trial = motor.Trial(self.drive)
            self.power()
            self.step(1000+delay, keys, connected)
            self.assertEqual(self.trial.phase, motor.ABORTED)
            self.drive.set_effort.assert_called_with(0, 0)
            self.step(1150)
            self.assertEqual(self.trial.number, 1)

    def test_hard_timeout(self):
        self.power()
        with patch.object(motor, "MAX_MS", 1050):
            self.step(1050)
        self.assertEqual(self.trial.phase, motor.ABORTED)
        self.drive.set_effort.assert_called_with(0, 0)

    def test_moving_baseline(self):
        self.step(-10, ())
        self.step(0)
        self.right = .6
        self.step(10)
        self.assertEqual(self.trial.phase, motor.ABORTED)

    def test_slow_radio_to_real_recorder(self):
        receiver = TelemetryReceiver()
        recorder = NamedCsvRecorder(fit.REQUIRED[1:] + ("battery_voltage",))
        keyboard = Mock()
        messages = []

        def notify(owner, handle, frame):
            message = receiver.receive(frame)
            if message:
                sample = parse_named_sample(message)
                if sample:
                    recorder.record(time.monotonic(), *sample)
                else:
                    messages.append(message)

        def tick(delay):
            self.ms += 2  # At most one 16-byte fragment per 2 ms.
            if self.ms > 7000:
                raise StopIteration()

        def update(allow_changes):
            tx.update_clock()
            tx.flush(1)
            self.left = self.right = min(16, max(0, (self.ms - 1500)*.02))

        def data(name, value, **kwargs):
            tx.send_data(name, value)
            return value

        with TemporaryDirectory() as folder, patch.object(time, "ticks_ms", lambda: self.ms, create=True), \
                patch.object(time, "sleep_ms", tick, create=True):
            path = Path(folder) / "run.csv"
            recorder.start(path)
            tx = TelemetryTransmitter(notify, 1, lambda: True)
            keyboard.update = update
            keyboard.data = data
            keyboard.send_data = tx.send_data
            keyboard.send_telemetry = tx.send_telemetry
            keyboard.set_telemetry_interval = tx.set_telemetry_interval
            keyboard.is_connected.return_value = True
            keyboard.just_pressed.side_effect = lambda key: self.ms == 500
            keyboard.get_pressed_keys.side_effect = lambda: {"g", "enter"} if self.ms >= 500 else set()
            try:
                with self.assertRaises(StopIteration):
                    motor.run(self.drive, keyboard, lambda: 6.)
            finally:
                recorder.close()
            rows, = fit.read_trials(path, volts=True)
            self.assertEqual(fit.problem(rows), "")
            self.assertEqual(len(rows), 55)
            self.assertEqual(rows[-1]["trial_time_s"], 2.7)
            self.assertTrue(any("End mean" in m for m in messages))

    def test_exception_during_power(self):
        keyboard = Mock()
        keyboard.is_connected.return_value = True
        keyboard.data.side_effect = lambda name, value, **kw: value
        keyboard.get_pressed_keys.side_effect = lambda: {"g", "enter"} if self.ms else set()

        def advance(delay):
            self.ms += 50
            if self.ms > 1100:
                raise RuntimeError("simulated interrupt")

        with patch.object(time, "ticks_ms", lambda: self.ms, create=True), \
                patch.object(time, "sleep_ms", advance, create=True):
            with self.assertRaisesRegex(RuntimeError, "simulated interrupt"):
                motor.run(self.drive, keyboard)
        self.drive.set_effort.assert_any_call(.2, .2)
        self.drive.set_effort.assert_called_with(0, 0)


class AnalysisTests(unittest.TestCase):
    def data(self, side, name="training", volts=False):
        rows = fit.read_trials(DATA / (name + ".csv"), volts)
        return [fit.points(group, side, volts, str(i)) for i, group in enumerate(rows)]

    def test_fit_signed_wheels_and_voltage(self):
        for side in TRUTH:
            for volts in (True, False):
                train = self.data(side, volts=volts)
                model, steady, dynamic, notes = fit.fit(train)
                self.assertEqual(len(steady), 8)
                self.assertTrue(any(a < 0 for a, r in dynamic))
                for estimated, expected in zip(model, TRUTH[side]):
                    expected *= 6 if volts else 1
                    self.assertAlmostEqual(estimated, expected, delta=expected*.015)
                validation = self.data(side, "validation", volts)
                fit.evaluate(model, validation)
                for trial in validation:
                    self.assertTrue(any(p["prediction_error"] is not None for p in trial))
                    for p in trial:
                        if p["prediction_error"] is not None:
                            self.assertEqual(p["phase"], 2)
                            self.assertLess(abs(p["prediction_error"]), .02)

    def test_missing_aborted_and_incomplete(self):
        rows = fit.read_trials(DATA / "training.csv")[0]
        for bad in (rows[:-1], rows[:25]+rows[26:], rows[:-1]+[dict(rows[-1], trial_phase=5)]):
            points = fit.points(bad, "left", False, "bad")
            self.assertFalse(any(p["flag"] == "powered" for p in points))
            self.assertIsNone(fit.mark_plateau(points))

    def test_exclusions_and_insufficient_data(self):
        rows = fit.read_trials(DATA / "training.csv")[0]
        for speed, flag in [(0, "stationary"), (1, "low speed"), (-15, "wrong direction")]:
            data = [dict(r, left_distance_cm=speed*r["trial_time_s"]) for r in rows]
            points = fit.points(data, "left", False, "test")
            self.assertEqual(points[24]["flag"], flag)
        model, _, _, notes = fit.fit(self.data("left")[:2])
        self.assertIsNone(model)
        self.assertIn("WARNING", notes[-1])

    def test_ramp_not_steady(self):
        rows = fit.read_trials(DATA / "training.csv")[0]
        data = [dict(r, left_distance_cm=20*r["trial_time_s"]**2) for r in rows]
        self.assertIsNone(fit.mark_plateau(fit.points(data, "left", False, "ramp")))
