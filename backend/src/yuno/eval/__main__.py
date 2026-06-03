"""`python -m yuno.eval` — the promote-to-production gate.

Prints a per-scenario report and exits non-zero if any golden scenario fails, so
CI (and the `verify` script) can block a regression from shipping.
"""

from __future__ import annotations

import sys

from yuno.eval.runner import run_all


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    results = run_all()
    passed = sum(1 for r in results if r.passed)
    total = len(results)

    rule = "-" * 60
    print(f"\nYuno eval gate -- {total} golden scenarios\n{rule}")
    for r in results:
        mark = "PASS" if r.passed else "FAIL"
        run = r.run
        summary = (
            f"{run.status.value} | terminal={run.terminal!r} | loops={run.loop_count} "
            f"| msgs={len(run.trail)} | ${run.total_cost:.3f}"
            if run else "no run"
        )
        print(f"[{mark}] {r.scenario_id:<32} {summary}")
        for failure in r.failures:
            print(f"        -> {failure}")

    print(rule)
    print(f"{passed}/{total} scenarios passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
