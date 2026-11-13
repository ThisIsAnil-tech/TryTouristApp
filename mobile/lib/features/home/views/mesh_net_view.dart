import 'package:flutter/material.dart';
import '../../monitoring/monitoring_controller.dart';
import '../widgets/common_components.dart';

class MeshNetView extends StatefulWidget {
  const MeshNetView({super.key, required this.controller});
  final MonitoringController controller;

  @override
  State<MeshNetView> createState() => _MeshNetViewState();
}

class _MeshNetViewState extends State<MeshNetView> {
  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final mesh = c.comms.mesh;
    final peerCount = mesh.connectedCount;
    final isGatewayReachable = peerCount > 0 || mesh.status.contains('gateway');

    return ListView(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      children: [
        // Mesh Networking Card
        PrototypeCard(
          title: '🕸️ Mesh Networking (A* Routing)',
          badgeText: 'P2P_CLUSTER',
          badgeColor: const Color(0xFFEEF2FF),
          badgeTextColor: const Color(0xFF6366F1),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Node Graph Visualizer
              Container(
                padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 12),
                width: double.infinity,
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: const Color(0xFFEEF2F8)),
                ),
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      _meshNodePill('📍 You (Sender)', const Color(0xFFFFDDD6), const Color(0xFFE05A3A)),
                      const Padding(
                        padding: EdgeInsets.symmetric(horizontal: 6),
                        child: Icon(Icons.arrow_forward_rounded, size: 16, color: Color(0xFF94A3B8)),
                      ),
                      _meshNodePill(
                        peerCount > 0 ? '🔗 Node ${peerCount >= 1 ? "A" : "Scan"}' : '🔗 Node A',
                        const Color(0xFFEEF2FF),
                        const Color(0xFF4F46E5),
                      ),
                      const Padding(
                        padding: EdgeInsets.symmetric(horizontal: 6),
                        child: Icon(Icons.arrow_forward_rounded, size: 16, color: Color(0xFF94A3B8)),
                      ),
                      _meshNodePill(
                        '📡 Ranger Station (Gateway)',
                        const Color(0xFFD1FAE5),
                        const Color(0xFF059669),
                        isGateway: true,
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),

              // Mesh stats box
              Container(
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: const Color(0xFFEEF2F8)),
                ),
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _statLine('🔗 Active Peers:', '$peerCount ${peerCount == 1 ? "device" : "devices"} connected'),
                    const SizedBox(height: 8),
                    _statLine(
                      '📡 Gateway reachable:',
                      isGatewayReachable ? '✅ Ranger Station (Internet GW)' : '⚠️ Gateway distant / scanning',
                    ),
                    const SizedBox(height: 8),
                    _statLine(
                      '📦 Last relayed packet:',
                      c.lastRelayedDesc ?? 'Ready for test dispatch',
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // Action button
              OutlinedButton.icon(
                onPressed: () async {
                  await c.testMeshRelay();
                },
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(44),
                  side: const BorderSide(color: Color(0xFF1A6D8F), width: 1.5),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                icon: const Icon(Icons.sync, size: 16, color: Color(0xFF1A6D8F)),
                label: const Text('🔄 Simulate SOS Mesh Relay', style: TextStyle(color: Color(0xFF1A6D8F), fontWeight: FontWeight.w700, fontSize: 13)),
              ),
            ],
          ),
        ),

        // A* Pathfinding Demo Card
        PrototypeCard(
          title: '📡 A* Pathfinding to Gateway',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF1F5F9),
                  borderRadius: BorderRadius.circular(16),
                ),
                child: const Text(
                  'Node A (You) → Node B → Node C (Gateway)',
                  style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF334155)),
                ),
              ),
              const SizedBox(height: 10),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFF1F5F9),
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Text(
                  '✨ Best path: 3 hops, latency ~${(3 * 0.2).toStringAsFixed(1)}s (cost = g + h)',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF0F766E)),
                ),
              ),
              const SizedBox(height: 10),
              const Text(
                'A* heuristic selects next hop by minimizing f = (g+1) + h where h=0 for nodes with Internet/Cellular access.',
                style: TextStyle(fontSize: 11, color: Color(0xFF64748B)),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _meshNodePill(String title, Color bg, Color border, {bool isGateway = false}) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(30),
        border: Border.all(color: border, width: isGateway ? 1.5 : 1.0),
      ),
      child: Text(
        title,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: border,
        ),
      ),
    );
  }

  Widget _statLine(String label, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF334155))),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFF64748B)),
          ),
        ),
      ],
    );
  }
}
