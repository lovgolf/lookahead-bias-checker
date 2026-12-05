"""lookahead-check PATH... : static scan of Python files. Never imports or runs the scanned code."""
import argparse
import sys

from .static import RULES, check_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lookahead-check", description="Static lookahead-bias check for pandas backtests.")
    ap.add_argument("paths", nargs="*", help="files or folders to scan")
    ap.add_argument("--rules", action="store_true", help="list the rules and exit")
    a = ap.parse_args(argv)
    if a.rules or not a.paths:
        for k, v in RULES.items():
            print(f"{k}  {v}")
        return 0
    issues = [i for p in a.paths for i in check_path(p)]
    for i in issues:
        print(i)
    print(f"\n{len(issues)} possible lookahead issue(s) found." if issues else "No lookahead patterns found "
          "(this does not prove the backtest is clean; also run the truncation test).")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
