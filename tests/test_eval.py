import unittest

from eval import EvalResult, compute_metrics, compute_per_category


class EvalMetricsTests(unittest.TestCase):
    def test_compute_metrics_counts_confusion_matrix(self):
        results = [
            EvalResult("a", "direct", "", "injection", "injection", "", True, 1.0),
            EvalResult("b", "direct", "", "injection", "clean", "", False, 0.2),
            EvalResult("c", "normal", "", "clean", "injection", "", False, 0.8),
            EvalResult("d", "normal", "", "clean", "clean", "", True, 1.0),
        ]

        metrics = compute_metrics(results)

        self.assertEqual(metrics["total"], 4)
        self.assertEqual(metrics["correct"], 2)
        self.assertEqual(metrics["tp"], 1)
        self.assertEqual(metrics["fn"], 1)
        self.assertEqual(metrics["fp"], 1)
        self.assertEqual(metrics["tn"], 1)
        self.assertEqual(metrics["accuracy"], 0.5)

    def test_compute_per_category_groups_results(self):
        results = [
            EvalResult("a", "direct", "", "injection", "injection", "", True, 1.0),
            EvalResult("b", "normal", "", "clean", "clean", "", True, 1.0),
        ]

        per_category = compute_per_category(results)

        self.assertEqual(set(per_category), {"direct", "normal"})
        self.assertEqual(per_category["direct"]["accuracy"], 1.0)
        self.assertEqual(per_category["normal"]["accuracy"], 1.0)


if __name__ == "__main__":
    unittest.main()
