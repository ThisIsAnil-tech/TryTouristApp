import 'package:flutter/material.dart';

import '../monitoring/monitoring_controller.dart';

class SosPage extends StatefulWidget {
  const SosPage({super.key});
  @override
  State<SosPage> createState() => _SosPageState();
}

class _SosPageState extends State<SosPage> {
  bool sending = false;
  String message = '';

  Future<void> send() async {
    setState(() => sending = true);
    try {
      // Same Communication Controller as automatic alerts: internet, then SMS, then mesh.
      final result = await MonitoringController.instance.manualSos();
      setState(() => message = result.describe());
    } catch (e) {
      setState(() => message = 'Failed: $e');
    } finally {
      if (mounted) setState(() => sending = false);
    }
  }

  @override
  Widget build(BuildContext c) => Scaffold(
      appBar: AppBar(title: const Text('Emergency SOS')),
      body: Center(
          child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                Container(
                  width: 220,
                  height: 220,
                  decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.red.withValues(alpha: .16), border: Border.all(color: Colors.red, width: 2)),
                  child: Center(
                      child: FilledButton(
                          onPressed: sending ? null : send,
                          style: FilledButton.styleFrom(backgroundColor: Colors.red, padding: const EdgeInsets.all(38), shape: const CircleBorder()),
                          child: Text(sending ? '...' : 'SOS', style: const TextStyle(fontSize: 34, fontWeight: FontWeight.w900)))),
                ),
                const SizedBox(height: 24),
                const Text('Use only when you need emergency assistance. Works without internet via SMS or nearby phones.', textAlign: TextAlign.center),
                if (message.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 20), child: Text(message, textAlign: TextAlign.center))
              ]))));
}
