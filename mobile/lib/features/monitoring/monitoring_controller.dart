import 'dart:async';
import 'package:dio/dio.dart';
import 'package:geolocator/geolocator.dart';
import 'package:record/record.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../../core/config/api_config.dart';
import '../devices/device_service.dart';
import '../edge_ai/tflite_service.dart';

class MonitoringController {
  final AudioRecorder recorder = AudioRecorder();
  final Dio dio = Dio(BaseOptions(baseUrl: ApiConfig.baseUrl));
  final storage = const FlutterSecureStorage();
  final TfliteService tflite = TfliteService();
  StreamSubscription<Position>? positionSub;
  String locationStatus = 'Waiting';
  String audioStatus = 'Model not loaded';
  bool active = false;

  Future<void> initialize() async {
    try { await tflite.load(); audioStatus = 'Model loaded'; } catch (_) { audioStatus = 'Model unavailable'; }
  }

  Future<void> start() async {
    if (active) return;
    final permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) throw StateError('Location permission required');
    final deviceId = await DeviceService().registerCurrentDevice();
    positionSub = Geolocator.getPositionStream(locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, distanceFilter: 5)).listen((p) async {
      locationStatus = '${p.latitude.toStringAsFixed(5)}, ${p.longitude.toStringAsFixed(5)}';
      final token = await storage.read(key: 'access_token');
      if (token == null) return;
      try {
        await dio.post('/locations/ingest', options: Options(headers: {'Authorization': 'Bearer $token'}), data: {
          'device_id_hash': deviceId, 'lat': p.latitude, 'lon': p.longitude, 'accuracy_m': p.accuracy, 'speed_mps': p.speed, 'heading_deg': p.heading, 'recorded_at': DateTime.now().toUtc().toIso8601String(),
        });
      } catch (_) {}
    });
    active = true;
    audioStatus = audioStatus == 'Model loaded' ? 'Ready for model inference' : audioStatus;
  }

  Future<void> stop() async {
    await positionSub?.cancel();
    positionSub = null;
    active = false;
    audioStatus = 'Paused';
  }
}
