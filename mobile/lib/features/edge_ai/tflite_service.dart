import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:tflite_flutter/tflite_flutter.dart';

import 'model_config.dart';

class AudioPrediction {
  AudioPrediction(this.probabilities, this.labels, this.distressLabels);
  final List<double> probabilities;
  final List<String> labels;
  final Set<String> distressLabels;

  int get topIndex {
    var best = 0;
    for (var i = 1; i < probabilities.length; i++) {
      if (probabilities[i] > probabilities[best]) best = i;
    }
    return best;
  }

  String get topLabel => labels[topIndex];

  /// Highest probability among the distress classes (the SOS confidence score).
  double get distressConfidence {
    var best = 0.0;
    for (var i = 0; i < labels.length; i++) {
      if (distressLabels.contains(labels[i]) && probabilities[i] > best) best = probabilities[i];
    }
    return best;
  }

  String get distressLabel {
    var best = -1;
    for (var i = 0; i < labels.length; i++) {
      if (distressLabels.contains(labels[i]) && (best < 0 || probabilities[i] > probabilities[best])) best = i;
    }
    return best < 0 ? topLabel : labels[best];
  }
}

/// Edge AI Classification Engine: runs the bundled TFLite model on log-mel input.
class TfliteService {
  Interpreter? interpreter;
  List<String> labels = const [];
  Set<String> distressLabels = const {};
  Map<String, dynamic> modelCard = const {};

  Future<void> load() async {
    modelCard = jsonDecode(await rootBundle.loadString(ModelConfig.modelCardAsset)) as Map<String, dynamic>;
    labels = List<String>.from(modelCard['labels'] as List);
    distressLabels = Set<String>.from(modelCard['distress_labels'] as List);
    interpreter = await Interpreter.fromAsset(ModelConfig.modelAsset);
    final shape = interpreter!.getInputTensor(0).shape;
    if (shape.length != 4 || shape[1] != ModelConfig.nMels || shape[2] != ModelConfig.nFrames) {
      throw StateError('Model input $shape does not match preprocessing');
    }
  }

  List<int> get inputShape => interpreter?.getInputTensor(0).shape ?? const [];
  List<int> get outputShape => interpreter?.getOutputTensor(0).shape ?? const [];

  /// [logMel] is nMels x nFrames row-major, as produced by MelSpectrogram.compute.
  AudioPrediction classify(Float32List logMel) {
    final interp = interpreter;
    if (interp == null) throw StateError('Model not loaded');
    final input = logMel.reshape([1, ModelConfig.nMels, ModelConfig.nFrames, 1]);
    final output = [List<double>.filled(labels.length, 0)];
    interp.run(input, output);
    return AudioPrediction(List<double>.from(output[0]), labels, distressLabels);
  }

  void close() {
    interpreter?.close();
    interpreter = null;
  }
}
