// Real-track evaluation for experiment 2 (reviewer item A6).
//
// Replays recorded walking tracks through the app's real GpsBehaviorAnalyzer, the fair fixed-timer
// baseline and the no-risk-adaptation ablation, exactly as MonitoringController feeds it
// (5 m distance filter, 30 s timer checks).
//
//   dart run tool/gps_track_eval.dart <tracks_dir> <labels.csv> [--risk 50] [--out result.json]
//
// tracks_dir: one file per walk, .gpx (any GPS logger app) or .csv with header time,lat,lon
//             (time = ISO-8601 with offset, or epoch milliseconds).
// labels.csv: header file,start,end,kind   -- one row per stop you made on purpose
//             kind = unplanned (acted "incapacitated": sat still, phone in pocket) | planned (meal, photo, rest)
//             start/end = ISO-8601 with offset, e.g. 2026-10-05T10:42:00+05:30
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;

import 'package:edge_guard_mobile/features/monitoring/gps_behavior.dart';

class Fix {
  Fix(this.t, this.lat, this.lon);
  final DateTime t;
  final double lat, lon;
}

class Stop {
  Stop(this.file, this.start, this.end, this.kind);
  final String file, kind;
  final DateTime start, end;
}

void main(List<String> args) {
  if (args.length < 2) {
    stderr.writeln('usage: dart run tool/gps_track_eval.dart <tracks_dir> <labels.csv> [--risk 50] [--out result.json]');
    exit(64);
  }
  double? risk;
  var out = 'gps_track_eval.json';
  for (var i = 2; i < args.length - 1; i++) {
    if (args[i] == '--risk') risk = double.parse(args[i + 1]);
    if (args[i] == '--out') out = args[i + 1];
  }
  final stops = _labels(File(args[1]));
  final detectors = <String, GpsBehaviorAnalyzer Function()>{
    'device_analyzer': () => GpsBehaviorAnalyzer(),
    'no_risk_adaptation': () => GpsBehaviorAnalyzer(),
    'fixed_20min_timer_baseline': () => GpsBehaviorAnalyzer(minTravelMeters: 0, minStoppage: const Duration(minutes: 20)),
  };
  final tracks = Directory(args[0]).listSync().whereType<File>().where((f) => f.path.endsWith('.gpx') || f.path.endsWith('.csv')).toList()
    ..sort((a, b) => a.path.compareTo(b.path));
  final perTrack = <Map<String, Object?>>[];
  final totals = {for (final d in detectors.keys) d: {'unplanned': 0, 'detected': 0, 'planned': 0, 'planned_flagged': 0, 'other_false_alarms': 0, 'delays_s': <int>[]}};
  var hours = 0.0;
  for (final f in tracks) {
    final name = f.uri.pathSegments.last;
    final fixes = f.path.endsWith('.gpx') ? _gpx(f) : _csv(f);
    if (fixes.length < 2) continue;
    hours += fixes.last.t.difference(fixes.first.t).inSeconds / 3600;
    final myStops = stops.where((s) => s.file == name).toList();
    final row = <String, Object?>{'file': name, 'fixes': fixes.length, 'minutes': fixes.last.t.difference(fixes.first.t).inMinutes};
    detectors.forEach((dName, make) {
      final flags = _replay(fixes, make(), dName == 'no_risk_adaptation' ? null : risk);
      final t = totals[dName]!;
      final used = <DateTime>{};
      for (final s in myStops) {
        final hit = flags.where((x) => !x.isBefore(s.start) && !x.isAfter(s.end.add(const Duration(minutes: 1)))).toList();
        used.addAll(hit);
        if (s.kind == 'unplanned') {
          t['unplanned'] = (t['unplanned'] as int) + 1;
          if (hit.isNotEmpty) {
            t['detected'] = (t['detected'] as int) + 1;
            (t['delays_s'] as List<int>).add(hit.first.difference(s.start).inSeconds);
          }
        } else {
          t['planned'] = (t['planned'] as int) + 1;
          if (hit.isNotEmpty) t['planned_flagged'] = (t['planned_flagged'] as int) + 1;
        }
      }
      final other = flags.where((x) => !used.contains(x)).length;
      t['other_false_alarms'] = (t['other_false_alarms'] as int) + other;
      row[dName] = flags.map((x) => x.toIso8601String()).toList();
    });
    perTrack.add(row);
  }
  final summary = <String, Object?>{};
  totals.forEach((d, t) {
    final delays = (t['delays_s'] as List<int>)..sort();
    final falseAlarms = (t['planned_flagged'] as int) + (t['other_false_alarms'] as int);
    summary[d] = {
      'unplanned_stops': t['unplanned'],
      'recall': (t['unplanned'] as int) == 0 ? null : (t['detected'] as int) / (t['unplanned'] as int),
      'planned_stops': t['planned'],
      'planned_stops_flagged': t['planned_flagged'],
      'false_alarms_per_hour': hours == 0 ? null : falseAlarms / hours,
      'median_detection_delay_s': delays.isEmpty ? null : delays[delays.length ~/ 2],
    };
  });
  final result = {
    'source': 'measured (real GPS tracks)',
    'method': 'Recorded tracks replayed through the app analyzers with a 5 m distance filter and 30 s timer checks; '
        'risk=${risk ?? 'none'}; a stop counts as detected if flagged between its start and end + 1 min.',
    'hours': hours,
    'summary': summary,
    'tracks': perTrack,
  };
  File(out).writeAsStringSync(const JsonEncoder.withIndent('  ').convert(result));
  stdout.writeln(const JsonEncoder.withIndent('  ').convert(summary));
  stdout.writeln('wrote $out');
}

List<DateTime> _replay(List<Fix> fixes, GpsBehaviorAnalyzer a, double? risk) {
  final flags = <DateTime>[];
  Fix? emitted;
  var nextTimer = fixes.first.t;
  for (final f in fixes) {
    while (!nextTimer.isAfter(f.t)) {
      if (a.evaluate(nextTimer, riskScore: risk) != null) flags.add(nextTimer);
      nextTimer = nextTimer.add(const Duration(seconds: 30));
    }
    if (emitted == null || _meters(emitted, f) >= 5) {
      emitted = f;
      if (a.addFix(f.lat, f.lon, f.t, riskScore: risk) != null) flags.add(f.t);
    }
  }
  return flags;
}

List<Stop> _labels(File f) {
  final lines = f.readAsLinesSync().where((l) => l.trim().isNotEmpty).toList();
  final h = lines.first.split(',').map((x) => x.trim()).toList();
  return [
    for (final l in lines.skip(1))
      () {
        final c = l.split(',').map((x) => x.trim()).toList();
        return Stop(c[h.indexOf('file')], DateTime.parse(c[h.indexOf('start')]), DateTime.parse(c[h.indexOf('end')]), c[h.indexOf('kind')]);
      }()
  ];
}

List<Fix> _gpx(File f) {
  final s = f.readAsStringSync();
  final re = RegExp(r'<trkpt[^>]*lat="([-\d.]+)"[^>]*lon="([-\d.]+)"[^>]*>.*?<time>([^<]+)</time>', dotAll: true);
  final re2 = RegExp(r'<trkpt[^>]*lon="([-\d.]+)"[^>]*lat="([-\d.]+)"[^>]*>.*?<time>([^<]+)</time>', dotAll: true);
  final out = [for (final m in re.allMatches(s)) Fix(DateTime.parse(m[3]!), double.parse(m[1]!), double.parse(m[2]!))];
  if (out.isEmpty) out.addAll([for (final m in re2.allMatches(s)) Fix(DateTime.parse(m[3]!), double.parse(m[2]!), double.parse(m[1]!))]);
  return out..sort((a, b) => a.t.compareTo(b.t));
}

List<Fix> _csv(File f) {
  final lines = f.readAsLinesSync().where((l) => l.trim().isNotEmpty).toList();
  final h = lines.first.toLowerCase().split(',').map((x) => x.trim()).toList();
  final ti = h.indexOf('time'), la = h.indexOf('lat'), lo = h.indexOf('lon');
  return [
    for (final l in lines.skip(1))
      () {
        final c = l.split(',');
        final raw = c[ti].trim();
        final t = int.tryParse(raw) != null ? DateTime.fromMillisecondsSinceEpoch(int.parse(raw), isUtc: true) : DateTime.parse(raw);
        return Fix(t, double.parse(c[la]), double.parse(c[lo]));
      }()
  ]..sort((a, b) => a.t.compareTo(b.t));
}

double _meters(Fix a, Fix b) {
  const r = 6371000.0;
  final p1 = a.lat * math.pi / 180, p2 = b.lat * math.pi / 180;
  final dp = (b.lat - a.lat) * math.pi / 180, dl = (b.lon - a.lon) * math.pi / 180;
  final h = math.pow(math.sin(dp / 2), 2) + math.cos(p1) * math.cos(p2) * math.pow(math.sin(dl / 2), 2);
  return 2 * r * math.asin(math.sqrt(h));
}
