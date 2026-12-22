
"""Run student examples through scripted sensor and keyboard inputs."""
from pathlib import Path
import runpy
import sys
import time
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


class EndSimulation(Exception):
    pass


def fake_module(name, **attributes):
    result = ModuleType(name)
    vars(result).update(attributes)
    return result


class ExampleTests(unittest.TestCase):
    def simulate(self, filename, script, *, invoke=None, edits=None):
        frames = iter(script)
        tick, connected, keys, left, right = next(frames)
        previous_keys = set()
        samples = []
        batch = {}
        gains = {}
        efforts = []
        angles = []

        def advance(delay):
            nonlocal tick, connected, keys, left, right, previous_keys
            if batch:
                samples.append(batch.copy())
                batch.clear()
            previous_keys = set(keys)
            try:
                tick, connected, keys, left, right = next(frames)
            except StopIteration:
                raise EndSimulation from None

        class Keyboard:
            def __init__(self, **kwargs):
                pass

            def update(self, allow_changes=True):
                if allow_changes and edits and tick in edits:
                    for name, value in edits[tick].items():
                        if name in gains:
                            gains[name] = value

            def is_connected(self):
                return connected

            def is_pressed(self, name):
                return name in self.get_pressed_keys()

            def just_pressed(self, name):
                return self.is_pressed(name) and name not in previous_keys

            def get_pressed_keys(self):
                return set(keys) if connected else set()

            def set_telemetry_interval(self, interval):
                self.interval = interval

            def data(self, name, value, **options):
                if options.get('tunable'):
                    value = gains.setdefault(name, value)
                batch[name] = value
                return value

            def send_data(self, values):
                batch.update(values)
                return True

            def send_telemetry(self, message):
                return True

        class Tuning(dict):
            def add(self, name, value, *args, **kwargs):
                self[name] = value

            def update(self, keyboard):
                pass

        class PID:
            """Small test double for the verified XRPLib PID API."""
            def __init__(self, kp, max_output, kd=0, **kwargs):
                self.kp, self.kd, self.cap = kp, kd, max_output
                self.clear_history()

            def clear_history(self):
                self.previous = None
                self.previous_tick = None

            def update(self, error):
                derivative = 0
                if self.previous_tick is not None and tick != self.previous_tick:
                    derivative = (error - self.previous) / ((tick - self.previous_tick) / 1000)
                self.previous, self.previous_tick = error, tick
                return max(-self.cap, min(self.cap, self.kp * error + self.kd * derivative))

        drive = SimpleNamespace(
            get_left_encoder_position=lambda: left,
            get_right_encoder_position=lambda: right,
            set_zero_effort_behavior=lambda brake: None,
            set_effort=lambda l, r: efforts.append((tick, l, r)),
        )
        servo = SimpleNamespace(set_angle=angles.append, free=lambda: angles.append('free'))
        dependencies = {
            'wellington_xrp': fake_module('wellington_xrp', WirelessKeyboard=Keyboard,
                                          TunableParameters=Tuning),
            'XRPLib.differential_drive': fake_module('XRPLib.differential_drive',
                DifferentialDrive=SimpleNamespace(get_default_differential_drive=lambda: drive)),
            'XRPLib.servo': fake_module('XRPLib.servo',
                Servo=SimpleNamespace(get_default_servo=lambda index: servo)),
            'XRPLib.pid': fake_module('XRPLib.pid', PID=PID),
        }

        with patch.dict(sys.modules, dependencies), \
                patch.object(time, 'ticks_ms', lambda: tick, create=True), \
                patch.object(time, 'ticks_diff', lambda a, b: a - b, create=True), \
                patch.object(time, 'sleep_ms', advance, create=True):
            entry = runpy.run_path(str(EXAMPLES / filename))
            with self.assertRaises(EndSimulation):
                if invoke is None:
                    entry['main']()
                else:
                    invoke(entry)
        return samples, efforts, angles

    def test_numbered_files_and_shared_runner_compile(self):
        expected = (
            '04_keyboard_drive.py', '02_servo_control.py', '03_text_telemetry.py',
            '01_numerical_telemetry.py', '05_encoder_telemetry.py',
            '06_one_meter_bang_bang.py', '07_one_meter_p.py', '08_one_meter_pd.py',
            'one_meter.py',
        )
        for name in expected:
            path = EXAMPLES / name
            with self.subTest(name=name):
                compile(path.read_bytes(), str(path), 'exec')

    def test_keyboard_drive_rearms_only_after_releasing_drive_keys(self):
        _, output, _ = self.simulate('04_keyboard_drive.py', [
            (0, True, 'w', 0, 0), (20, True, '', 0, 0), (40, True, 'w', 0, 0),
            (60, True, ('w', 'space'), 0, 0), (80, True, 'w', 0, 0),
            (100, True, '', 0, 0), (120, True, 'w', 0, 0), (140, False, 'w', 0, 0),
        ])
        self.assertEqual([tick for tick, left, right in output if left or right], [40, 120])
        self.assertEqual(output[-1][1:], (0, 0))

    def test_servo_steps_once_per_tap_and_releases_on_link_loss(self):
        _, efforts, angles = self.simulate('02_servo_control.py', [
            (0, True, '', 0, 0), (20, True, 'q', 0, 0), (40, True, 'q', 0, 0),
            (60, False, '', 0, 0), (80, True, 'q', 0, 0), (100, True, '', 0, 0),
            (120, True, 'e', 0, 0),
        ])
        self.assertEqual(angles, [65, 'free', 60, 'free'])
        self.assertFalse(efforts)

    def test_numerical_dashboard_demo_stays_motor_free(self):
        samples, efforts, _ = self.simulate('01_numerical_telemetry.py', [
            (0, True, '', 0, 0), (20, True, 'wa', 0, 0), (400, True, 'wa', 0, 0),
            (800, False, '', 0, 0), (820, True, '', 0, 0),
        ], edits={400: {'Signal scale': 0.25}})
        self.assertFalse(efforts)
        self.assertEqual([item['count'] for item in samples], [0, 1, 2])
        self.assertEqual([item['key_mask'] for item in samples], [0, 3, 0])
        self.assertEqual(set(samples[0]), {'Signal scale', 'sin', 'cos', 'count', 'simulated_sensor_cm', 'key_mask'})
        self.assertEqual(samples[1]['Signal scale'], 0.25)
        self.assertAlmostEqual(samples[1]['cos'], 0.23, places=3)
        self.assertNotEqual(samples[0]['simulated_sensor_cm'], samples[1]['simulated_sensor_cm'])

    def test_one_meter_modes_share_telemetry_and_stop_during_link_loss(self):
        script = [
            (0, True, ('enter',), 0, 0), (20, True, '', 0, 0),
            (40, True, ('enter',), 0, 0), (560, True, '', 25, 25),
            (1080, True, '', 105, 105), (1100, False, '', 105, 105),
            (1120, True, ('enter',), 105, 105), (1140, True, ('enter',), 105, 105),
        ]
        expected = {'target_cm', 'left_cm', 'right_cm', 'distance_cm', 'error_cm',
                    'wheel_error_cm', 'motor_effort', 'left_effort', 'right_effort',
                    'trial_state', 'trial_can_start'}
        for mode in ('bang_bang', 'p', 'pd'):
            with self.subTest(mode=mode):
                samples, output, _ = self.simulate(
                    'one_meter.py', script, invoke=lambda ns: ns['run_experiment'](
                        mode=mode, calibration_only=False, distance_kp=0.04,
                        distance_kd=0.005, max_effort=0.35,
                    )
                )
                commands = {tick: (left, right) for tick, left, right in output}
                self.assertGreater(commands[560][0], 0)
                self.assertLess(commands[1080][0], 0)
                self.assertTrue(all(commands[tick] == (0, 0) for tick in (0, 1100, 1120, 1140)))
                self.assertTrue(all(abs(left) <= 0.35 and abs(right) <= 0.35
                                    for _, left, right in output))
                gains = {'calibration_only', 'straight_kp'}
                if mode != 'bang_bang':
                    gains.add('distance_kp')
                if mode == 'pd':
                    gains.add('distance_kd')
                self.assertTrue(all(set(item) == expected | gains for item in samples))

    def test_calibration_switch_requires_fresh_enter_and_locks_during_motion(self):
        for mode in ('bang_bang', 'p', 'pd'):
            with self.subTest(mode=mode):
                samples, output, _ = self.simulate('one_meter.py', [
                    (0, True, '', 0, 0), (20, True, ('enter',), 0, 0),
                    (40, True, '', 0, 0), (60, True, ('enter',), 0, 0),
                    (500, True, ('enter',), 0, 0), (520, True, '', 0, 0),
                    (540, True, ('enter',), 0, 0), (1060, True, '', 20, 20),
                    (1080, True, ('space',), 20, 20), (1100, True, '', 20, 20),
                    (1120, True, ('enter',), 20, 20), (1540, True, '', 25, 25),
                    (1560, True, ('r',), 25, 25),
                ], invoke=lambda ns: ns['run_experiment'](mode=mode),
                    edits={40: {'calibration_only': 0}, 1060: {'calibration_only': 1},
                           1100: {'calibration_only': 1}})
                self.assertEqual([t for t, l, r in output if l or r], [1060])
                self.assertEqual(samples[0]['calibration_only'], 1)
                driving = [row for row in samples if row['trial_state'] == 2]
                self.assertEqual([row['calibration_only'] for row in driving], [0, 0])
                self.assertEqual(samples[-1]['trial_state'], 0)
                self.assertEqual(samples[-1]['trial_can_start'], 0)
                self.assertEqual(samples[-1]['distance_cm'], 0)

    def test_gain_edits_apply_at_launch_and_are_rejected_while_driving(self):
        samples, output, _ = self.simulate('one_meter.py', [
            (0, True, '', 0, 0), (20, True, ('enter',), 0, 0),
            (540, True, '', 90, 90), (560, True, ('space',), 90, 90),
            (580, True, '', 90, 90), (600, True, ('enter',), 90, 90),
            (1120, True, '', 181, 179), (1140, True, ('space',), 181, 179),
        ], invoke=lambda ns: ns['run_experiment'](
            mode='pd', calibration_only=False, distance_kp=0.03,
            distance_kd=0, max_effort=0.35,
        ), edits={540: {'distance_kp': 0.01},
                  580: {'distance_kp': 0.02, 'straight_kp': 0.01, 'distance_kd': 0.0001}})
        self.assertEqual([row['distance_kp'] for row in samples], [0.03]*4 + [0.02]*3)
        commands = {t: (l, r) for t, l, r in output}
        self.assertAlmostEqual(commands[540][0], 0.3)
        # Second run has 10 cm remaining and a 2 cm wheel mismatch.
        base = 0.02 * 10 - 0.0001 * 90 / 0.52
        self.assertAlmostEqual(commands[1120][0], base - 0.02)
        self.assertAlmostEqual(commands[1120][1], base + 0.02)


    def test_numbered_trial_launchers_select_the_expected_policy(self):
        modes = {
            '06_one_meter_bang_bang.py': 'bang_bang',
            '07_one_meter_p.py': 'p',
            '08_one_meter_pd.py': 'pd',
        }
        for name, mode in modes.items():
            with self.subTest(name=name):
                calls = []
                shared = fake_module('one_meter', run_experiment=lambda **kw: calls.append(kw))
                with patch.object(sys, 'path', ['.frozen', '/lib', *sys.path]), patch.dict(sys.modules, {'one_meter': shared}):
                    runpy.run_path(str(EXAMPLES / name), run_name='__main__')
                    self.assertIn('/examples', sys.path)
                    self.assertIn('/', sys.path)
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]['mode'], mode)
                self.assertTrue(calls[0]['calibration_only'])
                self.assertLessEqual(calls[0]['max_effort'], 0.35)
                if mode == 'pd':
                    self.assertGreater(calls[0]['distance_kd'], 0)
                elif mode == 'p':
                    self.assertEqual(calls[0]['distance_kd'], 0)

    def test_missing_one_meter_gives_upload_help_only_for_the_helper(self):
        import builtins
        original_import = builtins.__import__

        def simulate_import(name, *args, **kwargs):
            if name == 'one_meter':
                raise ImportError("no module named '%s'" % missing)
            return original_import(name, *args, **kwargs)

        for path in EXAMPLES.glob('0*_one_meter*.py'):
            code = compile(path.read_bytes(), str(path), 'exec')
            for missing in ('one_meter', 'XRPLib.pid'):
                with self.subTest(file=path.name, missing=missing), patch.object(sys, 'path', ['/']):
                    with patch('builtins.__import__', simulate_import), self.assertRaises(ImportError) as caught:
                        exec(code, {'__name__': '__main__'})
                    message = str(caught.exception)
                    if missing == 'one_meter':
                        self.assertIn('upload', message)
                        self.assertIn('one_meter.py', message)
                        self.assertIn('/examples/ or /', message)
                    else:
                        self.assertEqual(message, "no module named 'XRPLib.pid'")
                    self.assertEqual(sys.path.count('/'), 1)

    def test_encoder_demo_reads_positions_without_driving(self):
        samples, output, _ = self.simulate('05_encoder_telemetry.py', [
            (0, True, '', 8, 12), (260, True, '', 18, 24),
            (520, True, 'r', 18, 24), (780, True, '', 118, 124),
        ])
        self.assertEqual([row['distance_cm'] for row in samples], [0, 11, 0, 100])
        self.assertTrue(all(left == right == 0 for _, left, right in output))

    def test_one_meter_space_timeout_and_settling(self):
        baseline = [(0, True, '', 0, 0), (20, True, ('enter',), 0, 0),
                    (540, True, '', 30, 30)]
        cases = (
            ([(560, True, ('space',), 31, 31)], 4),
            ([(6020, True, '', 60, 60)], 6),
            ([(560 + 20 * step, True, '', 99.5, 100.5) for step in range(15)], 3),
        )
        for tail, final_state in cases:
            with self.subTest(state=final_state):
                samples, output, _ = self.simulate(
                    'one_meter.py', baseline + tail, invoke=lambda ns: ns['run_experiment'](
                        mode='p', calibration_only=False, max_effort=0.35,
                    )
                )
                self.assertEqual(samples[-1]['trial_state'], final_state)
                self.assertEqual(samples[-1]['motor_effort'], 0)
                self.assertGreater(output[2][1] + output[3][1], 0)
                self.assertEqual(output[-2][1:], (0, 0))

