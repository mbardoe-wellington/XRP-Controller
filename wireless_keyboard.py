"""Wellington XRP BLE keyboard receiver (MicroPython RP2350)."""
import bluetooth
import struct
import time

SERVICE_UUID = bluetooth.UUID('12345678-1234-5678-1234-56789abcdef0')
COMMAND_UUID = bluetooth.UUID('12345678-1234-5678-1234-56789abcdef1')

class WirelessKeyboard:
    def __init__(self, name='Wellington-XRP-01', timeout_ms=500):
        encoded = name.encode()
        if len(encoded) > 26:
            raise ValueError('Bluetooth name must be at most 26 UTF-8 bytes')
        self.timeout_ms = timeout_ms
        self.ble = bluetooth.BLE()
        self.ble.active(True)
        char = (COMMAND_UUID, bluetooth.FLAG_WRITE | bluetooth.FLAG_WRITE_NO_RESPONSE)
        ((self.handle,),) = self.ble.gatts_register_services(((SERVICE_UUID, (char,)),))
        self.ble.gatts_set_buffer(self.handle, 128)
        self._connections = set()
        self._owner = None
        self._pending = None
        self._pressed = set()
        self._previous = set()
        self._pressed_edges = set()
        self._released_edges = set()
        self._last = time.ticks_ms()
        self._advertisement = b'\x02\x01\x06' + struct.pack('BB', len(encoded)+1, 9) + encoded
        self.ble.irq(self._irq)
        self._advertise()

    def _advertise(self):
        self.ble.gap_advertise(100_000, adv_data=self._advertisement)

    def _irq(self, event, data):
        if event == 1:  # connect
            connection, _, _ = data
            self._connections.add(connection)
            if self._owner is None:
                self._owner = connection
        elif event == 2:  # disconnect
            connection, _, _ = data
            self._connections.discard(connection)
            if connection == self._owner:
                self._owner = None
                self._pending = None
                self._pressed = set()
                self._last = 0
            self._advertise()
        elif event == 3:  # write
            connection, handle = data
            if connection == self._owner and handle == self.handle:
                self._pending = self.ble.gatts_read(self.handle)

    def update(self):
        """Call once per robot control-loop iteration to refresh key state and edges."""
        self._previous = self._pressed.copy()
        pending = self._pending
        self._pending = None
        if pending is not None:
            try:
                message = pending.decode('ascii')
                # Protocol: comma-separated key names, e.g. 'w,a,space'; empty means none.
                keys = set(message.split(',')) if message else set()
                if all(k and len(k) <= 16 and k.replace('_', '').isalnum() for k in keys):
                    self._pressed = keys
                    self._last = time.ticks_ms()
            except (UnicodeError, ValueError):
                pass
        if not self.is_connected():
            self._pressed = set()
        self._pressed_edges = self._pressed - self._previous
        self._released_edges = self._previous - self._pressed

    def is_connected(self):
        return self._owner is not None and time.ticks_diff(time.ticks_ms(), self._last) < self.timeout_ms

    def is_pressed(self, key):
        return self.is_connected() and key.lower() in self._pressed

    def just_pressed(self, key):
        return key.lower() in self._pressed_edges

    def just_released(self, key):
        return key.lower() in self._released_edges

    def get_pressed_keys(self):
        return self._pressed.copy() if self.is_connected() else set()
