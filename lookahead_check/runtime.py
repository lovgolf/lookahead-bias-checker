"""Runtime test helper: the 'truncation test'.

Idea: a signal for bar t must only depend on data up to bar t. So compute the signal on the full data, then again
on data cut off right after bar t. If the value at bar t changes, the full-data run used the future.

Works with pandas DataFrames/Series and with plain lists. Only YOUR OWN function is called, on YOUR OWN data.
"""
import math
from typing import Callable, List, Optional


def _cut(data, end: int):
    if hasattr(data, "iloc"):
        return data.iloc[:end]
    return data[:end]


def _at(values, t: int):
    if hasattr(values, "iloc"):
        return values.iloc[t]
    return values[t]


def _same(a, b, tol: float) -> bool:
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return a == b
    if math.isnan(fa) and math.isnan(fb):
        return True
    return abs(fa - fb) <= tol * max(1.0, abs(fa), abs(fb))


def bars_to_check(n: int, checks: int = 25, warmup: int = 0) -> range:
    """The bar positions the truncation test looks at: at most `checks` bars, spread evenly after `warmup`."""
    start = max(warmup, 1)
    if n - 1 <= start:
        raise ValueError("not enough rows for the check")
    return range(start, n - 1, max(1, math.ceil((n - 1 - start) / checks)))


def find_lookahead(signal_fn: Callable, data, checks: int = 25, warmup: int = 0, tol: float = 1e-9) -> List[int]:
    """Return the bar positions where the signal changed when future bars were removed (empty list = passed)."""
    full = signal_fn(data)
    bad = []
    for t in bars_to_check(len(data), checks, warmup):
        part = signal_fn(_cut(data, t + 1))
        if not _same(_at(full, t), _at(part, t), tol):
            bad.append(t)
    return bad


def assert_no_lookahead(signal_fn: Callable, data, checks: int = 25, warmup: int = 0, tol: float = 1e-9,
                        msg: Optional[str] = None) -> None:
    """Raise AssertionError if `signal_fn` uses future rows. Drop it into a unit test."""
    bad = find_lookahead(signal_fn, data, checks, warmup, tol)
    if bad:
        raise AssertionError(msg or f"lookahead: signal at bars {bad[:5]}{'...' if len(bad) > 5 else ''} "
                                    "changes when later bars are removed")
