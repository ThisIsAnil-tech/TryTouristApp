import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:device_info_plus/device_info_plus.dart';
import '../../core/config/api_config.dart';
import '../../core/utils/device_id.dart';

class DeviceService {
  final Dio dio = Dio(BaseOptions(baseUrl: ApiConfig.baseUrl));
  final storage = const FlutterSecureStorage();

  Future<String> registerCurrentDevice() async {
    final token = await storage.read(key: 'access_token');
    if (token == null) throw StateError('Not authenticated');
    final info = await DeviceInfoPlugin().androidInfo;
    final idHash = await DeviceIdService().getHashedDeviceId();
    await dio.post('/devices/register', options: Options(headers: {'Authorization': 'Bearer $token'}), data: {
      'device_id_hash': idHash,
      'platform': 'android',
      'model': '${info.manufacturer} ${info.model}',
      'app_version': '1.0.0',
    });
    await storage.write(key: 'device_id_hash', value: idHash);
    return idHash;
  }
}
