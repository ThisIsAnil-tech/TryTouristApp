import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../config/api_config.dart';

/// Authenticated client. Access tokens expire after minutes while monitoring runs
/// for hours, so a 401 triggers one refresh-and-retry.
class ApiClient {
  final Dio dio = Dio(BaseOptions(baseUrl: ApiConfig.baseUrl, headers: {'Content-Type': 'application/json'}, connectTimeout: const Duration(seconds: 8)));
  final FlutterSecureStorage storage;
  Future<bool>? _refreshing;

  ApiClient(this.storage) {
    dio.interceptors.add(InterceptorsWrapper(
      onRequest: (o, h) async {
        o.baseUrl = ApiConfig.baseUrl; // follows a server change made on the login screen
        final t = await storage.read(key: 'access_token');
        if (t != null) o.headers['Authorization'] = 'Bearer $t';
        h.next(o);
      },
      onError: (e, h) async {
        final req = e.requestOptions;
        if (e.response?.statusCode == 401 && req.extra['retried'] != true && !req.path.startsWith('/auth/')) {
          if (await refreshToken()) {
            try {
              req.extra['retried'] = true;
              req.headers['Authorization'] = 'Bearer ${await storage.read(key: 'access_token')}';
              return h.resolve(await dio.fetch(req));
            } on DioException catch (retryError) {
              return h.next(retryError);
            }
          }
        }
        h.next(e);
      },
    ));
  }

  Future<bool> refreshToken() => _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);

  Future<bool> _doRefresh() async {
    final refresh = await storage.read(key: 'refresh_token');
    if (refresh == null) return false;
    try {
      final r = await Dio(BaseOptions(baseUrl: ApiConfig.baseUrl)).post('/auth/refresh', data: {'refresh_token': refresh});
      await storage.write(key: 'access_token', value: r.data['access_token'] as String);
      if (r.data['refresh_token'] != null) await storage.write(key: 'refresh_token', value: r.data['refresh_token'] as String);
      return true;
    } catch (_) {
      return false;
    }
  }
}
