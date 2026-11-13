import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:geolocator/geolocator.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/network/api_client.dart';
import 'adaptive_threshold.dart';

class RiskSnapshot {
  RiskSnapshot({
    required this.score,
    required this.level,
    required this.lat,
    required this.lon,
    required this.fetchedAt,
    required this.degraded,
    this.weatherDesc,
    this.newsDesc,
  });

  final double score;
  final String level;
  final double lat, lon;
  final DateTime fetchedAt;
  final bool degraded;
  final String? weatherDesc;
  final String? newsDesc;

  double get threshold => AdaptiveThreshold.forRisk(score);

  Map<String, dynamic> toJson() => {
    'score': score,
    'level': level,
    'lat': lat,
    'lon': lon,
    'fetched_at': fetchedAt.toIso8601String(),
    'degraded': degraded,
    'weather_desc': weatherDesc,
    'news_desc': newsDesc,
  };

  static RiskSnapshot fromJson(Map<String, dynamic> j) => RiskSnapshot(
    score: (j['score'] as num).toDouble(),
    level: j['level'] as String,
    lat: (j['lat'] as num).toDouble(),
    lon: (j['lon'] as num).toDouble(),
    fetchedAt: DateTime.parse(j['fetched_at'] as String),
    degraded: j['degraded'] == true,
    weatherDesc: j['weather_desc'] as String?,
    newsDesc: j['news_desc'] as String?,
  );
}

/// Local Risk Cache (105): zone risk synced from the backend Risk Score Database
/// and persisted, so the adaptive threshold keeps working offline.
class LocalRiskCache {
  LocalRiskCache(this.api);
  final ApiClient api;
  static const _key = 'local_risk_cache_v1';
  static const refreshAfter = Duration(minutes: 15);
  static const refreshDistanceMeters = 1000.0;
  static const staleAfter = Duration(hours: 12);

  RiskSnapshot? current;

  Future<void> load() async {
    final raw = (await SharedPreferences.getInstance()).getString(_key);
    if (raw != null) current = RiskSnapshot.fromJson(jsonDecode(raw) as Map<String, dynamic>);
  }

  /// Risk score for decisions; ignored once too old to describe the tourist's situation.
  double? get usableScore {
    final c = current;
    if (c == null || DateTime.now().difference(c.fetchedAt) > staleAfter) return null;
    return c.score;
  }

  double get threshold => AdaptiveThreshold.forRisk(usableScore);

  bool needsRefresh(double lat, double lon) {
    final c = current;
    if (c == null) return true;
    if (DateTime.now().difference(c.fetchedAt) > refreshAfter) return true;
    return Geolocator.distanceBetween(c.lat, c.lon, lat, lon) > refreshDistanceMeters;
  }

  /// Returns true when the cache was updated; false (keeping the old value) when offline.
  Future<bool> refresh(double lat, double lon) async {
    try {
      final r = await api.dio.get('/risk/current', queryParameters: {'lat': lat, 'lon': lon}, options: Options(receiveTimeout: const Duration(seconds: 10)));
      final d = Map<String, dynamic>.from(r.data as Map);
      
      String? weatherDesc;
      String? newsDesc;
      if (d['components'] is Map) {
        final comp = Map<String, dynamic>.from(d['components'] as Map);
        final w = comp['weather'];
        if (w is num) {
          weatherDesc = w > 30 ? '⛈️ Severe weather risk (score: ${w.toInt()})' : '⛅ Clear skies / low weather risk';
        }
        final n = comp['news'];
        if (n is num) {
          newsDesc = n > 0 ? '⚠️ Incident/hazard news near zone' : '📰 No active hazard news';
        }
      }

      current = RiskSnapshot(
        score: (d['score'] as num).toDouble(),
        level: d['level'] as String,
        lat: lat,
        lon: lon,
        fetchedAt: DateTime.now(),
        degraded: d['degraded'] == true,
        weatherDesc: weatherDesc ?? '⛅ Low weather risk',
        newsDesc: newsDesc ?? '✅ No active alerts',
      );
      await (await SharedPreferences.getInstance()).setString(_key, jsonEncode(current!.toJson()));
      return true;
    } catch (_) {
      return false;
    }
  }
}
