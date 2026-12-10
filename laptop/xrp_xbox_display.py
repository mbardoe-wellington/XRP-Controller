"""Compact local Xbox input monitor for the driver station."""
import tkinter as tk


class XboxDisplay(tk.Canvas):
    def __init__(self, parent, learn_paddle=None):
        super().__init__(parent, width=212, height=94, highlightthickness=0,
                         background=parent.cget('background'))
        self.create_polygon(23, 20, 36, 11, 66, 11, 80, 17, 131, 17, 146, 11,
                            176, 11, 191, 22, 205, 73, 203, 89, 192, 92, 167, 67,
                            148, 62, 64, 62, 44, 67, 21, 92, 9, 88, 8, 75,
                            smooth=True, fill='#263346', outline='#182331')
        self.buttons = {}
        self.triggers = {}
        for side, x in [('LEFT', 42), ('RIGHT', 144)]:
            self.create_rectangle(x, 1, x+26, 6, fill='#718197', outline='')
            self.triggers[side] = self.create_rectangle(x, 1, x, 6, fill='#16b8ac', outline='')
            self.buttons[side+'SHOULDER'] = self.create_rectangle(
                x-2, 9, x+28, 14, fill='#495a70', outline='')
        self.sticks = []
        for side, x, y in [('LEFT', 51, 34), ('RIGHT', 138, 53)]:
            self.create_oval(x-13, y-13, x+13, y+13, fill='#111c2a', outline='#8393a8')
            dot = self.create_oval(x-5, y-5, x+5, y+5, fill='#bfd1dd', outline='')
            self.sticks.append((side, x, y, dot))
        for key, x, y in [('Y',166,22), ('X',153,35), ('B',179,35), ('A',166,48)]:
            self.buttons[key] = self.create_oval(x-7,y-7,x+7,y+7,fill='#495a70',outline='')
            self.create_text(x,y,text=key,fill='white',font=('Arial',8,'bold'))
        for key, x, y in [('UP',79,46),('DOWN',79,62),('LEFT',71,54),('RIGHT',87,54)]:
            self.buttons['DPAD_'+key] = self.create_rectangle(x-4,y-4,x+4,y+4,outline='')
        for label, x in [('L4', 28), ('R4', 185)]:
            self.buttons[label] = self.create_rectangle(x-10, 64, x+10, 78, outline='')
            text = self.create_text(x, 71, text=label, fill='white', font=('Arial', 8, 'bold'))
            if learn_paddle is not None:
                for item in (self.buttons[label], text):
                    self.tag_bind(item, '<Button-1>', lambda event, key=label: learn_paddle(key))
        self.render({}, set())

    def render(self, axes, held):
        for key, item in self.buttons.items():
            self.itemconfigure(item, fill='#008977' if key in held else '#495a70')
        for side, x, y, dot in self.sticks:
            dx = axes.get(side+'X', 0) * 8
            dy = axes.get(side+'Y', 0) * 8
            self.coords(dot, x+dx-5, y+dy-5, x+dx+5, y+dy+5)
            self.itemconfigure(dot, fill='#26dfc3' if side+'STICK' in held else '#bfd1dd')
        for side, bar in self.triggers.items():
            x = self.coords(bar)[0]
            self.coords(bar, x, 1, x+26*axes.get('TRIGGER'+side, 0), 6)
