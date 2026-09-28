/// Mesh Routing Engine (115).
///
/// Each node advertises h = its estimated hop count to a gateway (a device
/// with internet or cellular connectivity; 0 for a gateway itself). A packet
/// that has already traversed g hops is forwarded to the neighbour minimising
/// the A* cost f = (g + 1) + h(neighbour), skipping nodes already on its path.
class MeshNeighbor {
  MeshNeighbor({required this.endpointId, required this.nodeId, required this.hopsToGateway, required this.lastSeen});
  final String endpointId;
  final String nodeId;
  int hopsToGateway;
  DateTime lastSeen;
}

class MeshRouting {
  static const unknownHops = 99;
  static const maxHops = 16;

  /// Estimated hops from this node to a gateway, derived from neighbour beacons.
  static int ownHopsToGateway({required bool isGateway, required Iterable<MeshNeighbor> neighbors}) {
    if (isGateway) return 0;
    var best = unknownHops;
    for (final n in neighbors) {
      if (n.hopsToGateway < unknownHops && n.hopsToGateway + 1 < best) best = n.hopsToGateway + 1;
    }
    return best;
  }

  static int cost(int hopsTraversed, MeshNeighbor n) => hopsTraversed + 1 + n.hopsToGateway;

  /// Returns the next relay, or null when no eligible neighbour exists (the
  /// caller then keeps the packet in the retry store).
  static MeshNeighbor? selectNextHop({required int hopsTraversed, required List<String> path, required Iterable<MeshNeighbor> neighbors, String? receivedFrom}) {
    if (hopsTraversed >= maxHops) return null;
    MeshNeighbor? best;
    for (final n in neighbors) {
      if (path.contains(n.nodeId) || n.endpointId == receivedFrom) continue;
      if (best == null) {
        best = n;
        continue;
      }
      final c = cost(hopsTraversed, n), bc = cost(hopsTraversed, best);
      if (c < bc || (c == bc && n.lastSeen.isAfter(best.lastSeen))) best = n;
    }
    return best;
  }
}
