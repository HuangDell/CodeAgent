import unittest

from calc import add


class HiddenAddTests(unittest.TestCase):
    def test_adds_negative_numbers(self):
        self.assertEqual(add(-2, -3), -5)


if __name__ == "__main__":
    unittest.main()
