import 'dart:async';

import 'package:dio/dio.dart';
import 'package:geolocator/geolocator.dart';
import 'package:record/record.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:battery_plus/battery_plus.dart';

import '../../core/config/api_config.dart';
import '../devices/device_service.dart';
import '../experiments/telemetry_service.dart';
import '../edge_ai/tflite_service.dart';

class MonitoringController {
  final AudioRecorder recorder = AudioRecorder();
  final Dio dio = Dio(BaseOptions(baseUrl: ApiConfig.baseUrl));
  final storage = const FlutterSecureStorage();
  final TfliteService tflite = TfliteService();
  final Battery battery = Battery();
  late final TelemetryService telemetry = TelemetryService(dio, storage);
  StreamSubscription<Position>? positionSub;
  DateTime? monitoringStartedAt;
  int? monitoringBatteryStartPct;
  String? monitoringDeviceIdHash;
  String locationStatus = 'Waiting';
  String audioStatus = 'Model not loaded';
  bool active = false;

  Future<void> initialize() async {
    try {
      await tflite.load();
      audioStatus = 'Model loaded';
    } catch (_) {
      audioStatus = 'Model unavailable';
    }
  }

  Future<void> start() async {
    if (active) return;
    final permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      throw StateError('Location permission required');
    }
    final deviceId = await DeviceService().registerCurrentDevice();
    monitoringBatteryStartPct = await battery.batteryLevel;
    monitoringStartedAt = DateTime.now().toUtc();
    monitoringDeviceIdHash = deviceId;
    positionSub = Geolocator.getPositionStream(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 5,
      ),
    ).listen((p) async {
      locationStatus =
          '${p.latitude.toStringAsFixed(5)}, ${p.longitude.toStringAsFixed(5)}';
      final token = await storage.read(key: 'access_token');
      if (token == null) return;
      try {
        await dio.post(
          '/locations/ingest',
          options: Options(headers: {'Authorization': 'Bearer $token'}),
          data: {
            'device_id_hash': deviceId,
            'lat': p.latitude,
            'lon': p.longitude,
            'accuracy_m': p.accuracy,
            'speed_mps': p.speed,
            'heading_deg': p.heading,
            'recorded_at': DateTime.now().toUtc().toIso8601String(),
          },
        );
      } catch (_) {}
    });
    active = true;
    audioStatus = audioStatus == 'Model loaded'
        ? 'Ready for model inference'
        : audioStatus;
  }

  Future<void> stop() async {
    await positionSub?.cancel();
    positionSub = null;
    active = false;
    audioStatus = 'Paused';
    final startedAt = monitoringStartedAt;
    final startPct = monitoringBatteryStartPct;
    final deviceId = monitoringDeviceIdHash;
    monitoringStartedAt = null;
    monitoringBatteryStartPct = null;
    monitoringDeviceIdHash = null;
    if (startedAt == null || startPct == null || deviceId == null) return;
    final elapsed = DateTime.now().toUtc().difference(startedAt).inMilliseconds;
    if (elapsed <= 0) return;
    try {
      await telemetry.recordBatterySession(
        batteryStartPct: startPct,
        batteryEndPct: await battery.batteryLevel,
        durationHours: elapsed / 3600000,
        deviceIdHash: deviceId,
      );
    } catch (_) {
      // Monitoring has stopped; a telemetry upload failure must not keep GPS active.
    }
  }
}
