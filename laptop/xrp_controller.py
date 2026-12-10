"""Mac/Windows XRP controller. Requires Bleak and Tkinter."""
import argparse
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog
from tkinter.scrolledtext import ScrolledText

from xrp_ble import BluetoothWorker, ble_loop, scan_robots
from xrp_channels import ChannelTable
from xrp_xbox_display import XboxDisplay
from xrp_tuning import TuningPanel
from xrp_plot import LiveTelemetryPlot
from xrp_telemetry import CsvRecorder, NamedCsvRecorder

APP_VERSION = '0.2.0'
CONSOLE_MAX_LINES = 1000


class Controller:
    def __init__(self, communication_demo=True, xbox=None, gamepad_mapping=None):
        self.xbox = xbox
        self.gamepad_mapping = gamepad_mapping
        self.gamepad_diagnostics = None
        self.gamepad_error = ''
        self.input_stop_until = 0
        self.xbox_command = b''
        self.xbox_sample_time = 0
        self.root = tk.Tk()
        self.root.title('Wellington XRP Controller')
        self.root.geometry('980x550')
        self.root.minsize(760, 490)
        self.pressed = set()
        self.tuning_command = b''
        self.pending_releases = {}
        self.lock = threading.Lock()
        self.events = queue.Queue()
        self.devices = {}
        self.bluetooth = BluetoothWorker()
        self.scan_task = None
        self.worker = None
        self.disconnect = threading.Event()
        self.accept_keys = False
        self.closing = False
        self.connection_id = 0
        self.named_mode = communication_demo
        self.recorder = NamedCsvRecorder(()) if communication_demo else CsvRecorder()
        self.recording_status = tk.StringVar(value='CSV recording off')
        self.include_parameters = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value='Click Scan to discover robots')
        header = tk.Frame(self.root)
        header.pack(fill='x', padx=16, pady=(12, 8))
        tk.Label(header, text='Wellington XRP Controller',
                 font=('Arial', 17, 'bold')).pack(side='left')
        tk.Label(header, text=f'v{APP_VERSION}', font='TkSmallCaptionFont').pack(side='right')

        columns = tk.Frame(self.root)
        columns.pack(fill='both', expand=True, padx=16, pady=(0, 16))
        columns.columnconfigure(0, weight=2, uniform='driver_station', minsize=278)
        columns.columnconfigure(1, weight=3, uniform='driver_station', minsize=382)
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
        self.robot_list.bind('<Double-Button-1>', self.connect_clicked_robot)
        self.robot_list.pack(fill='x')
        bar = tk.Frame(connection_panel)
        bar.pack(fill='x', pady=6)
        tk.Button(bar, text='Scan', command=self.scan).pack(side='left', padx=(0, 6))
        tk.Button(bar, text='Connect', command=self.connect).pack(side='left', padx=(0, 6))
        tk.Button(bar, text='Disconnect / Stop', command=self.stop).pack(side='left')

        input_row = tk.Frame(connection_panel)
        input_row.pack(fill='x')
        tk.Label(input_row, text='Input', font='TkHeadingFont').pack(side='left')
        initial_input = 'Keyboard' if xbox is None else 'Xbox'
        self.input_choice = tk.StringVar(value=initial_input)
        tk.OptionMenu(input_row, self.input_choice, 'Keyboard', 'Xbox',
                      command=self.select_input).pack(side='left', padx=4)
        tk.Button(input_row, text='Gamepad diagnostics',
                  command=self.open_gamepad_diagnostics).pack(side='left')
        self.xbox_label = tk.Label(connection_panel, anchor='w', wraplength=260)
        self.xbox_display = XboxDisplay(connection_panel, self.learn_paddle)
        if xbox is not None:
            self.xbox_label.pack(fill='x')
            self.xbox_display.pack(before=self.xbox_label, anchor='w')
            self.root.minsize(760, 590)
        self.keys_label = tk.Label(connection_panel, text='Keys: (none)', font=('Arial', 12, 'bold'))
        self.keys_label.pack(anchor='w', pady=(4, 2))
        tk.Label(connection_panel, text='WASD = drive   Space = stop   Q/E = servo\n'
                                        'Click this window to activate keyboard',
                 justify='left').pack(anchor='w')
        self.tuning_panel = TuningPanel(connection_panel, self.set_tuning_command) if communication_demo else None
        tk.Label(connection_panel, text='Telemetry console', font='TkHeadingFont').pack(
            anchor='w', pady=(10, 4)
        )
        self.console = ScrolledText(connection_panel, height=5, wrap='word',
                                    state='disabled', takefocus=False)
        self.console.pack(fill='both', expand=True)

        self.plot = None
        self.channel_table = None
        if communication_demo:
            self.build_recording_controls(data_panel, 'Experiment recording')
            self.channel_table = ChannelTable(data_panel, self.update_save_controls)
            self.update_save_controls(show_selection=True)
        else:
            self.build_telemetry_panel(data_panel)

        if self.tuning_panel is not None:
            # Widget bindings run before ttk's default Space-to-invoke binding.
            button = self.tuning_panel.apply_button
            button.bind('<KeyPress-space>', self.apply_space_down)
            button.bind('<KeyRelease-space>', self.apply_space_up)
        self.root.bind_all('<KeyPress>', self.key_down)
        self.root.bind_all('<KeyRelease>', self.key_up)
        self.root.bind('<FocusOut>', self.focus_lost)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(50, self.refresh)

    def build_telemetry_panel(self, data_panel):
        self.build_recording_controls(data_panel, 'Live telemetry')
        self.plot = LiveTelemetryPlot(data_panel)

    def build_recording_controls(self, data_panel, title):
        recording_bar = tk.Frame(data_panel)
        recording_bar.pack(fill='x')
        tk.Label(recording_bar, text=title, font='TkHeadingFont').pack(side='left')
        self.record_button = tk.Button(recording_bar, text='Record CSV…', command=self.toggle_recording)
        self.record_button.pack(side='right')
        if self.named_mode:
            self.include_parameters_checkbox = tk.Checkbutton(
                data_panel, text='Include tunable parameters', variable=self.include_parameters,
                command=self.update_save_controls
            )
            self.include_parameters_checkbox.pack(anchor='w')
        status = tk.Label(data_panel, textvariable=self.recording_status, anchor='w')
        status.pack(fill='x', pady=(2, 6))

    def normalize(self, keysym):
        k = keysym.lower()
        aliases = {'shift_l':'shift', 'shift_r':'shift', 'control_l':'ctrl',
                   'control_r':'ctrl', 'alt_l':'alt', 'alt_r':'alt',
                   'return':'enter', 'escape':'esc', 'prior':'pageup', 'next':'pagedown'}
        k = aliases.get(k, k)
        return k if len(k) <= 16 and k.isascii() and k.replace('_', '').isalnum() else None

    def apply_space_down(self, event):
        self.key_down(event)
        return 'break'

    def apply_space_up(self, event):
        self.key_up(event)
        return 'break'

    def key_down(self, event):
        if not self.accept_keys:
            return
        k = self.normalize(event.keysym)
        if self.tuning_panel is not None and event.widget in self.tuning_panel.editors and k != 'space':
            return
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
        if self.tuning_panel is not None and event.widget in self.tuning_panel.editors and k != 'space':
            return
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
        if self.worker and not self.worker.done():
            self.status.set('Disconnect before scanning')
            return
        if self.scan_task and not self.scan_task.done():
            return
        self.status.set('Scanning...')
        self.robot_list.delete(0, tk.END)
        self.devices.clear()
        self.scan_task = self.bluetooth.submit(scan_robots(self.events))

    def connect_clicked_robot(self, event):
        row = self.robot_list.nearest(event.y)
        if row >= 0:
            bounds = self.robot_list.bbox(row)
            if bounds and bounds[1] <= event.y < bounds[1] + bounds[3]:
                self.robot_list.selection_clear(0, tk.END)
                self.robot_list.selection_set(row)
                self.connect()
        return 'break'

    def connect(self):
        selection = self.robot_list.curselection()
        if not selection:
            self.status.set('Select a robot first')
            return
        if self.worker and not self.worker.done():
            self.status.set('Already connecting or connected')
            return
        name = self.robot_list.get(selection[0])
        device = self.devices[name]
        self.focus_lost()
        self.disconnect.clear()
        self.connection_id += 1
        if self.tuning_panel is not None:
            self.tuning_panel.reset()
        if self.channel_table is not None:
            self.channel_table.reset()
            self.update_save_controls(show_selection=True)
        self.worker = self.bluetooth.submit(ble_loop(
            device, self.connection_id, self.get_command, self.disconnect, self.events
        ))

    def set_tuning_command(self, token):
        with self.lock:
            self.tuning_command = token

    def learn_paddle(self, label):
        if self.xbox is not None:
            self.xbox.learn_paddle(label)

    def select_input(self, choice):
        self.focus_lost()
        with self.lock:
            self.xbox_command = b''
            self.input_stop_until = time.monotonic() + 0.3
        if self.xbox is not None:
            self.xbox.close()
            self.xbox = None
        self.xbox_label.config(text='')
        self.xbox_label.pack_forget()
        self.xbox_display.pack_forget()
        self.root.minsize(760, 490)
        self.gamepad_error = ''
        if choice != 'Keyboard':
            try:
                from xrp_xbox import XboxInput
                self.xbox = XboxInput(self.gamepad_mapping)
                self.xbox_label.pack(before=self.keys_label, fill='x')
                self.xbox_display.render({}, set())
                self.xbox_display.pack(before=self.xbox_label, anchor='w')
                self.root.minsize(760, 590)
            except (ImportError, RuntimeError, ValueError) as error:
                self.input_choice.set('Keyboard')
                self.gamepad_error = f'Gamepad initialization: {error}'
                self.status.set(self.gamepad_error)

    def open_gamepad_diagnostics(self):
        if self.gamepad_diagnostics is not None:
            self.gamepad_diagnostics.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self.root)
        window.title('Gamepad diagnostics')
        window.geometry('680x330')
        self.gamepad_diagnostics = ScrolledText(window, wrap='word', state='disabled')
        self.gamepad_diagnostics.pack(fill='both', expand=True, padx=8, pady=8)
        self.diagnostic_text = None
        window.protocol('WM_DELETE_WINDOW', self.close_gamepad_diagnostics)
        self.update_gamepad_diagnostics()

    def close_gamepad_diagnostics(self):
        self.gamepad_diagnostics.winfo_toplevel().destroy()
        self.gamepad_diagnostics = None

    def update_gamepad_diagnostics(self):
        panel = self.gamepad_diagnostics
        if panel is None:
            return
        message = (self.xbox.diagnostics() if self.xbox is not None
                   else self.gamepad_error or 'Select Input → Xbox to inspect attached gamepads.')
        if message != self.diagnostic_text:
            position = panel.yview()[0]
            panel.config(state='normal')
            panel.delete('1.0', tk.END)
            panel.insert('1.0', message)
            panel.config(state='disabled')
            panel.yview_moveto(position)
            self.diagnostic_text = message

    def get_command(self):
        with self.lock:
            if time.monotonic() < self.input_stop_until or 'space' in self.pressed:
                return b'space'
            # In stick mode only the gamepad drives. Space always stops.
            if self.pressed and self.xbox is None:
                return ','.join(sorted(self.pressed)).encode('ascii')
            if (self.accept_keys and self.xbox_command
                    and time.monotonic() - self.xbox_sample_time < 0.25):
                return self.xbox_command
            return self.tuning_command

    def stop(self):
        self.accept_keys = False
        self.focus_lost()
        self.disconnect.set()
        if self.tuning_panel is not None:
            self.tuning_panel.reset()

    def update_save_controls(self, show_selection=True):
        if self.recorder.active:
            return
        count = len(self.channel_table.saved)
        include = self.include_parameters.get()
        waiting = include and not self.tuning_panel.discovery_complete
        parameter_count = len(self.tuning_panel.parameters) if include else 0
        ready = self.accept_keys and not waiting and (count or parameter_count)
        self.record_button.config(state='normal' if ready else 'disabled')
        if waiting:
            self.recording_status.set('Waiting for all tunable parameters…')
        elif show_selection:
            if count or parameter_count:
                message = f'CSV columns: {count} measurements · {parameter_count} parameters'
            else:
                message = 'Check Save beside the channels to record.'
            self.recording_status.set(message)

    def toggle_recording(self):
        if self.recorder.active:
            self.stop_recording()
            return

        recording_connection = self.connection_id
        channels = tuple(self.channel_table.saved) if self.named_mode else ()
        include = self.named_mode and self.include_parameters.get()
        parameters = self.tuning_panel.csv_values() if include else {}
        if self.named_mode and (not self.accept_keys or not (channels or parameters)
                                or (include and not self.tuning_panel.discovery_complete)):
            return
        self.focus_lost()
        path = filedialog.asksaveasfilename(
            parent=self.root, title='Save numerical telemetry',
            defaultextension='.csv', filetypes=[('CSV files', '*.csv')]
        )
        self.focus_lost()
        if not path:
            return
        if self.named_mode and (not self.accept_keys or self.connection_id != recording_connection):
            return

        if self.named_mode:
            parameters = self.tuning_panel.csv_values() if include else {}
            if include and not self.tuning_panel.discovery_complete:
                return
            self.recorder = NamedCsvRecorder(channels, parameters)
        try:
            self.recorder.start(path)
        except OSError as exc:
            self.stop_recording('CSV error: ' + str(exc))
            return

        if self.named_mode:
            self.channel_table.saving_locked = True
            self.include_parameters_checkbox.config(state='disabled')
        self.record_button.config(text='Stop Recording')
        self.recording_status.set('Recording CSV · 0 samples')

    def record_sample(self, *sample_event):
        try:
            if self.recorder.record(*sample_event):
                self.recording_status.set(
                    'Recording CSV · {} samples'.format(self.recorder.sample_count)
                )
        except OSError as exc:
            self.stop_recording('CSV error: ' + str(exc))

    def stop_recording(self, status=None):
        try:
            self.recorder.close()
        except OSError as exc:
            if status is None:
                status = 'CSV error: ' + str(exc)
        self.record_button.config(text='Record CSV…')
        if self.named_mode:
            self.channel_table.saving_locked = False
            self.include_parameters_checkbox.config(state='normal')
            self.update_save_controls(show_selection=False)
        self.recording_status.set(status or 'CSV closed · {} samples'.format(self.recorder.sample_count))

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
        if self.xbox is not None and not self.closing:
            packet, label = self.xbox.poll()
            focus = self.root.focus_displayof()
            if focus is None or focus.winfo_toplevel() != self.root:
                packet = b''
            self.xbox_label.config(text=self.xbox.notice or label)
            self.xbox_display.render(self.xbox.axes, self.xbox.held)
            with self.lock:
                self.xbox_command = packet
                self.xbox_sample_time = time.monotonic()
        self.update_gamepad_diagnostics()
        plot_dirty = False
        channels_dirty = False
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
                    if self.named_mode:
                        self.update_save_controls()
            elif kind == 'disconnected':
                self.accept_keys = False
                if self.tuning_panel is not None:
                    self.tuning_panel.reset()
                self.focus_lost()
                self.status.set(value)
                if self.named_mode:
                    if self.recorder.active:
                        self.stop_recording()
                    self.record_button.config(state='disabled')
                if self.channel_table is not None:
                    self.channel_table.mark_disconnected()
                    channels_dirty = True
            elif kind == 'telemetry':
                self.append_telemetry(*value)
            elif kind == 'named_sample':
                connection_id, robot_ms, values, received_mono = value
                if (self.channel_table is not None and connection_id == self.connection_id
                        and not self.disconnect.is_set()):
                    if self.tuning_panel.consume(values):
                        if (self.recorder.active and self.include_parameters.get()
                                and set(self.tuning_panel.csv_values()) != set(self.recorder.parameters)):
                            self.stop_recording('CSV closed. Restart to include newly discovered parameters.')
                        elif not self.recorder.active:
                            self.update_save_controls()
                        continue
                    self.channel_table.accept_sample(robot_ms, values)
                    if self.recorder.active:
                        parameters = self.tuning_panel.csv_values() if self.recorder.parameters else None
                        self.record_sample(received_mono, robot_ms, values, parameters)
                    channels_dirty = True
            elif kind == 'sample' and self.plot is not None:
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
        if channels_dirty:
            self.channel_table.render()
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
        if self.recorder.active:
            self.stop_recording()
        if self.xbox is not None:
            self.xbox.close()
        self.root.withdraw()
        self.finish_close(20)

    def finish_close(self, checks_left):
        if checks_left and self.worker and not self.worker.done():
            self.root.after(50, self.finish_close, checks_left - 1)
        else:
            self.bluetooth.close()
            self.root.destroy()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Wellington XRP Controller')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--legacy', dest='communication_demo', action='store_false',
                       help='use the original fixed-format telemetry dashboard')
    modes.add_argument('--communication-demo', dest='communication_demo', action='store_true',
                       help=argparse.SUPPRESS)
    parser.set_defaults(communication_demo=True)
    parser.add_argument('--xbox', '--xbox-drive', action='store_true', help='start with Xbox selected')
    parser.add_argument('--gamepad-mapping', metavar='SDL_MAPPING',
                        help='use SDL-style raw bindings for a joystick GUID')
    args = parser.parse_args()
    app = Controller(communication_demo=args.communication_demo, gamepad_mapping=args.gamepad_mapping)
    if args.xbox:
        app.input_choice.set('Xbox')
        app.select_input('Xbox')
    app.root.mainloop()
