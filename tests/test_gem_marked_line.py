import unittest

from scripts.gem_marked_line import marked_line


class MarkedLineTest(unittest.TestCase):
    def test_contract(self):
        for text, expected in [
            ("ANSWER: 12", True), ("ANSWER: 12 sensors", True),
            ("ANSWER: 10", False), ("The answer is 12 sensors.", False),
            ("ANSWER: 12 or 10", False), ("ANSWER: ten\n12 sensors", False),
            ("ANSWER: 12 sensors\nANSWER: 10 sensors", False),
            ("ANSWER: 10\nANSWER: 12 sensors", False),
        ]:
            with self.subTest(text=text):
                self.assertEqual(marked_line(text, "12"), expected)
