"""Tkinter live plots for numeric XRP telemetry."""
from collections import deque
import tkinter as tk

PLOT_WINDOW_SECONDS = 30
PLOT_GAP_SECONDS = 1
PLOT_MAX_SAMPLES = 512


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
