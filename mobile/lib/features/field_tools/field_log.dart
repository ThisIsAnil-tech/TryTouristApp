import 'dart:convert';

import 'package:device_info_plus/device_info_plus.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/network/api_client.dart';
import '../experiments/telemetry_service.dart';

/// Offline-first store for field-experiment measurements.
///
/// Records are kept on the phone (tests often run with no network) and uploaded later to
/// /experiments/records, or exported as JSON. Every record carries the phone model and Android
/// version so results can be grouped per device in the paper.
class FieldLog {
  static const _key = 'field_log_v1';
  static Map<String, Object?>? _device;

  static Future<Map<String, Object?>> device() async {
    if (_device != null) return _device!;
    try {
      final a = await DeviceInfoPlugin().androidInfo;
      _device = {'manufacturer': a.manufacturer, 'model': a.model, 'android': a.version.release, 'sdk': a.version.sdkInt,
                 'soc': a.hardware, 'abis': a.supportedAbis};
    } catch (_) {
      _device = {'model': 'unknown'};
    }
    return _device!;
  }

  static Future<void> add(int experimentNo, String kind, Map<String, Object?> payload) async {
    final prefs = await SharedPreferences.getInstance();
    final list = prefs.getStringList(_key) ?? [];
    list.add(jsonEncode({
      'experiment_no': experimentNo,
      'payload': {'kind': kind, 'recorded_at': DateTime.now().toUtc().toIso8601String(), 'device': await device(), ...payload},
    }));
    await prefs.setStringList(_key, list);
  }

  static Future<List<Map<String, dynamic>>> all() async {
    final prefs = await SharedPreferences.getInstance();
    return (prefs.getStringList(_key) ?? []).map((e) => Map<String, dynamic>.from(jsonDecode(e) as Map)).toList();
  }

  static Future<String> exportJson() async => const JsonEncoder.withIndent(' ').convert(await all());

  /// Uploads every stored record; keeps the ones that fail. Returns (uploaded, remaining).
  static Future<(int, int)> upload(ApiClient api, FlutterSecureStorage storage) async {
    final telemetry = TelemetryService(api.dio, storage);
    final prefs = await SharedPreferences.getInstance();
    final left = <String>[];
    var ok = 0;
    for (final raw in prefs.getStringList(_key) ?? <String>[]) {
      final r = Map<String, dynamic>.from(jsonDecode(raw) as Map);
      try {
        await telemetry.recordObservation(
            experimentNo: r['experiment_no'] as int, payload: Map<String, Object?>.from(r['payload'] as Map), datasetVersion: 'field-2026');
        ok++;
      } catch (_) {
        left.add(raw);
      }
    }
    await prefs.setStringList(_key, left);
    return (ok, left.length);
  }

  static Future<void> clear() async => (await SharedPreferences.getInstance()).remove(_key);
}
