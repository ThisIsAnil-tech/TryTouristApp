// Controlled simulations for experiments 2 (GPS anomaly) and 7 (mesh relay).
//
// The code under test is the app's real GpsBehaviorAnalyzer and MeshRouting;
// only the inputs are simulated, because ground-truth labels for real tourist
// stoppages and multi-phone mesh deployments do not exist yet. Records are
// tagged source=simulation.
//
//   dart run tool/experiment_simulations.dart <output_dir>
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:edge_guard_mobile/features/mesh/mesh_routing.dart';
import 'package:edge_guard_mobile/features/monitoring/gps_behavior.dart';

const seed = 20260928;

void main(List<String> args) {
  final out = args.isNotEmpty ? args[0] : 'experiment_results';
  Directory(out).createSync(recursive: true);
  File('$out/exp02.json').writeAsStringSync(jsonEncode(gpsExperiment()));
  File('$out/exp07.json').writeAsStringSync(jsonEncode(meshExperiment()));
  stdout.writeln('wrote $out/exp02.json and $out/exp07.json');
}

// ---------------------------------------------------------------------------
// Experiment 2: 600 two-hour tracks. Ground truth: an unplanned stop of at
// least 25 minutes after travelling (the tourist is incapacitated).
// ---------------------------------------------------------------------------
Map<String, dynamic> gpsExperiment() {
  final rng = math.Random(seed);
  const scenarios = ['continuous_walk', 'short_break', 'long_meal_break', 'incapacitated_stop', 'stationary_all_day'];
  final rows = <Map<String, dynamic>>[];
  for (var i = 0; i < 600; i++) {
    final scenario = scenarios[i % scenarios.length];
    final risk = rng.nextDouble() * 100;
    final stopMinutes = switch (scenario) {
      'short_break' => 5 + rng.nextInt(11), // 5-15 min photo/rest stop
      'long_meal_break' => 16 + rng.nextInt(9), // 16-24 min cafe stop
      'incapacitated_stop' => 25 + rng.nextInt(60), // 25-84 min
      _ => 0,
    };
    final actual = scenario == 'incapacitated_stop';
    final track = _track(rng, scenario, stopMinutes);
    final device = GpsBehaviorAnalyzer();
    // Ablation: same analyzer, risk adaptation off (always the 20 min base limit).
    final noRisk = GpsBehaviorAnalyzer();
    // Fair baseline: same anchor + timer mechanics, fixed 20 min, no travel gating, no risk adaptation.
    final fixedTimer = GpsBehaviorAnalyzer(minTravelMeters: 0, minStoppage: const Duration(minutes: 20));
    var predicted = false;
    var predictedNoRisk = false;
    var fixedTimerRule = false;
    var fixedRule = false;
    DateTime? lastFix;
    ({double lat, double lon})? lastPos;
    var nextTimer = track.first.t;
    for (final f in track) {
      // 30 s timer evaluations between fixes, as in MonitoringController.
      while (!nextTimer.isAfter(f.t)) {
        if (device.evaluate(nextTimer, riskScore: risk) != null) predicted = true;
        if (noRisk.evaluate(nextTimer) != null) predictedNoRisk = true;
        if (fixedTimer.evaluate(nextTimer) != null) fixedTimerRule = true;
        nextTimer = nextTimer.add(const Duration(seconds: 30));
      }
      if (f.emitted) {
        if (device.addFix(f.lat, f.lon, f.t, riskScore: risk) != null) predicted = true;
        if (noRisk.addFix(f.lat, f.lon, f.t) != null) predictedNoRisk = true;
        if (fixedTimer.addFix(f.lat, f.lon, f.t) != null) fixedTimerRule = true;
        // Baseline: backend fixed rule -- consecutive received fixes <20 m apart and >= 5 min apart.
        if (lastFix != null && lastPos != null) {
          final d = _meters(lastPos.lat, lastPos.lon, f.lat, f.lon);
          if (d < 20 && f.t.difference(lastFix).inSeconds >= 300) fixedRule = true;
        }
        lastFix = f.t;
        lastPos = (lat: f.lat, lon: f.lon);
      }
    }
    rows.add({
      'actual_anomaly': actual,
      'predicted_anomaly': predicted,
      'fixed_threshold_anomaly': fixedTimerRule,
      'no_risk_adaptation_anomaly': predictedNoRisk,
      // Old baseline kept for transparency: needs two consecutive received fixes >= 5 min apart, which the
      // 5 m distance filter never produces under 5 m GPS noise, hence its zero recall.
      'consecutive_fix_rule_anomaly': fixedRule,
      'scenario': scenario,
      'stop_minutes': stopMinutes,
      'risk_score': double.parse(risk.toStringAsFixed(1)),
    });
  }
  return {
    'source': 'simulation',
    'method': 'Real GpsBehaviorAnalyzer (mobile) on 600 simulated 2-hour tracks: 1.4 m/s walking, 5 m GPS noise, '
        'fixes every 5 s through a 5 m distance filter, 30 s timer checks; risk uniformly 0-100. Ground truth = unplanned stop '
        '>= 25 min. Baseline (fixed_threshold_anomaly) = fixed 20 min stop timer with the same 30 m anchor and 30 s checks, '
        'no travel requirement and no risk adaptation; no_risk_adaptation_anomaly = device analyzer with risk ignored.',
    'rows': rows,
  };
}

class _Fix {
  _Fix(this.lat, this.lon, this.t, this.emitted);
  final double lat, lon;
  final DateTime t;
  final bool emitted;
}

List<_Fix> _track(math.Random rng, String scenario, int stopMinutes) {
  final start = DateTime.utc(2026, 9, 1, 9);
  const total = Duration(hours: 2);
  final stopAt = const Duration(minutes: 40);
  var lat = 12.0, lon = 77.0, heading = rng.nextDouble() * 2 * math.pi;
  const degPerMeter = 1 / 111320.0;
  final fixes = <_Fix>[];
  double? eLat, eLon;
  for (var s = 0; s <= total.inSeconds; s += 5) {
    final t = start.add(Duration(seconds: s));
    final min = s / 60;
    final moving = switch (scenario) {
      'stationary_all_day' => false,
      'continuous_walk' => true,
      'incapacitated_stop' => min < stopAt.inMinutes, // never resumes
      _ => min < stopAt.inMinutes || min >= stopAt.inMinutes + stopMinutes,
    };
    if (moving) {
      heading += (rng.nextDouble() - 0.5) * 0.3;
      lat += math.cos(heading) * 1.4 * 5 * degPerMeter;
      lon += math.sin(heading) * 1.4 * 5 * degPerMeter;
    }
    final nLat = lat + _gauss(rng) * 5 * degPerMeter;
    final nLon = lon + _gauss(rng) * 5 * degPerMeter;
    final emit = eLat == null || _meters(eLat, eLon!, nLat, nLon) >= 5; // Geolocator distanceFilter: 5
    if (emit) {
      eLat = nLat;
      eLon = nLon;
    }
    fixes.add(_Fix(nLat, nLon, t, emit));
  }
  return fixes;
}

// ---------------------------------------------------------------------------
// Experiment 7: 500 random trail deployments. Delivery via the real
// MeshRouting next-hop selection over converged hop estimates, vs. SMS only.
// ---------------------------------------------------------------------------
Map<String, dynamic> meshExperiment() {
  final rng = math.Random(seed + 7);
  const radioRange = 60.0; // metres, conservative Nearby Connections Bluetooth range
  const perHopMs = 350.0; // modelled per-hop transfer + processing time (stated assumption)
  final rows = <Map<String, dynamic>>[];
  for (var trial = 0; trial < 500; trial++) {
    final n = 15 + rng.nextInt(46); // 15-60 phones on the trail
    final coverage = 0.05 + rng.nextDouble() * 0.25; // 5-30 % of phones have signal
    final pos = List.generate(n, (_) => (x: rng.nextDouble() * 1500, y: rng.nextDouble() * 200)); // 1.5 km trail
    final gateway = List.generate(n, (_) => rng.nextDouble() < coverage);
    final adj = List.generate(n, (i) => [for (var j = 0; j < n; j++) if (i != j && _dist(pos[i], pos[j]) <= radioRange) j]);
    // Converged beacons: h = hop distance to nearest gateway (BFS), as ownHopsToGateway computes iteratively.
    final h = List<int>.filled(n, MeshRouting.unknownHops);
    final queue = <int>[];
    for (var i = 0; i < n; i++) {
      if (gateway[i]) {
        h[i] = 0;
        queue.add(i);
      }
    }
    for (var qi = 0; qi < queue.length; qi++) {
      final u = queue[qi];
      for (final v in adj[u]) {
        if (h[v] > h[u] + 1) {
          h[v] = h[u] + 1;
          queue.add(v);
        }
      }
    }
    final origin = rng.nextInt(n);
    var node = origin, hops = 0;
    final path = ['n$origin'];
    var delivered = gateway[origin];
    while (!delivered) {
      final next = MeshRouting.selectNextHop(
        hopsTraversed: hops,
        path: path,
        neighbors: [for (final j in adj[node]) MeshNeighbor(endpointId: 'e$j', nodeId: 'n$j', hopsToGateway: h[j], lastSeen: DateTime.utc(2026))],
      );
      if (next == null) break; // packet stays in the retry store
      node = int.parse(next.nodeId.substring(1));
      hops++;
      path.add(next.nodeId);
      delivered = gateway[node];
    }
    rows.add({
      'success': delivered,
      'delay_ms': delivered ? hops * perHopMs : null,
      'hops': delivered ? hops : null,
      'baseline_success': gateway[origin], // SMS only: works only if the origin phone itself has signal
      'baseline_delay_ms': gateway[origin] ? 0.0 : null,
      'phones': n,
      'coverage_fraction': double.parse(coverage.toStringAsFixed(3)),
      'optimal_hops': h[origin] >= MeshRouting.unknownHops ? null : h[origin],
    });
  }
  return {
    'source': 'simulation',
    'method': 'Real MeshRouting.selectNextHop on 500 random deployments: 15-60 phones on a 1.5 km x 200 m trail, '
        '60 m radio range, 5-30 % of phones with signal; converged hop beacons. delay_ms = hops x 350 ms (modelled). '
        'Baseline = SMS only (origin phone must have signal).',
    'rows': rows,
  };
}

double _dist(({double x, double y}) a, ({double x, double y}) b) => math.sqrt(math.pow(a.x - b.x, 2) + math.pow(a.y - b.y, 2));

double _meters(double lat1, double lon1, double lat2, double lon2) {
  const r = 6371000.0;
  final p1 = lat1 * math.pi / 180, p2 = lat2 * math.pi / 180;
  final dp = (lat2 - lat1) * math.pi / 180, dl = (lon2 - lon1) * math.pi / 180;
  final h = math.pow(math.sin(dp / 2), 2) + math.cos(p1) * math.cos(p2) * math.pow(math.sin(dl / 2), 2);
  return 2 * r * math.asin(math.sqrt(h));
}

double _gauss(math.Random r) => math.sqrt(-2 * math.log(1 - r.nextDouble())) * math.cos(2 * math.pi * r.nextDouble());
