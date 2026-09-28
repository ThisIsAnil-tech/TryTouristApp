import 'dart:async';
import 'dart:convert';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/network/api_client.dart';
import '../mesh/mesh_service.dart';
import 'emergency_packet.dart';
import 'retry_store.dart';
import 'telephony_channel.dart';

class DispatchResult {
  DispatchResult(this.tier, this.delivered, {this.eventId, this.status, this.detail});
  final String tier; // internet | sms | mesh | queued | rejected
  final bool delivered; // confirmed by the backend (internet) or the cellular network (sms)
  final String? eventId;
  final String? status;
  final String? detail;
  String describe() => switch (tier) {
        'internet' => 'Sent over internet${eventId != null ? ' ($eventId)' : ''}: $status',
        'sms' => 'Sent by SMS ${detail ?? ''}'.trim(),
        'mesh' => 'Handed to nearby phone over mesh; retrying until confirmed',
        'rejected' => 'Server did not raise an emergency: ${detail ?? status}',
        _ => 'No network or nearby phones; stored and retrying',
      };
}

/// Communication Controller (111): Internet (112) -> SMS (113) -> Mesh (114),
/// with a persistent retry store for anything not yet confirmed.
class CommunicationController {
  CommunicationController(this.api, {this.storage = const FlutterSecureStorage()}) {
    mesh = MeshService(isGateway: canReachBackend, uploadAsGateway: _relayAsGateway);
  }

  final ApiClient api;
  final FlutterSecureStorage storage;
  final RetryStore retryStore = RetryStore();
  late final MeshService mesh;
  Timer? _retryTimer;
  StreamSubscription<List<ConnectivityResult>>? _connSub;
  void Function(String message)? onLog;
  static const _contactsKey = 'emergency_contacts_cache_v1';

  /// Stage timings of the most recent [dispatch], ms from its start (tier-fallback experiment).
  List<Map<String, Object?>> lastTimeline = const [];

  Future<void> start({bool withMesh = true}) async {
    if (withMesh) await mesh.start();
    _retryTimer = Timer.periodic(const Duration(seconds: 60), (_) => retryPending());
    _connSub = Connectivity().onConnectivityChanged.listen((_) => retryPending());
    await refreshContactsCache();
    unawaited(retryPending());
  }

  Future<void> stop() async {
    _retryTimer?.cancel();
    await _connSub?.cancel();
    await mesh.stop();
  }

  Future<bool> _hasNetworkInterface() async {
    final r = await Connectivity().checkConnectivity();
    return r.any((c) => c != ConnectivityResult.none && c != ConnectivityResult.bluetooth);
  }

  /// Gateway capability used by the mesh: internet to the backend, or cellular SMS to the gateway number.
  Future<bool> canReachBackend() async {
    if (await _hasNetworkInterface() && await storage.read(key: 'access_token') != null) return true;
    return await _smsGatewayNumber() != null && await TelephonyChannel.hasCellularService() && await Permission.sms.isGranted;
  }

  Future<String?> _smsGatewayNumber() async {
    final n = await storage.read(key: 'sms_gateway_number');
    return (n == null || n.isEmpty) ? null : n;
  }

  Future<void> refreshContactsCache() async {
    try {
      final r = await api.dio.get('/users/me/contacts');
      final phones = (r.data as List).map((c) => (c as Map)['phone'] as String).toList();
      await (await SharedPreferences.getInstance()).setString(_contactsKey, jsonEncode(phones));
    } catch (_) {}
  }

  Future<List<String>> _cachedContacts() async {
    final raw = (await SharedPreferences.getInstance()).getString(_contactsKey);
    return raw == null ? [] : List<String>.from(jsonDecode(raw) as List);
  }

  Future<String?> packetFor(EmergencyPayload p) => _packetFor(p);
  Future<String?> smsGatewayNumber() => _smsGatewayNumber();

  Future<String?> _packetFor(EmergencyPayload p) async {
    final key = await storage.read(key: 'mesh_key');
    return key == null ? null : EmergencyPacket.build(p, key);
  }

  // ---- tiers ----------------------------------------------------------------
  /// Returns a result when the backend answered; null when unreachable.
  Future<DispatchResult?> _internet(EmergencyPayload p) async {
    if (!await _hasNetworkInterface()) return null;
    try {
      final r = await api.dio.post('/sos',
          data: p.toApi(),
          options: Options(sendTimeout: const Duration(seconds: 8), receiveTimeout: const Duration(seconds: 12)));
      final d = Map<String, dynamic>.from(r.data as Map);
      if (d['status'] == 'rejected') return DispatchResult('rejected', false, status: 'rejected', detail: d['reason'] as String?);
      return DispatchResult('internet', true, eventId: d['event_id_public'] as String?, status: d['status'] as String?);
    } on DioException catch (e) {
      final code = e.response?.statusCode;
      // 401: session lost (refresh failed) -- the signed packet tiers do not need a session, so fall through.
      if (code != null && code >= 400 && code < 500 && code != 401 && code != 408 && code != 429) {
        return DispatchResult('rejected', false, status: '$code', detail: e.response?.data.toString());
      }
      return null;
    }
  }

  Future<DispatchResult?> _sms(EmergencyPayload p, String? packet, {bool notifyContacts = true}) async {
    if (!await TelephonyChannel.hasCellularService()) return null;
    if (!await Permission.sms.request().isGranted) return null;
    final gateway = await _smsGatewayNumber();
    var backendOk = false;
    if (gateway != null && packet != null) backendOk = await TelephonyChannel.sendSms(gateway, packet);
    var contactsOk = 0;
    for (final phone in notifyContacts ? await _cachedContacts() : const <String>[]) {
      if (await TelephonyChannel.sendSms(phone, p.contactSms())) contactsOk++;
    }
    if (!backendOk && contactsOk == 0) return null;
    return DispatchResult('sms', backendOk, detail: '(${backendOk ? 'server' : 'server not reached'}, $contactsOk contact(s))');
  }

  /// Sends an emergency through the first tier that works.
  ///
  /// Field experiments only: [onlyTier] (internet | sms | mesh) skips the other tiers and
  /// [notifyContacts] = false keeps test alerts away from the real emergency contacts.
  Future<DispatchResult> dispatch(EmergencyPayload p, {String? onlyTier, bool notifyContacts = true}) async {
    final sw = Stopwatch()..start();
    final timeline = <Map<String, Object?>>[];
    void mark(String stage, [Object? detail]) => timeline.add({'stage': stage, 'ms': sw.elapsedMilliseconds, if (detail != null) 'detail': '$detail'});
    lastTimeline = timeline;
    bool use(String tier) => onlyTier == null || onlyTier == tier;
    final packet = await _packetFor(p);
    mark('packet_built', packet?.length);
    DispatchResult? internet;
    if (use('internet')) {
      mark('internet_start');
      internet = await _internet(p);
      mark('internet_end', internet?.tier ?? 'unreachable');
    }
    if (internet != null) {
      if (packet != null) await retryStore.remove(p.clientEventId);
      onLog?.call(internet.describe());
      return internet;
    }
    final pending = PendingEmergency(payload: p, packet: packet ?? '', queuedAt: DateTime.now(), attempts: 1);
    DispatchResult? sms;
    if (use('sms')) {
      mark('sms_start');
      sms = await _sms(p, packet, notifyContacts: notifyContacts);
      mark('sms_end', sms == null ? 'unavailable' : (sms.delivered ? 'sent_to_gateway' : 'contacts_only'));
    }
    if (sms != null) {
      pending.lastTier = 'sms';
      // Only the server copy confirms the emergency; keep retrying the internet tier until then.
      if (sms.delivered) {
        await retryStore.remove(p.clientEventId);
      } else {
        await retryStore.put(pending);
      }
      onLog?.call(sms.describe());
      return sms;
    }
    if (use('mesh')) mark('mesh_start');
    if (use('mesh') && packet != null && await mesh.originate(packet)) {
      mark('mesh_handed_off');
      pending
        ..lastTier = 'mesh'
        ..meshHandoffs = 1;
      await retryStore.put(pending);
      onLog?.call('Mesh hand-off');
      return DispatchResult('mesh', false);
    }
    mark('queued');
    pending.lastTier = 'queued';
    await retryStore.put(pending);
    return DispatchResult('queued', false);
  }

  bool _retrying = false;
  Future<void> retryPending() async {
    if (_retrying) return;
    _retrying = true;
    try {
      for (final item in await retryStore.all()) {
        item.attempts++;
        final internet = await _internet(item.payload);
        if (internet != null) {
          await retryStore.remove(item.payload.clientEventId);
          onLog?.call('Pending emergency delivered: ${internet.describe()}');
          continue;
        }
        if (item.lastTier != 'sms') {
          final sms = await _sms(item.payload, item.packet.isEmpty ? null : item.packet);
          if (sms != null && sms.delivered) {
            await retryStore.remove(item.payload.clientEventId);
            continue;
          }
          if (sms != null) item.lastTier = 'sms';
        }
        if (item.packet.isNotEmpty && mesh.connectedCount > 0 && await mesh.originate(item.packet)) {
          item.meshHandoffs++;
          item.lastTier = item.lastTier == 'sms' ? 'sms' : 'mesh';
        }
        await retryStore.put(item);
      }
    } finally {
      _retrying = false;
    }
  }

  /// Called when this phone is the gateway for a packet relayed over the mesh.
  Future<bool> _relayAsGateway(String packet, int hops, List<String> path) async {
    if (await _hasNetworkInterface() && await storage.read(key: 'access_token') != null) {
      try {
        await api.dio.post('/mesh/relay/device', data: {'packet': packet, 'hops': hops, 'path': path});
        onLog?.call('Relayed a mesh SOS to the server');
        return true;
      } on DioException catch (e) {
        if (e.response?.statusCode == 422) return true; // invalid/forged packet: drop, do not keep relaying
      }
    }
    final gateway = await _smsGatewayNumber();
    if (gateway != null && await TelephonyChannel.hasCellularService() && await Permission.sms.isGranted) {
      return TelephonyChannel.sendSms(gateway, packet);
    }
    return false;
  }
}
