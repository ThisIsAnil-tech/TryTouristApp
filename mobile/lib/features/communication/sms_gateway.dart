import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/network/api_client.dart';
import '../field_tools/field_log.dart';
import 'emergency_packet.dart';
import 'telephony_channel.dart';

/// SMS gateway mode: this phone (with a SIM and internet) receives tourists' signed SOS SMS and forwards
/// them to the server, replacing a paid SMS provider. Android's SmsGatewayReceiver queues each packet in
/// shared preferences; this class drains the queue immediately on arrival and every 10 s as a fallback.
/// Tourist phones text the number in SMS_GATEWAY_NUMBER (backend .env), i.e. this phone's SIM number.
class SmsGateway {
  SmsGateway._();
  static final SmsGateway instance = SmsGateway._();
  static const enabledKey = 'sms_gateway_enabled';
  static const _inboxKey = 'sms_gateway_inbox';

  ApiClient? _api;
  Timer? _timer;
  bool _draining = false;
  int forwarded = 0;
  String status = 'off';
  void Function()? onChanged;

  Future<bool> get enabled async => (await SharedPreferences.getInstance()).getBool(enabledKey) ?? false;

  /// Call once at app start; does nothing until gateway mode is switched on.
  Future<void> attach(ApiClient api) async {
    _api = api;
    TelephonyChannel.onSmsGatewayInbox(() => drain());
    if (await enabled) _startTimer();
  }

  Future<void> setEnabled(bool on) async {
    await (await SharedPreferences.getInstance()).setBool(enabledKey, on);
    if (on) {
      _startTimer();
      await drain();
    } else {
      _timer?.cancel();
      status = 'off';
      onChanged?.call();
    }
  }

  void _startTimer() {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 10), (_) => drain());
    status = 'waiting for SMS';
    onChanged?.call();
  }

  Future<void> drain() async {
    final api = _api;
    if (api == null || _draining) return;
    _draining = true;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.reload(); // the Android receiver writes behind the plugin's cache
      final raw = prefs.getString(_inboxKey);
      if (raw == null || raw == '[]') return;
      await prefs.setString(_inboxKey, '[]');
      final keep = <Map<String, dynamic>>[];
      for (final m in (jsonDecode(raw) as List).cast<Map>()) {
        final body = m['body'] as String;
        final rxMs = (m['rx_ms'] as num?)?.toInt();
        try {
          final r = await api.dio.post('/webhooks/sms-gateway', data: {'packet': body, 'from_number': m['from'], 'received_at_ms': rxMs});
          forwarded++;
          status = 'forwarded $forwarded';
          await FieldLog.add(6, 'sms_gateway_rx', {
            'client_event_id': EmergencyPacket.eventIdOf(body), 'gateway_rx_ms': rxMs,
            'forwarded_ms': DateTime.now().millisecondsSinceEpoch, 'chars': body.length,
            'server_status': (r.data as Map)['status'], 'event_id': (r.data as Map)['event_id_public'],
          });
        } on DioException catch (e) {
          if (e.response?.statusCode == 422) continue; // forged/invalid packet: drop
          keep.add(Map<String, dynamic>.from(m)); // offline: retry later
          status = 'server unreachable, ${keep.length} queued';
        }
      }
      if (keep.isNotEmpty) {
        await prefs.reload();
        final newer = (jsonDecode(prefs.getString(_inboxKey) ?? '[]') as List);
        await prefs.setString(_inboxKey, jsonEncode([...keep, ...newer]));
      }
    } finally {
      _draining = false;
      onChanged?.call();
    }
  }
}
