import 'package:permission_handler/permission_handler.dart';

class PermissionService {
  /// Required for monitoring: microphone (Edge AI), location (GPS analysis), notifications.
  Future<bool> requestSafetyPermissions() async {
    final results = await [Permission.microphone, Permission.locationWhenInUse, Permission.notification].request();
    return results.values.every((s) => s.isGranted || s.isLimited);
  }

  /// Optional tiers: peer-to-peer mesh radios and direct SMS. Monitoring still runs without them.
  Future<void> requestMeshPermissions() async {
    await [
      Permission.bluetoothScan,
      Permission.bluetoothAdvertise,
      Permission.bluetoothConnect,
      Permission.nearbyWifiDevices,
      Permission.sms,
    ].request();
  }
}
