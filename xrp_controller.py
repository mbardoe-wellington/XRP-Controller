"""Mac/Windows XRP controller. Requires: pip install bleak. tkinter is required."""
import asyncio
import queue
import struct
import threading
import tkinter as tk
from datetime import datetime
from tkinter.scrolledtext import ScrolledText
from bleak import BleakScanner, BleakClient

UUID = '12345678-1234-5678-1234-56789abcdef1'
TELEMETRY_UUID = '12345678-1234-5678-1234-56789abcdef2'
TELEMETRY_MAX_BYTES = 1024
CONSOLE_MAX_LINES = 1000
PREFIX = 'Wellington-XRP-'
SEND_INTERVAL = 0.05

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
            return self.buffer.decode('utf-8', errors='replace')
        return None


class Controller:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Wellington XRP Controller')
        self.root.geometry('580x560')
        self.root.minsize(450, 410)
        self.pressed = set()
        self.pending_releases = {}
        self.lock = threading.Lock()
        self.events = queue.Queue()
        self.devices = {}
        self.worker = None
        self.disconnect = threading.Event()
        self.accept_keys = False
        self.closing = False
        self.status = tk.StringVar(value='Click Scan to discover robots')
        tk.Label(self.root, text='Wellington XRP Controller', font=('Arial', 17, 'bold')).pack(pady=12)
        tk.Label(self.root, textvariable=self.status).pack(pady=6)
        self.robot_list = tk.Listbox(self.root, height=5, exportselection=False)
        self.robot_list.pack(fill='x', padx=20)
        bar = tk.Frame(self.root)
        bar.pack(pady=10)
        tk.Button(bar, text='Scan', command=self.scan).pack(side='left', padx=6)
        tk.Button(bar, text='Connect', command=self.connect).pack(side='left', padx=6)
        tk.Button(bar, text='Disconnect / Stop', command=self.stop).pack(side='left', padx=6)
        self.keys_label = tk.Label(self.root, text='Keys: (none)', font=('Arial', 12))
        self.keys_label.pack(pady=12)
        tk.Label(self.root, text='WASD = drive   Space = stop   Q/E = servo\nClick this window to activate keyboard').pack()
        tk.Label(self.root, text='Telemetry').pack(anchor='w', padx=20, pady=(10, 2))
        self.console = ScrolledText(self.root, height=9, wrap='word', state='disabled', takefocus=False)
        self.console.pack(fill='both', expand=True, padx=20, pady=(0, 12))
        self.root.bind_all('<KeyPress>', self.key_down)
        self.root.bind_all('<KeyRelease>', self.key_up)
        self.root.bind('<FocusOut>', self.focus_lost)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(50, self.refresh)

    def normalize(self, keysym):
        k = keysym.lower()
        aliases = {'shift_l':'shift', 'shift_r':'shift', 'control_l':'ctrl',
                   'control_r':'ctrl', 'alt_l':'alt', 'alt_r':'alt',
                   'return':'enter', 'escape':'esc', 'prior':'pageup', 'next':'pagedown'}
        k = aliases.get(k, k)
        return k if len(k) <= 16 and k.isascii() and k.replace('_', '').isalnum() else None

    def key_down(self, event):
        if not self.accept_keys:
            return
        k = self.normalize(event.keysym)
        if not k:
            return
        job = self.pending_releases.pop(k, None)
        if job is not None:
            self.root.after_cancel(job)
        with self.lock:
            self.pressed.add(k)

    def key_up(self, event):
        if not self.accept_keys:
            return
        k = self.normalize(event.keysym)
        if not k:
            return
        # Defer release to absorb OS-generated release/press auto-repeat pairs.
        old = self.pending_releases.pop(k, None)
        if old is not None:
            self.root.after_cancel(old)
        self.pending_releases[k] = self.root.after(30, lambda key=k: self.release(key))

    def release(self, key):
        self.pending_releases.pop(key, None)
        with self.lock:
            self.pressed.discard(key)

    def focus_lost(self, event=None):
        for job in self.pending_releases.values():
            self.root.after_cancel(job)
        self.pending_releases.clear()
        with self.lock:
            self.pressed.clear()

    def scan(self):
        if self.worker and self.worker.is_alive():
            self.status.set('Disconnect before scanning')
            return
        self.status.set('Scanning...')
        self.robot_list.delete(0, tk.END)
        self.devices.clear()
        def work():
            try:
                devices = asyncio.run(BleakScanner.discover(timeout=6))
                found = [(d.name, d) for d in devices if d.name and d.name.startswith(PREFIX)]
                self.events.put(('scan', found))
            except Exception as exc:
                self.events.put(('status', 'Scan error: ' + str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def connect(self):
        selection = self.robot_list.curselection()
        if not selection:
            self.status.set('Select a robot first')
            return
        if self.worker and self.worker.is_alive():
            self.status.set('Already connecting or connected')
            return
        name = self.robot_list.get(selection[0])
        device = self.devices[name]
        self.focus_lost()
        self.disconnect.clear()
        self.worker = threading.Thread(target=lambda: asyncio.run(self.ble_loop(device)), daemon=True)
        self.worker.start()

    async def ble_loop(self, device):
        receiver = TelemetryReceiver()

        def on_telemetry(_characteristic, packet):
            message = receiver.receive(packet)
            if message is not None:
                stamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
                self.events.put(('telemetry', (stamp, message)))

        status = 'Disconnected'
        try:
            self.events.put(('status', 'Connecting to ' + device.name + '...'))
            async with BleakClient(device) as client:
                if self.disconnect.is_set():
                    return
                await client.start_notify(TELEMETRY_UUID, on_telemetry)
                if self.disconnect.is_set():
                    return
                command = client.services.get_characteristic(UUID)
                if command is None:
                    raise RuntimeError('Robot command characteristic is missing')
                self.events.put(('ready', 'Connected: ' + device.name))
                while client.is_connected and not self.disconnect.is_set():
                    with self.lock:
                        packet = ','.join(sorted(self.pressed)).encode('ascii')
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
            if not self.disconnect.is_set():
                status = 'Connection error: ' + (str(exc) or type(exc).__name__)
        finally:
            self.events.put(('disconnected', status))

    def stop(self):
        self.accept_keys = False
        self.focus_lost()
        self.disconnect.set()

    def append_telemetry(self, stamp, message):
        follow = self.console.yview()[1] >= 1.0
        self.console.config(state='normal')
        self.console.insert(tk.END, '[{}] {}\n'.format(stamp, message))
        line_count = int(self.console.index('end-1c').split('.')[0]) - 1
        if line_count > CONSOLE_MAX_LINES:
            self.console.delete('1.0', '{}.0'.format(line_count - CONSOLE_MAX_LINES + 1))
        self.console.config(state='disabled')
        if follow:
            self.console.see(tk.END)

    def refresh(self):
        for _ in range(100):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == 'status':
                self.status.set(value)
            elif kind == 'ready':
                if not self.disconnect.is_set():
                    self.accept_keys = True
                    self.status.set(value)
            elif kind == 'disconnected':
                self.accept_keys = False
                self.focus_lost()
                self.status.set(value)
            elif kind == 'telemetry':
                self.append_telemetry(*value)
            elif kind == 'scan':
                for name, device in sorted(value, key=lambda item: (item[0], item[1].address)):
                    # Handle duplicate advertised names by displaying address too.
                    label = '{} ({})'.format(name, device.address)
                    self.devices[label] = device
                    self.robot_list.insert(tk.END, label)
                self.status.set('Found {} XRP(s)'.format(len(value)))
        with self.lock:
            keys = ', '.join(sorted(self.pressed)) or '(none)'
        self.keys_label.config(text='Keys: ' + keys)
        self.root.after(50, self.refresh)

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.stop()
        self.root.withdraw()
        self.finish_close(20)

    def finish_close(self, checks_left):
        if checks_left and self.worker and self.worker.is_alive():
            self.root.after(50, self.finish_close, checks_left - 1)
        else:
            self.root.destroy()

if __name__ == '__main__':
    Controller().root.mainloop()
