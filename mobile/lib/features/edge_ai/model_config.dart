import 'mel_spectrogram.dart';

class ModelConfig {
  static const modelAsset = 'assets/models/distress_audio_model.tflite';
  // Labels, preprocessing parameters and test metrics written by ml/train_distress_model.py.
  static const modelCardAsset = 'assets/models/distress_audio_model.json';

  static const nMels = MelSpectrogram.nMels;
  static const nFrames = MelSpectrogram.nFrames;
  static const inputShape = [1, nMels, nFrames, 1];
  static const tensorType = 'float32';
}
