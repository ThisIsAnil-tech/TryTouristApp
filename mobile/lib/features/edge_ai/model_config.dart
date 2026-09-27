class ModelConfig {
  static const modelAsset='assets/models/distress_audio_model.tflite';
  // Update these values to match the trained model exactly before using it for paper measurements.
  static const expectedSampleRate=16000;
  static const labels=['background','distress'];
  static const inputShapeHint=[1,16000];
}
