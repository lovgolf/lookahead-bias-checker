"""Runs the runtime truncation test on the example strategies, using SYNTHETIC random-walk prices (not real data)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from lookahead_check import find_lookahead
from lookahead_check.runtime import bars_to_check  # noqa: E402
import fixed_strategy  # noqa: E402
import flawed_strategy  # noqa: E402

rng = np.random.default_rng(1)
df = pd.DataFrame({"close": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))})

for name, mod in (("flawed_strategy", flawed_strategy), ("fixed_strategy", fixed_strategy)):
    bad = find_lookahead(mod.signals, df, checks=25, warmup=30)
    n = len(bars_to_check(len(df), 25, 30))
    print(f"{name:<16} {'FAIL' if bad else 'pass'}  ({len(bad)} of {n} checked bars changed when future rows were removed)")
