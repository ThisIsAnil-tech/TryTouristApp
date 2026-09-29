import 'dart:async';

import 'package:battery_plus/battery_plus.dart';

import '../monitoring/foreground_monitor.dart';
import '../monitoring/monitoring_controller.dart';
import 'field_log.dart';

/// Battery experiment (reviewer item A2). One session = one mode for 3-6 h, screen off, unplugged.
///
/// Modes: idle (only the logging foreground service), audio (microphone + model, no GPS, no mesh),
/// audio_gps (+ GPS behaviour analysis), full (+ mesh beacons/relay, i.e. normal monitoring).
/// Battery % is sampled every minute; the drain rate is the least-squares slope, which is more
/// robust than (start - end) / hours on 1 % steps. A sample taken while charging invalidates the session.
class BatterySession {
  BatterySession._();
  static final BatterySession instance = BatterySession._();
  static const modes = ['idle', 'audio', 'audio_gps', 'full'];

  final Battery _battery = Battery();
  Timer? _timer;
  String? mode;
  DateTime? startedAt;
  final List<Map<String, Object?>> samples = [];
  bool charged = false;
  bool get running => _timer != null;
  void Function()? onChanged;

  Future<void> start(String m) async {
    if (running) return;
    final c = MonitoringController.instance;
    mode = m;
    samples.clear();
    charged = false;
    startedAt = DateTime.now().toUtc();
    if (m == 'idle') {
      await ForegroundMonitor.start();
    } else {
      c.gpsEnabled = m != 'audio';
      c.meshEnabled = m == 'full';
      await c.start();
    }
    await _sample();
    _timer = Timer.periodic(const Duration(minutes: 1), (_) => _sample());
    onChanged?.call();
  }

  Future<void> _sample() async {
    final state = await _battery.batteryState;
    final tS = DateTime.now().toUtc().difference(startedAt!).inSeconds;
    // Charging in the first 3 min is the tester unplugging right after Start; the server trims it.
    if ((state == BatteryState.charging || state == BatteryState.full) && tS > 180) charged = true;
    samples.add({'t_s': tS, 'pct': await _battery.batteryLevel, 'state': state.name});
    onChanged?.call();
  }

  /// Least-squares drain in %/h (positive = draining).
  double? get drainPerHour {
    if (samples.length < 3) return null;
    final xs = samples.map((s) => (s['t_s'] as int) / 3600).toList();
    final ys = samples.map((s) => (s['pct'] as int).toDouble()).toList();
    final mx = xs.reduce((a, b) => a + b) / xs.length, my = ys.reduce((a, b) => a + b) / ys.length;
    var num = 0.0, den = 0.0;
    for (var i = 0; i < xs.length; i++) {
      num += (xs[i] - mx) * (ys[i] - my);
      den += (xs[i] - mx) * (xs[i] - mx);
    }
    return den == 0 ? null : -num / den;
  }

  Future<Map<String, Object?>> stop() async {
    _timer?.cancel();
    _timer = null;
    await _sample();
    final c = MonitoringController.instance;
    if (mode == 'idle') {
      await ForegroundMonitor.stop();
    } else {
      await c.stop();
    }
    c.gpsEnabled = true;
    c.meshEnabled = true;
    final hours = (samples.last['t_s'] as int) / 3600;
    final record = <String, Object?>{
      'mode': mode,
      'duration_hours': hours,
      'battery_start_pct': samples.first['pct'],
      'battery_end_pct': samples.last['pct'],
      'drain_pct_per_hour_slope': drainPerHour,
      'valid': !charged && hours >= 1,
      'invalid_reason': charged ? 'charging during session' : hours < 1 ? 'shorter than 1 h' : null,
      'samples': List<Map<String, Object?>>.from(samples),
    };
    await FieldLog.add(11, 'battery_session', record);
    onChanged?.call();
    return record;
  }
}
