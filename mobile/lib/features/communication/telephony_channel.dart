import 'package:flutter/services.dart';

/// Android telephony bridge (MainActivity.kt): cellular availability and
/// direct SMS sending with delivery-to-network confirmation.
class TelephonyChannel {
  static const _channel = MethodChannel('edgeguard/telephony');

  /// Called by the Android side when the SMS gateway receiver queued a packet.
  static void onSmsGatewayInbox(void Function() handler) {
    _channel.setMethodCallHandler((call) async {
      if (call.method == 'smsGatewayInbox') handler();
    });
  }

  /// True when a SIM is ready and registered on a mobile network.
  static Future<bool> hasCellularService() async {
    try {
      return await _channel.invokeMethod<bool>('hasCellularService') ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  /// Sends [body] (split into parts if needed). Returns true once the radio
  /// reports every part as sent; false on failure or timeout.
  static Future<bool> sendSms(String to, String body) async {
    try {
      return await _channel.invokeMethod<bool>('sendSms', {'to': to, 'body': body}) ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  /// Field experiment A8: sends [body] and returns epoch-ms timings
  /// {sent, start_ms, sent_ms, delivered_ms, parts, chars}; delivered_ms is the carrier delivery report.
  static Future<Map<String, Object?>> sendSmsTimed(String to, String body) async {
    try {
      final r = await _channel.invokeMethod<Map>('sendSmsTimed', {'to': to, 'body': body});
      return Map<String, Object?>.from(r ?? const {});
    } on PlatformException catch (e) {
      return {'sent': false, 'error': e.message};
    } on MissingPluginException {
      return {'sent': false, 'error': 'not on Android'};
    }
  }

  /// Number of SMS segments Android will split [body] into.
  static Future<int?> smsParts(String body) async {
    try {
      return await _channel.invokeMethod<int>('smsParts', {'body': body});
    } on PlatformException {
      return null;
    } on MissingPluginException {
      return null;
    }
  }
}
