"""Writes cross-language parity fixtures for the Flutter tests.

    python ml/export_fixtures.py
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'backend'))
import features as F  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mobile', 'test', 'fixtures')


def test_signal() -> np.ndarray:
    """Deterministic signal; mobile/test/mel_spectrogram_test.dart builds the same one."""
    n = np.arange(F.WINDOW_SAMPLES, dtype=np.float64)
    sr = F.SAMPLE_RATE
    return (0.5 * np.sin(2 * np.pi * 440 * n / sr)
            + 0.25 * np.sin(2 * np.pi * 3000 * n / sr + 0.3)
            + 0.1 * np.sin(2 * np.pi * 7000 * n / sr) * ((n % 1000) / 1000.0))


def packet_fixture():
    import base64
    import hashlib
    import hmac
    key = base64.urlsafe_b64encode(bytes(range(32))).decode().rstrip('=')
    body = 'EG1|0123456789abcdef0123456789abcdef|usr-abc|' + 'a' * 64 + '|audio|0.912|0|12.971600|77.594600|1790000000|screaming'
    raw = base64.urlsafe_b64decode(key + '=' * (-len(key) % 4))
    sig = base64.urlsafe_b64encode(hmac.new(raw, body.encode(), hashlib.sha256).digest()).decode().rstrip('=')
    return {'mesh_key': key, 'body': body, 'signature': sig}


def main():
    os.makedirs(OUT, exist_ok=True)
    mel = F.log_mel(test_signal())
    with open(os.path.join(OUT, 'mel_fixture.json'), 'w') as fh:
        json.dump({'n_mels': F.N_MELS, 'n_frames': F.N_FRAMES, 'log_mel': [round(float(v), 4) for v in mel.reshape(-1)]}, fh)
    with open(os.path.join(OUT, 'packet_fixture.json'), 'w') as fh:
        json.dump(packet_fixture(), fh, indent=2)
    print('wrote fixtures to', OUT)


if __name__ == '__main__':
    main()
