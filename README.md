![banner](assets/banner.png)

# lookahead-bias-checker

[![tests](https://github.com/lovgolf/lookahead-bias-checker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/lovgolf/lookahead-bias-checker/actions/workflows/tests.yml) ![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Lookahead bias means a backtest uses information that would not have existed yet, usually tomorrow's price. It is the
most common reason a backtest looks amazing and then fails live. This repo has two checks:

1. **Static scan** (`python -m lookahead_check`): reads your Python files with `ast` (never imports or runs them) and
   flags common patterns.
2. **Truncation test** (`assert_no_lookahead`): runs *your own* signal function on full data and on data cut off
   after each bar. If a past signal changes when future rows are removed, it was using the future.

Standard library only for the scanner. The truncation test works with pandas or plain lists.

## Quickstart

```bash
git clone https://github.com/lovgolf/lookahead-bias-checker && cd lookahead-bias-checker && python -m lookahead_check examples/
```

```bash
python -m lookahead_check path/to/your/backtest/      # scan a folder or file
python -m lookahead_check --rules                     # list the rules
python examples/truncation_demo.py                    # runtime test demo (needs pandas + numpy)
python -m unittest discover -s tests -v
```

Use the truncation test in your own tests:

```python
from lookahead_check import assert_no_lookahead
assert_no_lookahead(my_signal_function, prices_df, checks=25, warmup=50)
```

## What it flags

| Rule | Pattern |
|---|---|
| LB001 | `.shift(-n)`: pulls future rows into the current row |
| LB002 | `[i + 1]` / `.iloc[i + k]` inside a loop: reads a later bar |
| LB003 | `.fit(...)` / `.fit_transform(...)` on data not clearly the training part (fit before split) |
| LB004 | `signal * returns` without `.shift(1)`: enters at the same close that produced the signal |
| LB005 | `rolling(..., center=True)`: the window includes future bars |
| LB006 | `bfill` / `fillna(method="bfill")`: copies future values backwards |
| LB007 | `train_test_split` without `shuffle=False`: mixes future rows into training |

Add `# lookahead: ok` to a line you have reviewed and want to keep.

## Real output

`examples/flawed_strategy.py` is a deliberately broken example; `examples/fixed_strategy.py` is the same idea with the
leaks removed. Neither is a trading recommendation.

```text
$ python -m lookahead_check examples/
examples/flawed_strategy.py:7: LB005 centered window: rolling(..., center=True) uses future rows
    df["ma"] = df["close"].rolling(20, center=True).mean()       # window includes future bars
examples/flawed_strategy.py:8: LB001 negative shift: .shift(-n) pulls FUTURE rows into the current row
    df["next_close"] = df["close"].shift(-1)                      # tomorrow's price in today's row
examples/flawed_strategy.py:17: LB004 same-bar entry: a signal is multiplied by the same bar's return without .shift(1)
    strat = df["signal"] * df["ret"]                              # trades at the close that made the signal
examples/flawed_strategy.py:24: LB002 future index: [i + k] / .iloc[i + k] reads a later row than the loop is on
    if closes[i + 1] > closes[i]:                             # peeks at the next bar to decide
examples/flawed_strategy.py:33: LB003 fit before split: a scaler/model is fit on data that is not clearly the training part
    X = StandardScaler().fit_transform(X)                         # scaler sees the test period too
examples/flawed_strategy.py:34: LB007 shuffled split: train_test_split without shuffle=False mixes future rows into training
    X_train, X_test, y_train, y_test = train_test_split(X, y)     # shuffles time series

6 possible lookahead issue(s) found.
```

```text
$ python examples/truncation_demo.py      # synthetic random-walk prices, not real data
flawed_strategy  FAIL  (7 of 25 checked bars changed when future rows were removed)
fixed_strategy   pass  (0 of 25 checked bars changed when future rows were removed)
```

## Limits

- The static scan is pattern matching. It will miss leaks hidden behind helper functions or other libraries, and it can
  flag safe code (for example `i + 1` used for realised P&L). Treat hits as questions, not verdicts.
- The truncation test only finds leaks that change past signals. It doesn't catch survivorship bias, overfitting or
  bad data.
- A clean result does not prove the backtest is right.

## Disclaimer

For education and research only. **Not financial advice.** No profit is promised or implied.

## More free tools

Read-only research tools from the same author. None of them trade, sign or need a wallet.

- [solana-token-safety-check](https://github.com/lovgolf/solana-token-safety-check): mint/freeze authority, transfer fee, LP locked %, top holders for any Solana token
- [liquidity-volume-check](https://github.com/lovgolf/liquidity-volume-check): 24h volume vs pool liquidity, with a wash-volume warning
- [trading-repo-safety-scanner](https://github.com/lovgolf/trading-repo-safety-scanner): scan a "free trading bot" repo for key-stealing code before you run it
- [backtest-fee-reality-check](https://github.com/lovgolf/backtest-fee-reality-check): see how fees and slippage turn a "winning" backtest into a loser
- [awesome-solana-token-safety](https://github.com/lovgolf/awesome-solana-token-safety): free checks to run before buying a Solana token, and their limits
- [solana-copytrade-wallet-grader](https://github.com/lovgolf/solana-copytrade-wallet-grader): grade whether copying a Solana wallet would still pay when you arrive late
- [solana-rugcheck-toolkit](https://github.com/lovgolf/solana-rugcheck-toolkit) · [honest-crypto-backtester](https://github.com/lovgolf/honest-crypto-backtester) · [paper-trading-bot-template](https://github.com/lovgolf/paper-trading-bot-template) · [crypto-trading-research-notes](https://github.com/lovgolf/crypto-trading-research-notes)

## License

MIT, see [LICENSE](LICENSE).
