import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../core/utils/device_id.dart';

class TelemetryService {
  final Dio dio;
  final FlutterSecureStorage storage;
  final DeviceIdService deviceIdService = DeviceIdService();

  TelemetryService(this.dio, this.storage);

  Future<void> recordObservation({
    required int experimentNo,
    required Map<String, Object?> payload,
    String? deviceIdHash,
    String? modelVersion,
    String? datasetVersion,
  }) async {
    final token = await storage.read(key: 'access_token');
    if (token == null) {
      throw StateError('Sign in before uploading experiment telemetry.');
    }

    await dio.post(
      '/experiments/records',
      options: Options(headers: {'Authorization': 'Bearer $token'}),
      data: {
        'experiment_no': experimentNo,
        'device_id_hash':
            deviceIdHash ?? await deviceIdService.getHashedDeviceId(),
        'model_version': modelVersion,
        'dataset_version': datasetVersion,
        'payload': payload,
      },
    );
  }

  Future<void> recordBatterySession({
    required int batteryStartPct,
    required int batteryEndPct,
    required double durationHours,
    required String deviceIdHash,
  }) async {
    if (durationHours <= 0) return;
    await recordObservation(
      experimentNo: 11,
      deviceIdHash: deviceIdHash,
      payload: {
        'duration_hours': durationHours,
        'battery_start_pct': batteryStartPct,
        'battery_end_pct': batteryEndPct,
      },
    );
  }
}
