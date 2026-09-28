import 'dart:math' as math;

/// GPS Behavioral Analysis Module (109): on-device abnormal-stoppage detection.
///
/// A tourist who has been travelling and then stays within [stopRadiusMeters]
/// for longer than the allowed stoppage time is flagged. The allowed time
/// shrinks in higher-risk zones. Runs entirely on the phone, so it works
/// without connectivity.
class GpsBehaviorAnalyzer {
  GpsBehaviorAnalyzer({
    this.stopRadiusMeters = 30,
    this.minTravelMeters = 150,
    this.baseStoppage = const Duration(minutes: 20),
    this.minStoppage = const Duration(minutes: 8),
  });

  final double stopRadiusMeters;
  final double minTravelMeters;
  final Duration baseStoppage;
  final Duration minStoppage;

  _Fix? _anchor; // start of the current stationary period
  double _travelledSinceReset = 0;
  bool _flagged = false;

  /// Stoppage allowed before alarming, shortened linearly with zone risk (0-100).
  Duration allowedStoppage(double? riskScore) {
    final r = (riskScore ?? 0).clamp(0.0, 100.0) / 100.0;
    final ms = baseStoppage.inMilliseconds - (baseStoppage.inMilliseconds - minStoppage.inMilliseconds) * r;
    return Duration(milliseconds: ms.round());
  }

  /// Feed every GPS fix. Returns an anomaly reason when a new stoppage is detected.
  String? addFix(double lat, double lon, DateTime at, {double? riskScore}) {
    final fix = _Fix(lat, lon, at);
    final fromAnchor = _anchor == null ? 0.0 : _distanceMeters(_anchor!, fix);
    if (_anchor == null || fromAnchor > stopRadiusMeters) {
      // Moved: count real displacement only (GPS jitter inside the radius is ignored)
      // and start a new potential stationary period here.
      _travelledSinceReset += fromAnchor;
      _anchor = fix;
      _flagged = false;
      return null;
    }
    return evaluate(at, riskScore: riskScore);
  }

  /// Called on a timer too, since the location stream goes quiet while stationary.
  String? evaluate(DateTime now, {double? riskScore}) {
    final anchor = _anchor;
    if (anchor == null || _flagged) return null;
    if (_travelledSinceReset < minTravelMeters) return null; // was never travelling
    if (now.difference(anchor.at) < allowedStoppage(riskScore)) return null;
    _flagged = true;
    _travelledSinceReset = 0; // require fresh travel before the next alarm
    return 'abnormal_stoppage';
  }

  void reset() {
    _anchor = null;
    _travelledSinceReset = 0;
    _flagged = false;
  }

  static double _distanceMeters(_Fix a, _Fix b) {
    const r = 6371000.0;
    final p1 = a.lat * math.pi / 180, p2 = b.lat * math.pi / 180;
    final dp = (b.lat - a.lat) * math.pi / 180, dl = (b.lon - a.lon) * math.pi / 180;
    final h = math.pow(math.sin(dp / 2), 2) + math.cos(p1) * math.cos(p2) * math.pow(math.sin(dl / 2), 2);
    return 2 * r * math.asin(math.sqrt(h));
  }
}

class _Fix {
  _Fix(this.lat, this.lon, this.at);
  final double lat, lon;
  final DateTime at;
}
