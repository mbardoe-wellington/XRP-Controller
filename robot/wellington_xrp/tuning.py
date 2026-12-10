
"""Opt-in numeric tuning over an XRP driver-station connection."""
import time

MAX_PARAMETERS = 16
RAW_OFFSET = 0x80000
REPORT_INTERVAL_MS = 500
REPORT_REPEAT_MS = 5000
ACK_INTERVAL_MS = 400


class TunableParameters:
    """Register numeric values the driver station may edit, then poll in the robot loop."""

    def __init__(self):
        self._parameters = []
        self._by_name = {}
        self._last_request = None
        self._ack = None
        self._ack_at = None
        self._report_at = None
        self._report_index = 0

    def add(self, name, initial, minimum, maximum, decimals=3):
        """Expose one value with inclusive bounds and 0–5 decimal places."""
        if (not isinstance(name, str) or not name or len(name.encode()) > 30
                or name in self._by_name or len(self._parameters) >= MAX_PARAMETERS):
            raise ValueError('Use up to 16 unique parameter names of 1 to 30 UTF-8 bytes')
        if type(decimals) is not int or not 0 <= decimals <= 5:
            raise ValueError('decimals must be an integer from 0 to 5')
        factor = 10 ** decimals
        val, low, high = (round(value * factor) for value in (initial, minimum, maximum))
        if not -RAW_OFFSET <= low <= val <= high < RAW_OFFSET:
            raise ValueError('Check the initial value, bounds and decimal precision')
        self._by_name[name] = len(self._parameters)
        self._parameters.append([name, val, low, high, decimals])

    def __getitem__(self, name):
        _, value, _, _, decimals = self._parameters[self._by_name[name]]
        return value / 10 ** decimals

    def update(self, keyboard, allow_changes=True):
        """Poll after keyboard.update(). The caller decides when changes are allowed."""
        if not keyboard.is_connected():
            self._report_index = 0
            self._report_at = None
            return
        now = time.ticks_ms()
        keys = keyboard.get_pressed_keys()
        if len(keys) == 1:
            key = next(iter(keys))
            if self._handle(key, allow_changes):
                if self._ack_at is None or time.ticks_diff(now, self._ack_at) >= ACK_INTERVAL_MS:
                    if keyboard.send_data(self._ack):
                        self._ack_at = now
                        return
        interval = REPORT_REPEAT_MS if self._report_index == 0 else REPORT_INTERVAL_MS
        if self._parameters and (self._report_at is None
                                or time.ticks_diff(now, self._report_at) >= interval):
            slot = self._report_index
            name, value, low, high, decimals = self._parameters[slot]
            if keyboard.send_data({
                'tune_def:{}:{}'.format(slot, name): value,
                'tune_min': low, 'tune_max': high, 'tune_dp': decimals,
                'tune_count': len(self._parameters),
            }):
                self._report_at = now
                self._report_index = (slot + 1) % len(self._parameters)

    def _handle(self, key, allow_changes):
        if len(key) != 15 or not key.startswith('tune'):
            return False
        if key == self._last_request:
            return True
        try:
            request = int(key[4:8], 16)
            slot = int(key[8:10], 16)
            value = int(key[10:15], 16) - RAW_OFFSET
        except ValueError:
            return False
        if not request or not 0 <= slot < len(self._parameters):
            return False
        parameter = self._parameters[slot]
        if not allow_changes:
            result = -1
        elif not parameter[2] <= value <= parameter[3]:
            result = -2
        else:
            parameter[1] = value
            result = 1
        self._last_request = key
        self._ack_at = None
        self._ack = {
            'tune_ack': request, 'tune_slot': slot,
            'tune_result': result, 'tune_value': parameter[1],
        }
        return True

