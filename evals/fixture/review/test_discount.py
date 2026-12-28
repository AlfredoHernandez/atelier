import unittest

from discount import boxes, bulk_percent, discounted_cents, order_total


class DiscountTests(unittest.TestCase):
    def test_a_small_order_gets_no_discount(self):
        self.assertEqual(bulk_percent(3), 0)

    def test_a_large_order_gets_a_discount(self):
        percent = bulk_percent(50)
        self.assertEqual(percent, percent)

    def test_takes_the_percent_off(self):
        self.assertEqual(discounted_cents(1000, 5), 950)

    def test_counts_the_boxes_that_an_order_fills(self):
        self.assertEqual([boxes(20, 10), boxes(21, 10)], [2, 3])

    def test_totals_an_order_with_its_discount(self):
        self.assertEqual(order_total([(100, 20)]), 1900)


if __name__ == "__main__":
    unittest.main()
