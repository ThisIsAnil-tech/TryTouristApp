/// Adaptive Threshold Controller (406), mirrored from
/// backend/app/services/threshold_controller.py so the phone adapts offline.
class AdaptiveThreshold {
  static const maxThreshold = 0.75;
  static const minThreshold = 0.35;
  static const defaultThreshold = 0.65;

  /// Higher risk lowers the confidence needed to raise an alarm.
  static double forRisk(double? riskScore) {
    if (riskScore == null) return defaultThreshold;
    final s = riskScore.clamp(0.0, 100.0);
    final t = maxThreshold - (maxThreshold - minThreshold) * s / 100.0;
    return (t * 1000).round() / 1000;
  }
}
