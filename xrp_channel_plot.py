
"""Live numerical plots driven by the robot sample timestamp."""
from collections import deque
import tkinter as tk
from tkinter import ttk

COLORS = ('#1559ae', '#9d3d15', '#6443a9', '#11735b')
MAX_TRACES = len(COLORS)
MAX_POINTS = 600
HISTORY_MS = 60_000


class ChannelPlot:
    def __init__(self, parent):
        self.history = {}
        self.latest_ms = 0
        self.groups = {}
        self.redraw_job = None

        toolbar = ttk.Frame(parent)
        toolbar.pack(fill='x', pady=(6, 3))
        ttk.Label(toolbar, text='Live plots', font='TkHeadingFont').pack(side='left')
        self.window = tk.StringVar(master=parent, value='30 s')
        picker = ttk.Combobox(toolbar, textvariable=self.window, values=('10 s', '30 s', '60 s'),
                              state='readonly', width=5, takefocus=False)
        picker.pack(side='right')
        ttk.Label(toolbar, text='Time window').pack(side='right', padx=(0, 6))
        picker.bind('<<ComboboxSelected>>', self.schedule_redraw)

        self.canvas = tk.Canvas(parent, height=230, background='#ffffff',
                                highlightthickness=1, highlightbackground='#bdc7d4',
                                takefocus=False)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Configure>', self.schedule_redraw)

    def reset(self):
        self.history.clear()
        self.latest_ms = 0
        self.set_groups({})

    def record(self, robot_ms, name, value):
        self.latest_ms = max(self.latest_ms, robot_ms)
        if name not in self.history:
            self.history[name] = deque(maxlen=MAX_POINTS)
        points = self.history[name]
        points.append((robot_ms, value))
        while points and points[0][0] < self.latest_ms - HISTORY_MS:
            points.popleft()

    def set_groups(self, groups):
        self.groups = groups
        self.schedule_redraw()

    def schedule_redraw(self, event=None):
        if self.redraw_job is None:
            self.redraw_job = self.canvas.after(100, self.redraw)

    def redraw(self):
        self.redraw_job = None
        canvas = self.canvas
        canvas.delete('all')
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 200 or height < 100:
            return
        if not self.groups:
            canvas.create_text(width / 2, height / 2, text='Use the Graph dropdowns to add variables.',
                               fill='#334155')
            return

        window_ms = int(self.window.get().split()[0]) * 1000
        end = max(window_ms, self.latest_ms)
        start = end - window_ms
        left, right = 68, width - 20
        panel_height = (height - 29) / len(self.groups)
        for index, (graph, names) in enumerate(sorted(self.groups.items())):
            traces = [
                (name, [(stamp, value) for stamp, value in self.history.get(name, ())
                        if start <= stamp <= end])
                for name in names
            ]
            self.draw_panel(graph, traces, left, right, index * panel_height + 4,
                            panel_height, start, window_ms)
        for index in range(5):
            x = left + (right - left) * index / 4
            seconds = (start + window_ms * index / 4) / 1000
            canvas.create_text(x, height - 21, text=f'{seconds:.1f}', fill='#334155')
        canvas.create_text((left + right) / 2, height - 8, text='Robot time (s)', fill='#334155')

    def draw_panel(self, graph, traces, left, right, y, height, start, window_ms):
        canvas = self.canvas
        canvas.create_text(left - 5, y + 6, text=f'Graph {graph}', anchor='e',
                           fill='#334155', font='TkHeadingFont')
        slot = (right - left) / len(traces)
        for index, (name, _) in enumerate(traces):
            x = left + index * slot
            color = COLORS[index]
            canvas.create_line(x, y + 6, x + 10, y + 6, fill=color, width=2)
            max_chars = max(3, int((slot - 16) / 9))
            label = name if len(name) <= max_chars else name[:max_chars - 1] + '…'
            canvas.create_text(x + 14, y + 6, text=label, anchor='w', fill=color)
        top, bottom = y + 16, y + height - 7
        if bottom <= top:
            return
        for index in range(5):
            x = left + (right - left) * index / 4
            canvas.create_line(x, top, x, bottom, fill='#e0e6ee')
        for grid_y in (top, (top + bottom) / 2, bottom):
            canvas.create_line(left, grid_y, right, grid_y, fill='#e0e6ee')
        values = [value for _, points in traces for _, value in points]
        if not values:
            canvas.create_text((left + right) / 2, (top + bottom) / 2,
                               text='No samples in this time window', fill='#334155')
            return

        low, high = min(values), max(values)
        if low == high:
            canvas.create_text(left - 5, (top + bottom) / 2, text=f'{low:.4g}',
                               anchor='e', fill='#334155')
        else:
            canvas.create_text(left - 5, top, text=f'{high:.4g}', anchor='e', fill='#334155')
            canvas.create_text(left - 5, bottom, text=f'{low:.4g}', anchor='e', fill='#334155')

        # Scale before subtracting when opposite-sign finite floats could overflow.
        scale = max(abs(low), abs(high), 1)
        normalized_low = low / scale
        span = high / scale - normalized_low
        for index, (_, points) in enumerate(traces):
            self.draw_trace(points, COLORS[index], left, right, top, bottom,
                            start, window_ms, scale, normalized_low, span)

    def draw_trace(self, points, color, left, right, top, bottom,
                   start, window_ms, scale, normalized_low, span):
        canvas = self.canvas
        coordinates = []
        for stamp, value in points:
            x = left + (stamp - start) * (right - left) / window_ms
            fraction = (value / scale - normalized_low) / span if span else 0.5
            coordinates.extend((x, bottom - fraction * (bottom - top)))
        if len(coordinates) == 2:
            x, y = coordinates
            canvas.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline='')
        elif coordinates:
            canvas.create_line(*coordinates, fill=color, width=2)


