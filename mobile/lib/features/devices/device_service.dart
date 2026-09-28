import 'package:device_info_plus/device_info_plus.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../core/network/api_client.dart';
import '../../core/utils/device_id.dart';

class DeviceService {
  DeviceService({ApiClient? api, this.storage = const FlutterSecureStorage()}) : api = api ?? ApiClient(const FlutterSecureStorage());
  final ApiClient api;
  final FlutterSecureStorage storage;

  /// Registers this phone and stores the credentials needed to raise an
  /// emergency offline: user id, device hash, packet signing key and SMS gateway.
  Future<String> registerCurrentDevice() async {
    if (await storage.read(key: 'access_token') == null) throw StateError('Not authenticated');
    final info = await DeviceInfoPlugin().androidInfo;
    final idHash = await DeviceIdService().getHashedDeviceId();
    final r = await api.dio.post('/devices/register', data: {
      'device_id_hash': idHash,
      'platform': 'android',
      'model': '${info.manufacturer} ${info.model}',
      'app_version': '1.0.0',
    });
    final d = Map<String, dynamic>.from(r.data as Map);
    await storage.write(key: 'device_id_hash', value: idHash);
    await storage.write(key: 'user_id', value: d['user_id'] as String);
    await storage.write(key: 'mesh_key', value: d['mesh_key'] as String);
    await storage.write(key: 'sms_gateway_number', value: (d['sms_gateway_number'] as String?) ?? '');
    return idHash;
  }
}
