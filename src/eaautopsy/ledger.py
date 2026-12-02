"""Trade-ledger diagnostics: *why* does a strategy lose?

Input: a DataFrame with one row per closed trade and at least `net_r` (result in units of initial risk).
Optional columns: `gross_r` (before commission / financing), `mfe_r` (max favourable excursion, R), `mae_r`,
`side` (+1 / -1), `exit_reason` (e.g. "stop", "target", "trail", "time").
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def breakeven_win_rate(avg_win: float, avg_loss: float) -> float:
    """Win rate needed to break even given the average winner (>0) and average loser (<0), in R."""
    if avg_win <= 0 or avg_loss >= 0:
        return float("nan")
    return float(-avg_loss / (avg_win - avg_loss))


def autopsy(ledger: pd.DataFrame, never_in_profit_r: float = 0.5) -> dict:
    """Headline diagnostics plus a list of plain-language findings."""
    d = ledger
    net = d["net_r"].to_numpy(float)
    wins, losses = net[net > 0], net[net < 0]
    out = dict(trades=int(len(net)), net_r=float(net.sum()), r_per_trade=float(net.mean()) if len(net) else float("nan"),
               win_rate=float((net > 0).mean()) if len(net) else float("nan"),
               avg_win=float(wins.mean()) if len(wins) else 0.0, avg_loss=float(losses.mean()) if len(losses) else 0.0,
               pf=float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() < 0 else float("inf"))
    out["breakeven_win_rate"] = breakeven_win_rate(out["avg_win"], out["avg_loss"])
    if "gross_r" in d:
        out["gross_r"] = float(d["gross_r"].sum()); out["friction_r_per_trade"] = float((d["gross_r"] - d["net_r"]).mean())
    if "mfe_r" in d and len(losses):
        lm = d.loc[d["net_r"] < 0, "mfe_r"]
        out["losers_ever_in_profit"] = float((lm >= never_in_profit_r).mean())
    if "exit_reason" in d:
        out["by_exit"] = d.groupby("exit_reason")["net_r"].agg(["size", "mean", "sum"]).round(3).to_dict("index")
    if "side" in d:
        out["by_side"] = d.groupby(np.where(d["side"] > 0, "long", "short"))["net_r"].agg(["size", "mean", "sum"]).round(3).to_dict("index")
    out["findings"] = findings(out, never_in_profit_r)
    return out


def findings(a: dict, never_in_profit_r: float = 0.5) -> list[str]:
    f = []
    if "gross_r" in a and a["gross_r"] <= 0:
        f.append(f"No edge before costs: gross {a['gross_r']:+.1f} R. Cost filters and exits cannot fix this.")
    elif "gross_r" in a and a["net_r"] < 0 < a["gross_r"]:
        f.append(f"Costs eat a real gross edge ({a['friction_r_per_trade']:.3f} R per trade); try a cost gate or bigger targets.")
    be = a["breakeven_win_rate"]
    if np.isfinite(be) and a["win_rate"] < be:
        f.append(f"Payoff shape: average win {a['avg_win']:+.2f} R vs loss {a['avg_loss']:+.2f} R needs a {be:.0%} win rate; actual {a['win_rate']:.0%}.")
    if "losers_ever_in_profit" in a and a["losers_ever_in_profit"] < 0.15:
        f.append(f"Entries go straight against you: only {a['losers_ever_in_profit']:.0%} of losers were ever +{never_in_profit_r} R. Exit changes will not rescue this.")
    s = a.get("by_side", {})
    if s:
        n = sum(v["size"] for v in s.values()); big = max(s, key=lambda k: s[k]["size"])
        if s[big]["size"] / n > 0.85:
            f.append(f"Direction bias: {s[big]['size'] / n:.0%} of trades are {big}s - check for asymmetric thresholds or unit bugs.")
    ex = a.get("by_exit", {})
    if "trail" in ex and "stop" in ex and ex["trail"]["mean"] < abs(ex["stop"]["mean"]) / 2 and ex["trail"]["size"] > ex["stop"]["size"]:
        f.append(f"Trailing stop caps winners: trail exits average {ex['trail']['mean']:+.2f} R vs stops {ex['stop']['mean']:+.2f} R.")
    return f


def gate_saturation(gates, r_per_trade, tol: float = 0.02) -> dict:
    """Given R/trade at increasing cost-gate multiples (trade only when ATR >= k * spread), say whether the loss is cost.
    If tightening keeps improving R/trade, cost is the problem; if it flattens below zero, the edge is."""
    g = np.asarray(gates, float); r = np.asarray(r_per_trade, float); o = np.argsort(g); g, r = g[o], r[o]
    steps = np.diff(r)
    flat_at = next((g[i + 1] for i in range(len(steps)) if abs(steps[i]) < tol), None)
    verdict = ("cost-limited: tighter gates keep helping" if flat_at is None and r[-1] > r[0]
               else ("edge-limited: R/trade flattens below zero" if r[-1] < 0 else "gate makes it profitable"))
    return dict(gates=g.tolist(), r_per_trade=r.tolist(), flattens_at=flat_at, verdict=verdict)
