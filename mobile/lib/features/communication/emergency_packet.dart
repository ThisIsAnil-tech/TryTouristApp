import 'dart:convert';
import 'dart:math';

import 'package:crypto/crypto.dart';

/// Emergency payload produced by the SOS Decision Pipeline (110).
class EmergencyPayload {
  EmergencyPayload({
    required this.clientEventId,
    required this.userId,
    required this.deviceIdHash,
    required this.trigger,
    required this.lat,
    required this.lon,
    required this.createdAt,
    this.confidence,
    this.gpsAnomaly = false,
    this.gpsReason,
    this.label,
    this.localRiskScore,
    this.message,
  });

  final String clientEventId;
  final String userId;
  final String deviceIdHash;
  final String trigger; // manual | audio | gps | combined
  final double lat, lon;
  final DateTime createdAt;
  final double? confidence;
  final bool gpsAnomaly;
  final String? gpsReason;
  final String? label;
  final double? localRiskScore;
  final String? message;

  static String newEventId() {
    final r = Random.secure();
    return List.generate(16, (_) => r.nextInt(256).toRadixString(16).padLeft(2, '0')).join();
  }

  /// JSON body for POST /sos (internet tier).
  Map<String, dynamic> toApi({String deliveredVia = 'internet'}) => {
        'device_id_hash': deviceIdHash,
        'trigger_source': trigger,
        'distress_confidence': confidence,
        'gps_anomaly': gpsAnomaly,
        'gps_anomaly_reason': gpsReason,
        'lat': lat,
        'lon': lon,
        'message': message,
        'client_event_id': clientEventId,
        'delivered_via': deliveredVia,
        'detected_label': label,
        'local_risk_score': localRiskScore,
      };

  Map<String, dynamic> toJson() => {
        'client_event_id': clientEventId, 'user_id': userId, 'device_id_hash': deviceIdHash, 'trigger': trigger,
        'lat': lat, 'lon': lon, 'created_at': createdAt.toUtc().toIso8601String(), 'confidence': confidence,
        'gps_anomaly': gpsAnomaly, 'gps_reason': gpsReason, 'label': label, 'local_risk_score': localRiskScore, 'message': message,
      };

  static EmergencyPayload fromJson(Map<String, dynamic> j) => EmergencyPayload(
        clientEventId: j['client_event_id'] as String, userId: j['user_id'] as String, deviceIdHash: j['device_id_hash'] as String,
        trigger: j['trigger'] as String, lat: (j['lat'] as num).toDouble(), lon: (j['lon'] as num).toDouble(),
        createdAt: DateTime.parse(j['created_at'] as String), confidence: (j['confidence'] as num?)?.toDouble(),
        gpsAnomaly: j['gps_anomaly'] == true, gpsReason: j['gps_reason'] as String?, label: j['label'] as String?,
        localRiskScore: (j['local_risk_score'] as num?)?.toDouble(), message: j['message'] as String?,
      );

  /// Human-readable SMS for emergency contacts.
  String contactSms() {
    final what = switch (trigger) {
      'audio' => 'distress sound detected${label != null ? ' ($label)' : ''}',
      'gps' => 'abnormal stoppage detected',
      'combined' => 'distress detected',
      _ => 'SOS pressed',
    };
    return 'EDGE GUARD EMERGENCY: $what. Location: https://maps.google.com/?q=${lat.toStringAsFixed(6)},${lon.toStringAsFixed(6)} '
        'at ${createdAt.toUtc().toIso8601String().substring(0, 16)}Z';
  }
}

/// Signed EG1 packet for the SMS and mesh tiers.
/// Format and HMAC must match backend/app/services/packet_service.py.
class EmergencyPacket {
  static const prefix = 'EG1';

  static String body(EmergencyPayload p) => [
        prefix,
        p.clientEventId,
        p.userId,
        p.deviceIdHash,
        p.trigger,
        p.confidence == null ? '' : p.confidence!.toStringAsFixed(3),
        p.gpsAnomaly ? '1' : '0',
        p.lat.toStringAsFixed(6),
        p.lon.toStringAsFixed(6),
        (p.createdAt.toUtc().millisecondsSinceEpoch ~/ 1000).toString(),
        (p.label ?? '').replaceAll('|', ''),
      ].join('|');

  static String signature(String meshKey, String body) {
    final key = base64Url.decode(base64Url.normalize(meshKey));
    final mac = Hmac(sha256, key).convert(utf8.encode(body));
    return base64Url.encode(mac.bytes).replaceAll('=', '');
  }

  static String build(EmergencyPayload p, String meshKey) {
    final b = body(p);
    return '$b|${signature(meshKey, b)}';
  }

  /// Event id of a received packet (for de-duplication), or null when not an EG1 packet.
  static String? eventIdOf(String packet) {
    final parts = packet.split('|');
    return parts.length == 12 && parts[0] == prefix ? parts[1] : null;
  }
}
