"""Paper evaluation of the distress audio detector (reviewer items A1 quantisation, A3, A4, A5).

Everything runs on the held-out TEST split of ml/train_distress_model.py (grouped by
source recording, seed 7) unless --audio-dir points at your own field recordings.

    set EXTRA_DLL_DIR=C:\\Program Files\\RStudio\\resources\\app\\bin   (Windows TFLite DLL)
    python ml/paper_audio_eval.py all
    python ml/paper_audio_eval.py leakage | curves | snr | ablation | quant
    python ml/paper_audio_eval.py false-alarms                          # dataset proxy
    python ml/paper_audio_eval.py false-alarms --audio-dir field_audio  # real outdoor audio

field_audio/ layout: one sub-folder per environment (forest, trail, market, traffic, wind,
water, crowd, ...), each holding 16 kHz mono WAV files of any length:
    ffmpeg -i rec.m4a -ac 1 -ar 16000 -c:a pcm_s16le field_audio/market/rec01.wav

Outputs go to backend/experiment_results/paper/ (JSON + PNG). Nothing here is synthetic
except the explicit noise mixing of the SNR test.
"""
import argparse
import csv
import glob
import json
import os
import re
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import features as F  # noqa: E402
import train_distress_model as T  # noqa: E402

ROOT = T.ROOT
OUT = os.path.join(ROOT, 'backend', 'experiment_results', 'paper')
MODEL = os.path.join(ROOT, 'mobile', 'assets', 'models', 'distress_audio_model.tflite')
VARIANTS = os.path.join(ROOT, 'ml', '.cache', 'variants')
STEP = F.SAMPLE_RATE  # the phone classifies every 1 s (AudioMonitor.stepSamples)
COUNTDOWN_S = 15  # SosDecisionPipeline.countdown
COOLDOWN_S = 600  # SosDecisionPipeline.cooldown
THRESHOLDS = [0.35, 0.45, 0.55, 0.65, 0.75, 0.85]
SNRS = [None, 20, 10, 5, 0, -5]
# Categorical palette (dataviz reference, light mode), fixed order.
C = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300']
ESC_CLASSES = {0: 'dog', 1: 'rooster', 10: 'rain', 11: 'sea_waves', 12: 'crackling_fire', 14: 'chirping_birds',
               16: 'wind', 19: 'thunderstorm', 20: 'crying_baby', 21: 'sneezing', 24: 'coughing', 25: 'footsteps',
               38: 'clock_tick', 40: 'helicopter', 41: 'chainsaw'}


def adaptive_threshold(risk):
    return round(0.75 - 0.40 * max(0.0, min(100.0, risk)) / 100.0, 3)  # threshold_controller.py


def write(name, obj):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as fh:
        json.dump(obj, fh, indent=2)
    print('wrote', os.path.join(OUT, name))


def savefig(fig, name):
    os.makedirs(os.path.join(OUT, 'figures'), exist_ok=True)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'figures', name), dpi=200)
    print('wrote figure', name)


# --------------------------------------------------------------------------- models
class Tflite:
    """Batched TFLite runner; handles int8 input/output tensors too."""

    def __init__(self, path):
        import tensorflow as tf
        self.path = path
        self.interp = tf.lite.Interpreter(model_path=path, num_threads=4)
        self.i = self.interp.get_input_details()[0]
        self.o = self.interp.get_output_details()[0]
        self.batch = None

    def __call__(self, X, batch=64):
        out = []
        for s in range(0, len(X), batch):
            x = X[s:s + batch].astype(np.float32)
            if self.batch != len(x):
                self.interp.resize_tensor_input(self.i['index'], [len(x), F.N_MELS, F.N_FRAMES, 1])
                self.interp.allocate_tensors()
                self.batch = len(x)
            if self.i['dtype'] != np.float32:
                sc, zp = self.i['quantization']
                x = np.clip(np.round(x / sc + zp), -128, 127).astype(self.i['dtype'])
            self.interp.set_tensor(self.i['index'], x)
            self.interp.invoke()
            y = self.interp.get_tensor(self.o['index'])
            if self.o['dtype'] != np.float32:
                sc, zp = self.o['quantization']
                y = (y.astype(np.float32) - zp) * sc
            out.append(y)
        return np.concatenate(out)

    def latency_ms(self, x, n=200):
        self.interp.resize_tensor_input(self.i['index'], [1, F.N_MELS, F.N_FRAMES, 1])
        self.interp.allocate_tensors()
        self.batch = 1
        ts = []
        for k in range(n):
            t0 = time.perf_counter()
            self(x[k % len(x)][None], batch=1)
            ts.append((time.perf_counter() - t0) * 1000)
        return ts


def energy_score(windows):
    """Baseline 1: plain loudness detector = max short-frame energy (dB) of the window."""
    fr = F.N_FFT
    out = []
    for w in windows:
        n = len(w) // fr
        e = (w[:n * fr].reshape(n, fr) ** 2).mean(1)
        out.append(10 * np.log10(e.max() + 1e-10))
    return np.array(out)


def small_cnn(cache):
    """Baseline 2: small CNN (3 conv blocks) trained from scratch on exactly the same features."""
    import tensorflow as tf
    path = os.path.join(T.CACHE, 'small_cnn.tflite')
    if os.path.exists(path):
        return Tflite(path)
    tf.keras.utils.set_random_seed(T.SEED)
    Xtr, ytr, Xva, yva = cache['Xtr'], cache['ytr'], cache['Xva'], cache['yva']
    inp = tf.keras.Input((F.N_MELS, F.N_FRAMES, 1))
    norm = tf.keras.layers.Normalization(axis=None)
    norm.adapt(Xtr[::5])
    x = norm(inp)
    for f in (16, 32, 64):
        x = tf.keras.layers.Conv2D(f, 3, padding='same', activation='relu')(x)
        x = tf.keras.layers.BatchNormalization()(x)
        x = tf.keras.layers.MaxPooling2D(2)(x)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    out = tf.keras.layers.Dense(len(T.LABELS), activation='softmax')(x)
    m = tf.keras.Model(inp, out)
    m.compile(tf.keras.optimizers.Adam(1e-3), 'sparse_categorical_crossentropy', metrics=['accuracy'])
    counts = np.bincount(ytr, minlength=len(T.LABELS))
    m.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=20, batch_size=64, verbose=2,
          class_weight={i: float(len(ytr) / (len(T.LABELS) * c)) for i, c in enumerate(counts)},
          callbacks=[tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=4, restore_best_weights=True)])
    with open(path, 'wb') as fh:
        fh.write(tf.lite.TFLiteConverter.from_keras_model(m).convert())
    print('small CNN params', m.count_params())
    return Tflite(path)


# --------------------------------------------------------------------------- data
def load_audio(path):
    try:
        return T.load_mono_16k(path)
    except Exception:
        return None


def stream_windows(audio):
    """Windows exactly as the phone sees them: 33 536 samples, advancing 1 s."""
    if len(audio) < F.WINDOW_SAMPLES:
        audio = np.pad(audio, (0, F.WINDOW_SAMPLES - len(audio)))
    return [audio[s:s + F.WINDOW_SAMPLES] for s in range(0, len(audio) - F.WINDOW_SAMPLES + 1, STEP)]


def test_items():
    return T.split_files(np.random.default_rng(T.SEED))['test']


def test_windows(pool):
    """Labelled test windows as in training (loud windows of distress clips) + raw audio for baselines."""
    clips = pool.map(T.clip_windows, test_items(), chunksize=8)
    W, y, cid = [], [], []
    for k, (_, label, ws) in enumerate(clips):
        for w in ws:
            W.append(w); y.append(label); cid.append(k)
    return np.stack(W), np.array(y), np.array(cid), clips


def feats(windows, pool):
    return np.stack(pool.map(F.log_mel, list(windows), chunksize=32))[..., None]


def feature_cache():
    """Feature cache of the recipe that produced the shipped model (tag from its model card)."""
    card = json.load(open(MODEL.replace('.tflite', '.json'), encoding='utf-8'))
    t = card.get('training', {})
    tag = f"bg{t.get('background_windows_per_clip', 2)}_c{t.get('distress_oversampling_max_copies', 20)}{'_sa' if t.get('specaugment') else ''}"
    return np.load(os.path.join(T.CACHE, f'features_grouped_seed{T.SEED}_{tag}.npz'))


def distress_conf(probs):
    return probs[:, T.DISTRESS].max(1)


def roc_pr(score, positive):
    from sklearn.metrics import roc_curve, precision_recall_curve, roc_auc_score, average_precision_score
    fpr, tpr, _ = roc_curve(positive, score)
    prec, rec, _ = precision_recall_curve(positive, score)
    return {
        'roc_auc': round(float(roc_auc_score(positive, score)), 4),
        'average_precision': round(float(average_precision_score(positive, score)), 4),
        'recall_at_fpr_5pct': round(float(np.interp(0.05, fpr, tpr)), 4),
        'recall_at_fpr_1pct': round(float(np.interp(0.01, fpr, tpr)), 4),
        'fpr_at_recall_80pct': round(float(fpr[np.searchsorted(tpr, 0.80)]), 4),
    }, (fpr, tpr, prec, rec)


# --------------------------------------------------------------------------- experiments
def cmd_leakage(_args):
    splits = T.split_files(np.random.default_rng(T.SEED))
    src = {k: {T.source_id(f) for f, _ in v} for k, v in splits.items()}
    import hashlib
    hashes = {}
    dup = 0
    for f in glob.glob(os.path.join(T.DATASET, '*', '*.wav')):
        h = hashlib.md5(open(f, 'rb').read()).hexdigest()
        dup += h in hashes
        hashes[h] = f
    res = {
        'split': 'grouped by source recording',
        'files': {k: len(v) for k, v in splits.items()},
        'per_class': {k: {T.LABELS[i]: sum(1 for _, l in v if l == i) for i in range(len(T.LABELS))} for k, v in splits.items()},
        'shared_sources': {'train_test': len(src['train'] & src['test']), 'train_val': len(src['train'] & src['val']),
                           'val_test': len(src['val'] & src['test'])},
        'exact_duplicate_files': dup,
        'previous_per_file_split': 'leaked: 30 of 620 test files (ESC-50 background takes A/B/C.. of one Freesound '
                                   'recording) shared a source with training; fixed 2026-09-28 by grouping.',
        'limits': 'YouTube/AudioSet clips are one file per video id, so same-video leakage is excluded by name; '
                  'near-duplicate uploads under different ids cannot be ruled out from file names alone.',
    }
    write('leakage_audit.json', res)


def cmd_curves(args):
    import matplotlib.pyplot as plt
    with Pool(args.workers) as pool:
        W, y, _, _ = test_windows(pool)
        X = feats(W, pool)
    cache = feature_cache()
    positive = np.isin(y, T.DISTRESS)
    scores = {
        'MobileNetV2 (shipped)': distress_conf(Tflite(MODEL)(X)),
        'Small CNN (from scratch)': distress_conf(small_cnn(cache)(X)),
        'Energy threshold': energy_score(W),
    }
    res, curves = {}, {}
    for name, s in scores.items():
        res[name], curves[name] = roc_pr(s, positive)
    res['_note'] = ('Window level, distress (scream or glass) vs background. Distress windows are the loud windows of '
                    'each distress clip (weak labels), which favours the energy baseline.')
    res['_support'] = {'distress_windows': int(positive.sum()), 'background_windows': int((~positive).sum())}
    write('roc_pr.json', res)
    fig, ax = plt.subplots(1, 2, figsize=(9, 4))
    for k, (name, (fpr, tpr, prec, rec)) in enumerate(curves.items()):
        ax[0].plot(fpr, tpr, color=C[k], lw=2, label=f"{name} (AUC {res[name]['roc_auc']:.3f})")
        ax[1].plot(rec, prec, color=C[k], lw=2, label=f"{name} (AP {res[name]['average_precision']:.3f})")
    ax[0].plot([0, 1], [0, 1], color='#999', lw=1, ls=':')
    ax[0].set(xlabel='False positive rate', ylabel='True positive rate', title='ROC: distress vs background')
    ax[1].set(xlabel='Recall', ylabel='Precision', title='Precision-recall')
    for a in ax:
        a.grid(alpha=0.25); a.legend(fontsize=8, frameon=False)
    savefig(fig, 'roc_pr.png')


def cmd_snr(args):
    import matplotlib.pyplot as plt
    with Pool(args.workers) as pool:
        W, y, _, _ = test_windows(pool)
        positive = np.isin(y, T.DISTRESS)
        cache = feature_cache()
        models = {'MobileNetV2 (shipped)': Tflite(MODEL), 'Small CNN (from scratch)': small_cnn(cache)}
        rng = np.random.default_rng(T.SEED)
        bg, ds = W[~positive], W[positive]
        # Noise pool = background windows of the test split; each window is mixed with a DIFFERENT
        # noise window. Positives and negatives both get noise, so loudness alone cannot separate them.
        def mix(x, snr):
            if snr is None:
                return x
            idx = rng.integers(len(bg), size=len(x))
            noise = bg[idx]
            ps = (x ** 2).mean(1, keepdims=True) + 1e-12
            pn = (noise ** 2).mean(1, keepdims=True) + 1e-12
            return np.clip(x + noise * np.sqrt(ps / (pn * 10 ** (snr / 10))), -1, 1).astype(np.float32)
        rows = []
        for snr in SNRS:
            mixed, mixed_bg = mix(ds, snr), mix(bg, snr)
            mf, bf = feats(mixed, pool), feats(mixed_bg, pool)
            for name in list(models) + ['Energy threshold']:
                if name == 'Energy threshold':
                    s, sb = energy_score(mixed), energy_score(mixed_bg)
                else:
                    s, sb = distress_conf(models[name](mf)), distress_conf(models[name](bf))
                both = np.concatenate([s, sb])
                lab = np.concatenate([np.ones(len(s), bool), np.zeros(len(sb), bool)])
                m, _ = roc_pr(both, lab)
                row = {'snr_db': 'clean' if snr is None else snr, 'detector': name, **m}
                if name != 'Energy threshold':
                    for t in (0.55, 0.65):
                        row[f'recall_at_{t}'] = round(float((s >= t).mean()), 4)
                        row[f'background_fpr_at_{t}'] = round(float((sb >= t).mean()), 4)
                rows.append(row)
                print(row, flush=True)
    write('snr_robustness.json', {'method': 'Every test window (distress AND background) is mixed with a different random '
                                  'background test window at the given SNR relative to its own power, so loudness alone '
                                  'cannot separate the classes. The recordings already contain their own noise, so SNR is '
                                  'of the ADDED noise.', 'rows': rows})
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    xs = ['clean' if s is None else f'{s}' for s in SNRS]
    for k, name in enumerate(['MobileNetV2 (shipped)', 'Small CNN (from scratch)', 'Energy threshold']):
        ax.plot(xs, [r['roc_auc'] for r in rows if r['detector'] == name], marker='o', ms=6, lw=2, color=C[k], label=name)
    ax.set(xlabel='Added background noise, SNR (dB)', ylabel='ROC AUC', title='Robustness to background noise')
    ax.grid(alpha=0.25); ax.legend(fontsize=8, frameon=False)
    savefig(fig, 'snr_robustness.png')


def clip_streams(pool, model):
    """Per test clip: confidence of every 1-s-step window over the whole clip (not only loud windows)."""
    items = test_items()
    audios = pool.map(load_audio, [f for f, _ in items], chunksize=8)
    out = []
    for (path, label), a in zip(items, audios):
        if a is None:
            continue
        ws = stream_windows(a)
        out.append((os.path.basename(path), label, distress_conf(model(feats(ws, pool)))))
    return out


def two_of_three_fires(confs, thr):
    recent = []
    for c in confs:
        recent = (recent + [c >= thr])[-3:]
        if sum(recent) >= 2:
            return True
    return False


def cmd_ablation(args):
    with Pool(args.workers) as pool:
        streams = clip_streams(pool, Tflite(MODEL))
    rules = []
    for t in (0.35, 0.55, 0.65, 0.75):
        rules.append((f'single window >= {t}', lambda c, t=t: bool((c >= t).any())))
    for t in (0.35, 0.55, 0.65, 0.75):
        rules.append((f'2-of-3 fixed {t}', lambda c, t=t: two_of_three_fires(c, t)))
    for r in (0, 50, 100):
        rules.append((f'2-of-3 adaptive (risk {r} -> {adaptive_threshold(r)})', lambda c, r=r: two_of_three_fires(c, adaptive_threshold(r))))
    rows = []
    for name, rule in rules:
        tp = fp = fn = tn = 0
        per_class = {}
        for _, label, confs in streams:
            fire = rule(confs)
            pos = label in T.DISTRESS
            tp += fire and pos; fn += (not fire) and pos; fp += fire and not pos; tn += (not fire) and not pos
            pc = per_class.setdefault(T.LABELS[label], [0, 0])
            pc[0] += fire; pc[1] += 1
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        rows.append({'rule': name, 'recall': round(rec, 4), 'precision': round(prec, 4),
                     'f1': round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0.0,
                     'clip_false_alarm_rate': round(fp / (fp + tn), 4),
                     'fired_fraction_per_class': {k: round(v[0] / v[1], 4) for k, v in per_class.items()},
                     'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn})
        print(rows[-1], flush=True)
    write('decision_ablation.json', {
        'method': 'Each test clip streamed as on the phone (2.1 s window, 1 s step, whole clip); a clip is flagged when '
                  'the rule fires at least once. Background clips are 5-10 s, so clip_false_alarm_rate is per clip; '
                  'see false_alarms*.json for per-hour rates.',
        'note': 'At a fixed risk level the adaptive rule IS a fixed threshold (0.75 at risk 0, 0.55 at 50, 0.35 at 100). '
                'Its benefit can only appear when the risk score correlates with where emergencies happen, which needs '
                'field or incident data (see human_intervention.md, A5).',
        'clips': {T.LABELS[i]: sum(1 for _, l, _ in streams if l == i) for i in range(len(T.LABELS))},
        'rows': rows})


def stream_file_events(path, model, thresholds):
    """Streams a long 16 kHz mono WAV in 1 s steps; returns (seconds analysed, {thr: [event times]})."""
    import soundfile as sf
    info = sf.info(path)
    if info.samplerate != F.SAMPLE_RATE or info.channels != 1:
        raise SystemExit(f'{path}: convert first -> ffmpeg -i in -ac 1 -ar 16000 -c:a pcm_s16le out.wav')
    ring = np.zeros(F.WINDOW_SAMPLES, np.float32)
    filled, t, batch, times = 0, 0, [], []
    confs = []
    with sf.SoundFile(path) as fh:
        while True:
            block = fh.read(STEP, dtype='float32')
            if len(block) == 0:
                break
            ring = np.concatenate([ring[len(block):], block])
            filled = min(F.WINDOW_SAMPLES, filled + len(block))
            t += len(block) / F.SAMPLE_RATE
            if filled == F.WINDOW_SAMPLES and len(block) == STEP:
                batch.append(F.log_mel(ring)); times.append(t)
            if len(batch) == 256:
                confs.append(distress_conf(model(np.stack(batch)[..., None]))); batch = []
    if batch:
        confs.append(distress_conf(model(np.stack(batch)[..., None])))
    confs = np.concatenate(confs) if confs else np.zeros(0)
    events = {}
    for thr in thresholds:
        # A "prompt" = the 2-of-3 rule raising the cancel countdown; raises during a pending countdown merge into it.
        ev, recent, busy_until = [], [], -1.0
        for c, at in zip(confs, times):
            recent = (recent + [c >= thr])[-3:]
            if sum(recent) >= 2:
                recent = []
                if at >= busy_until:
                    ev.append(round(at, 1)); busy_until = at + COUNTDOWN_S
        events[thr] = ev
    return len(confs) * STEP / F.SAMPLE_RATE, events


def poisson_ci(k, hours):
    from scipy.stats import chi2
    lo = chi2.ppf(0.025, 2 * k) / 2 if k else 0.0
    hi = chi2.ppf(0.975, 2 * k + 2) / 2
    return round(lo / hours, 3), round(hi / hours, 3)


def cmd_false_alarms(args):
    model = Tflite(MODEL)
    thresholds = sorted({0.35, 0.55, 0.65, 0.75})
    if args.audio_dir:
        groups = {}
        for f in sorted(glob.glob(os.path.join(args.audio_dir, '*', '*.wav'))):
            groups.setdefault(os.path.basename(os.path.dirname(f)), []).append(f)
        source = f'field recordings in {args.audio_dir}'
        out_name = 'false_alarms_field.json'
    else:
        groups = {}
        for f, l in test_items():
            if l != 0:
                continue
            m = re.match(r'^[1-5]-\d+-[A-Z]-(\d+)\.wav$', os.path.basename(f))
            groups.setdefault('esc50_' + ESC_CLASSES.get(int(m.group(1)), m.group(1)) if m else 'audioset_youtube_misc', []).append(f)
        source = 'PROXY: background clips of the dataset test split (short clips, not continuous outdoor audio)'
        out_name = 'false_alarms_proxy.json'
        tmp = os.path.join(T.CACHE, 'fa_tmp')
        os.makedirs(tmp, exist_ok=True)
        import soundfile as sf
        for env, files in groups.items():  # resample to 16 kHz mono WAVs so both paths share the streaming code
            conv = []
            for f in files:
                a = load_audio(f)
                if a is None:
                    continue
                p = os.path.join(tmp, os.path.basename(f))
                sf.write(p, a, F.SAMPLE_RATE, subtype='PCM_16')
                conv.append(p)
            groups[env] = conv
    rows, event_rows = [], []
    for env, files in groups.items():
        secs, counts = 0.0, {t: 0 for t in thresholds}
        for f in files:
            s, ev = stream_file_events(f, model, thresholds)
            secs += s
            for t in thresholds:
                counts[t] += len(ev[t])
                event_rows += [{'environment': env, 'file': os.path.basename(f), 'threshold': t, 'time_s': x} for x in ev[t]]
        hours = max(secs / 3600, 1e-9)
        row = {'environment': env, 'files': len(files), 'hours_analysed': round(hours, 3)}
        for t in thresholds:
            row[f'prompts_per_hour_at_{t}'] = round(counts[t] / hours, 3)
            row[f'ci95_at_{t}'] = poisson_ci(counts[t], hours)
            row[f'count_at_{t}'] = counts[t]
        rows.append(row)
        print(row, flush=True)
    write(out_name, {
        'source': source,
        'method': 'Streamed exactly like AudioMonitor (2.1 s window, 1 s step) through the 2-of-3 rule. A false alarm = '
                  'one cancel-countdown prompt (raises during a pending 15 s countdown merge). If the user ignores a '
                  'prompt the app dispatches and then cools down 10 min, so dispatched false SOS/h <= min(prompts/h, 6). '
                  'Thresholds: 0.75 = risk 0, 0.55 = risk 50, 0.35 = risk 100, 0.65 = no risk information. '
                  '95% CI is exact Poisson. Listen to every event in the CSV: a real scream in a market is not a false alarm.',
        'rows': rows})
    with open(os.path.join(OUT, out_name.replace('.json', '_events.csv')), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['environment', 'file', 'threshold', 'time_s'])
        w.writeheader(); w.writerows(event_rows)


def cmd_quant(args):
    import tensorflow as tf
    keras_path = os.path.join(T.CACHE, 'distress_model.keras')
    if not os.path.exists(keras_path):
        raise SystemExit('run ml/train_distress_model.py first (it saves ml/.cache/distress_model.keras)')
    model = tf.keras.models.load_model(keras_path)
    cache = feature_cache()
    Xte, yte, Xtr = cache['Xte'], cache['yte'], cache['Xtr']
    os.makedirs(VARIANTS, exist_ok=True)
    rng = np.random.default_rng(T.SEED)
    rep = Xtr[rng.choice(len(Xtr), 300, replace=False)].astype(np.float32)

    def conv(kind):
        c = tf.lite.TFLiteConverter.from_keras_model(model)
        if kind == 'float16':
            c.optimizations = [tf.lite.Optimize.DEFAULT]; c.target_spec.supported_types = [tf.float16]
        elif kind == 'int8_dynamic':
            c.optimizations = [tf.lite.Optimize.DEFAULT]
        elif kind == 'int8_full':
            c.optimizations = [tf.lite.Optimize.DEFAULT]
            c.representative_dataset = lambda: ([rep[i:i + 1]] for i in range(len(rep)))
            c.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
            # Keep float32 input/output so the app's preprocessing and TfliteService stay unchanged.
        return c.convert()

    rows = []
    for kind in ('float32', 'float16', 'int8_dynamic', 'int8_full'):
        path = os.path.join(VARIANTS, f'distress_audio_model_{kind}.tflite')
        with open(path, 'wb') as fh:
            fh.write(conv(kind))
        m = Tflite(path)
        probs = m(Xte)
        pos = np.isin(yte, T.DISTRESS)
        met = T.metrics(yte, probs.argmax(1))
        auc, _ = roc_pr(distress_conf(probs), pos)
        lat = m.latency_ms(Xte[:50])
        rows.append({'variant': kind, 'size_kb': round(os.path.getsize(path) / 1024, 1),
                     'window_accuracy': met['accuracy'],
                     'macro_f1': round(float(np.mean([v['f1'] for v in met['per_class'].values()])), 4),
                     'distress_roc_auc': auc['roc_auc'],
                     'desktop_model_ms_mean': round(float(np.mean(lat)), 3), 'desktop_model_ms_p95': round(float(np.percentile(lat, 95)), 3)})
        print(rows[-1], flush=True)
    write('quantization.json', {'method': 'Post-training quantisation of the shipped model; accuracy on the grouped test '
                                'windows; latency = TFLite invoke only, batch 1, 4 threads, on the DESKTOP (phone numbers '
                                'come from the in-app Edge benchmark). Variants in ml/.cache/variants/ for adb push.',
                                'rows': rows})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', choices=['all', 'leakage', 'curves', 'snr', 'ablation', 'false-alarms', 'quant'])
    ap.add_argument('--audio-dir')
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    args = ap.parse_args()
    if os.environ.get('EXTRA_DLL_DIR'):
        os.add_dll_directory(os.environ['EXTRA_DLL_DIR'])
    cmds = {'leakage': cmd_leakage, 'curves': cmd_curves, 'snr': cmd_snr, 'ablation': cmd_ablation,
            'false-alarms': cmd_false_alarms, 'quant': cmd_quant}
    for name in (cmds if args.command == 'all' else [args.command]):
        print('==', name, flush=True)
        cmds[name](args)


if __name__ == '__main__':
    main()
