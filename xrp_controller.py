"""Mac/Windows XRP controller. Requires: pip install bleak. tkinter is required."""
import asyncio
import csv
import queue
import struct
import threading
import time
import tkinter as tk
from collections import deque
from datetime import datetime
from tkinter import filedialog
from tkinter.scrolledtext import ScrolledText
from bleak import BleakScanner, BleakClient

UUID = '12345678-1234-5678-1234-56789abcdef1'
TELEMETRY_UUID = '12345678-1234-5678-1234-56789abcdef2'
TELEMETRY_MAX_BYTES = 1024
CONSOLE_MAX_LINES = 1000
PLOT_WINDOW_SECONDS = 30
PLOT_GAP_SECONDS = 1
PLOT_MAX_SAMPLES = 512
SAMPLE_COLUMNS = (
    'robot_uptime_ms', 'servo_setpoint_deg', 'forward_command_pct',
    'turn_command_pct', 'command_age_ms'
)
CSV_COLUMNS = ('elapsed_s', 'received_at', 'robot', 'connection_id') + SAMPLE_COLUMNS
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


class LiveTelemetryPlot:
    """Plot the latest numerical samples on Tk's main thread."""

    def __init__(self, parent):
        self.samples = deque(maxlen=PLOT_MAX_SAMPLES)
        self.canvas = tk.Canvas(parent, height=254, background='#ffffff',
                                highlightthickness=1, highlightbackground='#bdc7d4',
                                takefocus=False)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Configure>', self.redraw)

    def add_sample(self, received_at, connection_id, sample):
        _, servo, forward, turn, _ = sample
        self.samples.append((received_at, connection_id, servo, forward, turn))
        cutoff = received_at - PLOT_WINDOW_SECONDS
        while self.samples[0][0] < cutoff:
            self.samples.popleft()

    def draw_panel(self, left, right, top, bottom, ticks, traces, end):
        canvas = self.canvas
        low, high = ticks[0], ticks[-1]
        width = right - left
        height = bottom - top

        for value in ticks:
            y = bottom - (value - low) * height / (high - low)
            canvas.create_line(left, y, right, y, fill='#dbe3ec')
            canvas.create_text(left - 7, y, text=str(value), anchor='e', fill='#334155')
        for age in range(PLOT_WINDOW_SECONDS, -1, -10):
            x = right - age * width / PLOT_WINDOW_SECONDS
            canvas.create_line(x, top, x, bottom, fill='#dbe3ec')
            canvas.create_text(x, bottom + 10, text=f'{-age} s', fill='#334155')

        for field, color, dash in traces:
            points = []
            previous_time = None
            previous_connection = None
            for sample in self.samples:
                received_at, connection_id = sample[:2]
                if (previous_time is not None
                        and (connection_id != previous_connection
                             or received_at - previous_time > PLOT_GAP_SECONDS)):
                    self.draw_trace(points, color, dash)
                    points = []
                x = right - (end - received_at) * width / PLOT_WINDOW_SECONDS
                y = bottom - (sample[field] - low) * height / (high - low)
                points.extend((x, y))
                previous_time, previous_connection = received_at, connection_id
            self.draw_trace(points, color, dash)

    def draw_trace(self, points, color, dash):
        if len(points) == 2:
            x, y = points
            self.canvas.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline='')
        elif points:
            self.canvas.create_line(*points, fill=color, width=2, dash=dash)

    def redraw(self, event=None):
        canvas = self.canvas
        right = canvas.winfo_width() - 24
        left = 51
        if right - left < 160:
            return

        canvas.delete('all')
        extra_height = max(0, canvas.winfo_height() - 256)
        servo_extra = extra_height // 2
        end = self.samples[-1][0] if self.samples else 0
        servo_color, forward_color, turn_color = '#6b36a8', '#1559ae', '#a54b0c'

        servo_label = 'Servo setpoint (°)'
        forward_label = 'Forward'
        turn_label = 'Turn'
        if self.samples:
            _, _, servo, forward, turn = self.samples[-1]
            servo_label = f'Servo setpoint · {servo}°'
            forward_label = f'Forward {forward:+d}%'
            turn_label = f'Turn {turn:+d}%'

        canvas.create_text(left, 12, text=servo_label, anchor='w',
                           fill=servo_color, font=('TkDefaultFont', 10, 'bold'))
        self.draw_panel(left, right, 29, 101 + servo_extra, (0, 90, 180), ((2, servo_color, ()),), end)

        canvas.create_text(left, 132 + servo_extra, text='Drive commands (%)', anchor='w',
                           fill='#182538', font=('TkDefaultFont', 10, 'bold'))
        legend_y = 151 + servo_extra
        canvas.create_line(left, legend_y, left + 21, legend_y, width=2, fill=forward_color)
        canvas.create_text(left + 27, legend_y, text=forward_label, anchor='w', fill=forward_color)
        canvas.create_line(left + 128, legend_y, left + 149, legend_y, width=2, fill=turn_color, dash=(5, 3))
        canvas.create_text(left + 155, legend_y, text=turn_label, anchor='w', fill=turn_color)
        self.draw_panel(left, right, 170 + servo_extra, 233 + extra_height, (-100, 0, 100),
                        ((3, forward_color, ()), (4, turn_color, (5, 3))), end)


class Controller:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Wellington XRP Controller')
        self.root.geometry('980x550')
        self.root.minsize(760, 490)
        self.pressed = set()
        self.pending_releases = {}
        self.lock = threading.Lock()
        self.events = queue.Queue()
        self.devices = {}
        self.worker = None
        self.disconnect = threading.Event()
        self.accept_keys = False
        self.closing = False
        self.connection_id = 0
        self.csv_file = None
        self.csv_writer = None
        self.recording_started = None
        self.sample_count = 0
        self.recording_status = tk.StringVar(value='CSV recording off')
        self.status = tk.StringVar(value='Click Scan to discover robots')
        tk.Label(self.root, text='Wellington XRP Controller',
                 font=('Arial', 17, 'bold')).pack(anchor='w', padx=16, pady=(12, 8))

        columns = tk.Frame(self.root)
        columns.pack(fill='both', expand=True, padx=16, pady=(0, 16))
        columns.columnconfigure(0, weight=2, minsize=302)
        columns.columnconfigure(1, weight=3, minsize=382)
        columns.rowconfigure(0, weight=1)
        connection_panel = tk.Frame(columns)
        connection_panel.grid(row=0, column=0, sticky='nsew', padx=(0, 14))
        data_panel = tk.Frame(columns)
        data_panel.grid(row=0, column=1, sticky='nsew')

        tk.Label(connection_panel, text='Connection', font='TkHeadingFont').pack(anchor='w')
        status_label = tk.Label(connection_panel, textvariable=self.status, justify='left')
        status_label.pack(fill='x', anchor='w', pady=(2, 6))
        status_label.bind('<Configure>', lambda event: status_label.config(wraplength=event.width))
        self.robot_list = tk.Listbox(connection_panel, height=4, exportselection=False)
        self.robot_list.pack(fill='x')
        bar = tk.Frame(connection_panel)
        bar.pack(fill='x', pady=6)
        tk.Button(bar, text='Scan', command=self.scan).pack(side='left', padx=(0, 6))
        tk.Button(bar, text='Connect', command=self.connect).pack(side='left', padx=(0, 6))
        tk.Button(bar, text='Disconnect / Stop', command=self.stop).pack(side='left')

        self.keys_label = tk.Label(connection_panel, text='Keys: (none)', font=('Arial', 12))
        self.keys_label.pack(anchor='w', pady=(4, 2))
        tk.Label(connection_panel, text='WASD = drive   Space = stop   Q/E = servo\\n'
                                        'Click this window to activate keyboard',
                 justify='left').pack(anchor='w')
        tk.Label(connection_panel, text='Telemetry console', font='TkHeadingFont').pack(
            anchor='w', pady=(10, 4)
        )
        self.console = ScrolledText(connection_panel, height=5, wrap='word',
                                    state='disabled', takefocus=False)
        self.console.pack(fill='both', expand=True)

        recording_bar = tk.Frame(data_panel)
        recording_bar.pack(fill='x')
        tk.Label(recording_bar, text='Live telemetry', font='TkHeadingFont').pack(side='left')
        self.record_button = tk.Button(recording_bar, text='Record CSV…', command=self.toggle_recording)
        self.record_button.pack(side='right')
        tk.Label(data_panel, textvariable=self.recording_status).pack(anchor='w', pady=(2, 6))
        self.plot = LiveTelemetryPlot(data_panel)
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
        self.connection_id += 1
        self.worker = threading.Thread(
            target=self.run_connection, args=(device, self.connection_id), daemon=True
        )
        self.worker.start()

    def run_connection(self, device, connection_id):
        asyncio.run(self.ble_loop(device, connection_id))

    async def ble_loop(self, device, connection_id=0):
        receiver = TelemetryReceiver()

        def on_telemetry(_characteristic, packet):
            message = receiver.receive(packet)
            if message is None:
                return
            received_at = datetime.now().astimezone()
            sample = parse_sample(message)
            if sample is not None:
                self.events.put(('sample', (
                    time.monotonic(), received_at.isoformat(timespec='milliseconds'),
                    str(device), connection_id, sample
                )))
            else:
                stamp = received_at.strftime('%H:%M:%S.%f')[:-3]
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

    def toggle_recording(self):
        if self.csv_file is not None:
            self.stop_recording()
            return

        self.focus_lost()
        path = filedialog.asksaveasfilename(
            parent=self.root, title='Save numerical telemetry',
            defaultextension='.csv', filetypes=[('CSV files', '*.csv')]
        )
        self.focus_lost()
        if not path:
            return

        try:
            self.csv_file = open(path, 'w', encoding='utf-8', newline='')
            self.csv_writer = csv.writer(self.csv_file)
            self.csv_writer.writerow(CSV_COLUMNS)
            self.csv_file.flush()
        except OSError as exc:
            self.stop_recording('CSV error: ' + str(exc))
            return

        self.recording_started = time.monotonic()
        self.sample_count = 0
        self.record_button.config(text='Stop Recording')
        self.recording_status.set('Recording CSV · 0 samples')

    def record_sample(self, received_mono, received_at, robot, connection_id, sample):
        if self.csv_writer is None or received_mono < self.recording_started:
            return
        elapsed = received_mono - self.recording_started
        try:
            self.csv_writer.writerow((format(elapsed, '.3f'), received_at, robot, connection_id, *sample))
            self.csv_file.flush()
        except OSError as exc:
            self.stop_recording('CSV error: ' + str(exc))
            return
        self.sample_count += 1
        self.recording_status.set('Recording CSV · {} samples'.format(self.sample_count))

    def stop_recording(self, status=None):
        if self.csv_file is not None:
            try:
                self.csv_file.close()
            except OSError as exc:
                if status is None:
                    status = 'CSV error: ' + str(exc)
        self.csv_file = None
        self.csv_writer = None
        self.recording_started = None
        self.record_button.config(text='Record CSV…')
        self.recording_status.set(status or 'CSV closed · {} samples'.format(self.sample_count))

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
        plot_dirty = False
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
            elif kind == 'sample':
                received_mono, _, _, connection_id, sample = value
                self.plot.add_sample(received_mono, connection_id, sample)
                plot_dirty = True
                self.record_sample(*value)
            elif kind == 'scan':
                for name, device in sorted(value, key=lambda item: (item[0], item[1].address)):
                    # Handle duplicate advertised names by displaying address too.
                    label = '{} ({})'.format(name, device.address)
                    self.devices[label] = device
                    self.robot_list.insert(tk.END, label)
                self.status.set('Found {} XRP(s)'.format(len(value)))
        if plot_dirty:
            self.plot.redraw()
        with self.lock:
            keys = ', '.join(sorted(self.pressed)) or '(none)'
        self.keys_label.config(text='Keys: ' + keys)
        self.root.after(50, self.refresh)

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.stop()
        if self.csv_file is not None:
            self.stop_recording()
        self.root.withdraw()
        self.finish_close(20)

    def finish_close(self, checks_left):
        if checks_left and self.worker and self.worker.is_alive():
            self.root.after(50, self.finish_close, checks_left - 1)
        else:
            self.root.destroy()

if __name__ == '__main__':
    Controller().root.mainloop()
