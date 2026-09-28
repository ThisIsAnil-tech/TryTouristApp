import 'package:flutter_foreground_task/flutter_foreground_task.dart';

/// Keeps the app process at foreground priority while monitoring, so the
/// microphone, GPS and mesh radios keep running with the screen off.
class ForegroundMonitor {
  static bool _initialised = false;

  static void _init() {
    if (_initialised) return;
    FlutterForegroundTask.init(
      androidNotificationOptions: AndroidNotificationOptions(
        channelId: 'edge_guard_monitoring',
        channelName: 'Safety monitoring',
        channelDescription: 'Shown while Edge Guard listens for distress and tracks your safety.',
      ),
      iosNotificationOptions: const IOSNotificationOptions(),
      foregroundTaskOptions: ForegroundTaskOptions(eventAction: ForegroundTaskEventAction.nothing(), allowWakeLock: true, allowWifiLock: true),
    );
    _initialised = true;
  }

  static Future<void> start() async {
    _init();
    if (await FlutterForegroundTask.isRunningService) return;
    await FlutterForegroundTask.startService(
      serviceId: 4101,
      notificationTitle: 'Edge Guard is protecting you',
      notificationText: 'Listening for distress, tracking movement, relaying mesh SOS',
      serviceTypes: [ForegroundServiceTypes.microphone, ForegroundServiceTypes.location, ForegroundServiceTypes.connectedDevice],
    );
  }

  static Future<void> update(String text) async {
    if (await FlutterForegroundTask.isRunningService) {
      await FlutterForegroundTask.updateService(notificationTitle: 'Edge Guard is protecting you', notificationText: text);
    }
  }

  static Future<void> stop() async {
    if (await FlutterForegroundTask.isRunningService) await FlutterForegroundTask.stopService();
  }
}
