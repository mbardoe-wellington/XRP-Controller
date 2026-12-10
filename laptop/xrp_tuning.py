
"""Discover and edit the numeric parameters explicitly exposed by the robot."""
import math
import secrets
import tkinter as tk
from tkinter import ttk

RAW_OFFSET = 0x80000
TIMEOUT_MS = 3500


class TuningPanel:
    def __init__(self, parent, send_command):
        self.send_command = send_command
        self.parameters = {}
        self.slots = {}
        self.pending = None
        self.timer = None
        self.request_id = secrets.randbelow(65535)
        self.frame = ttk.Frame(parent)
        self.frame.pack(fill='x', pady=(6, 2))
        ttk.Label(self.frame, text='Tunable parameters', font='TkHeadingFont').pack(anchor='w')
        row = ttk.Frame(self.frame)
        row.pack(fill='x')
        self.picker = ttk.Combobox(row, state='readonly', width=16)
        self.picker.pack(side='left', fill='x', expand=True)
        self.picker.bind('<<ComboboxSelected>>', self.select)
        self.entry = ttk.Entry(row, width=8)
        self.entry.pack(side='left', padx=4)
        self.apply_button = ttk.Button(row, text='Apply', width=6, command=self.apply)
        self.apply_button.pack(side='left')
        self.status = tk.StringVar(master=parent)
        ttk.Label(self.frame, textvariable=self.status).pack(anchor='w', pady=(3, 0))
        self.editors = (self.entry, self.picker)
        self.reset()

    def reset(self):
        self.finish('Waiting for tunable parameters')
        self.parameters.clear()
        self.slots.clear()
        self.parameter_count = None
        self.picker.configure(values=())
        self.picker.set('')
        self.entry.delete(0, 'end')
        self.apply_button.configure(state='disabled')

    def select(self, event=None):
        slot = self.slots.get(self.picker.get())
        if slot is None or self.pending is not None:
            return
        _, value, low, high, decimals = self.parameters[slot]
        factor = 10 ** decimals
        self.entry.delete(0, 'end')
        self.entry.insert(0, f'{value / factor:.{decimals}f}')
        self.status.set(f'Range: {low / factor:g} to {high / factor:g}')
        self.apply_button.configure(state='normal')

    def apply(self):
        slot = self.slots.get(self.picker.get())
        if slot is None or self.pending is not None:
            return
        _, _, low, high, decimals = self.parameters[slot]
        factor = 10 ** decimals
        try:
            value = float(self.entry.get())
            if not math.isfinite(value) or not low / factor <= value <= high / factor:
                raise ValueError
        except ValueError:
            self.status.set(f'Enter a number from {low / factor:g} to {high / factor:g}')
            return
        raw = round(value * factor)
        self.request_id = self.request_id % 65535 + 1
        self.pending = (self.request_id, slot)
        token = f'tune{self.request_id:04x}{slot:02x}{raw + RAW_OFFSET:05x}'
        self.send_command(token.encode('ascii'))
        self.apply_button.configure(state='disabled')
        self.status.set('Waiting for the XRP to confirm…')
        self.timer = self.frame.after(TIMEOUT_MS, self.expire)

    def expire(self):
        self.timer = None
        self.finish('No confirmation from the XRP')

    def finish(self, message):
        self.send_command(b'')
        if self.timer is not None:
            self.frame.after_cancel(self.timer)
            self.timer = None
        self.pending = None
        self.apply_button.configure(state='normal' if self.slots else 'disabled')
        self.status.set(message)

    @property
    def discovery_complete(self):
        return self.parameter_count is None or len(self.parameters) >= self.parameter_count

    def csv_values(self):
        values = {}
        for slot in sorted(self.parameters):
            name, raw, _, _, decimals = self.parameters[slot]
            values[name] = f'{raw / 10 ** decimals:.{decimals}f}'
        return values

    def consume(self, values):
        """Return True when this sample belongs to the tuning protocol."""
        if 'tune_ack' in values:
            pending = (values.get('tune_ack'), values.get('tune_slot'))
            if self.pending == pending:
                slot = pending[1]
                result = values.get('tune_result')
                if result == 1:
                    name, _, low, high, decimals = self.parameters[slot]
                    value = values.get('tune_value')
                    if type(value) is int and low <= value <= high:
                        self.parameters[slot] = (name, value, low, high, decimals)
                        self.finish('')
                        self.select()
                        self.status.set(f'Applied {name}: {value / 10 ** decimals:.{decimals}f}')
                elif result == -1:
                    self.finish('XRP declined the change. Wait until the trial stops.')
                elif result == -2:
                    self.finish('XRP declined the value. Check the allowed range.')
            return True

        for key, value in values.items():
            if not key.startswith('tune_def:'):
                continue
            _, slot_text, name = key.split(':', 2) if ':' in key[9:] else ('', '', '')
            low, high, decimals = (values.get(key) for key in ('tune_min', 'tune_max', 'tune_dp'))
            count = values.get('tune_count')
            if type(count) is int and 1 <= count <= 16:
                self.parameter_count = count
            if (slot_text.isascii() and slot_text.isdigit() and len(slot_text) <= 2 and name
                    and all(type(number) is int for number in (value, low, high, decimals))):
                slot = int(slot_text)
                if 0 <= slot < 16 and -RAW_OFFSET <= low <= value <= high < RAW_OFFSET and 0 <= decimals <= 5:
                    first = not self.slots
                    self.parameters[slot] = (name, value, low, high, decimals)
                    self.slots[name] = slot
                    self.picker.configure(values=tuple(self.slots))
                    if first:
                        self.picker.current(0)
                        self.select()
            return True
        return False

