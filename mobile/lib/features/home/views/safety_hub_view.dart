import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../../monitoring/monitoring_controller.dart';
import '../widgets/common_components.dart';

class SafetyHubView extends StatefulWidget {
  const SafetyHubView({super.key, required this.controller});
  final MonitoringController controller;

  @override
  State<SafetyHubView> createState() => _SafetyHubViewState();
}

class _SafetyHubViewState extends State<SafetyHubView> with SingleTickerProviderStateMixin {
  late AnimationController _pulseController;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 2),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final riskScore = c.effectiveRiskScore;
    final meshCount = c.comms.mesh.connectedCount;
    final isSosPending = c.pipeline.pending != null;

    return ListView(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      children: [
        // Quick Stats Row
        Row(
          children: [
            StatCard(
              icon: '🎙️',
              label: 'Audio AI',
              value: c.active ? 'Active' : 'Standby',
              ledColor: c.active ? const Color(0xFF10B981) : Colors.grey,
            ),
            const SizedBox(width: 10),
            StatCard(
              icon: '🌐',
              label: 'Connectivity',
              value: 'Level ${c.connectivityLevel}',
              ledColor: c.connectivityLevel == 1
                  ? const Color(0xFF10B981)
                  : c.connectivityLevel == 2
                      ? const Color(0xFFF59E0B)
                      : const Color(0xFF8B5CF6),
            ),
            const SizedBox(width: 10),
            StatCard(
              icon: '🕸️',
              label: 'Mesh Nodes',
              value: '$meshCount',
              ledColor: meshCount > 0 ? const Color(0xFF10B981) : const Color(0xFFF59E0B),
            ),
          ],
        ),
        const SizedBox(height: 16),

        // Live Tracking & Geofence Card
        PrototypeCard(
          title: '📍 Live Tracking & Geofence',
          badgeText: c.highRiskModeOverride ? '⚠️ High Alert Zone' : '🌿 Safe Zone',
          badgeColor: c.highRiskModeOverride ? const Color(0xFFFEE2E2) : const Color(0xFFD1FAE5),
          badgeTextColor: c.highRiskModeOverride ? const Color(0xFFDC2626) : const Color(0xFF047857),
          child: Column(
            children: [
              Container(
                height: 150,
                width: double.infinity,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(20),
                  gradient: const RadialGradient(
                    center: Alignment(-0.4, -0.2),
                    radius: 1.1,
                    colors: [Color(0xFFAAC9E0), Color(0xFF7DA1B9)],
                  ),
                ),
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    // Trail path line
                    Positioned(
                      top: 100,
                      left: 0,
                      right: 0,
                      child: Container(
                        height: 2,
                        color: const Color(0xFFFACC15).withValues(alpha: 0.6),
                      ),
                    ),
                    // Dashed Geofence Circle
                    Container(
                      width: 90,
                      height: 90,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: const Color(0xFFE05A3A).withValues(alpha: 0.7),
                          width: 2,
                          style: BorderStyle.solid,
                        ),
                      ),
                    ),
                    // Pulsing User Dot
                    AnimatedBuilder(
                      animation: _pulseController,
                      builder: (context, child) {
                        return Container(
                          width: 18 + (_pulseController.value * 6),
                          height: 18 + (_pulseController.value * 6),
                          decoration: BoxDecoration(
                            color: const Color(0xFFE05A3A),
                            shape: BoxShape.circle,
                            boxShadow: [
                              BoxShadow(
                                color: const Color(0xFFE05A3A).withValues(alpha: 0.4),
                                blurRadius: 8,
                                spreadRadius: 3 * _pulseController.value,
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 10),
              Text(
                c.lastPosition != null
                    ? (c.gpsAnomalyStatus.contains('Abnormal')
                        ? '🚨 Stopped - possible distress (${c.lastPosition!.latitude.toStringAsFixed(4)}, ${c.lastPosition!.longitude.toStringAsFixed(4)})'
                        : '🚶 Normal movement (${c.lastPosition!.latitude.toStringAsFixed(4)}, ${c.lastPosition!.longitude.toStringAsFixed(4)})')
                    : '🚶 Normal movement (GPS acquiring fix...)',
                style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFF5B6E8C)),
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),

        // Edge-AI & Anomaly Card
        PrototypeCard(
          title: '🧠 Edge-AI Monitoring',
          badgeText: c.tflite.interpreter != null ? 'TFLite ready' : 'TFLite init',
          badgeColor: const Color(0xFFE0F2FE),
          badgeTextColor: const Color(0xFF0E6B8F),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text('🔊 Audio classification:', style: TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
                  Text(
                    c.audioClassification,
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Color(0xFF1E293B)),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              // Confidence bar
              ClipRRect(
                borderRadius: BorderRadius.circular(20),
                child: LinearProgressIndicator(
                  value: c.distressConfidence.clamp(0.04, 1.0),
                  minHeight: 8,
                  backgroundColor: const Color(0xFFE2E8F0),
                  valueColor: AlwaysStoppedAnimation<Color>(
                    c.distressConfidence > 0.6 ? const Color(0xFFEF4444) : const Color(0xFF1A6D8F),
                  ),
                ),
              ),
              const SizedBox(height: 12),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text('⚠️ Behavior anomaly:', style: TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
                  Text(
                    c.gpsAnomalyStatus,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: c.gpsAnomalyStatus.contains('Abnormal') ? const Color(0xFFE05A3A) : const Color(0xFF1E293B),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: () => c.simulateTestScream(),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(40),
                  side: const BorderSide(color: Color(0xFF1A6D8F), width: 1.5),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                icon: const Icon(Icons.volume_up, size: 16, color: Color(0xFF1A6D8F)),
                label: const Text('Test SCREAM / Audio Anomaly (Demo)', style: TextStyle(color: Color(0xFF1A6D8F), fontWeight: FontWeight.w700, fontSize: 12)),
              ),
            ],
          ),
        ),

        // SOS & Multi-Tier Relay Card
        PrototypeCard(
          title: '🆘 SOS & Multi-Tier Relay',
          borderLeftColor: const Color(0xFFEF4444),
          badgeText: isSosPending ? '🚨 SOS ACTIVE' : 'Standby',
          badgeColor: isSosPending ? const Color(0xFFFEE2E2) : const Color(0xFFF1F5F9),
          badgeTextColor: isSosPending ? const Color(0xFFDC2626) : const Color(0xFF64748B),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                decoration: BoxDecoration(
                  color: const Color(0xFFF8FAFC),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: const Color(0xFFEEF2F8)),
                ),
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                child: Column(
                  children: [
                    _tierRow('🌐 Level 1 (Internet)', c.connectivityLevel == 1 ? '✅ Active' : '❌ Offline', c.connectivityLevel == 1 ? const Color(0xFF10B981) : Colors.grey),
                    const Divider(height: 12, color: Color(0xFFEEF2F8)),
                    _tierRow('📱 Level 2 (SMS Fallback)', c.connectivityLevel == 2 ? '📱 SMS Active' : '⚡ Standby', c.connectivityLevel == 2 ? const Color(0xFFF59E0B) : Colors.grey),
                    const Divider(height: 12, color: Color(0xFFEEF2F8)),
                    _tierRow('🕸️ Level 3 (Mesh Network + A*)', c.connectivityLevel == 3 ? '🕸️ Mesh Relaying' : (meshCount > 0 ? '✅ Scanning ($meshCount peers)' : '🔍 Scanning'), c.connectivityLevel == 3 ? const Color(0xFF8B5CF6) : Colors.grey),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              ElevatedButton(
                onPressed: () => c.manualSos(),
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFEF4444),
                  foregroundColor: Colors.white,
                  minimumSize: const Size.fromHeight(50),
                  elevation: 4,
                  shadowColor: const Color(0x66EF4444),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                child: const Text('🚨 EMERGENCY SOS', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800, letterSpacing: 0.5)),
              ),
              const SizedBox(height: 8),
              Center(
                child: Text(
                  c.pipeline.lastResult != null
                      ? 'Last alert: ${c.pipeline.lastResult!.describe()}'
                      : 'No active SOS',
                  style: const TextStyle(fontSize: 11, color: Color(0xFF64748B)),
                  textAlign: TextAlign.center,
                ),
              ),
            ],
          ),
        ),

        // Blockchain SSI + Risk Feed Card
        PrototypeCard(
          title: '⛓️ Blockchain SSI + Risk Feed',
          badgeText: 'Polygon Testnet',
          badgeColor: const Color(0xFFEEF2FF),
          badgeTextColor: const Color(0xFF6366F1),
          child: Column(
            children: [
              _feedItem('🆔 Digital ID (hashed):', '0x7c8e...a3f2'),
              const Divider(height: 14, color: Color(0xFFF1F5F9)),
              _feedItem('🌦️ Weather risk:', c.risk.current?.weatherDesc ?? 'Clear skies / low risk'),
              const Divider(height: 14, color: Color(0xFFF1F5F9)),
              _feedItem('📰 Live news alert:', c.risk.current?.newsDesc ?? 'No active alerts'),
              const Divider(height: 14, color: Color(0xFFF1F5F9)),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text('⚡ Dynamic risk score:', style: TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
                  Text(
                    '${riskScore.toStringAsFixed(0)} / 100',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w800,
                      color: riskScore > 65 ? const Color(0xFFDC2626) : riskScore > 35 ? const Color(0xFFD97706) : const Color(0xFF059669),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              ElevatedButton.icon(
                onPressed: () async {
                  if (c.lastPosition != null) {
                    await c.risk.refresh(c.lastPosition!.latitude, c.lastPosition!.longitude);
                  }
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFEEF2FF),
                  foregroundColor: const Color(0xFF1A6D8F),
                  minimumSize: const Size.fromHeight(42),
                  elevation: 0,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
                ),
                icon: const Icon(Icons.refresh, size: 16),
                label: const Text('🔄 Refresh Risk Context', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12)),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _tierRow(String title, String status, Color color) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(title, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFF334155))),
        Text(status, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: color)),
      ],
    );
  }

  Widget _feedItem(String title, String value) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(title, style: const TextStyle(fontSize: 12, color: Color(0xFF5B6E8C))),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
            color: const Color(0xFFF1F5F9),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Text(
            value,
            style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFF1E293B)),
          ),
        ),
      ],
    );
  }
}
