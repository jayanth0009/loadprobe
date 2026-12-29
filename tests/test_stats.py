import unittest

from loadprobe.stats import Result, histogram, percentile, summarise


class PercentileTest(unittest.TestCase):
    def test_nearest_rank_on_ten_values(self):
        values = list(range(1, 11))
        self.assertEqual(percentile(values, 50), 5)
        self.assertEqual(percentile(values, 90), 9)
        self.assertEqual(percentile(values, 95), 10)
        self.assertEqual(percentile(values, 100), 10)
        self.assertEqual(percentile(values, 1), 1)

    def test_every_answer_is_a_measured_value(self):
        values = [3.0, 11.0, 47.0]
        self.assertIn(percentile(values, 95), values)

    def test_unsorted_input_is_fine(self):
        self.assertEqual(percentile([9, 1, 5], 50), 5)

    def test_empty_is_zero(self):
        self.assertEqual(percentile([], 95), 0.0)

    def test_bad_percentile(self):
        with self.assertRaises(ValueError):
            percentile([1, 2], 0)
        with self.assertRaises(ValueError):
            percentile([1, 2], 101)


class HistogramTest(unittest.TestCase):
    def test_buckets(self):
        rows = dict(histogram([1, 9, 10, 24, 25, 99, 1000, 5000]))
        self.assertEqual(rows["under 10 ms"], 2)
        self.assertEqual(rows["under 25 ms"], 2)
        self.assertEqual(rows["under 50 ms"], 1)
        self.assertEqual(rows["under 100 ms"], 1)
        self.assertEqual(rows["1000 ms or more"], 2)

    def test_empty_input_still_has_buckets(self):
        rows = histogram([])
        self.assertEqual(sum(count for _, count in rows), 0)


class SummariseTest(unittest.TestCase):
    def make(self):
        return [
            Result(200, 10.0, at=0.0),
            Result(200, 20.0, at=0.0),
            Result(202, 30.0, at=1.0),
            Result(500, 40.0, at=1.0),
            Result(0, 5.0, error="ConnectionRefused", at=1.5),
        ]

    def test_counts_and_rates(self):
        summary = summarise(self.make(), 2.0)
        self.assertEqual(summary["requests"], 5)
        self.assertEqual(summary["rps"], 2.5)
        self.assertEqual(summary["errors"], 2)          # the 500 and the no-response
        self.assertEqual(summary["error_rate"], 40.0)
        self.assertEqual(summary["statuses"][200], 2)

    def test_percentiles_ignore_requests_with_no_response(self):
        summary = summarise(self.make(), 2.0)
        self.assertEqual(summary["p50_ms"], 20.0)
        self.assertEqual(summary["max_ms"], 40.0)

    def test_timeline_groups_by_second(self):
        summary = summarise(self.make(), 2.0)
        seconds = [row["second"] for row in summary["timeline"]]
        self.assertEqual(seconds, [0, 1])
        self.assertEqual(summary["timeline"][0]["requests"], 2)

    def test_empty_run_does_not_divide_by_zero(self):
        summary = summarise([], 1.0)
        self.assertEqual(summary["requests"], 0)
        self.assertEqual(summary["error_rate"], 0.0)
        self.assertEqual(summary["p95_ms"], 0.0)


if __name__ == "__main__":
    unittest.main()
