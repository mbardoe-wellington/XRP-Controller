
"""Wellington XRP BLE keyboard receiver (MicroPython RP2350)."""

import bluetooth
import json
import struct
import time
from XRPLib.board import Board

SERVICE_UUID = bluetooth.UUID(
    '12345678-1234-5678-1234-56789abcdef0'
)
COMMAND_UUID = bluetooth.UUID(
    '12345678-1234-5678-1234-56789abcdef1'
)

TELEMETRY_UUID = bluetooth.UUID(
    '12345678-1234-5678-1234-56789abcdef2'
)
TELEMETRY_MAX_BYTES = 1024
_TELEMETRY_CHUNK_BYTES = 16  # 4-byte header + payload fits the default ATT MTU
_TELEMETRY_QUEUE_SIZE = 4
_DATA_PREFIX = 'D1:'
_TEXT_PREFIX = 'T1:'
_MISSING = object()
_MAX_FIELDS = 32
_MAX_NAME_BYTES = 48
_MAX_EXACT_INT = 9007199254740991
_INFINITY = float('inf')


class WirelessKeyboard:
    def __init__(self, name='Wellington-XRP-01',
                 timeout_ms=500, activity_led=True):

        encoded = name.encode()
        if len(encoded) > 26:
            raise ValueError(
                'Bluetooth name must be at most 26 UTF-8 bytes'
            )

        self.timeout_ms = timeout_ms

        # RGB LED diagnostic
        self.board = Board.get_default_board() if activity_led else None
        if self.board is not None:
            self.board.set_rgb_led(0, 0, 0)
        self._led_on = False
        self._led_hold_ms = 200
        self.messages_received = 0

        # Bluetooth initialization
        self.ble = bluetooth.BLE()
        self.ble.active(True)

        char = (
            COMMAND_UUID,
            bluetooth.FLAG_WRITE |
            bluetooth.FLAG_WRITE_NO_RESPONSE
        )

        notify = (TELEMETRY_UUID, bluetooth.FLAG_NOTIFY)
        ((self.handle, self.telemetry_handle),) = self.ble.gatts_register_services(
            ((SERVICE_UUID, (char, notify)),)
        )

        self.ble.gatts_set_buffer(self.handle, 128)

        self._owner = None
        self._pending = None
        self._pressed = set()
        self._previous = set()
        self._pressed_edges = set()
        self._released_edges = set()

        self._last = None
        self._sample_tick = time.ticks_ms()
        self._sample_elapsed_ms = 0
        self._session = 0
        self._command_session = None
        self._telemetry = []
        self._telemetry_id = 0
        self._telemetry_index = 0

        self._advertisement = (
            b'\x02\x01\x06' +
            struct.pack('BB', len(encoded) + 1, 9) +
            encoded
        )

        self.ble.irq(self._irq)
        self._advertise()

    def _advertise(self):
        self.ble.gap_advertise(
            100_000,
            adv_data=self._advertisement
        )

    def _irq(self, event, data):
        if event == 1:  # Connect
            connection, _, _ = data
            if self._owner is None:
                self._session += 1
                self._owner = connection

        elif event == 2:  # Disconnect
            connection, _, _ = data

            if connection == self._owner:
                self._owner = None
                self._pending = None
                self._pressed = set()
                self._last = None
                self._telemetry = []
                self._telemetry_index = 0

            self._advertise()

        elif event == 3:  # Incoming BLE write
            connection, handle = data

            if (connection == self._owner
                    and handle == self.handle):

                # Only keep the newest message
                self._pending = (
                    self._session, self.ble.gatts_read(self.handle)
                )

    def _update_led(self):
        """Show whether valid messages arrived recently."""

        if self.board is None:
            return

        last = self._last
        recent = (
            self._owner is not None
            and self._command_session == self._session
            and last is not None
            and time.ticks_diff(
                time.ticks_ms(), last
            ) < self._led_hold_ms
        )

        if recent and not self._led_on:
            self.board.set_rgb_led(0, 30, 0)
            self._led_on = True

        elif not recent and self._led_on:
            self.board.set_rgb_led(0, 0, 0)
            self._led_on = False

    def update(self):
        """Refresh key state, key edges and LED."""

        tick = time.ticks_ms()
        self._sample_elapsed_ms += time.ticks_diff(tick, self._sample_tick)
        self._sample_tick = tick
        self._previous = self._pressed.copy()

        pending = self._pending
        self._pending = None

        if pending is not None:
            try:
                session, packet = pending
                message = packet.decode('ascii')

                keys = (
                    set(message.split(','))
                    if message else set()
                )

                valid = all(
                    k and len(k) <= 16 and
                    all(
                        c in
                        "abcdefghijklmnopqrstuvwxyz0123456789_"
                        for c in k
                    )
                    for k in keys
                )

                if valid and session == self._session:
                    self._pressed = keys
                    self._last = time.ticks_ms()
                    self._command_session = session

                    # Count successfully processed messages
                    self.messages_received += 1

            except (UnicodeError, ValueError):
                pass

        if not self.is_connected():
            self._pressed = set()

        self._pressed_edges = (
            self._pressed - self._previous
        )
        self._released_edges = (
            self._previous - self._pressed
        )

        # Update LED without blocking the control loop
        self._update_led()
        self._send_telemetry_chunk()

    def send_telemetry(self, message):
        """Queue a UTF-8 string up to 1024 bytes from the robot loop.

        Return False when commands are stale, the queue is full or the
        message is too long. True means queued for best-effort delivery.
        """
        outgoing = self._telemetry
        if not self.is_connected() or len(outgoing) >= _TELEMETRY_QUEUE_SIZE:
            return False
        if len(message) > TELEMETRY_MAX_BYTES:
            return False
        if message.startswith(_DATA_PREFIX) or message.startswith(_TEXT_PREFIX):
            message = _TEXT_PREFIX + message
        return self._queue_telemetry(outgoing, message)

    def send_data(self, name_or_values, value=_MISSING):
        """Queue a named number or a dict of numbers sharing one robot timestamp.

        Call update() regularly. Return False if disconnected, busy, or the
        sample cannot fit. Invalid names and values raise ValueError.
        """
        outgoing = self._telemetry
        if not self.is_connected() or len(outgoing) >= _TELEMETRY_QUEUE_SIZE:
            return False

        if value is _MISSING:
            values = name_or_values
        elif isinstance(name_or_values, str):
            values = {name_or_values: value}
        else:
            raise ValueError('Pass a variable name and number, or a dictionary')

        if not isinstance(values, dict) or not 1 <= len(values) <= _MAX_FIELDS:
            raise ValueError('Pass 1 to 32 named values')
        for name, number in values.items():
            if (not isinstance(name, str) or not name or len(name) > _MAX_NAME_BYTES
                    or len(name.encode('utf-8')) > _MAX_NAME_BYTES):
                raise ValueError('Names must be 1 to 48 UTF-8 bytes')
            if type(number) is int and -_MAX_EXACT_INT <= number <= _MAX_EXACT_INT:
                continue
            if type(number) is float and -_INFINITY < number < _INFINITY:
                continue
            raise ValueError('Values must be finite floats or integers within ±(2**53 - 1)')

        timestamp = self._sample_elapsed_ms + time.ticks_diff(time.ticks_ms(), self._sample_tick)
        message = _DATA_PREFIX + json.dumps((timestamp, values), separators=(',', ':'))
        return self._queue_telemetry(outgoing, message)

    def _queue_telemetry(self, outgoing, message):
        payload = message.encode('utf-8')
        if len(payload) > TELEMETRY_MAX_BYTES or outgoing is not self._telemetry:
            return False
        outgoing.append(payload)
        return True

    def _send_telemetry_chunk(self):
        # Pace notifications so large messages don't monopolize the control loop.
        outgoing = self._telemetry
        owner = self._owner
        if owner is None or not outgoing:
            return
        if not self.is_connected():
            outgoing.clear()
            self._telemetry_index = 0
            self._telemetry_id = (self._telemetry_id + 1) & 0xffff
            return

        payload = outgoing[0]
        index = self._telemetry_index
        offset = index * _TELEMETRY_CHUNK_BYTES
        end = offset + _TELEMETRY_CHUNK_BYTES
        final = end >= len(payload)
        frame = struct.pack('<HBB', self._telemetry_id, index, int(final))
        if outgoing is not self._telemetry:
            return
        try:
            self.ble.gatts_notify(owner, self.telemetry_handle, frame + payload[offset:end])
        except OSError:
            # The link may have closed after the owner check above.
            final = True

        if outgoing is not self._telemetry:
            return
        if final:
            outgoing.pop(0)
            self._telemetry_index = 0
            self._telemetry_id = (self._telemetry_id + 1) & 0xffff
        else:
            self._telemetry_index = index + 1

    def is_connected(self):
        last = self._last
        return (
            self._owner is not None
            and self._command_session == self._session
            and last is not None
            and time.ticks_diff(time.ticks_ms(), last) < self.timeout_ms
        )

    def is_pressed(self, key):
        return (
            self.is_connected()
            and key.lower() in self._pressed
        )

    def just_pressed(self, key):
        return key.lower() in self._pressed_edges

    def just_released(self, key):
        return key.lower() in self._released_edges

    def get_pressed_keys(self):
        return (
            self._pressed.copy()
            if self.is_connected()
            else set()
        )