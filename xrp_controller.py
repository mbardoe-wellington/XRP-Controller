"""Mac/Windows XRP controller. Requires: pip install bleak. tkinter is required."""
import asyncio
import queue
import threading
import tkinter as tk
from bleak import BleakScanner, BleakClient

UUID = '12345678-1234-5678-1234-56789abcdef1'
PREFIX = 'Wellington-XRP-'
SEND_INTERVAL = 0.05

class Controller:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Wellington XRP Controller')
        self.root.geometry('450x340')
        self.pressed = set()
        self.pending_releases = {}
        self.lock = threading.Lock()
        self.events = queue.Queue()
        self.devices = {}
        self.worker = None
        self.disconnect = threading.Event()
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
        tk.Label(self.root, text='WASD = drive   Space = stop\nClick this window to activate keyboard').pack()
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
        return k if len(k) <= 16 and k.replace('_', '').isalnum() else None

    def key_down(self, event):
        k = self.normalize(event.keysym)
        if not k:
            return
        job = self.pending_releases.pop(k, None)
        if job is not None:
            self.root.after_cancel(job)
        with self.lock:
            self.pressed.add(k)

    def key_up(self, event):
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
        self.disconnect.clear()
        self.worker = threading.Thread(target=lambda: asyncio.run(self.ble_loop(device)), daemon=True)
        self.worker.start()

    async def ble_loop(self, device):
        try:
            self.events.put(('status', 'Connecting to ' + device.name + '...'))
            async with BleakClient(device) as client:
                self.events.put(('status', 'Connected: ' + device.name))
                while client.is_connected and not self.disconnect.is_set():
                    with self.lock:
                        packet = ','.join(sorted(self.pressed)).encode('ascii')
                    await client.write_gatt_char(UUID, packet, response=False)
                    await asyncio.sleep(SEND_INTERVAL)
                if client.is_connected:
                    await client.write_gatt_char(UUID, b'', response=False)
        except Exception as exc:
            self.events.put(('status', 'Connection error: ' + str(exc)))
        finally:
            self.events.put(('status', 'Disconnected'))

    def stop(self):
        self.focus_lost()
        self.disconnect.set()

    def refresh(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == 'status':
                self.status.set(value)
            elif kind == 'scan':
                for name, device in sorted(value):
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
        self.stop()
        self.root.destroy()

if __name__ == '__main__':
    Controller().root.mainloop()
