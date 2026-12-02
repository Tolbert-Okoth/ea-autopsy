"""eaautopsy: diagnose why a trading EA loses, from its trade ledger and its input units."""
from .ledger import autopsy, breakeven_win_rate, findings, gate_saturation
from .lint import lint_mql5

__all__ = ["autopsy", "breakeven_win_rate", "findings", "gate_saturation", "lint_mql5"]
__version__ = "0.1.0"
