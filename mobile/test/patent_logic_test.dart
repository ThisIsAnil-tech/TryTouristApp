import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:edge_guard_mobile/features/communication/communication_controller.dart';
import 'package:edge_guard_mobile/features/communication/emergency_packet.dart';
import 'package:edge_guard_mobile/features/edge_ai/mel_spectrogram.dart';
import 'package:edge_guard_mobile/features/emergency/sos_decision_pipeline.dart';
import 'package:edge_guard_mobile/features/mesh/mesh_routing.dart';
import 'package:edge_guard_mobile/features/monitoring/gps_behavior.dart';
import 'package:edge_guard_mobile/features/risk/adaptive_threshold.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> fixture(String name) => jsonDecode(File('test/fixtures/$name').readAsStringSync()) as Map<String, dynamic>;

void main() {
  test('log-mel features match the Python training pipeline', () {
    // Same deterministic signal as ml/export_fixtures.py.
    const sr = MelSpectrogram.sampleRate;
    final x = Float32List(MelSpectrogram.windowSamples);
    for (var n = 0; n < x.length; n++) {
      x[n] = 0.5 * math.sin(2 * math.pi * 440 * n / sr) +
          0.25 * math.sin(2 * math.pi * 3000 * n / sr + 0.3) +
          0.1 * math.sin(2 * math.pi * 7000 * n / sr) * ((n % 1000) / 1000.0);
    }
    final dart = MelSpectrogram().compute(x);
    final expected = List<num>.from(fixture('mel_fixture.json')['log_mel'] as List);
    expect(dart.length, expected.length);
    var maxDiff = 0.0;
    for (var i = 0; i < expected.length; i++) {
      maxDiff = math.max(maxDiff, (dart[i] - expected[i]).abs());
    }
    // Input is float32 on the phone vs float64 in numpy; features are in dB.
    expect(maxDiff, lessThan(0.05), reason: 'max |dart - python| = $maxDiff dB');
  });

  test('emergency packet signature matches the backend verifier', () {
    final f = fixture('packet_fixture.json');
    expect(EmergencyPacket.signature(f['mesh_key'] as String, f['body'] as String), f['signature']);
    final p = EmergencyPayload(
      clientEventId: '0123456789abcdef0123456789abcdef', userId: 'usr-abc', deviceIdHash: 'a' * 64, trigger: 'audio',
      lat: 12.9716, lon: 77.5946, createdAt: DateTime.fromMillisecondsSinceEpoch(1790000000 * 1000, isUtc: true),
      confidence: 0.9124, label: 'screaming',
    );
    expect(EmergencyPacket.body(p), f['body']);
    expect(EmergencyPacket.eventIdOf(EmergencyPacket.build(p, f['mesh_key'] as String)), p.clientEventId);
  });

  test('adaptive threshold falls as risk rises (claim 3)', () {
    expect(AdaptiveThreshold.forRisk(0), 0.75);
    expect(AdaptiveThreshold.forRisk(100), 0.35);
    expect(AdaptiveThreshold.forRisk(80), lessThan(AdaptiveThreshold.forRisk(20)));
    expect(AdaptiveThreshold.forRisk(null), AdaptiveThreshold.defaultThreshold);
  });

  group('A* mesh routing (claim 5)', () {
    final now = DateTime(2026);
    MeshNeighbor n(String id, int h) => MeshNeighbor(endpointId: 'ep-$id', nodeId: id, hopsToGateway: h, lastSeen: now);

    test('picks the neighbour with the lowest hops-so-far + estimated hops to a gateway', () {
      final next = MeshRouting.selectNextHop(hopsTraversed: 2, path: ['origin', 'r1'], neighbors: [n('a', 3), n('b', 1), n('c', MeshRouting.unknownHops)]);
      expect(next!.nodeId, 'b');
      expect(MeshRouting.cost(2, n('b', 1)), 4);
    });

    test('never routes back through nodes already on the path', () {
      final next = MeshRouting.selectNextHop(hopsTraversed: 1, path: ['origin', 'b'], neighbors: [n('b', 0), n('a', 4)]);
      expect(next!.nodeId, 'a');
    });

    test('returns null (caller keeps it in the retry store) when nobody is reachable', () {
      expect(MeshRouting.selectNextHop(hopsTraversed: 0, path: ['origin'], neighbors: []), isNull);
      expect(MeshRouting.selectNextHop(hopsTraversed: MeshRouting.maxHops, path: [], neighbors: [n('a', 0)]), isNull);
    });

    test('hop estimate propagates from gateway beacons', () {
      expect(MeshRouting.ownHopsToGateway(isGateway: true, neighbors: []), 0);
      expect(MeshRouting.ownHopsToGateway(isGateway: false, neighbors: [n('a', 2), n('b', 0)]), 1);
      expect(MeshRouting.ownHopsToGateway(isGateway: false, neighbors: [n('a', MeshRouting.unknownHops)]), MeshRouting.unknownHops);
    });
  });

  group('GPS behavioural analysis (claim 1 abnormal stoppage)', () {
    final t0 = DateTime(2026, 1, 1, 10);
    // ~111 m per 0.001 degree of latitude.
    void travel(GpsBehaviorAnalyzer g) {
      for (var i = 0; i <= 5; i++) {
        g.addFix(12.0 + i * 0.001, 77.0, t0.add(Duration(minutes: i)));
      }
    }

    test('flags a prolonged stop after travelling', () {
      final g = GpsBehaviorAnalyzer();
      travel(g);
      final stopAt = t0.add(const Duration(minutes: 5));
      expect(g.evaluate(stopAt.add(const Duration(minutes: 19))), isNull);
      expect(g.evaluate(stopAt.add(const Duration(minutes: 21))), 'abnormal_stoppage');
      expect(g.evaluate(stopAt.add(const Duration(minutes: 40))), isNull, reason: 'one alarm per stop');
    });

    test('high-risk zones shorten the allowed stop', () {
      final g = GpsBehaviorAnalyzer();
      travel(g);
      final stopAt = t0.add(const Duration(minutes: 5));
      expect(g.evaluate(stopAt.add(const Duration(minutes: 9)), riskScore: 100), 'abnormal_stoppage');
    });

    test('a stationary tourist who never travelled is not flagged; GPS jitter is ignored', () {
      final g = GpsBehaviorAnalyzer();
      for (var i = 0; i < 60; i++) {
        g.addFix(12.0 + (i.isEven ? 0.0001 : 0), 77.0, t0.add(Duration(minutes: i)));
      }
      expect(g.evaluate(t0.add(const Duration(hours: 2))), isNull);
    });
  });

  group('SOS decision pipeline (claims 2 and 8)', () {
    late List<EmergencyPayload> sent;
    SosDecisionPipeline pipeline({double threshold = 0.6}) {
      sent = [];
      return SosDecisionPipeline(
        countdown: const Duration(milliseconds: 50),
        threshold: () => threshold,
        buildPayload: ({required String trigger, double? confidence, String? label, bool gpsAnomaly = false, String? gpsReason}) async => EmergencyPayload(
            clientEventId: EmergencyPayload.newEventId(), userId: 'u', deviceIdHash: 'd', trigger: trigger, lat: 0, lon: 0,
            createdAt: DateTime.now(), confidence: confidence, label: label, gpsAnomaly: gpsAnomaly, gpsReason: gpsReason),
        dispatch: (p) async {
          sent.add(p);
          return DispatchResult('internet', true);
        },
      );
    }

    test('audio alone triggers automatically after 2 of 3 windows above the threshold', () async {
      final p = pipeline();
      p.onAudioConfidence(0.9, 'screaming');
      expect(p.pending, isNull, reason: 'one window is not enough');
      p.onAudioConfidence(0.2, 'screaming');
      p.onAudioConfidence(0.8, 'screaming');
      expect(p.pending!.trigger, 'audio');
      await Future<void>.delayed(const Duration(milliseconds: 120));
      expect(sent.single.trigger, 'audio');
      expect(sent.single.label, 'screaming');
    });

    test('the threshold comes from the risk-adapted controller', () async {
      final p = pipeline(threshold: 0.95);
      for (var i = 0; i < 5; i++) {
        p.onAudioConfidence(0.9, 'screaming');
      }
      expect(p.pending, isNull);
    });

    test('GPS alone triggers; a second signal during the countdown becomes combined', () async {
      final p = pipeline();
      p.onGpsAnomaly('abnormal_stoppage');
      p.onAudioConfidence(0.9, 'glass_break');
      p.onAudioConfidence(0.9, 'glass_break');
      await Future<void>.delayed(const Duration(milliseconds: 120));
      expect(sent.single.trigger, 'combined');
      expect(sent.single.gpsAnomaly, isTrue);
    });

    test('the tourist can cancel a false alarm; cooldown blocks repeats after sending', () async {
      final p = pipeline();
      p.onGpsAnomaly('abnormal_stoppage');
      p.cancelPending();
      await Future<void>.delayed(const Duration(milliseconds: 120));
      expect(sent, isEmpty);
      p.onGpsAnomaly('abnormal_stoppage');
      await Future<void>.delayed(const Duration(milliseconds: 120));
      p.onGpsAnomaly('abnormal_stoppage');
      await Future<void>.delayed(const Duration(milliseconds: 120));
      expect(sent.length, 1);
    });
  });
}
