import unittest
from factual_utf16_span import convert_span, Span, Hold, MAX_BYTES


class SpanTests(unittest.TestCase):
    def test_emoji_before_desire(self):
        value = 'vreau mașină roșie cu jante aurii'
        self.assertEqual(convert_span('🚗 ' + value, 3, 3 + len(value), value),
                         Span(2, 2 + len(value), value))

    def test_combining(self):
        self.assertEqual(convert_span('e\u0301!', 1, 2, '\u0301'), Span(1, 2, '\u0301'))
        self.assertEqual(convert_span('e\u0301', 0, 2, 'é'), Hold())

    def test_full(self):
        self.assertEqual(convert_span('a🚗', 0, 3, 'a🚗'), Span(0, 2, 'a🚗'))

    def test_split(self):
        for start, end in [(0, 1), (1, 2), (1, 3)]:
            self.assertEqual(convert_span('🚗x', start, end, 'x'), Hold())

    def test_invalid(self):
        for start, end in [(True, 2), (0, False), (-1, 1), (0, 4), (1, 1), (2, 1), (0.0, 1), (0, '1')]:
            with self.subTest(start=start, end=end):
                self.assertEqual(convert_span('abc', start, end, 'a'), Hold())
        for source, fragment in [('abc', 'b'), ('abc', ''), ('', 'a'), ('a\ud800', 'a'), ('abc', '\udfff'), (b'a', 'a'), ('a', b'a')]:
            self.assertEqual(convert_span(source, 0, 1, fragment), Hold())

    def test_limits(self):
        value = 'a' * (MAX_BYTES // 2)
        self.assertEqual(convert_span(value, 0, len(value), value), Span(0, len(value), value))
        self.assertEqual(convert_span(value + 'a', 0, 1, 'a'), Hold())
        self.assertEqual(convert_span('€' * (MAX_BYTES // 2), 0, 1, '€'), Hold())
        self.assertEqual(convert_span('a', 0, 1, 'a' * (MAX_BYTES + 1)), Hold())


if __name__ == '__main__':
    unittest.main()
