"""MQL5 input linter: find settings written in *points* that silently change meaning between instruments.

A threshold of "40 points" is $0.40 on 2-digit gold, 0.40 index points on a 2-digit index and 0.040 yen on a 3-digit
yen pair. Compared with typical volatility, that can be anything from "blocks every trade" to "never triggers".
"""
from __future__ import annotations

import re

INPUT = re.compile(r"^\s*input\s+(?:double|int|long)\s+(\w+)\s*=\s*([-\d.]+)\s*;\s*(?://\s*(.*))?$", re.M)
POINTY = re.compile(r"(?i)(point|pts|pips|spread|slippage|deviation)")


def lint_mql5(source: str, instruments: dict) -> list[dict]:
    """`instruments` = {name: {"point": 0.01, "atr": typical bar ATR in price units, "spread": typical spread (price)}}.
    Returns one row per point-denominated input per instrument, with its size in price, ATR and spread units."""
    rows = []
    used = set(re.findall(r"(\w+)\s*\*\s*_Point|(\w+)\s*\*\s*point", source))
    used_names = {a or b for a, b in used}
    div_point = set(re.findall(r"/\s*_Point", source))
    for name, val, comment in INPUT.findall(source):
        c = comment or ""
        if not (POINTY.search(name) or POINTY.search(c) or name in used_names):
            continue
        v = float(val)
        for inst, p in instruments.items():
            price = v * p["point"]
            rows.append(dict(input=name, value=v, instrument=inst, price_units=price,
                             atr_multiple=price / p["atr"] if p.get("atr") else None,
                             spread_multiple=price / p["spread"] if p.get("spread") else None,
                             flag=_flag(name, price, p)))
    if div_point and not rows:
        rows.append(dict(input="(expression / _Point)", value=None, instrument="*", price_units=None, atr_multiple=None, spread_multiple=None,
                         flag="price moves converted to points: check every threshold they are compared with"))
    return rows


def _flag(name: str, price: float, p: dict) -> str:
    if re.search(r"(?i)spread|slippage|deviation", name):          # execution limits: compare with the spread only
        if p.get("spread") and price < p["spread"]:
            return "BLOCKS ALL: cap is below the normal spread" if "spread" in name.lower() else "below the normal spread: frequent requotes / rejections"
        return "ok"
    if p.get("atr") and price < 0.5 * p["atr"]:
        return "tiny vs volatility: a threshold this small will almost always trigger"
    if p.get("atr") and price > 20 * p["atr"]:
        return "huge vs volatility: effectively disabled"
    return "ok"
