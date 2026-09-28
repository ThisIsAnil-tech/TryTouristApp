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

  // ---- field experiment A7 (Field tools) ----
  /// astar (the patent's routing) | random (random eligible neighbour) | flood (every eligible neighbour).
  String routingMode = 'astar';
  static const routingModes = ['astar', 'random', 'flood'];
  /// Called on the gateway phone with the packet's per-node trace when it uploads a relayed SOS.
  void Function(Map<String, Object?> record)? onTrace;
  void Function(Map<String, Object?> record)? onForward;
  final Map<String, Completer<int>> _pings = {};
  final Random _rng = Random();
  String status = 'Mesh off';

  int get connectedCount => _connected.length;
  int get heldCount => _held.length;
  Iterable<MeshNeighbor> get connectedNeighbors => neighbors.values.where((n) => _connected.contains(n.endpointId));

  Future<void> start() async {
    if (running) return;
    final prefs = await SharedPreferences.getInstance();
    nodeId = prefs.getString('mesh_node_id') ?? _randomId();
    await prefs.setString('mesh_node_id', nodeId);
    routingMode = prefs.getString('mesh_routing_mode') ?? 'astar';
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
    return _forward({'type': 'sos', 'packet': packet, 'hops': 0, 'path': [nodeId], 'trace': <Object>[]}, null);
  }

  Future<void> setRoutingMode(String mode) async {
    routingMode = mode;
    await (await SharedPreferences.getInstance()).setString('mesh_routing_mode', mode);
    onChanged?.call();
  }

  /// Round-trip times (ms) of [count] pings to a connected neighbour; -1 = no reply within 5 s.
  /// Clock-free per-link latency: one-way ~ RTT / 2.
  Future<List<int>> ping(String endpointId, {int count = 20, int bytes = 0}) async {
    final out = <int>[];
    for (var i = 0; i < count; i++) {
      final id = '${nodeId}_${DateTime.now().microsecondsSinceEpoch}';
      final done = Completer<int>();
      _pings[id] = done;
      final sw = Stopwatch()..start();
      final ok = await _sendTo(endpointId, {'type': 'ping', 'id': id, 'pad': 'x' * bytes});
      if (!ok) {
        _pings.remove(id);
        out.add(-1);
        continue;
      }
      try {
        await done.future.timeout(const Duration(seconds: 5));
        out.add(sw.elapsedMilliseconds);
      } on TimeoutException {
        out.add(-1);
      } finally {
        _pings.remove(id);
      }
      await Future<void>.delayed(const Duration(milliseconds: 200));
    }
    return out;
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
    if (msg['type'] == 'ping') {
      await _sendTo(endpointId, {'type': 'pong', 'id': msg['id']});
      return;
    }
    if (msg['type'] == 'pong') {
      _pings[msg['id']]?.complete(0);
      return;
    }
    if (msg['type'] != 'sos') return;
    final rxMs = DateTime.now().millisecondsSinceEpoch;
    final packet = msg['packet'] as String? ?? '';
    final id = EmergencyPacket.eventIdOf(packet);
    if (id == null || _seen.contains(id)) return; // loop / duplicate suppression
    _seen.add(id);
    final hops = (msg['hops'] as num?)?.toInt() ?? 0;
    final path = List<String>.from((msg['path'] as List?) ?? const []);
    // Per-node residence times use only this phone's clock, so they are valid without clock sync.
    final trace = [...((msg['trace'] as List?) ?? const []), {'n': nodeId, 'rx': rxMs}];
    if (await isGateway()) {
      final uploadStart = DateTime.now().millisecondsSinceEpoch;
      if (await uploadAsGateway(packet, hops, path)) {
        onTrace?.call({'event_id': id, 'hops': hops, 'path': [...path, nodeId], 'routing_mode': msg['mode'] ?? 'astar',
                       'trace': trace, 'gateway_rx_ms': rxMs, 'upload_start_ms': uploadStart,
                       'upload_end_ms': DateTime.now().millisecondsSinceEpoch});
        onChanged?.call();
        return;
      }
    }
    await _forward({'type': 'sos', 'packet': packet, 'hops': hops, 'path': [...path, nodeId], 'trace': trace, 'mode': msg['mode']}, endpointId);
  }

  // ---- routing ------------------------------------------------------------
  Future<bool> _forward(Map<String, dynamic> msg, String? receivedFrom) async {
    final candidates = neighbors.values.where((n) => _connected.contains(n.endpointId)).toList();
    final path = List<String>.from(msg['path'] as List);
    final hops = msg['hops'] as int;
    final List<MeshNeighbor> targets;
    if (routingMode == 'astar') {
      final next = MeshRouting.selectNextHop(hopsTraversed: hops, path: path, neighbors: candidates, receivedFrom: receivedFrom);
      targets = next == null ? const [] : [next];
    } else {
      // Baselines for the field comparison; same loop, duplicate and hop-limit rules as A*.
      final eligible = hops >= MeshRouting.maxHops
          ? <MeshNeighbor>[]
          : candidates.where((n) => !path.contains(n.nodeId) && n.endpointId != receivedFrom).toList();
      targets = routingMode == 'flood' || eligible.isEmpty ? eligible : [eligible[_rng.nextInt(eligible.length)]];
    }
    if (targets.isEmpty) {
      _held.add({...msg, 'from': receivedFrom});
      onChanged?.call();
      return false;
    }
    // 'hops' on the wire = hops traversed when the packet arrives at the receiver.
    final trace = [...((msg['trace'] as List?) ?? const [])];
    if (trace.isNotEmpty && (trace.last as Map)['n'] == nodeId) {
      trace[trace.length - 1] = {...(trace.last as Map), 'tx': DateTime.now().millisecondsSinceEpoch};
    } else {
      trace.add({'n': nodeId, 'tx': DateTime.now().millisecondsSinceEpoch}); // origin
    }
    var sent = false;
    for (final t in targets) {
      sent = await _sendTo(t.endpointId, {...msg, 'hops': hops + 1, 'trace': trace, 'mode': msg['mode'] ?? routingMode}) || sent;
    }
    // Every transmission is counted so flooding's overhead can be compared with A* (field log, exp 7).
    onForward?.call({'event_id': EmergencyPacket.eventIdOf(msg['packet'] as String? ?? ''), 'node': nodeId, 'mode': msg['mode'] ?? routingMode,
                     'hops': hops, 'transmissions': targets.length, 'sent': sent});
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
