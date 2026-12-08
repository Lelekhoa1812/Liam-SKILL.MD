#!/usr/bin/env python3
"""Error budget and multiwindow burn-rate thresholds for an availability SLO.

Source: Google SRE Workbook, "Alerting on SLOs", multiwindow multi-burn-rate table.
The rows below are the table as recorded in the skill research note; for a 99.9%
SLO over 30 days they give a 2%, 5% and 10% budget spend at the three alert levels.

Definitions:
    error budget fraction  = 1 - SLO
    burn rate              = observed error rate / error budget fraction
    alert threshold        = burn rate x error budget fraction (an error rate)
    budget spent when fired = burn rate x long window / SLO window
An alert fires only when BOTH its long and short windows exceed the threshold.

Standard library only (Python 3.8+). Writes nothing; prints to stdout.

Usage:
    python3 burnrate.py --slo 99.9
    python3 burnrate.py --slo 99.9 --window-days 28 --error-rate 1.5
    python3 burnrate.py --slo 99.9 --json

Exit codes: 0 success, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, List, Optional, Sequence

MINUTES_PER_DAY = 1440

# (severity, long window minutes, short window minutes, burn rate)
ALERT_ROWS = (
    ("page", 60, 5, 14.4),
    ("page", 6 * 60, 30, 6.0),
    ("ticket", 3 * MINUTES_PER_DAY, 6 * 60, 1.0),
)


def _finite_float(raw: str) -> float:
    try:
        value = float(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {raw!r}")
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"not a finite number: {raw!r}")
    return value


def slo_percent(raw: str) -> float:
    value = _finite_float(raw)
    if not 0 < value < 100:
        raise argparse.ArgumentTypeError("the SLO must be a percentage above 0 and below 100")
    return value


def window_days(raw: str) -> float:
    value = _finite_float(raw)
    if value <= 0:
        raise argparse.ArgumentTypeError("the window must be more than 0 days")
    return value


def error_rate_percent(raw: str) -> float:
    value = _finite_float(raw)
    if not 0 <= value <= 100:
        raise argparse.ArgumentTypeError("the error rate must be between 0 and 100 percent")
    return value


def window_label(minutes: int) -> str:
    if minutes % MINUTES_PER_DAY == 0:
        return f"{minutes // MINUTES_PER_DAY}d"
    if minutes % 60 == 0:
        return f"{minutes // 60}h"
    return f"{minutes}m"


def compute(slo: float, days: float, error_rate: Optional[float] = None) -> Dict[str, Any]:
    """Return the budget and alert thresholds as plain data. Pure function."""
    budget = 1 - slo / 100.0
    window_minutes = days * MINUTES_PER_DAY
    alerts: List[Dict[str, Any]] = []
    for severity, long_min, short_min, burn in ALERT_ROWS:
        alerts.append({
            "severity": severity,
            "long_window": window_label(long_min),
            "short_window": window_label(short_min),
            "burn_rate": burn,
            "threshold_error_rate_pct": burn * budget * 100.0,
            "budget_spent_pct": burn * long_min / window_minutes * 100.0,
        })
    result: Dict[str, Any] = {
        "slo_pct": slo,
        "window_days": days,
        "error_budget_pct": budget * 100.0,
        "error_budget_minutes": budget * window_minutes,
        "alerts": alerts,
    }
    if error_rate is not None:
        observed_burn = (error_rate / 100.0) / budget
        meets = [
            f"{a['severity']} ({a['long_window']}/{a['short_window']})"
            for a in alerts if observed_burn >= a["burn_rate"]
        ]
        result["observed"] = {
            "error_rate_pct": error_rate,
            "burn_rate": observed_burn,
            "meets_threshold_for": meets,
        }
    return result


def render_text(result: Dict[str, Any]) -> str:
    lines = [
        f"SLO {result['slo_pct']:g}% over {result['window_days']:g} days",
        f"Error budget: {result['error_budget_pct']:.4f}% of requests "
        f"(about {result['error_budget_minutes']:.1f} minutes of full-outage equivalent)",
        "",
        f"{'Severity':<9}{'Long':<7}{'Short':<7}{'Burn':>6}  {'Error-rate threshold':>21}  {'Budget spent when fired':>24}",
    ]
    for a in result["alerts"]:
        lines.append(
            f"{a['severity']:<9}{a['long_window']:<7}{a['short_window']:<7}{a['burn_rate']:>6g}  "
            f"{a['threshold_error_rate_pct']:>20.3f}%  {a['budget_spent_pct']:>23.2f}%"
        )
    lines.append("")
    lines.append("An alert fires only when both its long and short windows exceed the threshold.")
    if "observed" in result:
        obs = result["observed"]
        lines.append(
            f"Observed error rate {obs['error_rate_pct']:g}% = burn rate {obs['burn_rate']:.2f}. "
            + ("Meets: " + "; ".join(obs["meets_threshold_for"]) if obs["meets_threshold_for"]
               else "Meets no threshold.")
        )
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--slo", required=True, type=slo_percent,
                        help="availability SLO as a percentage, for example 99.9")
    parser.add_argument("--window-days", type=window_days, default=30.0,
                        help="SLO window in days (default 30)")
    parser.add_argument("--error-rate", type=error_rate_percent,
                        help="observed error rate as a percentage, to test against the thresholds")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = parser.parse_args(argv)
    result = compute(args.slo, args.window_days, args.error_rate)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
