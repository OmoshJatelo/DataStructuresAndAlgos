# Spring Candy Dispenser: Design Decisions

A candy dispenser built as a **stack** (push, pop, top, isEmpty, length) on a
**resizable array**, drawn as a **damped spring** that compresses when candies
are pushed and expands when they are popped.

This document explains every algorithmic decision, the alternatives I
rejected, and why.

---

## 1. Files and how to run

| File | Purpose |
|---|---|
| `stack_core.py` | The data structure (`CandyStack`) and the spring physics (`Spring`). No GUI code, so it can be tested and explained alone. |
| `candy_dispenser.py` | The tkinter GUI: buttons, drawing, animation. |
| `test_stack.py` | Unit tests for the stack and the spring. |

```
sudo apt install python3-tk        # Ubuntu only, once
python3 candy_dispenser.py         # run the dispenser
python3 -m unittest test_stack -v  # run the tests
```

---

## 2. Choice of abstract data type: a stack

**Decision:** LIFO stack.

**Why:** The assignment asks for `push`, `pop`, `top`, `isEmpty` and `length`,
which is the stack interface. It also matches the physical picture: candies
sit on a spring, you can only add to or remove from the top, and the last
candy in is the first one out.

**Alternatives rejected:**
- *Queue (FIFO):* would remove from the bottom, which makes no sense with a
  spring underneath.
- *Deque or list with random access:* more power than the problem needs.
  Restricting the interface to the five stack operations makes the behaviour
  easy to reason about and to prove correct.

---

## 3. Choice of underlying structure: a dynamic array

The stack needs flexible capacity (you can keep pushing when it is "full").
Four ways to implement that:

| Option | `push` | `pop` | Handles "full"? | Why I did not choose it |
|---|---|---|---|---|
| Fixed-size array | O(1) | O(1) | No, it overflows | Fails the flexibility requirement. |
| Singly linked list | O(1) worst case | O(1) worst case | Yes | See below. |
| Python's built-in `list` (`append`/`pop`) | O(1) amortized | O(1) amortized | Yes | It hides the algorithm. The point of the assignment is to show how it works. |
| **Dynamic array (mine)** | **O(1) amortized** | **O(1) amortized** | **Yes** | **Chosen.** |

**Why a dynamic array rather than a linked list?** The linked list has the
better worst case, since no single operation is O(n), and I want to be honest
about that. I chose the array because:
- **Memory:** a linked list stores a pointer per candy on top of the candy
  itself. The array stores only the candies, plus some spare slots.
- **Locality:** array elements are contiguous in memory, so iterating (which
  the GUI does every frame to draw) is cache-friendly. Linked nodes are
  scattered.
- **Allocation cost:** a linked list allocates one object per push. The array
  allocates rarely, in big chunks.
- **Simplicity:** the top is just an index (`_top`), and `length()` is
  `_top + 1`.
- **It shows more:** growth and shrinking policy lets me demonstrate amortized
  analysis, which is the interesting part of the course.

The linked list wins only if a single slow push cannot be tolerated (for
example, a real-time system). A candy dispenser has no such requirement.

---

## 4. Growth policy: double when full

**Decision:** when `push()` finds the array full, allocate a new array of
**twice** the size, copy the elements, then push.

**Alternatives:**

| Growth rule | Total copying over n pushes | Amortized cost per push |
|---|---|---|
| Add a constant c (e.g. +5) | about n²/(2c) | O(n), linear |
| Multiply by 1.5 | on the order of 2n | O(1) |
| **Multiply by 2** | **less than 2n** | **O(1)** |

**Proof that doubling gives O(1) amortized (aggregate method).**
Starting capacity is 4. Resizes happen at sizes 4, 8, 16, ..., up to the last
size below n, and each copies as many elements as the old capacity:

```
total copies = 4 + 8 + 16 + ... + 2^k    (where 2^k < n)
             < 2 * 2^k  <  2n            (a geometric series is dominated by its last term)
```

So n pushes cost at most n (the pushes themselves) + 2n (the copies) = 3n
operations, which is **at most 3 operations per push, a constant**.

**Measured:** pushing 1000 candies triggers 8 resizes and 1020 element
copies, about 1.02 copies per push. The test
`test_amortized_copies_are_linear` asserts that copies stay below 2n.

**Why not add a constant?** Each resize copies everything, and resizes happen
every c pushes, so the total is quadratic. That is the classic mistake this
design avoids.

**Why 2 and not 1.5?** The growth factor trades time against space. A bigger
factor means fewer copies but more wasted space. At factor 2 the array can be
up to 50% empty right after growing. Factor 1.5 wastes less but copies about
twice as much overall. I chose 2 because it is the textbook standard, the
proof is clean, and the space cost is acceptable here.

**Honest worst case:** the single push that triggers a resize costs O(n).
That is why the correct claim in the report is "`push` is O(1) **amortized**,
O(n) worst case", not "O(1)".

---

## 5. Shrink policy: halve at one quarter full

**Decision:** after a `pop()`, if `length <= capacity / 4` (and capacity is
above the starting capacity of 4), halve the capacity.

**Why shrink at all?** Without shrinking, pushing 1,000,000 candies and
popping them all would leave a million-slot array allocated forever. Shrinking
keeps space proportional to the actual number of candies.

**Why one quarter and not one half? (thrashing)**
Suppose I shrank at half full. Take an array of capacity 8 holding 4 candies:
- pop gives 3 candies, which is at most half of 8, so shrink to 4. The array
  is now full.
- push now finds it full, so double to 8.
- pop shrinks again, push doubles again, and so on.

Every operation would cost O(n). That is **thrashing**. Shrinking at a
quarter leaves a gap:
- After a shrink the array is at most **half** full (cap/4 candies in cap/2
  slots).
- To grow again you need to fill the other half, so about cap/4 more pushes.
- To shrink again you need to drop to a quarter, so about cap/8 more pops.

So at least a constant fraction of cap operations happen between any two
resizes, and each resize costs O(cap). The cost spreads out to **O(1)
amortized for `pop` too**. The test `test_no_thrashing_on_boundary` pushes and
pops 20 times right at the boundary and checks that no resize happens.

**Space bound:** because shrinking happens at a quarter, the allocated
capacity is never more than **4n** (except for the minimum-capacity floor).
Space is O(n).

**Minimum capacity:** the array never shrinks below its starting capacity (4).
This avoids pointless resizing churn for tiny stacks and avoids a zero-length
array.

---

## 6. Details inside the array implementation

- **`_top = -1` means empty.** The top candy is at index `_top`, so
  `length() = _top + 1`, `is_empty()` is `_top == -1`, and `top()` is
  `_items[_top]`. All are O(1) with no counters to keep in sync.
- **`pop()` sets the slot to `None`.** This drops the reference so the candy
  object can be garbage-collected, and no "ghost" element lingers in the
  array.
- **Errors are exceptions** (`StackEmptyError`), not special return values
  like `None` or `-1`. Candy objects are never `None`, but in general a
  sentinel return can be silently ignored by the caller, while an exception
  cannot. This is also the Pythonic convention.
- **`is_full()` is informational.** It means "the next push will cause a
  resize". It is not an error condition, because the stack never refuses a
  push.
- **`_resize` is private** and is the only place that allocates. It also
  counts `resize_count` and `copy_count`, which let the program (and the tests
  and the GUI stats panel) check the amortized analysis with real numbers.

---

## 7. Complexity summary

| Operation | Time | Notes |
|---|---|---|
| `push` | O(1) amortized, O(n) worst case | Worst case is the push that triggers a doubling. |
| `pop` | O(1) amortized, O(n) worst case | Worst case is the pop that triggers a shrink. |
| `top` | O(1) | Single index read. |
| `isEmpty` | O(1) | Compares `_top` with -1. |
| `length` | O(1) | `_top + 1`. |
| Space | O(n) | At most 4n slots allocated. |

---

## 8. The spring: physics choices

### 8.1 Why a physical model and not a simple animation

The challenge was an "elastic spring". I model it with **Hooke's law with
damping**:

```
force    = -k * (height - target) - damping * velocity
velocity = velocity + force * dt
height   = height + velocity * dt
```

`k` is the stiffness, `height` is the spring's current length and `target` is
the length it is pulled toward. The damping term removes energy so the spring
settles.

**Alternative: easing or tweening** (animate from the old height to the new
one over a fixed time). Rejected because:
- It has to be restarted when a new push arrives mid-animation, which causes
  visible jumps. The physics version never restarts: every event just adds to
  the spring's velocity, so rapid pushes blend naturally.
- A tween is monotonic. It cannot **overshoot and wobble**, which is the
  defining behaviour of a real spring.

### 8.2 Damping value

The damping ratio is ζ = c / (2·√(k·m)) = 7 / (2·√140) ≈ **0.3**.
Since ζ < 1 the spring is **underdamped**: it overshoots and oscillates
before settling. That gives the bounce. With ζ ≥ 1 it would creep to its
target with no bounce, which looks dead. Two tests check this:
`test_settles_to_target` and `test_overshoots`.

### 8.3 Integration method: semi-implicit Euler

The code updates velocity first, then position with the new velocity.
- **Explicit Euler** (position first, using the old velocity) adds energy to
  oscillators, so the spring can blow up over time.
- **Semi-implicit Euler** is just as simple but stays stable for oscillating
  systems.
- **RK4 or an exact analytic solution** are more accurate but overkill here,
  and an analytic solution cannot easily absorb sudden impulses such as a
  candy landing.

Stability check: the natural frequency is ω = √k ≈ 11.8 rad/s and the time
step is 1/60 s, so ω·dt ≈ 0.2, far below the stability limit of 2.

### 8.4 Impulses

Events are modelled as instant velocity changes (`Spring.kick`): a landing
candy gives a downward thump, and a pop gives an upward one. This is how a
real impact transfers momentum, and it is why the spring bounces on push and
pop with no special-case animation code.

### 8.5 Target height: exponential decay

```
target(n) = MIN + (REST - MIN) * e^(-n / τ)
```

where n is the number of candies resting on the spring, REST = 230 is the
unloaded height, MIN = 60 is the floor and τ = 10.

**Why this function:**
- **Linear** (`REST - n·c`) goes negative for large n, which is impossible.
  With unlimited capacity this would break the spring.
- **Hard floor** (`max(MIN, ...)`) has a sudden stop: candies 20 to 100 would
  all look identical.
- **Exponential decay** is smooth, strictly decreasing, always above MIN, and
  squashes a lot at first and less and less after. That matches the intuition
  of a spring that gets stiffer as it compresses.

### 8.6 Only landed candies count

The target uses only candies that have finished falling. Otherwise the spring
would squash before the candy touched it, which would look wrong.

---

## 9. Display decisions

### 9.1 Zoom to fit

With unlimited candies the stack eventually exceeds the screen. Options:

| Option | Problem |
|---|---|
| Fixed tube, stack overflows | Candies draw outside the tube or off screen. |
| Scrolling | Hides the spring and the bottom candies. |
| **Zoom out so everything fits** | **Chosen**: the whole stack and spring stay visible, and proportions are preserved. |

The scale is eased smoothly (`SCALE_EASE`) so zooming does not jump when the
array grows.

### 9.2 Separation of data and view

The stack knows nothing about drawing. The view reads the stack every frame
and derives positions from it, so the view can never disagree with the data.

**Compromise (to be upfront):** the `Candy` object carries two animation
fields (`fall_y`, `fall_v`). Strictly, those belong to the view. I kept them
on the candy so each candy owns its fall state without needing a second
parallel structure. They never affect the stack's behaviour.

### 9.3 Known limitation

The stack operations are O(1), but **drawing is O(n) per frame** because it
draws every candy, and counting landed candies is also O(n). This is a
property of the visualization, not of the data structure. For very large
stacks, I skip the fine detail (wrapper and shine) when the zoom gets small. A
further optimization would be to stop drawing candies thinner than one pixel.

---

## 10. Testing strategy

| Test | What it proves |
|---|---|
| `test_push_pop_lifo` | Last in, first out. |
| `test_top_does_not_remove` | `top` is read-only. |
| `test_empty_errors` | `pop` and `top` on an empty stack raise `StackEmptyError`. |
| `test_grows_by_doubling_when_full` | Capacity goes 4 to 8 to 16, and a push on a full stack still works. |
| `test_order_preserved_across_growth` | Copying during a resize does not scramble elements. |
| `test_shrinks_at_quarter_full` | Shrinks exactly at cap/4, not before. |
| `test_never_shrinks_below_initial_capacity` | The minimum-capacity floor holds. |
| `test_no_thrashing_on_boundary` | The reason for choosing 1/4 over 1/2. |
| `test_amortized_copies_are_linear` | The amortized O(1) claim with real numbers. |
| `test_settles_to_target` / `test_overshoots` | The spring converges and bounces. |

---

## 11. Questions I should be ready for

**Why not just use Python's `list`?**
It already is a dynamic array, so using it would hide exactly what the
assignment is about. I implemented growth, shrinking and the amortized
analysis myself.

**Is `push` really O(1)?**
Amortized, yes: at most 3 operations per push over any sequence of pushes
(section 4). A single push can cost O(n) when it triggers a resize.

**Why double and not add a fixed number?**
A fixed increment makes total copying quadratic. Doubling makes it linear.

**Why shrink at 1/4 and not 1/2?**
Shrinking at 1/2 allows thrashing: a push and a pop at the boundary would
resize every time. A quarter guarantees at least about cap/8 operations
between resizes (section 5).

**What is the space overhead?**
Between 1x and 4x the number of candies: the array is at least a quarter full
(above the minimum size) and never more than full.

**Would a linked list be better?**
It has a better worst case (no O(n) push) but more memory per element, worse
cache behaviour and a separate allocation per push. For this application, the
dynamic array is the better fit (section 3).

**Why does the spring bounce?**
The damping ratio is about 0.3, which is underdamped. The spring overshoots
its target and oscillates, losing energy through the damping term each time.

**Why semi-implicit Euler?**
It is as simple as explicit Euler but stable for oscillators. Explicit Euler
gains energy and can make the spring blow up.

**What happens if memory runs out?**
Python raises `MemoryError` during the resize allocation. Because the new
array is built before the old one is replaced, the stack would be left
unchanged. The program does not handle that error specially.

**What would you improve?**
A linked-list version for comparison; culling off-screen or sub-pixel candies
to make drawing cheaper; moving the animation fields off `Candy`.