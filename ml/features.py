"""Log-mel feature extraction shared by training and the mobile app.

The Dart implementation in mobile/lib/features/edge_ai/mel_spectrogram.dart must
produce the same values; tests/test_features_fixture.py writes a golden fixture
that the Flutter test suite checks against.
"""
import numpy as np

SAMPLE_RATE = 16000
N_FFT = 1024
HOP = 256
N_MELS = 64
N_FRAMES = 128
FMIN = 20.0
FMAX = 8000.0
WINDOW_SAMPLES = N_FFT + (N_FRAMES - 1) * HOP  # 33536 samples ~= 2.1 s
LOG_FLOOR = 1e-10


def hz_to_mel(hz):
    return 2595.0 * np.log10(1.0 + np.asarray(hz, dtype=np.float64) / 700.0)


def mel_to_hz(mel):
    return 700.0 * (10.0 ** (np.asarray(mel, dtype=np.float64) / 2595.0) - 1.0)


def mel_filterbank() -> np.ndarray:
    """HTK-scale triangular filters, shape (N_MELS, N_FFT // 2 + 1), unnormalised."""
    n_bins = N_FFT // 2 + 1
    bin_hz = np.arange(n_bins) * SAMPLE_RATE / N_FFT
    edges = mel_to_hz(np.linspace(hz_to_mel(FMIN), hz_to_mel(FMAX), N_MELS + 2))
    fb = np.zeros((N_MELS, n_bins), dtype=np.float64)
    for m in range(N_MELS):
        lo, mid, hi = edges[m], edges[m + 1], edges[m + 2]
        up = (bin_hz - lo) / (mid - lo)
        down = (hi - bin_hz) / (hi - mid)
        fb[m] = np.maximum(0.0, np.minimum(up, down))
    return fb


def hann_window() -> np.ndarray:
    n = np.arange(N_FFT)
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * n / N_FFT)  # periodic Hann


_FB = mel_filterbank()
_WIN = hann_window()


def log_mel(window: np.ndarray) -> np.ndarray:
    """window: float samples in [-1, 1], length WINDOW_SAMPLES. Returns (N_MELS, N_FRAMES) float32."""
    x = np.asarray(window, dtype=np.float64)
    if x.shape[0] != WINDOW_SAMPLES:
        raise ValueError(f'expected {WINDOW_SAMPLES} samples, got {x.shape[0]}')
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(N_FRAMES)[:, None]
    frames = x[idx] * _WIN
    power = np.abs(np.fft.rfft(frames, n=N_FFT, axis=1)) ** 2  # (frames, bins)
    mel = _FB @ power.T
    return (10.0 * np.log10(np.maximum(mel, LOG_FLOOR))).astype(np.float32)
