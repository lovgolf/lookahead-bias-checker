import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lookahead_check import assert_no_lookahead, check_path, check_source, find_lookahead  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "examples")


def rules(src):
    return [i.rule for i in check_source(src)]


class Static(unittest.TestCase):
    def test_negative_shift(self):
        self.assertEqual(rules("y = df['c'].shift(-1)"), ["LB001"])
        self.assertEqual(rules("y = df['c'].shift(periods=-3)"), ["LB001"])
        self.assertEqual(rules("y = df['c'].shift(1)"), [])

    def test_future_index(self):
        self.assertIn("LB002", rules("for i in range(9):\n    x = df.iloc[i + 1]"))
        self.assertEqual(rules("for i in range(9):\n    x = df.iloc[i - 1]"), [])

    def test_fit_before_split(self):
        self.assertIn("LB003", rules("s.fit_transform(X)"))
        self.assertEqual(rules("s.fit(X_train)"), [])

    def test_same_bar(self):
        self.assertEqual(rules("r = df['signal'] * df['ret']"), ["LB004"])
        self.assertEqual(rules("r = df['signal'].shift(1) * df['ret']"), [])
        self.assertEqual(rules("r = position * close.pct_change()"), ["LB004"])

    def test_center_bfill_shuffle(self):
        self.assertEqual(rules("m = c.rolling(5, center=True).mean()"), ["LB005"])
        self.assertEqual(rules("c = c.bfill()"), ["LB006"])
        self.assertEqual(rules("c = c.fillna(method='bfill')"), ["LB006"])
        self.assertEqual(rules("a = train_test_split(X, y)"), ["LB007"])
        self.assertEqual(rules("a = train_test_split(X, y, shuffle=False)"), [])

    def test_opt_out(self):
        self.assertEqual(rules("y = c.shift(-1)  # lookahead: ok"), [])

    def test_examples(self):
        flawed = {i.rule for i in check_path(os.path.join(EX, "flawed_strategy.py"))}
        self.assertEqual(flawed, {"LB001", "LB002", "LB003", "LB004", "LB005", "LB007"})
        self.assertEqual(check_path(os.path.join(EX, "fixed_strategy.py")), [])


class Runtime(unittest.TestCase):
    prices = [100 + (i * 7919 % 13) - 6 + i * 0.1 for i in range(200)]

    def test_clean_list_signal(self):
        def trailing(p):
            return [0] + [1 if p[i] > p[i - 1] else 0 for i in range(1, len(p))]
        self.assertEqual(find_lookahead(trailing, self.prices), [])
        assert_no_lookahead(trailing, self.prices)

    def test_leaky_list_signal(self):
        def peek(p):
            return [1 if i + 1 < len(p) and p[i + 1] > p[i] else 0 for i in range(len(p))]
        with self.assertRaises(AssertionError):
            assert_no_lookahead(peek, self.prices)

    def test_pandas_examples(self):
        try:
            import numpy as np
            import pandas as pd
        except ImportError:
            self.skipTest("pandas not installed")
        sys.path.insert(0, EX)
        import fixed_strategy
        import flawed_strategy
        rng = np.random.default_rng(1)
        df = pd.DataFrame({"close": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))})
        self.assertTrue(find_lookahead(flawed_strategy.signals, df, warmup=30))
        self.assertEqual(find_lookahead(fixed_strategy.signals, df, warmup=30), [])


if __name__ == "__main__":
    unittest.main()
