"""Reproduce the README figures on synthetic data. Run: python examples/headline.py (needs matplotlib)."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import eaautopsy as ea

HERE = os.path.dirname(os.path.abspath(__file__)); DOCS = os.path.join(os.path.dirname(HERE), "docs"); os.makedirs(DOCS, exist_ok=True)


def fade_scalper(n=3000, continuation=0.004, stop=2.0, target=3.0, trail_act=1.0, trail_off=0.5, spread_atr=None, seed=5):
    """Each trade fades a band touch; the path afterwards has a small continuation bias against the trade.
    Prices are in ATR units; a trade is 1 R = `stop` ATR. Returns a trade ledger."""
    g = np.random.default_rng(seed); rows = []
    for i in range(n):
        side = 1 if g.random() < 0.08 else -1                                   # asymmetric thresholds -> mostly shorts
        sp = spread_atr[i] if spread_atr is not None else 0.03
        x = np.cumsum(g.normal(-continuation, 0.18, 600))                       # moves against the fade on average
        best = 0.0; sl = -stop; active = False; exit_px = x[-1]; reason = "time"
        for v in x:
            best = max(best, v)
            if not active and best >= trail_act:
                active = True
            if active:
                sl = max(sl, best - trail_off)
            if v <= sl:
                exit_px, reason = sl, ("trail" if active else "stop"); break
            if v >= target:
                exit_px, reason = target, "target"; break
        gross = (exit_px - sp) / stop
        rows.append(dict(side=side, gross_r=gross, net_r=gross - 0.01, mfe_r=best / stop, mae_r=min(x.min(), 0) / stop, exit_reason=reason, spread_atr=sp))
    return pd.DataFrame(rows)


led = fade_scalper()
a = ea.autopsy(led, never_in_profit_r=0.25)
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in a.items() if k not in ("by_exit", "by_side", "findings")})
for f in a["findings"]:
    print(" -", f)

# cost-gate curve: the same strategy with a realistic spread distribution, gated at k x spread
spreads = np.random.default_rng(7).lognormal(np.log(0.06), 0.7, 3000)
led2 = fade_scalper(spread_atr=spreads, seed=8)
gates = [0, 5, 10, 20]; rpt = [float(led2.loc[1.0 / led2.spread_atr >= k, "net_r"].mean()) if k else float(led2.net_r.mean()) for k in gates]
sat = ea.gate_saturation(gates, rpt); print(sat)

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
be = a["by_exit"]; names = list(be); ax[0].bar(names, [be[k]["mean"] for k in names], color=["#c44" if be[k]["mean"] < 0 else "#4a4" for k in names])
for i, k in enumerate(names):
    ax[0].text(i, be[k]["mean"], f"n={be[k]['size']}", ha="center", va="bottom" if be[k]["mean"] > 0 else "top")
ax[0].axhline(0, color="k", lw=0.8); ax[0].set_ylabel("average R per trade"); ax[0].set_title(f"Win rate {a['win_rate']:.0%}, needs {a['breakeven_win_rate']:.0%}")
ax[1].plot(gates, rpt, "o-"); ax[1].axhline(0, color="k", lw=0.8); ax[1].set_xlabel("cost gate: trade only if ATR >= k x spread"); ax[1].set_ylabel("net R per trade")
ax[1].set_title(sat["verdict"]); fig.tight_layout(); fig.savefig(os.path.join(DOCS, "autopsy.png"), dpi=120)

src = open(os.path.join(HERE, "toy_ea.mq5"), encoding="utf-8").read()
inst = {"gold (2-digit)": dict(point=0.01, atr=1.2, spread=0.15), "US tech index (2-digit)": dict(point=0.01, atr=12.0, spread=1.0), "USDJPY (3-digit)": dict(point=0.001, atr=0.05, spread=0.008)}
lt = pd.DataFrame(ea.lint_mql5(src, inst)).round(3); print(lt.to_string(index=False)); lt.to_csv(os.path.join(DOCS, "lint_table.csv"), index=False)
