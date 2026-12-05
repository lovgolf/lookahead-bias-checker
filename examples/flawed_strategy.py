"""EXAMPLE ONLY: a deliberately broken backtest showing common lookahead mistakes. Do not use it to trade."""
import pandas as pd


def signals(df: pd.DataFrame) -> pd.Series:
    df = df.copy()
    df["ma"] = df["close"].rolling(20, center=True).mean()       # window includes future bars
    df["next_close"] = df["close"].shift(-1)                      # tomorrow's price in today's row
    df["signal"] = (df["next_close"] > df["ma"]).astype(int)
    return df["signal"]


def backtest(df: pd.DataFrame) -> float:
    df = df.copy()
    df["ret"] = df["close"].pct_change()
    df["signal"] = signals(df)
    strat = df["signal"] * df["ret"]                              # trades at the close that made the signal
    return strat.sum()


def loop_backtest(closes: list) -> float:
    pnl = 0.0
    for i in range(len(closes) - 1):
        if closes[i + 1] > closes[i]:                             # peeks at the next bar to decide
            pnl += closes[i + 1] - closes[i]                      # lookahead: ok (realised P&L)
    return pnl


def ml_model(X, y):
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler

    X = StandardScaler().fit_transform(X)                         # scaler sees the test period too
    X_train, X_test, y_train, y_test = train_test_split(X, y)     # shuffles time series
    return X_train, X_test, y_train, y_test
