import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:go_router/go_router.dart';

import '../../core/permissions/permission_service.dart';
import '../monitoring/monitoring_controller.dart';

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final MonitoringController controller = MonitoringController.instance;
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
    // Monitoring deliberately keeps running (foreground service) when this page is left.
    _tick?.cancel();
    controller.onChanged = null;
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final locationReady = controller.locationStatus != 'Waiting';
    final audioReady = controller.tflite.interpreter != null;
    final pending = controller.pipeline.pending;
    final risk = controller.risk.current;
    final mesh = controller.comms.mesh;
    return Scaffold(
      appBar: AppBar(
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Edge Guard'),
            Text('TRAVEL SAFETY', style: TextStyle(fontSize: 10, letterSpacing: 1.2)),
          ],
        ),
        actions: [
          IconButton(tooltip: 'Emergency profile', onPressed: () => context.push('/profile'), icon: const Icon(Icons.badge_outlined)),
          IconButton(tooltip: 'Experiments', onPressed: () => context.push('/experiments'), icon: const Icon(Icons.science_outlined)),
          IconButton(tooltip: 'Settings', onPressed: () => context.push('/settings'), icon: const Icon(Icons.settings_outlined)),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(18, 12, 18, 28),
          children: [
            if (pending != null) ...[
              Card(
                color: Colors.red.shade900,
                child: Padding(
                  padding: const EdgeInsets.all(18),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        pending.trigger == 'gps' ? 'Abnormal stoppage detected' : 'Distress sound detected${pending.label != null ? ' (${pending.label})' : ''}',
                        style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 6),
                      Text('Sending emergency alert in ${pending.deadline.difference(DateTime.now()).inSeconds.clamp(0, 999)} s'),
                      const SizedBox(height: 12),
                      FilledButton(
                        style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: Colors.red.shade900),
                        onPressed: () => controller.pipeline.cancelPending(),
                        child: const Text("I'm safe, cancel"),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
            ],
            Card(
              clipBehavior: Clip.antiAlias,
              child: Padding(
                padding: const EdgeInsets.all(22),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Safety hub', style: TextStyle(fontSize: 25, fontWeight: FontWeight.w700)),
                              SizedBox(height: 5),
                              Text('Your field status, at a glance.', style: TextStyle(color: Colors.white70)),
                            ],
                          ),
                        ),
                        Container(
                          width: 46,
                          height: 46,
                          decoration: BoxDecoration(color: Theme.of(context).colorScheme.primary.withValues(alpha: 0.15), shape: BoxShape.circle),
                          child: Icon(Icons.shield_outlined, color: Theme.of(context).colorScheme.primary),
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),
                    Row(
                      children: [
                        Icon(monitoring ? Icons.circle : Icons.pause_circle_outline, size: 11, color: monitoring ? Colors.greenAccent : Colors.white54),
                        const SizedBox(width: 8),
                        Text(monitoring ? 'MONITORING ACTIVE' : 'MONITORING PAUSED',
                            style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 1)),
                      ],
                    ),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: _toggleMonitoring,
                      icon: Icon(monitoring ? Icons.pause_rounded : Icons.play_arrow),
                      label: Text(monitoring ? 'Pause safety monitor' : 'Start safety monitor'),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: _StatusCard(icon: Icons.my_location, label: 'LOCATION', value: locationReady ? 'Fix received' : 'Waiting for GPS', active: locationReady),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _StatusCard(
                    icon: Icons.graphic_eq,
                    label: 'ON-DEVICE AI',
                    value: controller.audioStatus,
                    active: audioReady && controller.audio.running,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: _StatusCard(
                    icon: Icons.terrain_outlined,
                    label: 'ZONE RISK',
                    value: risk == null
                        ? 'Not synced'
                        : '${risk.level} · ${risk.score.toStringAsFixed(0)}${risk.degraded ? ' (history only)' : ''}\nAlert at ${(controller.risk.threshold * 100).toStringAsFixed(0)}% confidence',
                    active: controller.risk.usableScore != null,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _StatusCard(
                    icon: Icons.hub_outlined,
                    label: 'MESH RELAY',
                    value: '${mesh.status}${mesh.heldCount > 0 ? '\n${mesh.heldCount} packet(s) held' : ''}',
                    active: mesh.connectedCount > 0,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.location_on_outlined, size: 19),
                        SizedBox(width: 8),
                        Text('Last location', style: TextStyle(fontWeight: FontWeight.w700)),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(locationReady ? controller.locationStatus : 'Coordinates appear after the first GPS fix.', style: const TextStyle(color: Colors.white70)),
                    const SizedBox(height: 8),
                    const Text(
                      'Audio is analysed on this phone and never uploaded. Location is shared with the safety service only while monitoring is active.',
                      style: TextStyle(fontSize: 12, color: Colors.white54),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: ListTile(
                leading: const Icon(Icons.warning_amber_rounded, color: Colors.orange),
                title: const Text('Emergency'),
                subtitle: const Text('Send your location to the response service'),
                trailing: FilledButton(onPressed: () => context.push('/sos'), child: const Text('SOS')),
              ),
            ),
            if (controller.pipeline.lastResult != null) ...[
              const SizedBox(height: 8),
              Card(
                child: ListTile(
                  leading: const Icon(Icons.outgoing_mail),
                  title: const Text('Last emergency'),
                  subtitle: Text(controller.pipeline.lastResult!.describe()),
                ),
              ),
            ],
            const SizedBox(height: 16),
            Card(
              child: Column(
                children: [
                  ListTile(
                    leading: const Icon(Icons.badge_outlined),
                    title: const Text('Emergency profile'),
                    subtitle: const Text('Encrypted medical info and emergency contacts'),
                    trailing: const Icon(Icons.arrow_forward_ios, size: 15),
                    onTap: () => context.push('/profile'),
                  ),
                  const Divider(height: 1, indent: 56),
                  ListTile(
                    leading: const Icon(Icons.science_outlined),
                    title: const Text('Research experiments'),
                    subtitle: const Text('Browse the study catalog, add observations, and review runs.'),
                    trailing: const Icon(Icons.arrow_forward_ios, size: 15),
                    onTap: () => context.push('/experiments'),
                  ),
                  const Divider(height: 1, indent: 56),
                  ListTile(
                    leading: const Icon(Icons.speed_outlined),
                    title: const Text('Field experiment tools'),
                    subtitle: const Text('Phone benchmark, battery, tier timing, SMS and mesh tests.'),
                    trailing: const Icon(Icons.arrow_forward_ios, size: 15),
                    onTap: () => context.push('/field-tools'),
                  ),
                  const Divider(height: 1, indent: 56),
                  ListTile(
                    leading: const Icon(Icons.history),
                    title: const Text('Emergency history'),
                    trailing: const Icon(Icons.arrow_forward_ios, size: 15),
                    onTap: () => context.push('/history'),
                  ),
                ],
              ),
            ),
            if (controller.log.isNotEmpty) ...[
              const SizedBox(height: 16),
              Card(
                child: ExpansionTile(
                  leading: const Icon(Icons.list_alt),
                  title: const Text('Activity'),
                  children: [
                    for (final line in controller.log.take(20))
                      Padding(
                        padding: const EdgeInsets.fromLTRB(16, 2, 16, 2),
                        child: Align(alignment: Alignment.centerLeft, child: Text(line, style: const TextStyle(fontSize: 12, color: Colors.white70))),
                      ),
                    const SizedBox(height: 10),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({required this.icon, required this.label, required this.value, required this.active});

  final IconData icon;
  final String label;
  final String value;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: Theme.of(context).colorScheme.primary, size: 19),
            const SizedBox(height: 12),
            Text(label, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, letterSpacing: 0.8, color: Colors.white60)),
            const SizedBox(height: 4),
            Row(
              children: [
                Expanded(child: Text(value, maxLines: 3, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600))),
                const SizedBox(width: 5),
                Icon(Icons.circle, size: 7, color: active ? Colors.greenAccent : Colors.white38),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
