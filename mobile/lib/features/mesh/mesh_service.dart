import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:nearby_connections/nearby_connections.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../communication/emergency_packet.dart';
import 'mesh_routing.dart';

/// Peer-to-Peer Mesh Communication Module (114) over Google Nearby Connections
/// (Bluetooth / BLE / Wi-Fi, no internet required).
///
/// Every monitoring phone joins the mesh as a relay. Nodes exchange beacons
/// carrying their hop distance to a gateway; SOS packets are forwarded hop by
/// hop using [MeshRouting] until a node with connectivity uploads them.
class MeshService {
  MeshService({required this.isGateway, required this.uploadAsGateway});

  /// Whether this phone can currently deliver to the backend (internet or SMS).
  final Future<bool> Function() isGateway;

  /// Delivers a relayed packet from this phone; returns true on success.
  final Future<bool> Function(String packet, int hops, List<String> path) uploadAsGateway;

  static const _serviceId = 'com.edgeguard.mesh';
  static const _strategy = Strategy.P2P_CLUSTER;
  final Nearby _nearby = Nearby();
  final Map<String, MeshNeighbor> neighbors = {};
  final Set<String> _connected = {};
  final Set<String> _seen = {};
  final List<Map<String, dynamic>> _held = []; // relay packets awaiting a neighbour
  late String nodeId;
  int ownHops = MeshRouting.unknownHops;
  bool _gateway = false;
  bool running = false;
  Timer? _beaconTimer;
  void Function()? onChanged;
  String status = 'Mesh off';

  int get connectedCount => _connected.length;
  int get heldCount => _held.length;

  Future<void> start() async {
    if (running) return;
    final prefs = await SharedPreferences.getInstance();
    nodeId = prefs.getString('mesh_node_id') ?? _randomId();
    await prefs.setString('mesh_node_id', nodeId);
    running = true;
    try {
      await _nearby.startAdvertising(nodeId, _strategy,
          serviceId: _serviceId, onConnectionInitiated: _onInitiated, onConnectionResult: _onResult, onDisconnected: _onDisconnected);
      await _nearby.startDiscovery(nodeId, _strategy, serviceId: _serviceId, onEndpointFound: _onFound, onEndpointLost: (id) {
        if (id != null) _drop(id);
      });
      status = 'Mesh searching';
    } catch (e) {
      status = 'Mesh unavailable: $e';
    }
    _beaconTimer = Timer.periodic(const Duration(seconds: 20), (_) => _beacon());
    await _beacon();
    onChanged?.call();
  }

  Future<void> stop() async {
    running = false;
    _beaconTimer?.cancel();
    try {
      await _nearby.stopAdvertising();
      await _nearby.stopDiscovery();
      await _nearby.stopAllEndpoints();
    } catch (_) {}
    neighbors.clear();
    _connected.clear();
    status = 'Mesh off';
    onChanged?.call();
  }

  /// Originates an SOS on the mesh. Returns true if handed to a neighbour.
  Future<bool> originate(String packet) async {
    final id = EmergencyPacket.eventIdOf(packet);
    if (id != null) _seen.add(id);
    return _forward({'type': 'sos', 'packet': packet, 'hops': 0, 'path': [nodeId]}, null);
  }

  // ---- Nearby callbacks -------------------------------------------------
  void _onFound(String endpointId, String name, String serviceId) {
    if (serviceId != _serviceId || _connected.contains(endpointId)) return;
    _nearby
        .requestConnection(nodeId, endpointId, onConnectionInitiated: _onInitiated, onConnectionResult: _onResult, onDisconnected: _onDisconnected)
        .catchError((_) => false);
  }

  void _onInitiated(String endpointId, ConnectionInfo info) {
    _nearby.acceptConnection(endpointId, onPayLoadRecieved: _onPayload).catchError((_) => false);
    neighbors[endpointId] = MeshNeighbor(endpointId: endpointId, nodeId: info.endpointName, hopsToGateway: MeshRouting.unknownHops, lastSeen: DateTime.now());
  }

  void _onResult(String endpointId, Status s) {
    if (s == Status.CONNECTED) {
      _connected.add(endpointId);
      status = 'Mesh: ${_connected.length} peer(s)';
      _sendTo(endpointId, _beaconMessage());
      _flushHeld();
    } else {
      _drop(endpointId);
    }
    onChanged?.call();
  }

  void _onDisconnected(String endpointId) => _drop(endpointId);

  void _drop(String endpointId) {
    _connected.remove(endpointId);
    neighbors.remove(endpointId);
    status = _connected.isEmpty ? 'Mesh searching' : 'Mesh: ${_connected.length} peer(s)';
    onChanged?.call();
  }

  Future<void> _onPayload(String endpointId, Payload payload) async {
    final bytes = payload.bytes;
    if (payload.type != PayloadType.BYTES || bytes == null) return;
    Map<String, dynamic> msg;
    try {
      msg = Map<String, dynamic>.from(jsonDecode(utf8.decode(bytes)) as Map);
    } catch (_) {
      return;
    }
    final n = neighbors[endpointId];
    if (msg['type'] == 'beacon') {
      if (n != null) {
        n.hopsToGateway = (msg['h'] as num?)?.toInt() ?? MeshRouting.unknownHops;
        n.lastSeen = DateTime.now();
      }
      _recomputeHops();
      _flushHeld();
      return;
    }
    if (msg['type'] != 'sos') return;
    final packet = msg['packet'] as String? ?? '';
    final id = EmergencyPacket.eventIdOf(packet);
    if (id == null || _seen.contains(id)) return; // loop / duplicate suppression
    _seen.add(id);
    final hops = (msg['hops'] as num?)?.toInt() ?? 0;
    final path = List<String>.from((msg['path'] as List?) ?? const []);
    if (await isGateway() && await uploadAsGateway(packet, hops, path)) {
      onChanged?.call();
      return;
    }
    await _forward({'type': 'sos', 'packet': packet, 'hops': hops, 'path': [...path, nodeId]}, endpointId);
  }

  // ---- routing ------------------------------------------------------------
  Future<bool> _forward(Map<String, dynamic> msg, String? receivedFrom) async {
    final candidates = neighbors.values.where((n) => _connected.contains(n.endpointId)).toList();
    final next = MeshRouting.selectNextHop(
        hopsTraversed: msg['hops'] as int, path: List<String>.from(msg['path'] as List), neighbors: candidates, receivedFrom: receivedFrom);
    if (next == null) {
      _held.add({...msg, 'from': receivedFrom});
      onChanged?.call();
      return false;
    }
    // 'hops' on the wire = hops traversed when the packet arrives at the receiver.
    final sent = await _sendTo(next.endpointId, {...msg, 'hops': (msg['hops'] as int) + 1});
    if (!sent) _held.add({...msg, 'from': receivedFrom});
    onChanged?.call();
    return sent;
  }

  void _flushHeld() {
    if (_held.isEmpty || _connected.isEmpty) return;
    final pending = List<Map<String, dynamic>>.from(_held);
    _held.clear();
    for (final m in pending) {
      _forward(Map<String, dynamic>.from(m)..remove('from'), m['from'] as String?);
    }
  }

  void _recomputeHops() {
    final updated = MeshRouting.ownHopsToGateway(isGateway: _gateway, neighbors: neighbors.values);
    if (updated != ownHops) {
      ownHops = updated;
      for (final id in _connected) {
        _sendTo(id, _beaconMessage());
      }
      onChanged?.call();
    }
  }

  Future<void> _beacon() async {
    if (!running) return;
    _gateway = await isGateway();
    _recomputeHops();
    for (final id in _connected) {
      await _sendTo(id, _beaconMessage());
    }
  }

  Map<String, dynamic> _beaconMessage() => {'type': 'beacon', 'node': nodeId, 'h': ownHops};

  Future<bool> _sendTo(String endpointId, Map<String, dynamic> msg) async {
    try {
      await _nearby.sendBytesPayload(endpointId, Uint8List.fromList(utf8.encode(jsonEncode(msg))));
      return true;
    } catch (_) {
      return false;
    }
  }

  static String _randomId() {
    final r = Random.secure();
    return 'eg${List.generate(6, (_) => r.nextInt(36).toRadixString(36)).join()}';
  }
}
