
"""Wellington XRP BLE keyboard receiver (MicroPython RP2350)."""

import bluetooth
import struct
import time
from XRPLib.board import Board

SERVICE_UUID = bluetooth.UUID(
    '12345678-1234-5678-1234-56789abcdef0'
)
COMMAND_UUID = bluetooth.UUID(
    '12345678-1234-5678-1234-56789abcdef1'
)


class WirelessKeyboard:
    def __init__(self, name='Wellington-XRP-01',
                 timeout_ms=500):

        encoded = name.encode()
        if len(encoded) > 26:
            raise ValueError(
                'Bluetooth name must be at most 26 UTF-8 bytes'
            )

        self.timeout_ms = timeout_ms

        # RGB LED diagnostic
        self.board = Board.get_default_board()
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

        ((self.handle,),) = (
            self.ble.gatts_register_services(
                ((SERVICE_UUID, (char,)),)
            )
        )

        self.ble.gatts_set_buffer(self.handle, 128)

        self._connections = set()
        self._owner = None
        self._pending = None
        self._pressed = set()
        self._previous = set()
        self._pressed_edges = set()
        self._released_edges = set()

        self._last = time.ticks_ms()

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
            self._connections.add(connection)

            if self._owner is None:
                self._owner = connection

        elif event == 2:  # Disconnect
            connection, _, _ = data
            self._connections.discard(connection)

            if connection == self._owner:
                self._owner = None
                self._pending = None
                self._pressed = set()
                self._last = 0

            self._advertise()

        elif event == 3:  # Incoming BLE write
            connection, handle = data

            if (connection == self._owner
                    and handle == self.handle):

                # Only keep the newest message
                self._pending = self.ble.gatts_read(
                    self.handle
                )

    def _update_led(self):
        """Show whether valid messages arrived recently."""

        recent = (
            self._owner is not None
            and self.messages_received > 0
            and time.ticks_diff(
                time.ticks_ms(), self._last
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

        self._previous = self._pressed.copy()

        pending = self._pending
        self._pending = None

        if pending is not None:
            try:
                message = pending.decode('ascii')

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

                if valid:
                    self._pressed = keys
                    self._last = time.ticks_ms()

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

    def is_connected(self):
        return (
            self._owner is not None
            and time.ticks_diff(
                time.ticks_ms(), self._last
            ) < self.timeout_ms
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

