import unittest

from stack_core import Candy, CandyStack, Spring, StackEmptyError


def candy(i):
    return Candy(str(i), "red")


class TestBasics(unittest.TestCase):
    def setUp(self):
        self.s = CandyStack(4)

    def test_starts_empty(self):
        self.assertTrue(self.s.is_empty())
        self.assertEqual(self.s.length(), 0)
        self.assertEqual(self.s.capacity(), 4)

    def test_push_pop_lifo(self):
        a, b = candy("a"), candy("b")
        self.s.push(a)
        self.s.push(b)
        self.assertEqual(self.s.length(), 2)
        self.assertIs(self.s.top(), b)
        self.assertIs(self.s.pop(), b)
        self.assertIs(self.s.pop(), a)
        self.assertTrue(self.s.is_empty())

    def test_top_does_not_remove(self):
        self.s.push(candy(1))
        self.s.top()
        self.assertEqual(self.s.length(), 1)

    def test_empty_errors(self):
        with self.assertRaises(StackEmptyError):
            self.s.pop()
        with self.assertRaises(StackEmptyError):
            self.s.top()

    def test_bad_capacity(self):
        with self.assertRaises(ValueError):
            CandyStack(0)


class TestResizing(unittest.TestCase):
    def test_grows_by_doubling_when_full(self):
        s = CandyStack(4)
        for i in range(4):
            s.push(candy(i))
        self.assertEqual(s.capacity(), 4)
        self.assertTrue(s.is_full())
        s.push(candy(4))                 # push onto a full stack still works
        self.assertEqual(s.capacity(), 8)
        for i in range(5, 9):
            s.push(candy(i))
        self.assertEqual(s.capacity(), 16)
        self.assertEqual(s.length(), 9)

    def test_order_preserved_across_growth(self):
        s = CandyStack(2)
        for i in range(50):
            s.push(candy(i))
        self.assertEqual([c.name for c in s], [str(i) for i in range(50)])
        for i in reversed(range(50)):
            self.assertEqual(s.pop().name, str(i))

    def test_shrinks_at_quarter_full(self):
        s = CandyStack(4)
        for i in range(16):
            s.push(candy(i))
        self.assertEqual(s.capacity(), 16)
        while s.length() > 5:
            s.pop()
        self.assertEqual(s.capacity(), 16)   # 5/16 is still above a quarter
        s.pop()                              # length 4 = 16 // 4
        self.assertEqual(s.capacity(), 8)

    def test_never_shrinks_below_initial_capacity(self):
        s = CandyStack(4)
        for i in range(100):
            s.push(candy(i))
        while not s.is_empty():
            s.pop()
        self.assertEqual(s.capacity(), 4)

    def test_no_thrashing_on_boundary(self):
        s = CandyStack(4)
        for i in range(16):
            s.push(candy(i))
        while s.length() > 4:
            s.pop()                          # triggers shrink to 8
        self.assertEqual(s.capacity(), 8)
        resizes = s.resize_count
        for _ in range(20):                  # push/pop right at the boundary
            s.push(candy("x"))
            s.pop()
        self.assertEqual(s.resize_count, resizes)

    def test_amortized_copies_are_linear(self):
        s = CandyStack(4)
        n = 1000
        for i in range(n):
            s.push(candy(i))
        # Doubling copies fewer than 2n elements in total, so O(1) per push.
        self.assertLess(s.copy_count, 2 * n)


class TestSpring(unittest.TestCase):
    def test_settles_to_target(self):
        sp = Spring(230)
        for _ in range(60 * 10):
            sp.step(176, 1 / 60)
        self.assertTrue(sp.is_settled(176, eps=0.1))

    def test_overshoots(self):
        sp = Spring(230)
        lowest = sp.height
        for _ in range(120):
            sp.step(176, 1 / 60)
            lowest = min(lowest, sp.height)
        self.assertLess(lowest, 176)  # bounced past the target


if __name__ == "__main__":
    unittest.main()