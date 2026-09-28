import 'dart:async';
import 'dart:typed_data';

import 'package:record/record.dart';

import 'mel_spectrogram.dart';
import 'tflite_service.dart';

/// Continuous on-device audio capture -> log-mel -> TFLite classification.
///
/// Classifies the most recent ~2.1 s every [stepSamples] (1 s by default).
/// Audio never leaves the phone; only the resulting confidence does.
class AudioMonitor {
  AudioMonitor(this.classifier, {this.stepSamples = MelSpectrogram.sampleRate});

  final TfliteService classifier;
  final int stepSamples;
  final AudioRecorder _recorder = AudioRecorder();
  final MelSpectrogram _mel = MelSpectrogram();
  final Float32List _ring = Float32List(MelSpectrogram.windowSamples);
  StreamSubscription<Uint8List>? _sub;
  int _filled = 0;
  int _sinceLast = 0;
  int? _pendingByte; // odd trailing byte carried between stream chunks
  bool get running => _sub != null;

  void Function(AudioPrediction prediction)? onPrediction;
  void Function(Object error)? onError;

  Future<void> start() async {
    if (running) return;
    if (!await _recorder.hasPermission()) throw StateError('Microphone permission required');
    final stream = await _recorder.startStream(const RecordConfig(
      encoder: AudioEncoder.pcm16bits,
      sampleRate: MelSpectrogram.sampleRate,
      numChannels: 1,
      // Raw signal, matching the training data; platform effects would change the features.
      autoGain: false,
      echoCancel: false,
      noiseSuppress: false,
    ));
    _filled = 0;
    _sinceLast = 0;
    _pendingByte = null;
    _sub = stream.listen(_onChunk, onError: (Object e) => onError?.call(e));
  }

  void _onChunk(Uint8List bytes) {
    var data = bytes;
    if (_pendingByte != null) {
      data = Uint8List(bytes.length + 1)
        ..[0] = _pendingByte!
        ..setRange(1, bytes.length + 1, bytes);
      _pendingByte = null;
    }
    final usable = data.length & ~1;
    if (usable < data.length) _pendingByte = data[data.length - 1];
    final view = ByteData.sublistView(data, 0, usable);
    final n = usable ~/ 2;
    final size = _ring.length;
    if (n >= size) {
      for (var i = 0; i < size; i++) {
        _ring[i] = view.getInt16((n - size + i) * 2, Endian.little) / 32768.0;
      }
    } else {
      _ring.setRange(0, size - n, _ring, n); // shift left
      for (var i = 0; i < n; i++) {
        _ring[size - n + i] = view.getInt16(i * 2, Endian.little) / 32768.0;
      }
    }
    _filled = (_filled + n).clamp(0, size);
    _sinceLast += n;
    if (_filled == size && _sinceLast >= stepSamples) {
      _sinceLast = 0;
      try {
        onPrediction?.call(classifier.classify(_mel.compute(_ring)));
      } catch (e) {
        onError?.call(e);
      }
    }
  }

  Future<void> stop() async {
    await _sub?.cancel();
    _sub = null;
    if (await _recorder.isRecording()) await _recorder.stop();
  }

  Future<void> dispose() async {
    await stop();
    await _recorder.dispose();
  }
}
