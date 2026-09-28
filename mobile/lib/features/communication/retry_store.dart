import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import 'emergency_packet.dart';

class PendingEmergency {
  PendingEmergency({required this.payload, required this.packet, required this.queuedAt, this.attempts = 0, this.lastTier = 'none', this.meshHandoffs = 0});
  final EmergencyPayload payload;
  final String packet;
  final DateTime queuedAt;
  int attempts;
  String lastTier;
  int meshHandoffs;

  Map<String, dynamic> toJson() => {'payload': payload.toJson(), 'packet': packet, 'queued_at': queuedAt.toIso8601String(), 'attempts': attempts, 'last_tier': lastTier, 'mesh_handoffs': meshHandoffs};
  static PendingEmergency fromJson(Map<String, dynamic> j) => PendingEmergency(
      payload: EmergencyPayload.fromJson(Map<String, dynamic>.from(j['payload'] as Map)), packet: j['packet'] as String,
      queuedAt: DateTime.parse(j['queued_at'] as String), attempts: j['attempts'] as int? ?? 0,
      lastTier: j['last_tier'] as String? ?? 'none', meshHandoffs: j['mesh_handoffs'] as int? ?? 0);
}

/// Local retry buffer: emergencies not yet confirmed by the backend survive app
/// restarts and are retried until an internet or SMS attempt succeeds.
class RetryStore {
  static const _key = 'emergency_retry_store_v1';
  static const maxAge = Duration(hours: 24); // matches the backend packet acceptance window

  Future<List<PendingEmergency>> all() async {
    final raw = (await SharedPreferences.getInstance()).getString(_key);
    if (raw == null) return [];
    final items = (jsonDecode(raw) as List).map((e) => PendingEmergency.fromJson(Map<String, dynamic>.from(e as Map))).toList();
    return items.where((e) => DateTime.now().difference(e.queuedAt) < maxAge).toList();
  }

  Future<void> _save(List<PendingEmergency> items) async =>
      (await SharedPreferences.getInstance()).setString(_key, jsonEncode(items.map((e) => e.toJson()).toList()));

  Future<void> put(PendingEmergency item) async {
    final items = await all();
    items.removeWhere((e) => e.payload.clientEventId == item.payload.clientEventId);
    items.add(item);
    await _save(items);
  }

  Future<void> remove(String clientEventId) async {
    final items = await all();
    items.removeWhere((e) => e.payload.clientEventId == clientEventId);
    await _save(items);
  }
}
