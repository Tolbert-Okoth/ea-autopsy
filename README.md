# eaautopsy: why does that trading EA lose?

[![tests](https://github.com/Tolbert-Okoth/ea-autopsy/actions/workflows/tests.yml/badge.svg)](https://github.com/Tolbert-Okoth/ea-autopsy/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%E2%80%933.12-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![data](https://img.shields.io/badge/data-synthetic%20only-lightgrey)

When an Expert Advisor loses, the usual reaction is to tweak exits, add a spread filter or re-optimise. Usually none of that helps, because the loss is somewhere else. `eaautopsy` reads the trade ledger and the EA's inputs and says **where** the loss comes from:

1. **Before or after costs?** If gross R is already negative, no cost filter or exit tweak can fix it.
2. **Payoff shape:** the win rate the average winner and loser *require*, against the one achieved.
3. **Entries or exits?** If almost no losers were ever in profit, the entries go straight against you and exit changes are pointless.
4. **Direction bias:** a ledger that is 90 %+ one side usually means asymmetric thresholds or a units bug, not a market view.
5. **Cost-gate saturation:** trade only when ATR ≥ k × spread for rising k. If R/trade keeps improving, the problem is cost. If it levels off below zero, the problem is the edge.
6. **Point-unit lint (MQL5):** "40 points" is $0.40 on 2-digit gold, 0.4 index points on a 2-digit index and 0.04 yen on a 3-digit yen pair. The linter converts every point-denominated input into price, ATR and spread units per instrument and flags the ones that block every trade or can never bind.

![autopsy](docs/autopsy.png)

## What the demo shows (synthetic data, `python examples/headline.py`)
A synthetic band-fade scalper with a small continuation bias against its entries, a 2 ATR stop, a 3 ATR target and a trailing stop:

| Trades | R/trade | Win rate | Needs | PF | Gross R | Losers ever +0.25 R | Shorts |
|---|---|---|---|---|---|---|---|
| 3,000 | −0.113 | 58 % | 65 % | 0.74 | −309 | 35 % | 92 % |

Findings printed:
- No edge before costs: gross −309 R. Cost filters and exits cannot fix this.
- Payoff shape: average win +0.56 R vs loss −1.03 R needs a 65 % win rate; actual 58 %.
- Direction bias: 92 % of trades are shorts. Check for asymmetric thresholds or unit bugs.

The cost-gate curve stays at about −0.15 R/trade from gate 0 to gate 20: **edge-limited**.

The input linter on a toy EA (`examples/toy_ea.mq5`):

| Input | Instrument | Price | × ATR | × spread | Flag |
|---|---|---|---|---|---|
| Momentum guard 40 pts | gold (2-digit) | 0.40 | 0.33 | 2.7 | tiny vs volatility: almost always triggers |
| Momentum guard 40 pts | US tech index (2-digit) | 0.40 | 0.03 | 0.4 | tiny vs volatility |
| Momentum guard 40 pts | USDJPY (3-digit) | 0.04 | 0.80 | 5.0 | ok |
| Max spread 50 pts | US tech index (2-digit) | 0.50 | 0.04 | 0.5 | **BLOCKS ALL: cap is below the normal spread** |

## Why I built it
I tested a public M5 Bollinger/RSI scalper EA on gold and the US tech index with recorded spreads and tick data.
- **The headline numbers looked fixable:** a 64 % win rate, losing slowly.
  - Trailing exits averaged +0.36 R against stops at −1.14 R, so break-even needed a **73 %** win rate.
  - Only **4 %** of losers were ever +0.5 R in profit. Exits were not the problem.
- **Direction bias:** 92–95 % of trades were shorts, from asymmetric RSI thresholds (25 / 65).
- **Units bugs:**
  - A 40-point momentum guard meant $0.40 on gold. Fixing it to an ATR multiple raised trades from 107 to 4,889 and changed nothing else: still −0.25 R/trade, still 95 % shorts.
  - On the index the default spread cap sat below the normal spread, so the EA could never trade.
- **Cost gate:**
  - Gating at 10 × spread improved the index from −0.20 to −0.14 R/trade and gold from −0.25 to −0.11.
  - Gating at 20 × did not improve further (−0.145 on the index). The loss is the edge, not costs.

## Quick start
```bash
pip install "git+https://github.com/Tolbert-Okoth/ea-autopsy.git#egg=eaautopsy[plot]"
```
```python
import eaautopsy as ea

a = ea.autopsy(ledger)            # columns: net_r [, gross_r, mfe_r, side, exit_reason]
for f in a["findings"]:
    print(f)
ea.gate_saturation([0, 5, 10, 20], r_per_trade_at_each_gate)
ea.lint_mql5(open("MyEA.mq5").read(), {"gold": dict(point=0.01, atr=1.2, spread=0.15)})
```

## API
| Function | What it does |
|---|---|
| `autopsy(ledger, never_in_profit_r=0.5)` | Trades, R/trade, win rate, PF, break-even win rate, friction, share of losers ever in profit, by side, by exit, findings |
| `breakeven_win_rate(avg_win, avg_loss)` | Win rate needed to break even, in R |
| `findings(stats)` | Plain-language diagnosis from the stats |
| `gate_saturation(gates, r_per_trade)` | Cost-limited vs edge-limited verdict from a gate curve |
| `lint_mql5(source, instruments)` | Point-denominated inputs in price / ATR / spread units, with flags |

## Limits
- The ledger needs MFE (max favourable excursion) for the entries-vs-exits check. Many platforms' reports omit it, so log it in the EA or compute it from ticks.
- The linter finds inputs by name, comment or `* _Point` use. Unusual code may hide a point-unit input from it.
- A diagnosis is not a fix. A strategy with no gross edge needs a new idea, not a new filter.

MIT licence. The data in this repo is synthetic. The real-market results above come from my own research, and the code here is the method, not the strategies.
