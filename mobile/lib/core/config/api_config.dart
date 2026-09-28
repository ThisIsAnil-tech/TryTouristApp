import 'package:shared_preferences/shared_preferences.dart';

/// Backend address. The build-time value (--dart-define=API_BASE_URL=...) is the default; the
/// "Server" button on the login screen overrides it on the phone, so one APK works with any backend
/// (LAN IP, tunnel URL, deployed server).
class ApiConfig {
  static const String defaultBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000/api/v1');
  static const _key = 'api_base_url';
  static String baseUrl = defaultBaseUrl;

  static Future<void> load() async {
    final saved = (await SharedPreferences.getInstance()).getString(_key);
    if (saved != null && saved.isNotEmpty) baseUrl = saved;
  }

  static Future<void> save(String url) async {
    baseUrl = normalize(url);
    await (await SharedPreferences.getInstance()).setString(_key, baseUrl);
  }

  /// Accepts "192.168.1.23:8000", "https://x.trycloudflare.com", or a full ".../api/v1" URL.
  static String normalize(String url) {
    var s = url.trim();
    if (!s.startsWith('http://') && !s.startsWith('https://')) s = 'http://$s';
    while (s.endsWith('/')) {
      s = s.substring(0, s.length - 1);
    }
    return s.endsWith('/api/v1') ? s : '$s/api/v1';
  }
}
