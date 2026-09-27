import 'dart:convert';
import 'package:crypto/crypto.dart';
import 'package:device_info_plus/device_info_plus.dart';

class DeviceIdService {
  Future<String> getHashedDeviceId() async {
    final info = await DeviceInfoPlugin().androidInfo;
    final raw = '${info.id}|${info.manufacturer}|${info.model}';
    return sha256.convert(utf8.encode(raw)).toString();
  }
}
