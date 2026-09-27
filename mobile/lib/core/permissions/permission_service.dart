import 'package:permission_handler/permission_handler.dart';
class PermissionService {
  Future<bool> requestSafetyPermissions() async {final results=await [Permission.microphone,Permission.locationWhenInUse,Permission.notification].request();return results.values.every((s)=>s.isGranted||s.isLimited);}
}
