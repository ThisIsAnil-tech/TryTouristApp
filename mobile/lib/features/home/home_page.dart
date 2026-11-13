import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:go_router/go_router.dart';

import '../../core/permissions/permission_service.dart';
import '../monitoring/monitoring_controller.dart';
import 'views/blockchain_identity_view.dart';
import 'views/mesh_net_view.dart';
import 'views/safety_hub_view.dart';
import 'widgets/common_components.dart';

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final MonitoringController controller = MonitoringController.instance;
  int _currentTabIndex = 0;
  Timer? _tick;

  bool get monitoring => controller.active;

  @override
  void initState() {
    super.initState();
    controller.onChanged = () {
      if (mounted) setState(() {});
    };
    // Redraws the cancel countdown once a second while an alert is pending.
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && controller.pipeline.pending != null) setState(() {});
    });
    _initialize();
    _checkAuth();
  }

  Future<void> _initialize() async {
    await controller.initialize();
    if (mounted) setState(() {});
  }

  Future<void> _checkAuth() async {
    final token = await const FlutterSecureStorage().read(key: 'access_token');
    if (token == null && mounted) context.go('/login');
  }

  Future<void> _toggleMonitoring() async {
    try {
      if (!monitoring) {
        final allowed = await PermissionService().requestSafetyPermissions();
        if (!allowed) {
          _snack('Microphone, location and notification permissions are required for monitoring.');
          return;
        }
        await PermissionService().requestMeshPermissions();
        await controller.start();
      } else {
        await controller.stop();
      }
      if (mounted) setState(() {});
    } catch (error) {
      _snack(error.toString());
    }
  }

  void _snack(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  @override
  void dispose() {
    _tick?.cancel();
    controller.onChanged = null;
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final pending = controller.pipeline.pending;
    final riskScore = controller.effectiveRiskScore;
    final riskLevel = controller.effectiveRiskLevel;

    return Scaffold(
      backgroundColor: const Color(0xFFF4F6FB),
      appBar: PreferredSize(
        preferredSize: const Size.fromHeight(64),
        child: Container(
          decoration: const BoxDecoration(
            color: Colors.white,
            border: Border(bottom: BorderSide(color: Color(0xFFEEF2F8), width: 1.2)),
          ),
          child: SafeArea(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  // App Title & Tagline
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      ShaderMask(
                        shaderCallback: (bounds) => const LinearGradient(
                          colors: [Color(0xFF166B8F), Color(0xFF2B9BBE)],
                        ).createShader(bounds),
                        child: const Text(
                          'GuardianTour',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w800,
                            color: Colors.white,
                            letterSpacing: -0.4,
                          ),
                        ),
                      ),
                      const Text(
                        'Edge-AI · Mesh · Blockchain',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                          color: Color(0xFF5B6E8C),
                        ),
                      ),
                    ],
                  ),
                  const Spacer(),
                  // Risk Pill Badge
                  RiskPill(level: riskLevel, score: riskScore),
                  const SizedBox(width: 8),
                  // Extra Actions Menu
                  PopupMenuButton<String>(
                    icon: const Icon(Icons.more_vert, color: Color(0xFF5B6E8C), size: 20),
                    onSelected: (route) => context.push(route),
                    itemBuilder: (context) => [
                      const PopupMenuItem(value: '/profile', child: Text('👤 Emergency Profile')),
                      const PopupMenuItem(value: '/experiments', child: Text('🔬 Research Experiments')),
                      const PopupMenuItem(value: '/field-tools', child: Text('⚡ Field Tools')),
                      const PopupMenuItem(value: '/history', child: Text('📜 Emergency History')),
                      const PopupMenuItem(value: '/settings', child: Text('⚙️ Settings')),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
      body: SafeArea(
        child: Column(
          children: [
            // Active Monitoring Switch Strip
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              color: monitoring ? const Color(0xFFECFDF5) : const Color(0xFFF8FAFC),
              child: Row(
                children: [
                  StatusLed(
                    color: monitoring ? const Color(0xFF10B981) : Colors.grey,
                    size: 8,
                  ),
                  const SizedBox(width: 8),
                  Text(
                    monitoring ? 'MONITORING ACTIVE (TFLite + GPS)' : 'MONITORING PAUSED',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: monitoring ? const Color(0xFF047857) : const Color(0xFF64748B),
                      letterSpacing: 0.5,
                    ),
                  ),
                  const Spacer(),
                  SizedBox(
                    height: 28,
                    child: TextButton.icon(
                      onPressed: _toggleMonitoring,
                      style: TextButton.styleFrom(
                        padding: const EdgeInsets.symmetric(horizontal: 10),
                        backgroundColor: monitoring ? const Color(0xFFD1FAE5) : const Color(0xFFEEF2FF),
                        foregroundColor: monitoring ? const Color(0xFF065F46) : const Color(0xFF1A6D8F),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                      ),
                      icon: Icon(monitoring ? Icons.pause : Icons.play_arrow, size: 14),
                      label: Text(
                        monitoring ? 'Pause' : 'Start',
                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            // Pending SOS Cancellation Banner
            if (pending != null)
              Container(
                margin: const EdgeInsets.all(12),
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: const Color(0xFFEF4444),
                  borderRadius: BorderRadius.circular(20),
                  boxShadow: const [
                    BoxShadow(
                      color: Color(0x33EF4444),
                      blurRadius: 10,
                      offset: Offset(0, 4),
                    ),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.warning, color: Colors.white, size: 20),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            pending.trigger == 'gps'
                                ? 'Abnormal stoppage detected'
                                : 'Distress sound detected${pending.label != null ? ' (${pending.label})' : ''}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 14,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Dispatching emergency alert in ${pending.deadline.difference(DateTime.now()).inSeconds.clamp(0, 999)} s',
                      style: const TextStyle(color: Colors.white70, fontSize: 12),
                    ),
                    const SizedBox(height: 10),
                    ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: const Color(0xFFEF4444),
                        minimumSize: const Size.fromHeight(36),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
                      ),
                      onPressed: () => controller.pipeline.cancelPending(),
                      child: const Text("I'm safe, cancel alert", style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12)),
                    ),
                  ],
                ),
              ),

            // Active Tab View
            Expanded(
              child: IndexedStack(
                index: _currentTabIndex,
                children: [
                  SafetyHubView(controller: controller),
                  MeshNetView(controller: controller),
                  BlockchainIdentityView(controller: controller),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(
          color: Colors.white,
          border: Border(top: BorderSide(color: Color(0xFFEEF2F8), width: 1.2)),
        ),
        child: BottomNavigationBar(
          currentIndex: _currentTabIndex,
          onTap: (index) => setState(() => _currentTabIndex = index),
          backgroundColor: Colors.white,
          selectedItemColor: const Color(0xFF1A6D8F),
          unselectedItemColor: const Color(0xFF5B6E8C),
          selectedLabelStyle: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
          unselectedLabelStyle: const TextStyle(fontSize: 11, fontWeight: FontWeight.w500),
          elevation: 0,
          items: const [
            BottomNavigationBarItem(
              icon: Padding(
                padding: EdgeInsets.only(bottom: 4),
                child: Text('🏠', style: TextStyle(fontSize: 20)),
              ),
              label: 'Safety Hub',
            ),
            BottomNavigationBarItem(
              icon: Padding(
                padding: EdgeInsets.only(bottom: 4),
                child: Text('🕸️', style: TextStyle(fontSize: 20)),
              ),
              label: 'Mesh Net',
            ),
            BottomNavigationBarItem(
              icon: Padding(
                padding: EdgeInsets.only(bottom: 4),
                child: Text('🔐', style: TextStyle(fontSize: 20)),
              ),
              label: 'Blockchain ID',
            ),
          ],
        ),
      ),
    );
  }
}
