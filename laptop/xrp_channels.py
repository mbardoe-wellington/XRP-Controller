"""Show the latest received value and robot timestamp for each named channel."""
import tkinter as tk
from tkinter import ttk

from xrp_channel_plot import MAX_TRACES, ChannelPlot

MAX_CHANNELS = 256
GRAPH_CHOICES = ('Off', 'Graph 1', 'Graph 2', 'Graph 3')


class ChannelTable:
    tuning = None

    def __init__(self, parent, on_save_change):
        tk.Label(parent, text='Data channels', font='TkHeadingFont').pack(anchor='w')
        self.status = tk.StringVar(master=parent)
        self.on_save_change = on_save_change
        tk.Label(parent, textvariable=self.status, anchor='w').pack(fill='x', pady=(2, 6))
        frame = ttk.Frame(parent)
        frame.pack(fill='x')

        style = ttk.Style(parent)
        style.configure('Channels.Treeview.Heading', font='TkHeadingFont')
        self.table = ttk.Treeview(frame, style='Channels.Treeview', columns=('channel', 'value', 'robot_ms', 'graph', 'save', 'edit'),
                                  displaycolumns=('channel', 'value', 'edit', 'robot_ms', 'graph', 'save'),
                                  show='headings', selectmode='none', height=4, takefocus=False)
        self.table.heading('channel', text='Variable')
        self.table.heading('value', text='Latest value')
        self.table.heading('edit', text='Tune')
        self.table.column('edit', width=55, minwidth=50, stretch=False, anchor='center')
        self.table.heading('robot_ms', text='Time (ms)')
        self.table.heading('graph', text='Graph')
        self.table.heading('save', text='Save')
        self.table.column('channel', width=103, minwidth=72)
        self.table.column('value', width=73, minwidth=63, anchor='e')
        self.table.column('robot_ms', width=88, minwidth=85, anchor='e')
        self.table.column('graph', width=68, minwidth=68, anchor='center', stretch=False)
        self.table.column('save', width=42, minwidth=42, anchor='center', stretch=False)
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.table.yview)
        def on_scroll(first, last):
            scrollbar.set(first, last)
            if self.tuning:
                self.tuning.position()

        self.table.config(yscrollcommand=on_scroll)
        scrollbar.pack(side='right', fill='y')
        self.table.pack(side='left', fill='both', expand=True)

        self.plot_hint = tk.StringVar(master=parent)
        tk.Label(parent, textvariable=self.plot_hint, anchor='w').pack(fill='x', pady=(3, 0))
        self.plot = ChannelPlot(parent)
        self.table.bind('<Button-1>', self.handle_cell_click)
        self.graph_choice = tk.IntVar(master=parent)
        self.graph_menu = tk.Menu(self.table, tearoff=False)

        self.rows = {}
        self.assignments = {}
        self.saved = {}
        self.saving_locked = False
        self.pending = {}
        self.reset()

    def reset(self):
        """Start a fresh display for each connection, including another robot."""
        children = self.table.get_children()
        if children:
            self.table.delete(*children)
        self.graph_menu.unpost()
        self.rows.clear()
        self.assignments.clear()
        self.saved.clear()
        self.saving_locked = False
        self.pending.clear()
        self.samples_received = 0
        self.disconnected = False
        self.limit_reached = False
        self.plot.reset()
        self.plot_hint.set('Choose a graph in each row. Matching numbers share an axis.')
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
            self.plot.record(robot_ms, name, value)

    def handle_cell_click(self, event):
        row = self.table.identify_row(event.y)
        if not row or self.table.identify_region(event.x, event.y) != 'cell':
            return
        column = self.table.identify_column(event.x)
        name = self.table.set(row, 'channel')
        if column == '#3' and self.tuning:
            if self.tuning.action(name) == 'Apply':
                self.tuning.apply()
            else:
                self.tuning.edit(name)
            return 'break'
        if column == '#6':
            self.toggle_saved(name)
            return 'break'
        if column == '#5':
            self.open_graph_dropdown(row, name)
            return 'break'

    def toggle_saved(self, name):
        if self.saving_locked or name == 'robot_time_ms' or name not in self.rows:
            return
        if name in self.saved:
            del self.saved[name]
        else:
            self.saved[name] = None
        self.table.set(self.rows[name], 'save', self.save_cell(name))
        self.on_save_change()

    def save_cell(self, name):
        if name == 'robot_time_ms':
            return '—'
        return '☑' if name in self.saved else '☐'

    def open_graph_dropdown(self, row, name):
        self.graph_choice.set(self.assignments.get(name, 0))
        self.graph_menu.delete(0, 'end')
        for graph, label in enumerate(GRAPH_CHOICES):
            full = sum(number == graph for number in self.assignments.values()) >= MAX_TRACES
            available = graph == 0 or not full or self.graph_choice.get() == graph
            self.graph_menu.add_radiobutton(
                label=label if available else f'{label} (full)',
                variable=self.graph_choice, value=graph,
                state='normal' if available else 'disabled',
                command=lambda choice=graph: self.assign_graph(name, choice)
            )
        x, y, _, height = self.table.bbox(row, 'graph')
        try:
            self.graph_menu.tk_popup(self.table.winfo_rootx() + x,
                                     self.table.winfo_rooty() + y + height)
        finally:
            self.graph_menu.grab_release()

    def assign_graph(self, name, graph):
        if name not in self.rows or not 0 <= graph < len(GRAPH_CHOICES):
            return
        if graph and self.assignments.get(name) != graph:
            if sum(number == graph for number in self.assignments.values()) >= MAX_TRACES:
                return
        if graph:
            self.assignments[name] = graph
        else:
            self.assignments.pop(name, None)

        row = self.rows[name]
        if self.table.exists(row):
            self.table.set(row, 'graph', self.graph_cell(name))
        groups = {}
        for channel, number in self.assignments.items():
            groups.setdefault(number, []).append(channel)
        self.plot.set_groups(groups)

    def graph_cell(self, name):
        return GRAPH_CHOICES[self.assignments.get(name, 0)] + ' ▾'

    def mark_disconnected(self):
        self.disconnected = True
        for row in self.rows.values():
            if not self.table.exists(row):
                continue
            self.table.set(row, 'edit', '')

    def render(self):
        """Update only changed rows, once per Tkinter refresh."""
        for name, (value, robot_ms) in self.pending.items():
            row = self.rows[name]
            cells = (name, str(value), str(robot_ms), self.graph_cell(name), self.save_cell(name),
                     self.tuning.action(name) if self.tuning else '')
            if self.table.exists(row):
                self.table.item(row, values=cells)
            else:
                self.table.insert('', 'end', iid=row, values=cells)
        self.pending.clear()
        if self.plot.groups:
            self.plot.schedule_redraw()

        if self.disconnected:
            status = 'Disconnected. Showing last received values.'
        elif not self.rows:
            status = 'Waiting for a named sample from the robot.'
        else:
            status = f'{len(self.rows)} channels · {self.samples_received} samples received'
            if self.limit_reached:
                status += ' · Channel limit reached'
        self.status.set(status)
