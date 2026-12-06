"""Laptop Bluetooth discovery and command/telemetry exchange with the XRP."""
import asyncio
import time
from datetime import datetime

from bleak import BleakClient, BleakScanner

from xrp_telemetry import (
    DATA_PREFIX, TEXT_PREFIX, TelemetryReceiver, parse_named_sample, parse_sample
)

UUID = '12345678-1234-5678-1234-56789abcdef1'
TELEMETRY_UUID = '12345678-1234-5678-1234-56789abcdef2'
PREFIX = 'Wellington-XRP-'
SEND_INTERVAL = 0.05


def scan_robots(events):
    try:
        devices = asyncio.run(BleakScanner.discover(timeout=6))
        found = [(d.name, d) for d in devices if d.name and d.name.startswith(PREFIX)]
        events.put(('scan', found))
    except Exception as exc:
        events.put(('status', 'Scan error: ' + str(exc)))


def run_connection(device, connection_id, get_command, disconnect, events):
    asyncio.run(ble_loop(device, connection_id, get_command, disconnect, events))


async def ble_loop(device, connection_id, get_command, disconnect, events):
    receiver = TelemetryReceiver()

    def on_telemetry(_characteristic, packet):
        message = receiver.receive(packet)
        if message is None:
            return
        if message.startswith(DATA_PREFIX):
            named = parse_named_sample(message)
            if named is not None:
                events.put(('named_sample', (connection_id, *named, time.monotonic())))
            return

        received_at = datetime.now().astimezone()
        escaped_text = message.startswith(TEXT_PREFIX)
        if escaped_text:
            message = message[len(TEXT_PREFIX):]
        sample = None if escaped_text else parse_sample(message)
        if sample is not None:
            events.put(('sample', (
                time.monotonic(), received_at.isoformat(timespec='milliseconds'),
                str(device), connection_id, sample
            )))
        else:
            stamp = received_at.strftime('%H:%M:%S.%f')[:-3]
            events.put(('telemetry', (stamp, message)))

    status = 'Disconnected'
    try:
        events.put(('status', 'Connecting to ' + device.name + '...'))
        async with BleakClient(device) as client:
            if disconnect.is_set():
                return
            await client.start_notify(TELEMETRY_UUID, on_telemetry)
            if disconnect.is_set():
                return
            command = client.services.get_characteristic(UUID)
            if command is None:
                raise RuntimeError('Robot command characteristic is missing')
            events.put(('ready', 'Connected: ' + device.name))
            while client.is_connected and not disconnect.is_set():
                packet = get_command()
                if len(packet) > min(128, command.max_write_without_response_size):
                    packet = b'space'
                await asyncio.wait_for(
                    client.write_gatt_char(command, packet, response=False), timeout=1
                )
                await asyncio.sleep(SEND_INTERVAL)
            if client.is_connected:
                await asyncio.wait_for(
                    client.write_gatt_char(command, b'', response=False), timeout=1
                )
    except Exception as exc:
        if not disconnect.is_set():
            status = 'Connection error: ' + (str(exc) or type(exc).__name__)
    finally:
        events.put(('disconnected', status))
