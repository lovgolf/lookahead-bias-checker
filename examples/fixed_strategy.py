"""EXAMPLE ONLY: the same ideas as flawed_strategy.py with the lookahead removed. Not a trading recommendation."""
import pandas as pd


def signals(df: pd.DataFrame) -> pd.Series:
    df = df.copy()
    df["ma"] = df["close"].rolling(20).mean()                     # trailing window only
    df["signal"] = (df["close"] > df["ma"]).astype(int)           # uses this bar's close, known at the close
    return df["signal"]


def backtest(df: pd.DataFrame) -> float:
    df = df.copy()
    df["ret"] = df["close"].pct_change()
    df["signal"] = signals(df)
    strat = df["signal"].shift(1) * df["ret"]                     # act on the NEXT bar
    return strat.sum()


def loop_backtest(closes: list) -> float:
    pnl = 0.0
    for i in range(1, len(closes) - 1):
        if closes[i] > closes[i - 1]:                             # decide with what is known now
            pnl += closes[i + 1] - closes[i]                      # lookahead: ok (this is the realised P&L of the trade)
    return pnl


def ml_model(X, y):
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler

    X_train, X_test, y_train, y_test = train_test_split(X, y, shuffle=False)  # keep time order
    scaler = StandardScaler().fit(X_train)                        # fit on the training part only
    return scaler.transform(X_train), scaler.transform(X_test), y_train, y_test
