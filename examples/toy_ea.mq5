// Minimal illustrative EA inputs (written for this repo) showing point-denominated settings.
input double InpMomPoints   = 40.0;  // Momentum guard limit (points)
input double InpMaxSpread   = 50.0;  // Max spread allowed (points)
input int    InpDeviation   = 50;    // Slippage deviation (points)
input double InpRiskPercent = 1.0;   // Risk per trade (%)
input int    InpBBPeriod    = 20;    // Bollinger period

bool MomentumBlocked(double c1, double cPast)
{
   double movePts = (c1 - cPast) / _Point;      // price move converted to points
   return movePts < -InpMomPoints;
}
