import 'package:flutter/material.dart';
import '../../monitoring/monitoring_controller.dart';
import '../widgets/common_components.dart';

class BlockchainIdentityView extends StatefulWidget {
  const BlockchainIdentityView({super.key, required this.controller});
  final MonitoringController controller;

  @override
  State<BlockchainIdentityView> createState() => _BlockchainIdentityViewState();
}

class _BlockchainIdentityViewState extends State<BlockchainIdentityView> {
  bool _isUnlocked = false;

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;

    return ListView(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      children: [
        // Self-Sovereign Identity Card
        PrototypeCard(
          title: '🔐 Self-Sovereign Identity (SSI)',
          badgeText: 'Smart Contract',
          badgeColor: const Color(0xFFEEF2FF),
          badgeTextColor: const Color(0xFF6366F1),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _idRow('DID:', 'did:polygon:testnet:0x9f3e...b21a'),
              const SizedBox(height: 10),
              _idRow('User Hash (PII encrypted):', '0x3a7f...c9d2'),
              const SizedBox(height: 10),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text('Emergency responder role:', style: TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
                  Text(
                    _isUnlocked ? '🔓 UNLOCKED (Responder)' : '🔒 Locked',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: _isUnlocked ? const Color(0xFF10B981) : const Color(0xFFE05A3A),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              ElevatedButton.icon(
                onPressed: () {
                  setState(() {
                    _isUnlocked = !_isUnlocked;
                  });
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFEEF2FF),
                  foregroundColor: const Color(0xFF4F46E5),
                  minimumSize: const Size.fromHeight(42),
                  elevation: 0,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                icon: Icon(_isUnlocked ? Icons.lock : Icons.lock_open, size: 16),
                label: Text(
                  _isUnlocked ? '🔒 Lock Responder Access' : '🚑 Simulate Responder Decryption',
                  style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                ),
              ),
              if (_isUnlocked) ...[
                const SizedBox(height: 12),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFE6F7EC),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: const Color(0xFFA7F3D0)),
                  ),
                  child: const Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '🔐 Decrypted PII (Vault):',
                        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF065F46)),
                      ),
                      SizedBox(height: 4),
                      Text(
                        '• Name: Tourist Traveler\n• Passport / ID: ID-IND-2026-X7\n• Blood Group: O+\n• Emergency Contact: +91 98765 43210\n• Blockchain hash verified on ledger.',
                        style: TextStyle(fontSize: 11, height: 1.4, color: Color(0xFF047857)),
                      ),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),

        // Dynamic Risk Scoring & Geofence Override Card
        PrototypeCard(
          title: '🌍 Dynamic Risk Scoring (FastAPI)',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Geofence high-risk zones: Landslide / flash-flood areas trigger high sensitivity AI mode (threshold drops to 0.35, stoppage timer shortens to 8 min).',
                style: TextStyle(fontSize: 12, color: Color(0xFF5B6E8C), height: 1.4),
              ),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: () {
                  c.setHighRiskOverride(!c.highRiskModeOverride);
                },
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(44),
                  side: BorderSide(
                    color: c.highRiskModeOverride ? const Color(0xFF059669) : const Color(0xFFE05A3A),
                    width: 1.5,
                  ),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                icon: Icon(
                  c.highRiskModeOverride ? Icons.check_circle_outline : Icons.warning_amber_rounded,
                  size: 16,
                  color: c.highRiskModeOverride ? const Color(0xFF059669) : const Color(0xFFE05A3A),
                ),
                label: Text(
                  c.highRiskModeOverride ? '🌿 Return to Normal Safe Zone' : '⚠️ Enter \'High Risk Zone\' (Demo)',
                  style: TextStyle(
                    color: c.highRiskModeOverride ? const Color(0xFF059669) : const Color(0xFFE05A3A),
                    fontWeight: FontWeight.w700,
                    fontSize: 12,
                  ),
                ),
              ),
              if (c.highRiskModeOverride) ...[
                const SizedBox(height: 12),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFFF3E6),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: const Color(0xFFFFE0B5)),
                  ),
                  child: const Text(
                    '🚨 Geofence: Active high-risk zone. Edge-AI switched to HIGH SENSITIVITY mode (threshold: 0.35).',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFFD97706)),
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  Widget _idRow(String label, String value) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: const TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
            color: const Color(0xFFF1F5F9),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Text(
            value,
            style: const TextStyle(fontSize: 11, fontFamily: 'monospace', fontWeight: FontWeight.w600, color: Color(0xFF1E293B)),
          ),
        ),
      ],
    );
  }
}
