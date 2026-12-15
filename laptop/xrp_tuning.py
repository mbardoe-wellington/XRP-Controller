
"""Discover and edit the numeric parameters explicitly exposed by the robot."""
import math
import secrets
from tkinter import ttk

RAW_OFFSET = 0x80000
TIMEOUT_MS = 3500


class InlineTuning:
    def __init__(self, channels, send_command):
        self.channels = channels
        self.table = channels.table
        self.status = channels.plot_hint
        self.send_command = send_command
        self.parameters = {}
        self.slots = {}
        self.pending = None
        self.timer = None
        self.name = None
        self.request_id = secrets.randbelow(65535)
        self.entry = ttk.Entry(self.table, justify='right')
        self.entry.bind('<Return>', self.submit_entry)
        self.entry.bind('<Escape>', self.cancel)
        self.table.bind('<Configure>', self.position, add='+')
        self.reset()

    def reset(self):
        self.finish('Choose a graph in each row. Matching numbers share an axis.')
        self.parameters.clear()
        self.slots.clear()
        self.changed = {}

    def action(self, name):
        if name == self.name:
            return 'Wait' if self.pending else 'Apply'
        return 'Edit' if name in self.slots else ''

    def position(self, event=None):
        if self.name is None or self.pending:
            return
        bounds = self.table.bbox(self.channels.rows[self.name], 'value')
        if bounds:
            x, y, width, height = bounds
            self.entry.place(x=x, y=y, width=width, height=height)
        else:
            self.entry.place_forget()

    def cancel(self, event=None):
        if not self.pending:
            self.finish('')
        return 'break'

    def edit(self, name):
        if self.pending or name not in self.slots or self.channels.disconnected:
            return
        self.cancel()
        self.name = name
        slot = self.slots[name]
        _, value, low, high, decimals = self.parameters[slot]
        factor = 10 ** decimals
        self.entry.delete(0, 'end')
        self.entry.insert(0, f'{value / factor:.{decimals}f}')
        self.status.set(f'Range: {low / factor:g} to {high / factor:g}')
        self.table.set(self.channels.rows[name], 'edit', 'Apply')
        self.position()
        self.entry.focus_set()
        self.entry.selection_range(0, 'end')

    def submit_entry(self, event):
        self.apply()
        return 'break'

    def apply(self):
        slot = self.slots.get(self.name)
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
        self.entry.place_forget()
        self.table.focus_set()
        self.table.set(self.channels.rows[self.name], 'edit', 'Wait')
        self.status.set('Waiting for the XRP to confirm…')
        self.timer = self.table.after(TIMEOUT_MS, self.expire)

    def expire(self):
        self.timer = None
        self.finish('No confirmation from the XRP')

    def finish(self, message):
        self.send_command(b'')
        if self.timer is not None:
            self.table.after_cancel(self.timer)
            self.timer = None
        self.pending = None
        if self.name is not None:
            row = self.channels.rows.get(self.name)
            if row is not None and self.table.exists(row):
                self.table.set(row, 'edit', 'Edit')
            self.entry.place_forget()
            if self.entry.focus_get() == self.entry:
                self.table.focus_set()
            self.name = None
        self.status.set(message)

    def csv_values(self):
        values = {}
        for slot in sorted(self.parameters):
            name, raw, _, _, decimals = self.parameters[slot]
            values[name] = f'{raw / 10 ** decimals:.{decimals}f}'
        return values

    def consume(self, values):
        """Return True when this sample belongs to the tuning protocol."""
        self.changed = {}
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
                        self.changed[name] = value / 10 ** decimals
                        self.finish('')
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
            if (slot_text.isascii() and slot_text.isdigit() and len(slot_text) <= 2 and name
                    and all(type(number) is int for number in (value, low, high, decimals))):
                slot = int(slot_text)
                if 0 <= slot < 16 and -RAW_OFFSET <= low <= value <= high < RAW_OFFSET and 0 <= decimals <= 5:
                    self.parameters[slot] = (name, value, low, high, decimals)
                    self.slots[name] = slot
                    self.changed[name] = value / 10 ** decimals
            return True
        return False
