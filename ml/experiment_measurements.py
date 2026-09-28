"""Host-side measurements for experiments 1, 4, 10 and the detection half of 12.

Runs the shipped TFLite model on the held-out test split used in training
(same seed, same files) and writes JSON under backend/experiment_results/measurements/.
Nothing here is synthetic: every number is a model output or a timing taken
on this machine.

    EXTRA_DLL_DIR=<dir with vcruntime140_threads.dll> python ml/experiment_measurements.py
"""
import json
import os
import platform
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import features as F  # noqa: E402
import train_distress_model as T  # noqa: E402

ROOT = T.ROOT
OUT = os.path.join(ROOT, 'backend', 'experiment_results', 'measurements')
MODEL = os.path.join(ROOT, 'mobile', 'assets', 'models', 'distress_audio_model.tflite')
DISTRESS = {1, 2}


def adaptive_threshold(risk):
    # Mirrors backend/app/services/threshold_controller.py
    return round(0.75 - 0.40 * max(0.0, min(100.0, risk)) / 100.0, 3)


def two_of_three(confidences, threshold):
    """Returns the index of the window at which the pipeline confirms, or None."""
    recent = []
    for i, c in enumerate(confidences):
        recent.append(c >= threshold)
        recent = recent[-3:]
        if sum(recent) >= 2:
            return i
    return None


def original_features(window_16k):
    """Best-known input for the previously bundled model: librosa log-mel at 22.05 kHz, 3 s, 128x130."""
    import librosa
    from scipy.signal import resample_poly
    y = resample_poly(window_16k, 441, 320).astype(np.float32)
    y = np.pad(y, (0, max(0, 66150 - len(y))))[:66150]
    S = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=22050, n_fft=2048, hop_length=512, n_mels=128), ref=np.max)
    return S[:, :130][None, :, :, None].astype(np.float32)


def main():
    if os.environ.get('EXTRA_DLL_DIR'):
        os.add_dll_directory(os.environ['EXTRA_DLL_DIR'])
    import tensorflow as tf
    import psutil

    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(T.SEED)
    test_items = T.split_files(rng)['test']  # identical split to training
    with Pool(max(1, (os.cpu_count() or 2) - 2)) as pool:
        clips = pool.map(T.clip_windows, test_items, chunksize=8)

    interp = tf.lite.Interpreter(model_path=MODEL)
    interp.allocate_tensors()
    i_det, o_det = interp.get_input_details()[0], interp.get_output_details()[0]
    old = tf.lite.Interpreter(model_path=os.path.join(ROOT, 'ml', '.cache', 'original_bundled_model.tflite')) \
        if os.path.exists(os.path.join(ROOT, 'ml', '.cache', 'original_bundled_model.tflite')) else None
    if old:
        old.allocate_tensors()
        oi, oo = old.get_input_details()[0], old.get_output_details()[0]

    proc = psutil.Process()
    proc.cpu_percent(None)
    exp1, exp4, exp10, exp12 = [], [], [], []
    for clip_idx, (path, label, windows) in enumerate(clips):
        confs = []
        for w in windows:
            t0 = time.perf_counter()
            feat = F.log_mel(w)[None, :, :, None]
            t1 = time.perf_counter()
            interp.set_tensor(i_det['index'], feat)
            interp.invoke()
            probs = interp.get_tensor(o_det['index'])[0]
            t2 = time.perf_counter()
            pred = int(probs.argmax())
            conf = float(max(probs[1], probs[2]))
            confs.append(conf)
            row = {'y_true': T.LABELS[label], 'y_pred': T.LABELS[pred], 'clip': os.path.basename(path),
                   'probabilities': [round(float(p), 6) for p in probs]}
            if old:
                old.set_tensor(oi['index'], original_features(w))
                old.invoke()
                row['baseline_y_pred'] = T.LABELS[int(old.get_tensor(oo['index'])[0].argmax())]
            exp1.append(row)
            if len(exp10) < 400:
                exp10.append({'inference_ms': round((t2 - t0) * 1000, 3), 'feature_ms': round((t1 - t0) * 1000, 3),
                              'model_ms': round((t2 - t1) * 1000, 3), 'cpu_pct': round(proc.cpu_percent(None), 2),
                              'ram_mb': round(proc.memory_info().rss / 2 ** 20, 2)})
        is_distress = label in DISTRESS
        for risk in (0.0, 50.0, 100.0):
            thr = adaptive_threshold(risk)
            exp4.append({'actual_trigger': is_distress, 'predicted_trigger': two_of_three(confs, thr) is not None,
                         'rule_engine_trigger': any(c >= 0.65 for c in confs), 'risk_score': risk, 'threshold': thr,
                         'clip': os.path.basename(path), 'windows': len(confs)})
        if is_distress:
            hit = two_of_three(confs, adaptive_threshold(50.0))
            if hit is not None:
                # Audio time until the confirming window ends + compute for the windows analysed.
                audio_ms = (F.WINDOW_SAMPLES + hit * T.HOP_WINDOWS) / F.SAMPLE_RATE * 1000
                compute_ms = float(np.mean([r['inference_ms'] for r in exp10])) * (hit + 1)
                exp12.append({'detection_latency_ms': round(audio_ms + compute_ms, 3), 'clip': os.path.basename(path), 'label': T.LABELS[label],
                              'confidence': round(float(max(confs[max(0, hit - 2):hit + 1])), 6)})
        if clip_idx % 100 == 0:
            print(f'{clip_idx}/{len(clips)} clips', flush=True)

    host = {'machine': platform.processor() or platform.machine(), 'os': platform.platform(), 'cpu_count': os.cpu_count()}
    write('exp01', exp1, 'Held-out test windows (split grouped by source recording, seed 7) classified by the shipped TFLite model; '
          'baseline_y_pred = previously bundled model on librosa 22.05 kHz log-mel of the same window.')
    write('exp04', exp4, 'Per test clip, model window confidences through the device 2-of-3 rule with the adaptive threshold '
          'at risk 0/50/100; rule_engine_trigger = any single window >= fixed 0.65.')
    write('exp10', exp10, f'On-device pipeline timing (log-mel + TFLite) measured on this desktop CPU, NOT a phone: {host}.')
    write('exp12_detection', exp12, 'Detection latency: audio duration until the 2-of-3 confirmation plus measured compute. '
          'Combined with measured delivery latency by backend/scripts/run_experiments.py.')


def write(name, rows, method):
    with open(os.path.join(OUT, f'{name}.json'), 'w', encoding='utf-8') as fh:
        json.dump({'method': method, 'source': 'measured', 'rows': rows}, fh)
    print(name, len(rows), 'rows')


if __name__ == '__main__':
    main()
