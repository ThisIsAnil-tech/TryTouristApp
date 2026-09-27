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
  final MonitoringController controller = MonitoringController();
  bool monitoring = false;

  @override
  void initState() {
    super.initState();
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
        if (!allowed) return;
        await controller.start();
      } else {
        await controller.stop();
      }
      if (mounted) setState(() => monitoring = !monitoring);
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(error.toString())),
        );
      }
    }
  }

  @override
  void dispose() {
    controller.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Edge Guard'),
        actions: [
          IconButton(
            tooltip: 'Settings',
            onPressed: () => context.push('/settings'),
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Safety monitor',
                      style:
                          TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      monitoring
                          ? 'Location monitoring is active'
                          : 'Location monitoring is paused',
                      style: const TextStyle(color: Colors.white70),
                    ),
                    const SizedBox(height: 20),
                    FilledButton.icon(
                      onPressed: _toggleMonitoring,
                      icon: Icon(monitoring ? Icons.pause : Icons.play_arrow),
                      label: Text(
                        monitoring ? 'Pause monitoring' : 'Start monitoring',
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              children: [
                Expanded(
                  child: Card(
                    child: ListTile(
                      leading: const Icon(Icons.location_on),
                      title: const Text('GPS'),
                      subtitle: Text(controller.locationStatus),
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Card(
                    child: ListTile(
                      leading: const Icon(Icons.mic),
                      title: const Text('Edge AI'),
                      subtitle: Text(controller.audioStatus),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Card(
              child: ListTile(
                leading: const Icon(
                  Icons.warning_amber_rounded,
                  color: Colors.orange,
                ),
                title: const Text('Emergency'),
                subtitle: const Text('Manual SOS or automatic detection'),
                trailing: FilledButton(
                  onPressed: () => context.push('/sos'),
                  child: const Text('SOS'),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: ListTile(
                leading: const Icon(Icons.history),
                title: const Text('Emergency history'),
                onTap: () => context.push('/history'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
