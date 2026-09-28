import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

import '../edge_ai/mel_spectrogram.dart';
import '../edge_ai/model_config.dart';

/// On-phone Edge AI benchmark (reviewer item A1): the exact per-window work of AudioMonitor
/// (log-mel of a 2.1 s window + one TFLite invoke), timed on the phone.
class EdgeBenchmark {
  /// Extra model variants are read from here; push them with
  ///   adb push distress_audio_model_int8_full.tflite /sdcard/Android/data/com.example.mobile/files/models/
  static const variantsDir = '/storage/emulated/0/Android/data/com.example.mobile/files/models';

  static List<String> variants() {
    final d = Directory(variantsDir);
    if (!d.existsSync()) return const [];
    return d.listSync().whereType<File>().map((f) => f.path).where((p) => p.endsWith('.tflite')).toList()..sort();
  }

  /// [modelPath] null = the bundled model. Returns a JSON-ready summary incl. raw timings.
  static Future<Map<String, Object?>> run({String? modelPath, int windows = 300, int threads = 4, void Function(int done)? progress}) async {
    final options = InterpreterOptions()..threads = threads;
    final interp = modelPath == null
        ? await Interpreter.fromAsset(ModelConfig.modelAsset, options: options)
        : Interpreter.fromFile(File(modelPath), options: options);
    final sizeBytes = modelPath == null
        ? (await rootBundle.load(ModelConfig.modelAsset)).lengthInBytes
        : File(modelPath).lengthSync();
    final mel = MelSpectrogram();
    final rng = Random(7);
    final window = Float32List(MelSpectrogram.windowSamples);
    final outShape = interp.getOutputTensor(0).shape;
    final melMs = <double>[], modelMs = <double>[];
    final rssStart = ProcessInfo.currentRss;
    var rssPeak = rssStart;
    final cpuStart = _cpuTicks();
    final wall = Stopwatch()..start();
    for (var i = 0; i < windows + 10; i++) {
      for (var k = 0; k < window.length; k++) {
        window[k] = (rng.nextDouble() * 2 - 1) * 0.1; // content does not change the compute
      }
      final t0 = Stopwatch()..start();
      final feats = mel.compute(window);
      final t1 = t0.elapsedMicroseconds;
      final output = [List<double>.filled(outShape.last, 0)];
      interp.run(feats.reshape([1, ModelConfig.nMels, ModelConfig.nFrames, 1]), output);
      final t2 = t0.elapsedMicroseconds;
      if (i >= 10) {
        // First 10 windows are warm-up (allocation, delegate init).
        melMs.add(t1 / 1000);
        modelMs.add((t2 - t1) / 1000);
      }
      rssPeak = max(rssPeak, ProcessInfo.currentRss);
      if (i % 25 == 0) progress?.call(i);
    }
    final wallS = wall.elapsedMilliseconds / 1000;
    final cpuEnd = _cpuTicks();
    interp.close();
    final total = [for (var i = 0; i < melMs.length; i++) melMs[i] + modelMs[i]];
    return {
      'model': modelPath == null ? 'bundled float32' : modelPath.split('/').last,
      'model_size_kb': (sizeBytes / 1024).round(),
      'threads': threads,
      'windows': melMs.length,
      'mel_ms': _stats(melMs),
      'model_ms': _stats(modelMs),
      'total_ms': _stats(total),
      // CPU time / wall time over the benchmark, in % of ONE core (can exceed 100 with threads).
      'cpu_pct_of_one_core': cpuStart == null || cpuEnd == null ? null : ((cpuEnd - cpuStart) / 100 / wallS * 100).round(),
      'rss_mb_start': (rssStart / 1048576).round(),
      'rss_mb_peak': (rssPeak / 1048576).round(),
      // The app classifies one window per second, so duty cycle = mean total ms / 1000 ms.
      'duty_cycle_pct_at_1s_step': double.parse((_mean(total) / 10).toStringAsFixed(2)),
      'raw_total_ms': total.map((x) => double.parse(x.toStringAsFixed(2))).toList(),
    };
  }

  /// utime + stime of this process in clock ticks (USER_HZ = 100 on Android).
  static int? _cpuTicks() {
    try {
      final stat = File('/proc/self/stat').readAsStringSync();
      final f = stat.substring(stat.lastIndexOf(')') + 2).split(' ');
      return int.parse(f[11]) + int.parse(f[12]);
    } catch (_) {
      return null;
    }
  }

  static double _mean(List<double> x) => x.reduce((a, b) => a + b) / x.length;

  static Map<String, double> _stats(List<double> x) {
    final s = [...x]..sort();
    double q(double p) => s[min(s.length - 1, (p * s.length).floor())];
    return {'mean': double.parse(_mean(s).toStringAsFixed(3)), 'p50': q(0.5), 'p95': q(0.95), 'max': s.last};
  }
}
