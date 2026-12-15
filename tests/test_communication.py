"""Exercise the real robot and laptop protocol code with simulated BLE."""
import csv
from importlib import import_module
from pathlib import Path
import queue
import struct
import sys
import threading
import time
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from laptop.xrp_telemetry import NamedCsvRecorder, TelemetryReceiver, parse_named_sample, parse_sample

ROOT = Path(__file__).resolve().parents[1]
TICKS_PERIOD = 1024


class FakeBLE:
    def __init__(self):
        self.notifications = []
        self.packet = b''

    def active(self, enabled):
        pass

    def gatts_register_services(self, services):
        self.services = services
        return ((10, 11),)

    def gatts_set_buffer(self, handle, size):
        pass

    def gap_advertise(self, interval, adv_data):
        pass

    def irq(self, callback):
        self.callback = callback

    def gatts_read(self, handle):
        return self.packet

    def gatts_notify(self, owner, handle, frame):
        self.notifications.append((owner, handle, frame))


class CommunicationTests(unittest.TestCase):
    def setUp(self):
        self.now = TICKS_PERIOD - 10
        bluetooth = ModuleType('bluetooth')
        bluetooth.UUID = str
        bluetooth.BLE = FakeBLE
        bluetooth.FLAG_WRITE = 1
        bluetooth.FLAG_WRITE_NO_RESPONSE = 2
        bluetooth.FLAG_NOTIFY = 4
        board = ModuleType('XRPLib.board')
        board.Board = SimpleNamespace(get_default_board=lambda: self.board)
        bleak = ModuleType('bleak')
        bleak.BleakClient = bleak.BleakScanner = None
        self.board = Mock()
        patches = (
            patch.dict(sys.modules, {'bluetooth': bluetooth, 'XRPLib.board': board, 'bleak': bleak}),
            patch.object(sys, 'path', [str(ROOT / 'robot'), str(ROOT / 'laptop'), *sys.path]),
            patch.object(time, 'ticks_ms', lambda: self.now % TICKS_PERIOD, create=True),
            patch.object(time, 'ticks_diff', self.ticks_diff, create=True),
        )
        for context in patches:
            context.start()
            self.addCleanup(context.stop)
        module = import_module('wellington_xrp.keyboard')
        self.keyboard = module.WirelessKeyboard(timeout_ms=250)
        self.ble = self.keyboard.ble
        self.ble.callback(1, (0, 0, b''))

    @staticmethod
    def ticks_diff(later, earlier):
        half = TICKS_PERIOD // 2
        return (later - earlier + half) % TICKS_PERIOD - half

    def write(self, packet, owner=0, handle=10):
        self.ble.packet = packet
        self.ble.callback(3, (owner, handle))

    def pump(self, count, packet=b''):
        for _ in range(count):
            self.now += 20
            self.write(packet)
            self.keyboard.update()

    @property
    def frames(self):
        return [frame for _, _, frame in self.ble.notifications]

    @staticmethod
    def decode(frames):
        receiver = TelemetryReceiver()
        return [message for frame in frames if (message := receiver.receive(frame)) is not None]

    def test_full_queue_keeps_latest_batch_and_separates_tuning(self):
        self.pump(1)
        self.keyboard.send_data('speed', 1)
        self.keyboard.send_data({'tune_ack': 7})
        for _ in range(3):
            self.assertTrue(self.keyboard.send_telemetry('busy'))
        self.pump(1)
        self.assertTrue(self.keyboard.send_data('speed', 2))
        self.pump(15)
        messages = self.decode(self.frames)
        self.assertEqual(parse_named_sample(messages[0]), (20, {'tune_ack': 7}))
        self.assertEqual(messages[1:4], ['busy'] * 3)
        self.assertEqual(parse_named_sample(messages[4]), (40, {'speed': 2}))

    def test_batch_validation_is_atomic(self):
        self.pump(1)
        for invalid in (-1, 1.5, True):
            with self.assertRaises(ValueError):
                self.keyboard.set_telemetry_interval(invalid)
        fields = {str(i): i for i in range(32)}
        self.assertTrue(self.keyboard.send_data(fields))
        self.assertFalse(self.keyboard.send_data({'0': 55, 'extra': 1}))
        self.pump(25)
        self.assertEqual(parse_named_sample(self.decode(self.frames)[0]), (20, fields))

    def test_pending_data_expires_on_timeout(self):
        self.pump(1)
        self.keyboard.send_data('old', 1)
        self.now += 300
        self.keyboard.update()
        self.pump(5)
        self.assertFalse(self.frames)

    def test_data_reports_readings_and_retains_confirmed_tuning(self):
        def gain():
            return self.keyboard.data('gain', 0.4, tunable=True, minimum=0, maximum=1, decimals=2)

        self.assertEqual(gain(), 0.4)
        self.pump(12)
        self.assertEqual(self.keyboard.data('distance', 12), 12)
        self.assertEqual(gain(), 0.4)
        self.pump(10)
        self.pump(1, b'tune0001008004b')
        self.assertEqual(gain(), 0.75)
        self.pump(14)
        self.assertEqual(gain(), 0.75)
        values = [parse_named_sample(m)[1] for m in self.decode(self.frames)]
        self.assertIn({'distance': 12, 'gain': 0.4}, values)
        self.assertIn({'gain': 0.75}, values)
        self.assertTrue(any('tune_def:0:gain' in v for v in values))
        self.assertFalse(any('tune_def:1:distance' in v for v in values))
        self.assertTrue(any(v.get('tune_result') == 1 for v in values))
        self.pump(1, b'tune00020080065')
        self.assertEqual(gain(), 0.75)
        self.write(b'tune00030080032')
        self.keyboard.update(allow_changes=False)
        self.assertEqual(gain(), 0.75)

    def test_data_requires_explicit_bounds(self):
        with self.assertRaises(ValueError):
            self.keyboard.data('gain', 1, tunable=True)
        with self.assertRaises(ValueError):
            self.keyboard.data('tune_ack', 1)

    def test_batched_readings_and_interval(self):
        self.keyboard.set_telemetry_interval(100)
        self.pump(1)
        self.keyboard.send_data('forward', 1)
        self.keyboard.send_data('turn', 2)
        self.pump(1)
        self.keyboard.send_data({'forward': 3, 'turn': 4})
        self.pump(2)
        self.keyboard.send_data('forward', 5)
        self.pump(2)
        self.assertEqual(len(self.decode(self.frames)), 1)
        self.pump(10)
        self.assertEqual(list(map(parse_named_sample, self.decode(self.frames))), [
            (20, {'forward': 1, 'turn': 2}), (80, {'forward': 5, 'turn': 4})])

    def test_key_edges_repeat_release_and_snapshot_copy(self):
        self.assertFalse(self.keyboard.is_connected())
        self.write(b'w,a')
        self.keyboard.update()
        self.assertTrue(self.keyboard.is_connected())
        self.assertTrue(self.keyboard.just_pressed('W'))
        self.assertTrue(self.keyboard.just_pressed('a'))
        keys = self.keyboard.get_pressed_keys()
        keys.clear()
        self.assertTrue(self.keyboard.is_pressed('w'))
        self.pump(1, b'w,a')
        self.assertFalse(self.keyboard.just_pressed('w'))
        self.pump(1, b'a')
        self.assertTrue(self.keyboard.just_released('w'))
        self.assertTrue(self.keyboard.is_pressed('a'))
        self.pump(1)
        self.assertEqual(self.keyboard.get_pressed_keys(), set())
        self.assertTrue(self.keyboard.is_connected())

    def test_bad_nonowner_and_wrong_characteristic_writes_do_not_refresh_timeout(self):
        self.write(b'w')
        self.keyboard.update()
        self.now += 100
        for packet, owner, handle in ((b'w!', 0, 10), (b'w', 1, 10), (b'w', 0, 11)):
            self.write(packet, owner, handle)
            self.keyboard.update()
        self.assertEqual(self.keyboard.messages_received, 1)
        self.now += 150
        self.keyboard.update()
        self.assertFalse(self.keyboard.is_connected())
        self.assertFalse(self.keyboard.is_pressed('w'))
        self.assertTrue(self.keyboard.just_released('w'))
        self.board.set_rgb_led.assert_called_with(0, 0, 0)

    def test_disconnect_discards_queued_commands_and_fragments(self):
        self.write(b'w')
        self.keyboard.update()
        self.assertTrue(self.keyboard.send_telemetry('old ' * 15))
        self.pump(1, b'w')
        self.keyboard.send_data('old_session', 42)
        self.write(b'w,a')
        self.ble.callback(2, (0, 0, b''))
        self.ble.callback(1, (0, 0, b''))
        self.keyboard.update()
        self.assertFalse(self.keyboard.send_data('distance', 2))
        self.assertEqual(self.keyboard.get_pressed_keys(), set())
        self.pump(1)
        self.assertTrue(self.keyboard.send_telemetry('new'))
        self.pump(2)
        self.assertEqual(self.decode(self.frames), ['new'])

    def test_sender_and_receiver_round_trip_utf8_and_tick_rollover(self):
        self.write(b'')
        self.keyboard.update()
        self.assertTrue(self.keyboard.send_data('start', 1))
        self.pump(2)
        sample = {'café reading': 3.25, 'simulated sensor distance': 14}
        self.assertTrue(self.keyboard.send_data(sample))
        self.pump(12)
        self.assertTrue(all(len(frame) <= 20 for frame in self.frames))
        first, second = map(parse_named_sample, self.decode(self.frames))
        self.assertEqual(first, (0, {'start': 1}))
        self.assertEqual(second, (40, sample))

    def test_missing_fragment_discards_one_message_and_resynchronizes(self):
        self.pump(1)
        self.assertTrue(self.keyboard.send_telemetry('a' * 60))
        self.assertTrue(self.keyboard.send_data('good', 5))
        self.pump(15)
        self.assertEqual(list(map(parse_named_sample, self.decode(self.frames[:1] + self.frames[2:]))),
                         [(20, {'good': 5})])

    def test_queue_bounds_and_malformed_payloads(self):
        self.pump(1)
        self.assertFalse(self.keyboard.send_telemetry('é' * 513))
        for _ in range(4):
            self.assertTrue(self.keyboard.send_telemetry('ok'))
        self.assertFalse(self.keyboard.send_telemetry('full'))
        for message in ('D1:[true,{"x":2}]', 'D1:[1,{"x":NaN}]', 'D1:[1,{"x":false}]',
                        'D1:[2,{}]', 'D1:[5,{"x":9007199254740992}]', 'D1:[1,{"x":'):
            with self.subTest(message=message):
                self.assertIsNone(parse_named_sample(message))
        receiver = TelemetryReceiver()
        self.assertIsNone(receiver.receive(struct.pack('<HBB', 0, 0, 2) + b'x'))
        self.assertIsNone(receiver.receive(struct.pack('<HBB', 0, 0, 1) + b'D1:\xff'))
        self.assertEqual(parse_sample('S1,200,43,-32,0,15'), (200, 43, -32, 0, 15))

    def test_discovered_device_keeps_its_event_loop_on_reconnect(self):
        import asyncio
        ble = import_module('xrp_ble')
        events = queue.Queue()
        stop = threading.Event()
        stop.set()  # Only exercise client entry and exit.
        owners = []

        class Scanner:
            @staticmethod
            async def discover(timeout):
                return [SimpleNamespace(name='Wellington-XRP-Test', loop=asyncio.get_running_loop())]

        class Client:
            def __init__(self, device):
                self.device = device

            async def __aenter__(self):
                owners.append((self.device.loop, asyncio.get_running_loop()))
                return self

            async def __aexit__(self, *args):
                pass

        worker = ble.BluetoothWorker()
        try:
            with patch.object(ble, 'BleakScanner', Scanner), patch.object(ble, 'BleakClient', Client):
                worker.submit(ble.scan_robots(events)).result(timeout=5)
                _, found = events.get_nowait()
                device = found[0][1]
                for session in (1, 2):
                    worker.submit(ble.ble_loop(device, session, bytes, stop, events)).result(timeout=5)
            self.assertEqual(owners, [(worker.loop, worker.loop)] * 2)
        finally:
            worker.close()
            worker.thread.join(timeout=5)
        self.assertFalse(worker.thread.is_alive())

    def test_robot_notifications_create_laptop_events_and_stop_packet(self):
        self.keyboard.set_telemetry_interval(0)
        laptop_ble = import_module('xrp_ble')
        events = queue.Queue()
        stop = threading.Event()
        writes = []
        test = self

        class Client:
            is_connected = True
            services = SimpleNamespace(get_characteristic=lambda _: SimpleNamespace(
                max_write_without_response_size=20,
            ))

            def __init__(self, device):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def start_notify(self, uuid, callback):
                test.assertEqual(uuid, laptop_ble.TELEMETRY_UUID)
                self.notify = callback

            async def write_gatt_char(self, characteristic, data, response):
                writes.append(data)
                test.write(data)
                test.keyboard.update()
                if len(writes) == 1:
                    test.assertEqual(test.keyboard.get_pressed_keys(), {'w', 'a'})
                    test.keyboard.send_data({'counter': 3, 'sine wave output': 0.5})
                    test.keyboard.send_telemetry('D1: ordinary console text')
                    test.pump(10, data)
                    for frame in test.frames:
                        self.notify(None, frame)
                    stop.set()

        async def wait_for(awaitable, timeout):
            return await awaitable

        async def sleep(delay):
            pass

        # All simulated async operations complete inline. No Bluetooth, sockets
        # or wall-clock sleeps are needed to exercise the real BLE loop.
        with patch.object(laptop_ble, 'BleakClient', Client), patch.object(
                laptop_ble, 'asyncio', SimpleNamespace(wait_for=wait_for, sleep=sleep)):
            loop = laptop_ble.ble_loop(SimpleNamespace(name='Wellington-XRP-Test'),
                                       5, lambda: b'w,a', stop, events)
            with self.assertRaises(StopIteration):
                loop.send(None)
        self.assertEqual(writes, [b'w,a', b''])
        self.assertEqual(self.keyboard.get_pressed_keys(), set())
        queued = list(events.queue)
        self.assertEqual([kind for kind, _ in queued],
                         ['status', 'ready', 'named_sample', 'telemetry', 'disconnected'])
        self.assertEqual(queued[2][1][:3], (5, 0, {'counter': 3, 'sine wave output': 0.5}))
        self.assertEqual(queued[3][1][1], 'D1: ordinary console text')

        # Use the delivered robot sample to verify the final on-disk record.
        _, robot_ms, values, received_at = queued[2][1]
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'round_trip.csv'
            recorder = NamedCsvRecorder(('counter',))
            with patch.object(time, 'monotonic', return_value=received_at):
                recorder.start(path)
            try:
                self.assertTrue(recorder.record(received_at, robot_ms, values))
            finally:
                recorder.close()
            with path.open(encoding='utf-8', newline='') as stream:
                self.assertEqual(list(csv.reader(stream)), [['robot_time_ms', 'counter'], ['0', '3']])

