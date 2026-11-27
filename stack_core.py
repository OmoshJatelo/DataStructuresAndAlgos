"""Core logic for the candy dispenser: a resizable stack and a damped spring.

No GUI code lives here, so this file can be tested and explained on its own.
"""

from dataclasses import dataclass


class StackEmptyError(Exception):
    """Raised when pop() or top() is called on an empty stack."""


@dataclass
class Candy:
    name: str
    color: str
    # Animation state (used by the GUI only): how many pixels above its
    # resting place the candy currently is, and its falling speed.
    fall_y: float = 0.0
    fall_v: float = 0.0


class CandyStack:
    """Stack (LIFO) on a dynamic array that grows and shrinks.

    Growth:  when push() finds the array full, allocate an array of twice
             the size and copy the elements across.
    Shrink:  when pop() leaves the stack a quarter full (or less), halve the
             array, but never go below the starting capacity. Shrinking at
             1/4 instead of 1/2 stops a push/pop pair on the boundary from
             triggering a resize every time (thrashing).

    Complexity:
        top, pop*, is_empty, length ... O(1)
        push ........................ O(1) amortized, O(n) worst case
        (* pop is O(1) amortized for the same reason as push)
        space ....................... O(n), at most 4n slots allocated

    `resize_count` and `copy_count` record how much resizing has happened,
    which lets you check the amortized analysis empirically.
    """

    def __init__(self, capacity=4):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self._min_capacity = capacity
        self._items = [None] * capacity
        self._top = -1  # index of the top element, -1 when empty
        self.resize_count = 0
        self.copy_count = 0

    # ------------------------------------------------------------ resizing
    def _resize(self, new_capacity):
        new_items = [None] * new_capacity
        for i in range(self._top + 1):
            new_items[i] = self._items[i]
        self._items = new_items
        self.resize_count += 1
        self.copy_count += self._top + 1

    # ----------------------------------------------------------- operations
    def push(self, candy):
        if self.is_full():
            self._resize(2 * len(self._items))
        self._top += 1
        self._items[self._top] = candy

    def pop(self):
        if self.is_empty():
            raise StackEmptyError("Stack is empty")
        candy = self._items[self._top]
        self._items[self._top] = None  # drop the reference
        self._top -= 1
        cap = len(self._items)
        if cap > self._min_capacity and self.length() <= cap // 4:
            self._resize(max(self._min_capacity, cap // 2))
        return candy

    def top(self):
        if self.is_empty():
            raise StackEmptyError("Stack is empty")
        return self._items[self._top]

    def is_empty(self):
        return self._top == -1

    def is_full(self):
        """True when the next push will have to grow the array."""
        return self._top == len(self._items) - 1

    def length(self):
        return self._top + 1

    def capacity(self):
        return len(self._items)

    def __iter__(self):
        """Yield candies from bottom to top (used for drawing)."""
        for i in range(self._top + 1):
            yield self._items[i]


class Spring:
    """A damped spring following Hooke's law.

    force = -k * (height - target) - damping * velocity

    `height` is the spring's current length, `target` is the length it wants
    to settle at (shorter when more candies are sitting on it). Because the
    damping is lower than critical, the spring overshoots and wobbles before
    it settles, which is what gives the bouncy look.
    """

    def __init__(self, rest_height, k=140.0, damping=7.0):
        self.height = rest_height
        self.velocity = 0.0
        self.k = k
        self.damping = damping

    def step(self, target, dt):
        force = -self.k * (self.height - target) - self.damping * self.velocity
        self.velocity += force * dt          # mass = 1
        self.height += self.velocity * dt

    def kick(self, dv):
        """Add an instant change in velocity (e.g. a candy landing)."""
        self.velocity += dv

    def is_settled(self, target, eps=0.05):
        return abs(self.height - target) < eps and abs(self.velocity) < eps