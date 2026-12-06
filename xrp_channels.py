"""Show the latest received value and robot timestamp for each named channel."""
import tkinter as tk
from tkinter import ttk

MAX_CHANNELS = 256


class ChannelTable:
    def __init__(self, parent):
        tk.Label(parent, text='Data channels', font='TkHeadingFont').pack(anchor='w')
        self.status = tk.StringVar(master=parent)
        tk.Label(parent, textvariable=self.status, anchor='w').pack(fill='x', pady=(2, 6))
        frame = ttk.Frame(parent)
        frame.pack(fill='both', expand=True)

        self.table = ttk.Treeview(frame, columns=('channel', 'value', 'robot_ms'),
                                  show='headings', selectmode='browse', takefocus=False)
        self.table.heading('channel', text='Variable')
        self.table.heading('value', text='Latest value')
        self.table.heading('robot_ms', text='Robot time (ms)')
        self.table.column('channel', width=140, minwidth=95)
        self.table.column('value', width=105, minwidth=80, anchor='e')
        self.table.column('robot_ms', width=110, minwidth=95, anchor='e')
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.table.yview)
        self.table.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.table.pack(side='left', fill='both', expand=True)

        self.rows = {}
        self.pending = {}
        self.reset()

    def reset(self):
        """Start a fresh display for each connection, including another robot."""
        children = self.table.get_children()
        if children:
            self.table.delete(*children)
        self.rows.clear()
        self.pending.clear()
        self.samples_received = 0
        self.disconnected = False
        self.limit_reached = False
        self.render()

    def accept_sample(self, robot_ms, values):
        if self.disconnected:
            return
        self.samples_received += 1
        for name, value in values.items():
            if name not in self.rows:
                if len(self.rows) >= MAX_CHANNELS:
                    self.limit_reached = True
                    continue
                # Use an internal row ID so arbitrary channel names remain display text.
                self.rows[name] = str(len(self.rows))
            self.pending[name] = (value, robot_ms)

    def mark_disconnected(self):
        self.disconnected = True

    def render(self):
        """Update only changed rows, once per Tkinter refresh."""
        for name, (value, robot_ms) in self.pending.items():
            row = self.rows[name]
            cells = (name, str(value), str(robot_ms))
            if self.table.exists(row):
                self.table.item(row, values=cells)
            else:
                self.table.insert('', 'end', iid=row, values=cells)
        self.pending.clear()

        if self.disconnected:
            status = 'Disconnected. Showing last received values.'
        elif not self.rows:
            status = 'Waiting for a named sample from the robot.'
        else:
            status = f'{len(self.rows)} channels · {self.samples_received} samples received'
            if self.limit_reached:
                status += ' · Channel limit reached'
        self.status.set(status)
