import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../core/permissions/permission_service.dart';
import '../communication/sms_gateway.dart';
import '../communication/telephony_channel.dart';
import '../monitoring/monitoring_controller.dart';
import 'battery_session.dart';
import 'edge_benchmark.dart';
import 'field_log.dart';

/// Field experiment tools (see human_intervention.md). Every result goes to the on-phone field log,
/// which is uploaded to /experiments/records or exported as JSON afterwards.
class FieldToolsPage extends StatefulWidget {
  const FieldToolsPage({super.key});

  @override
  State<FieldToolsPage> createState() => _FieldToolsPageState();
}

class _FieldToolsPageState extends State<FieldToolsPage> {
  final c = MonitoringController.instance;
  final battery = BatterySession.instance;
  final gateway = SmsGateway.instance;
  bool _gatewayOn = false;
  String _gatewayNumber = '-';
  String _busy = '';
  String _benchModel = 'bundled';
  int _threads = 4;
  String _batteryMode = 'full';
  String _tier = 'auto';
  final _smsTo = TextEditingController();
  int _smsRepeats = 5;
  String _last = '';
  int _logCount = 0;
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    battery.onChanged = _refresh;
    c.comms.mesh.onChanged = _refresh;
    gateway.onChanged = _refresh;
    gateway.enabled.then((v) => mounted ? setState(() => _gatewayOn = v) : null);
    c.comms.smsGatewayNumber().then((n) => mounted ? setState(() => _gatewayNumber = n ?? 'not set (start monitoring once online)') : null);
    _tick = Timer.periodic(const Duration(seconds: 5), (_) => _refresh());
    _refresh();
  }

  @override
  void dispose() {
    _tick?.cancel();
    battery.onChanged = null;
    _smsTo.dispose();
    super.dispose();
  }

  Future<void> _refresh() async {
    final n = (await FieldLog.all()).length;
    if (mounted) setState(() => _logCount = n);
  }

  Future<void> _run(String label, Future<String> Function() job) async {
    setState(() => _busy = label);
    try {
      final out = await job();
      if (mounted) setState(() => _last = out);
    } catch (e) {
      if (mounted) setState(() => _last = '$label failed: $e');
    } finally {
      if (mounted) setState(() => _busy = '');
      await _refresh();
    }
  }

  String _pretty(Object o) => const JsonEncoder.withIndent('  ').convert(o);

  // ---- A1 edge benchmark ----------------------------------------------------
  Future<String> _bench() async {
    final r = await EdgeBenchmark.run(
        modelPath: _benchModel == 'bundled' ? null : _benchModel,
        threads: _threads,
        progress: (i) => mounted ? setState(() => _busy = 'Benchmark $i/310') : null);
    await FieldLog.add(10, 'edge_benchmark', r);
    return _pretty({...r}..remove('raw_total_ms'));
  }

  // ---- A8 SMS timing --------------------------------------------------------
  Future<String> _smsTiming({bool sizeSweep = false}) async {
    if (!await Permission.sms.request().isGranted) return 'SMS permission denied';
    final to = _smsTo.text.trim().isEmpty ? await c.comms.smsGatewayNumber() : _smsTo.text.trim();
    if (to == null) return 'No SMS gateway number provisioned; start monitoring once online, or type a number';
    final rows = <Map<String, Object?>>[];
    if (sizeSweep) {
      for (final n in [70, 160, 161, 306, 307, 459, 612]) {
        final body = 'EGSIZE$n|'.padRight(n, 'x');
        final r = await TelephonyChannel.sendSmsTimed(to, body);
        rows.add({'target_chars': n, ...r});
        await FieldLog.add(6, 'sms_size_sweep', {'to_is_gateway': _smsTo.text.trim().isEmpty, 'target_chars': n, ...r});
      }
    } else {
      for (var i = 0; i < _smsRepeats; i++) {
        final (payload, packet) = await c.testPacket();
        if (packet == null) return 'No mesh key provisioned; start monitoring once online';
        final r = await TelephonyChannel.sendSmsTimed(to, packet);
        final rec = {'client_event_id': payload.clientEventId, 'to_is_gateway': _smsTo.text.trim().isEmpty, 'packet_chars': packet.length, ...r};
        rows.add(rec);
        await FieldLog.add(6, 'sms_timing', rec);
        setState(() => _busy = 'SMS ${i + 1}/$_smsRepeats');
        await Future<void>.delayed(const Duration(seconds: 10));
      }
    }
    return _pretty(rows.map((r) {
      final s = r['start_ms'] as int?, a = r['sent_ms'] as int?, d = r['delivered_ms'] as int?;
      return {'chars': r['chars'], 'parts': r['parts'], 'sent_after_ms': a != null && s != null ? a - s : null,
              'delivery_report_after_ms': d != null && s != null ? d - s : null};
    }).toList());
  }

  // ---- A7 mesh ping ---------------------------------------------------------
  Future<String> _pingAll({int bytes = 0}) async {
    final mesh = c.comms.mesh;
    final out = <String, Object?>{};
    for (final n in mesh.connectedNeighbors.toList()) {
      final rtt = await mesh.ping(n.endpointId, bytes: bytes);
      final ok = rtt.where((x) => x >= 0).toList()..sort();
      final rec = {'neighbour': n.nodeId, 'payload_bytes': bytes, 'rtt_ms': rtt, 'loss': (rtt.length - ok.length) / rtt.length,
                   'rtt_median_ms': ok.isEmpty ? null : ok[ok.length ~/ 2]};
      await FieldLog.add(7, 'mesh_ping', {'self': mesh.nodeId, ...rec});
      out[n.nodeId] = {'median_rtt_ms': rec['rtt_median_ms'], 'loss': rec['loss']};
    }
    return out.isEmpty ? 'No connected neighbours' : _pretty(out);
  }

  @override
  Widget build(BuildContext context) {
    final mesh = c.comms.mesh;
    final variants = EdgeBenchmark.variants();
    if (_benchModel != 'bundled' && !variants.contains(_benchModel)) _benchModel = 'bundled';
    return Scaffold(
      appBar: AppBar(title: const Text('Field experiment tools')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (_busy.isNotEmpty) ...[const LinearProgressIndicator(), Text(_busy), const SizedBox(height: 8)],
        _section('A1 · Edge AI benchmark', [
          DropdownButton<String>(
            isExpanded: true,
            value: _benchModel,
            items: [
              const DropdownMenuItem(value: 'bundled', child: Text('Bundled model (float32)')),
              for (final v in variants) DropdownMenuItem(value: v, child: Text(v.split('/').last)),
            ],
            onChanged: (v) => setState(() => _benchModel = v!),
          ),
          Row(children: [
            const Text('Threads '),
            for (final t in [1, 2, 4]) Padding(padding: const EdgeInsets.only(right: 6), child: ChoiceChip(label: Text('$t'), selected: _threads == t, onSelected: (_) => setState(() => _threads = t))),
          ]),
          FilledButton(onPressed: _busy.isEmpty ? () => _run('Benchmark', _bench) : null, child: const Text('Run 300 windows')),
          Text('Variants: adb push *.tflite ${EdgeBenchmark.variantsDir}/', style: Theme.of(context).textTheme.bodySmall),
        ]),
        _section('A2 · Battery session', [
          if (!battery.running)
            Wrap(spacing: 6, children: [
              for (final m in BatterySession.modes) ChoiceChip(label: Text(m), selected: _batteryMode == m, onSelected: (_) => setState(() => _batteryMode = m)),
            ]),
          Text(battery.running
              ? 'Running "${battery.mode}" · ${battery.samples.length} samples · '
                  '${battery.drainPerHour?.toStringAsFixed(2) ?? '-'} %/h${battery.charged ? ' · INVALID (charged)' : ''}'
              : 'Unplug, fully charge to ~100 % first, screen off during the run, 3-6 h per mode.'),
          FilledButton(
            onPressed: _busy.isNotEmpty
                ? null
                : () => _run('Battery', () async {
                      if (battery.running) return _pretty({...await battery.stop()}..remove('samples'));
                      if (_batteryMode != 'idle' && !await PermissionService().requestSafetyPermissions()) return 'Permissions missing';
                      await battery.start(_batteryMode);
                      return 'Battery session "$_batteryMode" started';
                    }),
            child: Text(battery.running ? 'Stop and save' : 'Start'),
          ),
        ]),
        _section('A9/A10 · Test SOS with tier timing', [
          Wrap(spacing: 6, children: [
            for (final t in ['auto', 'internet', 'sms', 'mesh']) ChoiceChip(label: Text(t), selected: _tier == t, onSelected: (_) => setState(() => _tier = t)),
          ]),
          const Text('Creates a REAL emergency on the server (cancel it on the dashboard). Contacts are not messaged.'),
          FilledButton(
            onPressed: _busy.isEmpty
                ? () => _run('Test SOS', () async {
                      final r = await c.testSos(onlyTier: _tier == 'auto' ? null : _tier);
                      return '${r.describe()}\n${_pretty(c.comms.lastTimeline)}';
                    })
                : null,
            child: const Text('Send test SOS'),
          ),
        ]),
        _section('SMS gateway (this phone receives SOS SMS)', [
          const Text('Turn on for ONE phone that has a SIM and internet. Put its number in SMS_GATEWAY_NUMBER in the backend .env, '
              'restart the backend, then start monitoring once online on every tourist phone so they learn the number.'),
          Text('SMS gateway number on this phone: $_gatewayNumber', style: const TextStyle(fontWeight: FontWeight.w600)),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('This phone is the SMS gateway'),
            subtitle: Text(_gatewayOn ? 'Status: ${gateway.status}' : 'Off'),
            value: _gatewayOn,
            onChanged: (on) async {
              if (on && !await Permission.sms.request().isGranted) {
                setState(() => _last = 'SMS permission denied: allow "Receive SMS" for Edge Guard in app settings');
                return;
              }
              await gateway.setEnabled(on);
              setState(() => _gatewayOn = on);
            },
          ),
        ]),
        _section('A8 · SMS timing', [
          TextField(controller: _smsTo, decoration: const InputDecoration(labelText: 'Destination (blank = SMS gateway number)')),
          Row(children: [
            const Text('Repeats '),
            for (final n in [1, 5, 10]) Padding(padding: const EdgeInsets.only(right: 6), child: ChoiceChip(label: Text('$n'), selected: _smsRepeats == n, onSelected: (_) => setState(() => _smsRepeats = n))),
          ]),
          Wrap(spacing: 8, children: [
            FilledButton(onPressed: _busy.isEmpty ? () => _run('SMS timing', _smsTiming) : null, child: const Text('Send signed packets')),
            OutlinedButton(onPressed: _busy.isEmpty ? () => _run('SMS size sweep', () => _smsTiming(sizeSweep: true)) : null, child: const Text('Size sweep')),
          ]),
        ]),
        _section('A7 · Mesh', [
          Text('${mesh.status} · node ${mesh.running ? mesh.nodeId : '-'} · hops to gateway ${mesh.ownHops} · held ${mesh.heldCount}'),
          Wrap(spacing: 6, children: [
            for (final m in ['astar', 'random', 'flood']) ChoiceChip(label: Text(m), selected: mesh.routingMode == m, onSelected: (_) => mesh.setRoutingMode(m)),
          ]),
          for (final n in mesh.connectedNeighbors) Text('  ${n.nodeId}: h=${n.hopsToGateway}'),
          Wrap(spacing: 8, children: [
            OutlinedButton(
                onPressed: mesh.running
                    ? null
                    : () => _run('Mesh', () async {
                          await PermissionService().requestMeshPermissions();
                          await mesh.start();
                          return 'Mesh started (relay only; start monitoring for full behaviour)';
                        }),
                child: const Text('Start mesh')),
            OutlinedButton(onPressed: _busy.isEmpty ? () => _run('Ping', _pingAll) : null, child: const Text('Ping neighbours ×20')),
            OutlinedButton(onPressed: _busy.isEmpty ? () => _run('Ping 400 B', () => _pingAll(bytes: 400)) : null, child: const Text('Ping with 400 B')),
          ]),
        ]),
        _section('Field log ($_logCount records)', [
          Wrap(spacing: 8, children: [
            FilledButton(
                onPressed: _busy.isEmpty
                    ? () => _run('Upload', () async {
                          final (ok, left) = await FieldLog.upload(c.api, c.storage);
                          return 'Uploaded $ok, $left left on the phone';
                        })
                    : null,
                child: const Text('Upload')),
            OutlinedButton(
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: await FieldLog.exportJson()));
                  if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Field log copied as JSON')));
                },
                child: const Text('Copy JSON')),
            OutlinedButton(
                onPressed: () async {
                  final yes = await showDialog<bool>(
                      context: context,
                      builder: (d) => AlertDialog(title: const Text('Delete all field records on this phone?'), actions: [
                            TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Keep')),
                            TextButton(onPressed: () => Navigator.pop(d, true), child: const Text('Delete')),
                          ]));
                  if (yes == true) await FieldLog.clear();
                  await _refresh();
                },
                child: const Text('Clear')),
          ]),
        ]),
        if (_last.isNotEmpty) SelectableText(_last, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
      ]),
    );
  }

  Widget _section(String title, List<Widget> children) => Card(
        margin: const EdgeInsets.only(bottom: 12),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            ...children.expand((w) => [w, const SizedBox(height: 6)]),
          ]),
        ),
      );
}
