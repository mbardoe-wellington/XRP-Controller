"""Robot-side telemetry encoding, queueing, and notification fragmentation."""

import json
import struct
import time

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


class TelemetryTransmitter:
    def __init__(self, notify, handle, commands_fresh):
        self._notify = notify
        self._handle = handle
        self._commands_fresh = commands_fresh
        self._tick = time.ticks_ms()
        self._elapsed_ms = 0
        self._outgoing = []
        self._interval_ms = 100
        self._last_batch_ms = None
        self._pending_data = {}
        self._message_id = 0
        self._index = 0

    def update_clock(self):
        tick = time.ticks_ms()
        self._elapsed_ms += time.ticks_diff(tick, self._tick)
        self._tick = tick

    def clear(self):
        # Replace the list so an in-progress operation can detect a disconnect.
        self._outgoing = []
        self._index = 0

        self._pending_data = {}
        self._last_batch_ms = None

    def set_telemetry_interval(self, interval_ms):
        if type(interval_ms) is not int or interval_ms < 0:
            raise ValueError('Telemetry interval must be a nonnegative integer in ms')
        self._interval_ms = interval_ms

    def send_telemetry(self, message):
        """Queue a UTF-8 string up to 1024 bytes from the robot loop.

        Return False when commands are stale, the queue is full or the
        message is too long. True means queued for best-effort delivery.
        """
        outgoing = self._outgoing
        if not self._commands_fresh() or len(outgoing) >= _TELEMETRY_QUEUE_SIZE:
            return False
        if len(message) > TELEMETRY_MAX_BYTES:
            return False
        if message.startswith(_DATA_PREFIX) or message.startswith(_TEXT_PREFIX):
            message = _TEXT_PREFIX + message
        return self._queue_telemetry(outgoing, message)

    def send_data(self, name_or_values, value=_MISSING):
        """Collect the latest readings until the next scheduled sample."""
        outgoing = self._outgoing
        if not self._commands_fresh():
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

        timestamp = self._elapsed_ms + time.ticks_diff(time.ticks_ms(), self._tick)
        # The laptop consumes tuning packets separately from measurements.
        if any(name.startswith('tune_') for name in values):
            return self._queue_sample(outgoing, timestamp, values)
        if not self._interval_ms:
            self._flush_data(outgoing)
            return self._queue_sample(outgoing, timestamp, values)

        pending = self._pending_data
        combined = pending.copy()
        combined.update(values)
        if len(combined) > _MAX_FIELDS:
            return False
        if len(self._encode_sample(timestamp, combined)) > TELEMETRY_MAX_BYTES:
            return False
        if outgoing is not self._outgoing:
            return False
        pending.update(values)
        self._sample_ms = timestamp
        return True

    @staticmethod
    def _encode_sample(timestamp, values):
        message = _DATA_PREFIX + json.dumps((timestamp, values), separators=(',', ':'))
        return message.encode('utf-8')

    def _queue_sample(self, outgoing, timestamp, values):
        if len(outgoing) >= _TELEMETRY_QUEUE_SIZE:
            return False
        payload = self._encode_sample(timestamp, values)
        if len(payload) > TELEMETRY_MAX_BYTES or outgoing is not self._outgoing:
            return False
        outgoing.append(payload)
        return True

    def _flush_data(self, outgoing):
        if not self._pending_data:
            return
        if (self._last_batch_ms is not None and
                self._elapsed_ms - self._last_batch_ms < self._interval_ms):
            return
        if self._queue_sample(outgoing, self._sample_ms, self._pending_data):
            self._pending_data = {}
            self._last_batch_ms = self._elapsed_ms

    def _queue_telemetry(self, outgoing, message):
        payload = message.encode('utf-8')
        if len(payload) > TELEMETRY_MAX_BYTES or outgoing is not self._outgoing:
            return False
        outgoing.append(payload)
        return True

    def flush(self, owner):
        # Pace notifications so large messages don't monopolize the control loop.
        outgoing = self._outgoing
        if owner is None or (not outgoing and not self._pending_data):
            return
        if not self._commands_fresh():
            if outgoing is not self._outgoing:
                return
            self.clear()
            self._message_id = (self._message_id + 1) & 0xffff
            return

        self._flush_data(outgoing)
        if not outgoing:
            return
        payload = outgoing[0]
        index = self._index
        offset = index * _TELEMETRY_CHUNK_BYTES
        end = offset + _TELEMETRY_CHUNK_BYTES
        final = end >= len(payload)
        frame = struct.pack('<HBB', self._message_id, index, int(final))
        if outgoing is not self._outgoing:
            return
        try:
            self._notify(owner, self._handle, frame + payload[offset:end])
        except OSError:
            # The link may have closed after the owner check above.
            final = True

        if outgoing is not self._outgoing:
            return
        if final:
            outgoing.pop(0)
            self._index = 0
            self._message_id = (self._message_id + 1) & 0xffff
        else:
            self._index = index + 1

