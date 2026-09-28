import 'dart:async';
import 'dart:collection';

import '../communication/communication_controller.dart';
import '../communication/emergency_packet.dart';

class PendingAlert {
  PendingAlert(this.trigger, this.deadline, {this.confidence, this.label, this.gpsReason});
  String trigger; // audio | gps | combined
  final DateTime deadline;
  double? confidence;
  String? label;
  String? gpsReason;
}

typedef PayloadBuilder = Future<EmergencyPayload> Function({
  required String trigger,
  double? confidence,
  String? label,
  bool gpsAnomaly,
  String? gpsReason,
});

/// Autonomous SOS Decision Pipeline (110).
///
/// Shared by the Edge AI engine and the GPS behavioural module; either can
/// invoke it on its own (no joint evaluation needed). Audio must clear the
/// risk-adapted threshold in [requiredHits] of the last [windowSize]
/// classifications. Automatic alerts wait [countdown] so the tourist can cancel
/// a false alarm, then dispatch without any user action.
class SosDecisionPipeline {
  SosDecisionPipeline({
    required this.buildPayload,
    required this.dispatch,
    required this.threshold,
    this.countdown = const Duration(seconds: 15),
    this.cooldown = const Duration(minutes: 10),
    this.requiredHits = 2,
    this.windowSize = 3,
  });

  final PayloadBuilder buildPayload;
  final Future<DispatchResult> Function(EmergencyPayload) dispatch;
  final double Function() threshold;
  final Duration countdown;
  final Duration cooldown;
  final int requiredHits;
  final int windowSize;

  final Queue<bool> _recent = Queue<bool>();
  PendingAlert? pending;
  DateTime? _cooldownUntil;
  Timer? _timer;
  DispatchResult? lastResult;
  double lastConfidence = 0;
  void Function()? onChanged;

  bool get coolingDown => _cooldownUntil != null && DateTime.now().isBefore(_cooldownUntil!);

  /// Edge AI Classification Engine entry point.
  void onAudioConfidence(double confidence, String label) {
    lastConfidence = confidence;
    _recent.addLast(confidence >= threshold());
    while (_recent.length > windowSize) {
      _recent.removeFirst();
    }
    final hits = _recent.where((x) => x).length;
    if (hits >= requiredHits) {
      _recent.clear();
      _raise('audio', confidence: confidence, label: label);
    }
    onChanged?.call();
  }

  /// GPS Behavioral Analysis Module entry point.
  void onGpsAnomaly(String reason) => _raise('gps', gpsReason: reason);

  void _raise(String trigger, {double? confidence, String? label, String? gpsReason}) {
    if (coolingDown) return;
    final p = pending;
    if (p != null) {
      // Second independent signal during the countdown: record both.
      if (p.trigger != trigger) p.trigger = 'combined';
      p.confidence ??= confidence;
      p.label ??= label;
      p.gpsReason ??= gpsReason;
      onChanged?.call();
      return;
    }
    pending = PendingAlert(trigger, DateTime.now().add(countdown), confidence: confidence, label: label, gpsReason: gpsReason);
    _timer = Timer(countdown, _fire);
    onChanged?.call();
  }

  /// Tourist confirmed they are safe.
  void cancelPending() {
    _timer?.cancel();
    pending = null;
    _recent.clear();
    onChanged?.call();
  }

  Future<void> _fire() async {
    final p = pending;
    if (p == null) return;
    pending = null;
    _cooldownUntil = DateTime.now().add(cooldown);
    final payload = await buildPayload(
        trigger: p.trigger, confidence: p.confidence, label: p.label, gpsAnomaly: p.gpsReason != null, gpsReason: p.gpsReason);
    lastResult = await dispatch(payload);
    onChanged?.call();
  }

  /// Manual SOS: no countdown, not subject to the automatic cooldown.
  Future<DispatchResult> manual({String? message}) async {
    final payload = await buildPayload(trigger: 'manual');
    lastResult = await dispatch(payload);
    onChanged?.call();
    return lastResult!;
  }

  void dispose() => _timer?.cancel();
}
