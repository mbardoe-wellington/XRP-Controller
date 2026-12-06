"""XRP telemetry reassembly, sample parsing, and CSV recording."""
import csv
import json
import math
import struct
import time

TELEMETRY_MAX_BYTES = 1024
DATA_PREFIX = 'D1:'
TEXT_PREFIX = 'T1:'
_MAX_EXACT_INT = 9007199254740991
SAMPLE_COLUMNS = (
    'robot_uptime_ms', 'servo_setpoint_deg', 'forward_command_pct',
    'turn_command_pct', 'command_age_ms'
)
CSV_COLUMNS = ('elapsed_s', 'received_at', 'robot', 'connection_id') + SAMPLE_COLUMNS


class TelemetryReceiver:
    """Reassemble UTF-8 messages and discard frames with missing chunks."""

    def __init__(self):
        self.message_id = None
        self.next_index = 0
        self.buffer = bytearray()

    def receive(self, packet):
        if not 4 <= len(packet) <= 20:
            return None
        message_id, index, final = struct.unpack_from('<HBB', packet)
        if final not in (0, 1) or (not final and len(packet) != 20):
            self.message_id = None
            return None
        if index == 0:
            self.message_id = message_id
            self.next_index = 0
            self.buffer.clear()
        if (self.message_id != message_id or index != self.next_index
                or len(self.buffer) + len(packet) - 4 > TELEMETRY_MAX_BYTES):
            self.message_id = None
            return None

        self.buffer.extend(packet[4:])
        self.next_index += 1
        if final:
            self.message_id = None
            if self.buffer.startswith(DATA_PREFIX.encode()):
                try:
                    return self.buffer.decode('utf-8')
                except UnicodeError:
                    return None
            return self.buffer.decode('utf-8', errors='replace')
        return None


def parse_sample(message):
    """Parse the reserved S1 telemetry format and validate its numeric fields."""
    fields = message.split(',')
    if len(fields) != 6 or fields[0] != 'S1':
        return None
    try:
        values = tuple(int(field) for field in fields[1:])
    except ValueError:
        return None
    uptime, servo, forward, turn, command_age = values
    if (uptime < 0 or not 0 <= servo <= 180 or not -100 <= forward <= 100
            or not -100 <= turn <= 100 or command_age < 0):
        return None
    return values


def parse_named_sample(message):
    """Decode one D1 envelope or return None for malformed data."""
    if not message.startswith(DATA_PREFIX):
        return None
    try:
        envelope = json.loads(message[len(DATA_PREFIX):])
        if not isinstance(envelope, list) or len(envelope) != 2:
            return None
        timestamp, values = envelope
        if type(timestamp) is not int or not 0 <= timestamp <= _MAX_EXACT_INT:
            return None
        if not isinstance(values, dict) or not 1 <= len(values) <= 32:
            return None
        for name, number in values.items():
            if not 1 <= len(name.encode('utf-8')) <= 48:
                return None
            if type(number) is int and -_MAX_EXACT_INT <= number <= _MAX_EXACT_INT:
                continue
            if type(number) is float and math.isfinite(number):
                continue
            return None
    except (ValueError, RecursionError):
        return None
    return timestamp, values


class CsvRecorder:
    def __init__(self):
        self._file = None
        self._writer = None
        self._started = None
        self.sample_count = 0

    @property
    def active(self):
        return self._file is not None

    def start(self, path, columns=CSV_COLUMNS):
        stream = open(path, 'w', encoding='utf-8', newline='')
        try:
            writer = csv.writer(stream)
            writer.writerow(columns)
            stream.flush()
        except OSError:
            stream.close()
            raise
        self._file = stream
        self._writer = writer
        self._started = time.monotonic()
        self.sample_count = 0

    def record(self, received_mono, received_at, robot, connection_id, sample):
        if not self.active or received_mono < self._started:
            return False
        elapsed = received_mono - self._started
        return self.write_row((format(elapsed, '.3f'), received_at, robot, connection_id, *sample))

    def write_row(self, cells):
        self._writer.writerow(cells)
        self._file.flush()
        self.sample_count += 1
        return True

    def close(self):
        stream = self._file
        self._file = self._writer = self._started = None
        if stream is not None:
            stream.close()


class NamedCsvRecorder(CsvRecorder):
    """Write robot time and only the experiment's configured channels."""

    def __init__(self, channels, parameters=()):
        super().__init__()
        self.channels = tuple(dict.fromkeys(channels))
        self.parameters = tuple(dict.fromkeys(parameters))
        columns = ['robot_time_ms', *self.channels]
        for parameter in self.parameters:
            heading = 'Parameter: ' + parameter
            while heading in columns:
                heading += ' (parameter)'
            columns.append(heading)
        self.columns = tuple(columns)
        if any(not name or name == 'robot_time_ms' for name in self.channels):
            raise ValueError('Channel names must be nonempty and cannot be robot_time_ms')

    def start(self, path):
        if not self.channels and not self.parameters:
            raise ValueError('Select at least one channel or include tunable parameters')
        super().start(path, self.columns)

    def record(self, received_mono, robot_ms, values, parameter_values=None):
        if not self.active or received_mono < self._started:
            return False
        if parameter_values is None:
            parameter_values = {}
        return self.write_row((
            robot_ms,
            *(values.get(name, '') for name in self.channels),
            *(parameter_values.get(name, '') for name in self.parameters),
        ))
