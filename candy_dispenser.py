"""Spring-loaded candy dispenser with flexible capacity.

Run:  python3 candy_dispenser.py

push()    adds the selected candy on top; the spring compresses. If the
          underlying array is full it is doubled first.
pop()     removes the top candy and flings it out; the spring expands.
isEmpty / length / top report on the stack without changing it.
"""

import math
import tkinter as tk

from stack_core import Candy, CandyStack, Spring, StackEmptyError

# ---------------------------------------------------------------- settings
INITIAL_CAPACITY = 4

CANDIES = [
    ("Cherry", "#e63946"),
    ("Orange", "#f77f00"),
    ("Lemon", "#f4d35e"),
    ("Lime", "#6bbf59"),
    ("Blueberry", "#3a86ff"),
    ("Grape", "#8338ec"),
]

CANVAS_W, CANVAS_H = 360, 640
CX = CANVAS_W // 2          # centre x of tube / spring
BASE_Y = 570                # top of the base plate
TUBE_TOP = 60
TUBE_HALF_W = 78

CANDY_H = 30                # height each candy takes in the stack
REST_HEIGHT = 230           # spring height with no candies
MIN_HEIGHT = 60             # the spring approaches this but never reaches it
SQUASH_TAU = 10.0           # bigger = spring squashes more slowly per candy
PLATE_H = 8                 # platform on top of the spring

GRAVITY = 1400.0            # px/s^2 for falling candies
DROP_HEIGHT = 220.0         # candies start this far above their slot
LAND_KICK = 90.0            # downward kick given to the spring on landing
POP_KICK = 60.0             # upward kick given to the spring on pop

SCALE_EASE = 0.12           # how quickly the zoom follows its target
DT = 1 / 60                 # animation step
FRAME_MS = 16


def darken(hex_color, factor=0.7):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * factor), int(g * factor), int(b * factor))


def spring_target(landed):
    """Spring height with `landed` candies on it.

    Exponential decay toward MIN_HEIGHT: the first candies squash the spring
    a lot, later ones less and less, so any number of candies is possible
    and the height never goes negative.
    """
    return MIN_HEIGHT + (REST_HEIGHT - MIN_HEIGHT) * math.exp(-landed / SQUASH_TAU)


class FlyingCandy:
    """A popped candy being flung out of the tube (screen coordinates)."""

    def __init__(self, candy, x, y, scale):
        self.candy, self.x, self.y, self.scale = candy, x, y, scale
        self.vx, self.vy = 110.0, -520.0


class DispenserApp:
    def __init__(self, root):
        self.root = root
        root.title("Spring Candy Dispenser")
        root.resizable(False, False)

        self.stack = CandyStack(INITIAL_CAPACITY)
        self.spring = Spring(REST_HEIGHT)
        self.flying = []
        self.scale = 1.0
        self.highlight_frames = 0
        self.flash_frames = 0
        self.flash_text = ""
        self.selected = tk.IntVar(value=0)
        self.output = tk.StringVar(value="Ready. Pick a candy and push it in!")
        self.stats = tk.StringVar()
        self.output_label = None

        self._build_ui()
        self._update_stats()
        self._tick()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        self.canvas = tk.Canvas(self.root, width=CANVAS_W, height=CANVAS_H,
                                bg="#fdf6ec", highlightthickness=0)
        self.canvas.grid(row=0, column=0, rowspan=2)

        panel = tk.Frame(self.root, padx=16, pady=16)
        panel.grid(row=0, column=1, sticky="n")

        tk.Label(panel, text="Choose a candy", font=("Helvetica", 12, "bold")
                 ).pack(anchor="w")
        for i, (name, color) in enumerate(CANDIES):
            row = tk.Frame(panel)
            row.pack(anchor="w", pady=1)
            tk.Radiobutton(row, variable=self.selected, value=i).pack(side="left")
            tk.Label(row, bg=color, width=3).pack(side="left", padx=4)
            tk.Label(row, text=name).pack(side="left")

        tk.Label(panel, text="Operations", font=("Helvetica", 12, "bold")
                 ).pack(anchor="w", pady=(16, 4))
        buttons = [
            ("push()", self.do_push),
            ("pop()", self.do_pop),
            ("isEmpty()", self.do_is_empty),
            ("length()", self.do_length),
            ("top()", self.do_top),
        ]
        for text, cmd in buttons:
            tk.Button(panel, text=text, width=16, command=cmd).pack(pady=2)
        tk.Button(panel, text="push x10 (demo)", width=16,
                  command=self.do_push_many).pack(pady=(8, 2))

        tk.Label(panel, text="Result", font=("Helvetica", 12, "bold")
                 ).pack(anchor="w", pady=(16, 4))
        self.output_label = tk.Label(panel, textvariable=self.output,
                                     width=26, height=3, wraplength=190,
                                     justify="left", anchor="nw",
                                     relief="sunken", bg="white")
        self.output_label.pack()

        tk.Label(panel, text="Array stats", font=("Helvetica", 12, "bold")
                 ).pack(anchor="w", pady=(16, 4))
        tk.Label(panel, textvariable=self.stats, justify="left",
                 anchor="w", font=("Courier", 10)).pack(anchor="w")

    def _say(self, text, error=False):
        self.output.set(text)
        self.output_label.config(fg="#c1121f" if error else "#1b4332")

    def _update_stats(self):
        s = self.stack
        self.stats.set(f"length    {s.length()}\n"
                       f"capacity  {s.capacity()}\n"
                       f"resizes   {s.resize_count}\n"
                       f"copies    {s.copy_count}")

    def _announce_resize(self, old_cap):
        new_cap = self.stack.capacity()
        if new_cap == old_cap:
            return ""
        verb = "doubled" if new_cap > old_cap else "halved"
        self.flash_text = f"array {verb}: {old_cap} -> {new_cap}"
        self.flash_frames = 90
        return f"\n(array {verb}: {old_cap} -> {new_cap})"

    # ----------------------------------------------------------- operations
    def do_push(self, candy_index=None):
        if candy_index is None:
            candy_index = self.selected.get()
        name, color = CANDIES[candy_index]
        old_cap = self.stack.capacity()
        self.stack.push(Candy(name, color, fall_y=DROP_HEIGHT))
        note = self._announce_resize(old_cap)
        self._say(f"push({name}) -> length {self.stack.length()}{note}")
        self._update_stats()

    def do_push_many(self, i=0):
        if i >= 10:
            return
        self.do_push(i % len(CANDIES))
        self.root.after(150, lambda: self.do_push_many(i + 1))

    def do_pop(self):
        try:
            top = self.stack.top()
        except StackEmptyError:
            self._say("pop() failed: stack is empty", error=True)
            return
        x, y = self._to_screen(CX, self._slot_bottom(self.stack.length() - 1, top))
        old_cap = self.stack.capacity()
        candy = self.stack.pop()
        self.flying.append(FlyingCandy(candy, x, y, self.scale))
        self.spring.kick(POP_KICK)
        note = self._announce_resize(old_cap)
        self._say(f"pop() -> {candy.name}{note}")
        self._update_stats()

    def do_is_empty(self):
        self._say(f"isEmpty() -> {self.stack.is_empty()}")

    def do_length(self):
        self._say(f"length() -> {self.stack.length()}")

    def do_top(self):
        try:
            candy = self.stack.top()
        except StackEmptyError:
            self._say("top() failed: stack is empty", error=True)
            return
        self.highlight_frames = 60
        self._say(f"top() -> {candy.name} (not removed)")

    # -------------------------------------------------------------- physics
    def _landed_count(self):
        return sum(1 for c in self.stack if c.fall_y <= 0)

    def _target_height(self):
        return spring_target(self._landed_count())

    def _plate_top(self):
        """World y of the top of the platform (unscaled coordinates)."""
        return BASE_Y - self.spring.height - PLATE_H

    def _slot_bottom(self, index, candy):
        """World y of the bottom edge of the candy at `index`."""
        return self._plate_top() - index * CANDY_H - candy.fall_y

    def _target_scale(self):
        """Zoom factor that keeps the whole stack inside the tube."""
        needed = (self._target_height() + PLATE_H
                  + (self.stack.length() + 1) * CANDY_H)
        available = BASE_Y - TUBE_TOP - 10
        return min(1.0, available / needed)

    def _to_screen(self, x, y):
        """Zoom about the bottom-centre of the tube."""
        s = self.scale
        return CX + (x - CX) * s, BASE_Y - (BASE_Y - y) * s

    def _update(self):
        # Falling candies
        for candy in self.stack:
            if candy.fall_y > 0:
                candy.fall_v += GRAVITY * DT
                candy.fall_y -= candy.fall_v * DT
                if candy.fall_y <= 0:
                    candy.fall_y = 0
                    candy.fall_v = 0
                    self.spring.kick(-LAND_KICK)   # landing thump

        # Spring and zoom
        self.spring.step(self._target_height(), DT)
        self.scale += (self._target_scale() - self.scale) * SCALE_EASE

        # Popped candies
        for f in self.flying:
            f.vy += GRAVITY * 0.6 * DT
            f.x += f.vx * DT
            f.y += f.vy * DT
        self.flying = [f for f in self.flying if f.y < CANVAS_H + 40]

        if self.highlight_frames > 0:
            self.highlight_frames -= 1
        if self.flash_frames > 0:
            self.flash_frames -= 1

    # -------------------------------------------------------------- drawing
    def _draw(self):
        c = self.canvas
        c.delete("all")

        # Tube (glass)
        c.create_rectangle(CX - TUBE_HALF_W, TUBE_TOP, CX + TUBE_HALF_W, BASE_Y,
                           fill="#e8f4f8", outline="#7aa3b8", width=3)
        # Base
        c.create_rectangle(CX - TUBE_HALF_W - 14, BASE_Y, CX + TUBE_HALF_W + 14,
                           BASE_Y + 22, fill="#5c4033", outline="")

        self._draw_spring()

        # Platform on top of spring
        plate = self._plate_top()
        x0, y0 = self._to_screen(CX - TUBE_HALF_W + 4, plate)
        x1, y1 = self._to_screen(CX + TUBE_HALF_W - 4, plate + PLATE_H)
        c.create_rectangle(x0, y0, x1, y1, fill="#8d99ae", outline="#2b2d42")

        # Candies in the stack
        top_index = self.stack.length() - 1
        blink = self.highlight_frames > 0 and (self.highlight_frames // 6) % 2 == 0
        for i, candy in enumerate(self.stack):
            x, y = self._to_screen(CX, self._slot_bottom(i, candy))
            self._draw_candy(x, y, candy.color, self.scale,
                             highlight=(blink and i == top_index))

        # Popped candies (drawn over everything)
        for f in self.flying:
            self._draw_candy(f.x, f.y, f.candy.color, f.scale)

        # Header
        n, cap = self.stack.length(), self.stack.capacity()
        c.create_text(CX, 24, text=f"{n} candies  |  capacity {cap}",
                      font=("Helvetica", 13, "bold"), fill="#2b2d42")
        if self.flash_frames > 0:
            c.create_text(CX, 44, text=self.flash_text,
                          font=("Helvetica", 11, "bold"),
                          fill="#e76f51" if (self.flash_frames // 8) % 2 == 0
                          else "#2b2d42")

    def _draw_spring(self):
        coils = 10
        h = self.spring.height
        step = h / (coils * 2)
        pts = [CX, BASE_Y]
        for i in range(1, coils * 2):
            pts += [CX + (36 if i % 2 else -36), BASE_Y - i * step]
        pts += [CX, BASE_Y - h]
        screen = []
        for j in range(0, len(pts), 2):
            screen += self._to_screen(pts[j], pts[j + 1])
        self.canvas.create_line(*screen, fill="#6c757d",
                                width=max(2, round(4 * self.scale)),
                                joinstyle="round")

    def _draw_candy(self, cx, bottom_y, color, s, highlight=False):
        c = self.canvas
        h = (CANDY_H - 4) * s
        w = 56 * s
        cy = bottom_y - h / 2 - 2 * s
        dark = darken(color)
        line = max(1, round(2 * s))
        if s > 0.3:  # skip the fine detail when zoomed far out (speed)
            for sign in (-1, 1):
                x0 = cx + sign * w / 2
                x1 = cx + sign * (w / 2 + 14 * s)
                c.create_polygon(x0, cy, x1, cy - 9 * s, x1, cy + 9 * s,
                                 fill=dark, outline="")
        c.create_oval(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2,
                      fill=color, outline="black" if highlight else dark,
                      width=max(2, round(4 * s)) if highlight else line)
        if s > 0.5:
            c.create_oval(cx - w / 4, cy - h / 3, cx, cy - h / 8,
                          fill="white", outline="", stipple="gray50")

    # ----------------------------------------------------------------- loop
    def _tick(self):
        self._update()
        self._draw()
        self.root.after(FRAME_MS, self._tick)


def main():
    root = tk.Tk()
    DispenserApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()