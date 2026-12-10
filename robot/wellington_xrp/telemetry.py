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
        """Queue a named number or a dict of numbers sharing one robot timestamp.

        Call update() regularly. Return False if disconnected, busy, or the
        sample cannot fit. Invalid names and values raise ValueError.
        """
        outgoing = self._outgoing
        if not self._commands_fresh() or len(outgoing) >= _TELEMETRY_QUEUE_SIZE:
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
        message = _DATA_PREFIX + json.dumps((timestamp, values), separators=(',', ':'))
        return self._queue_telemetry(outgoing, message)

    def _queue_telemetry(self, outgoing, message):
        payload = message.encode('utf-8')
        if len(payload) > TELEMETRY_MAX_BYTES or outgoing is not self._outgoing:
            return False
        outgoing.append(payload)
        return True

    def flush(self, owner):
        # Pace notifications so large messages don't monopolize the control loop.
        outgoing = self._outgoing
        if owner is None or not outgoing:
            return
        if not self._commands_fresh():
            if outgoing is not self._outgoing:
                return
            self.clear()
            self._message_id = (self._message_id + 1) & 0xffff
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

