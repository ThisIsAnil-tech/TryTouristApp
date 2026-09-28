"""Train the on-device distress audio classifier from dataset/ and export TFLite.

Usage (from repo root):
    python ml/train_distress_model.py [--epochs 30]

Outputs:
    mobile/assets/models/distress_audio_model.tflite
    mobile/assets/models/distress_audio_model.json   (labels, preprocessing, metrics)
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone
from multiprocessing import Pool

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(__file__))
import features as F  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(ROOT, 'dataset')
CACHE = os.path.join(ROOT, 'ml', '.cache')
OUT_DIR = os.path.join(ROOT, 'mobile', 'assets', 'models')
LABELS = ['background', 'glass_break', 'screaming']
DISTRESS = [1, 2]
SEED = 7
HOP_WINDOWS = F.WINDOW_SAMPLES // 2


def load_mono_16k(path: str) -> np.ndarray:
    audio, sr = sf.read(path, dtype='float32', always_2d=True)
    audio = audio.mean(axis=1)
    if sr != F.SAMPLE_RATE:
        g = np.gcd(sr, F.SAMPLE_RATE)
        audio = resample_poly(audio, F.SAMPLE_RATE // g, sr // g).astype(np.float32)
    return audio


def windows(audio: np.ndarray) -> list[np.ndarray]:
    if len(audio) < F.WINDOW_SAMPLES:
        audio = np.pad(audio, (0, F.WINDOW_SAMPLES - len(audio)))
    starts = range(0, len(audio) - F.WINDOW_SAMPLES + 1, HOP_WINDOWS)
    return [audio[s:s + F.WINDOW_SAMPLES] for s in starts]


def source_id(path: str) -> str:
    """Recording a clip was cut from. ESC-50 names are {fold}-{freesound id}-{take}-{class}.wav and the
    A/B/C... takes are fragments of one recording; YouTube/AudioSet names are {video id}_out.wav."""
    name = os.path.basename(path)
    m = re.match(r'^([1-5]-\d+)-[A-Z]-\d+\.wav$', name)
    return 'esc:' + m.group(1) if m else 'yt:' + re.sub(r'_out\.wav$', '', name)


def split_files(rng):
    """Stratified 70/15/15 split grouped by source recording, so no recording contributes to two splits."""
    splits = {'train': [], 'val': [], 'test': []}
    for label_idx, label in enumerate(LABELS):
        by_source = {}
        for f in sorted(glob.glob(os.path.join(DATASET, label, '*.wav'))):
            by_source.setdefault(source_id(f), []).append(f)
        groups = sorted(by_source)
        rng.shuffle(groups)
        n = sum(len(v) for v in by_source.values())
        n_test = max(int(round(n * 0.15)), 4)
        n_val = max(int(round(n * 0.15)), 4)
        taken = {'test': 0, 'val': 0}
        for g in groups:
            files = by_source[g]
            name = 'test' if taken['test'] < n_test else 'val' if taken['val'] < n_val else 'train'
            if name in taken:
                taken[name] += len(files)
            splits[name] += [(f, label_idx) for f in files]
    return splits


def clip_windows(item):
    """Returns the windows used for one clip. Weak labels: keep loud windows of distress clips."""
    path, label = item
    try:
        audio = load_mono_16k(path)
    except Exception:
        return path, label, []
    ws = windows(audio)
    if label in DISTRESS and len(ws) > 1:
        rms = np.array([np.sqrt(np.mean(w ** 2)) for w in ws])
        ws = [w for w, r in zip(ws, rms) if r >= 0.5 * rms.max()]
    return path, label, ws


def augment(w, rng, noise_pool):
    y = w * (10 ** (rng.uniform(-12, 6) / 20))
    if noise_pool is not None and rng.random() < 0.6:
        n = noise_pool[rng.integers(len(noise_pool))]
        snr_db = rng.uniform(0, 20)
        ps = np.mean(y ** 2) + 1e-12
        pn = np.mean(n ** 2) + 1e-12
        y = y + n * np.sqrt(ps / (pn * 10 ** (snr_db / 10)))
    shift = rng.integers(-F.HOP * 8, F.HOP * 8)
    y = np.roll(y, shift)
    return np.clip(y, -1, 1).astype(np.float32)


def spec_augment(m, rng):
    """SpecAugment-style masking on a log-mel patch: one frequency band and one time span set to the floor."""
    m = m.copy()
    f0, fw = rng.integers(0, F.N_MELS - 8), rng.integers(0, 9)
    t0, tw = rng.integers(0, F.N_FRAMES - 16), rng.integers(0, 17)
    m[f0:f0 + fw, :] = m.min()
    m[:, t0:t0 + tw] = m.min()
    return m


def build_set(clips, rng, train: bool, noise_pool=None, bg_windows=2, max_copies=20, specaug=False):
    X, y, clip_ids = [], [], []
    counts = {i: sum(len(ws) for _, l, ws in clips if l == i) for i in range(len(LABELS))}
    target = max(counts.values())
    for cid, (_, label, ws) in enumerate(clips):
        if not ws:
            continue
        if train and label == 0:
            chosen = [ws[i] for i in rng.choice(len(ws), size=min(bg_windows, len(ws)), replace=False)]
        else:
            chosen = ws
        for w in chosen:
            X.append(F.log_mel(w)); y.append(label); clip_ids.append(cid)
        if train and label in DISTRESS:
            # Oversample rare distress classes with augmented copies towards the background count.
            copies = int(min(max_copies, max(1, (min(target, counts[0] * 2 // 3) // max(counts[label], 1)))))
            for _ in range(copies):
                for w in ws:
                    m = F.log_mel(augment(w, rng, noise_pool))
                    X.append(spec_augment(m, rng) if specaug else m); y.append(label); clip_ids.append(cid)
    return np.stack(X)[..., None], np.array(y), np.array(clip_ids)


def build_model(norm_data, lr=5e-4):
    import tensorflow as tf
    inp = tf.keras.Input((F.N_MELS, F.N_FRAMES, 1), name='log_mel')
    norm = tf.keras.layers.Normalization(axis=None, name='norm')
    norm.adapt(norm_data)
    x = norm(inp)
    x = tf.keras.layers.Concatenate(name='to_rgb')([x, x, x])  # ImageNet backbone expects 3 channels
    # Transfer learning: from-scratch training on ~4k clips left BatchNorm statistics unusable at
    # inference (validation collapsed to 'background'), so start from ImageNet weights and keep
    # BatchNorm in inference mode while fine-tuning the convolutions.
    backbone = tf.keras.applications.MobileNetV2(
        input_shape=(F.N_MELS, F.N_FRAMES, 3), alpha=0.35, include_top=False, weights='imagenet', pooling='avg')
    x = backbone(x, training=False)
    x = tf.keras.layers.Dropout(0.3)(x)
    out = tf.keras.layers.Dense(len(LABELS), activation='softmax', name='probs')(x)
    model = tf.keras.Model(inp, out)
    model.compile(optimizer=tf.keras.optimizers.Adam(lr), loss='sparse_categorical_crossentropy', metrics=['accuracy'])
    return model


def metrics(y_true, y_pred):
    k = len(LABELS)
    cm = np.zeros((k, k), int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    per = {}
    for i, name in enumerate(LABELS):
        tp = cm[i, i]; fp = cm[:, i].sum() - tp; fn = cm[i, :].sum() - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per[name] = {'precision': round(float(prec), 4), 'recall': round(float(rec), 4), 'f1': round(float(f1), 4), 'support': int(cm[i].sum())}
    return {'accuracy': round(float(np.trace(cm) / cm.sum()), 4), 'confusion_matrix': cm.tolist(), 'per_class': per}


def threshold_table(probs, y):
    conf = probs[:, DISTRESS].max(axis=1)
    is_distress = np.isin(y, DISTRESS)
    rows = []
    for t in [0.35, 0.45, 0.55, 0.65, 0.75, 0.85]:
        fire = conf >= t
        rows.append({
            'threshold': t,
            'distress_recall': round(float(fire[is_distress].mean()), 4),
            'background_false_positive_rate': round(float(fire[~is_distress].mean()), 4),
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--epochs', type=int, default=30)
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    # Defaults reproduce the 2026-09-28 per-file-split recipe; see human_intervention.md for the chosen config.
    ap.add_argument('--bg-windows', type=int, default=2, help='background windows kept per training clip')
    ap.add_argument('--max-copies', type=int, default=20, help='max augmented copies per distress window')
    ap.add_argument('--specaug', action='store_true', help='SpecAugment masks on augmented copies')
    ap.add_argument('--lr', type=float, default=5e-4)
    ap.add_argument('--out-dir', default=OUT_DIR, help='where the .tflite and model card go (default: the app assets)')
    args = ap.parse_args()
    tag = f'bg{args.bg_windows}_c{args.max_copies}{"_sa" if args.specaug else ""}'
    cache = os.path.join(CACHE, f'features_grouped_seed{SEED}_{tag}.npz')
    if os.environ.get('EXTRA_DLL_DIR'):  # Windows: TFLite needs vcruntime140_threads.dll (newest VC++ redist)
        os.add_dll_directory(os.environ['EXTRA_DLL_DIR'])

    rng = np.random.default_rng(SEED)
    splits = split_files(rng)
    os.makedirs(CACHE, exist_ok=True)
    clips = {}
    cached = os.path.exists(cache)
    with Pool(args.workers) as pool:
        for name, items in splits.items():
            if cached:
                clips[name] = [(f, l, [None]) for f, l in items]  # windows come from the feature cache
                continue
            clips[name] = pool.map(clip_windows, items, chunksize=16)
            print(name, {LABELS[i]: sum(1 for _, l, ws in clips[name] if l == i and ws) for i in range(3)}, flush=True)

    if os.path.exists(cache):
        z = np.load(cache)
        Xtr, ytr, Xva, yva, Xte, yte, cte = (z[k] for k in ('Xtr', 'ytr', 'Xva', 'yva', 'Xte', 'yte', 'cte'))
    else:
        noise_pool = [ws[0] for _, l, ws in clips['train'] if l == 0 and ws][:600]
        Xtr, ytr, _ = build_set(clips['train'], rng, True, noise_pool, args.bg_windows, args.max_copies, args.specaug)
        Xva, yva, _ = build_set(clips['val'], rng, False)
        Xte, yte, cte = build_set(clips['test'], rng, False)
        np.savez(cache, Xtr=Xtr, ytr=ytr, Xva=Xva, yva=yva, Xte=Xte, yte=yte, cte=cte)
    print('windows train/val/test', len(ytr), len(yva), len(yte), 'train class counts', np.bincount(ytr).tolist(), flush=True)

    import tensorflow as tf
    tf.keras.utils.set_random_seed(SEED)
    model = build_model(Xtr[rng.choice(len(Xtr), size=min(3000, len(Xtr)), replace=False)], args.lr)
    counts = np.bincount(ytr, minlength=len(LABELS))
    class_weight = {i: float(len(ytr) / (len(LABELS) * c)) for i, c in enumerate(counts)}
    model.fit(
        Xtr, ytr, validation_data=(Xva, yva), epochs=args.epochs, batch_size=64, class_weight=class_weight, verbose=2,
        callbacks=[
            tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=6, restore_best_weights=True),
            tf.keras.callbacks.ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=3),
        ],
    )

    val_probs = model.predict(Xva, verbose=0)
    val_metrics = metrics(yva, val_probs.argmax(1))
    val_loss = float(tf.keras.losses.sparse_categorical_crossentropy(yva, val_probs).numpy().mean())
    print('VALIDATION (model selection)', json.dumps({'loss': val_loss, **val_metrics}), flush=True)
    probs = model.predict(Xte, verbose=0)
    window_metrics = metrics(yte, probs.argmax(1))
    clip_true, clip_pred = [], []
    for cid in np.unique(cte):
        mask = cte == cid
        p = probs[mask]
        # Clip-level: distress if any window is distress-classified, else background.
        preds = p.argmax(1)
        distress_windows = preds[np.isin(preds, DISTRESS)]
        clip_pred.append(int(np.bincount(distress_windows).argmax()) if len(distress_windows) else 0)
        clip_true.append(int(yte[mask][0]))
    clip_metrics = metrics(np.array(clip_true), np.array(clip_pred))
    print('test windows', json.dumps(window_metrics), '\ntest clips', json.dumps(clip_metrics), flush=True)

    os.makedirs(args.out_dir, exist_ok=True)
    # Keras copy for quantised variants (ml/paper_audio_eval.py quant); never inside the app assets.
    model.save(os.path.join(CACHE if args.out_dir == OUT_DIR else args.out_dir, 'distress_model.keras'))  # for quantised variants (ml/paper_audio_eval.py quant)
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    tflite_bytes = converter.convert()
    tflite_path = os.path.join(args.out_dir, 'distress_audio_model.tflite')
    with open(tflite_path, 'wb') as fh:
        fh.write(tflite_bytes)

    interp = tf.lite.Interpreter(model_content=tflite_bytes)
    interp.allocate_tensors()
    i_det, o_det = interp.get_input_details()[0], interp.get_output_details()[0]
    max_diff = 0.0
    for k in range(min(50, len(Xte))):
        interp.set_tensor(i_det['index'], Xte[k:k + 1].astype(np.float32))
        interp.invoke()
        max_diff = max(max_diff, float(np.abs(interp.get_tensor(o_det['index'])[0] - probs[k]).max()))
    print('tflite vs keras max abs diff', max_diff, flush=True)

    card = {
        'model': 'MobileNetV2 (alpha 0.35, ImageNet-initialised) log-mel audio classifier',
        'trained_at': datetime.now(timezone.utc).isoformat(),
        'labels': LABELS,
        'distress_labels': [LABELS[i] for i in DISTRESS],
        'input_shape': [1, F.N_MELS, F.N_FRAMES, 1],
        'output_shape': [1, len(LABELS)],
        'preprocessing': {
            'sample_rate': F.SAMPLE_RATE, 'n_fft': F.N_FFT, 'hop': F.HOP, 'n_mels': F.N_MELS, 'n_frames': F.N_FRAMES,
            'fmin': F.FMIN, 'fmax': F.FMAX, 'window': 'periodic hann', 'mel_scale': 'htk', 'filter_norm': 'none',
            'log': '10*log10(max(mel_power, 1e-10))', 'window_samples': F.WINDOW_SAMPLES,
            'normalization': 'inside model (Normalization layer)',
        },
        'dataset': {
            'source': 'dataset/ (background, glass_break, screaming)',
            'split': 'stratified 70/15/15 grouped by source recording (ESC-50 takes and YouTube ids never cross splits), seed %d' % SEED,
            'train_windows': int(len(ytr)), 'val_windows': int(len(yva)), 'test_windows': int(len(yte)),
            'test_clips': {LABELS[i]: int(sum(1 for t in clip_true if t == i)) for i in range(len(LABELS))},
        },
        'training': {'optimizer': 'Adam', 'lr': args.lr, 'batch_size': 64, 'max_epochs': args.epochs,
                     'early_stopping': 'val_loss, patience 6, best weights restored', 'lr_schedule': 'ReduceLROnPlateau x0.5, patience 3',
                     'class_weight': 'inverse frequency', 'background_windows_per_clip': args.bg_windows,
                     'distress_oversampling_max_copies': args.max_copies, 'specaugment': args.specaug,
                     'augmentation': 'gain -12..+6 dB; 60% mixed with a train background window at 0-20 dB SNR; time shift +-8 hops',
                     'weak_labels': 'distress clips keep windows with RMS >= 0.5 x the clip max'},
        'validation_metrics': {'loss': round(val_loss, 4), **val_metrics},
        'test_window_metrics': window_metrics,
        'test_clip_metrics': clip_metrics,
        'distress_threshold_table': threshold_table(probs, yte),
        'tflite_vs_keras_max_abs_diff': max_diff,
    }
    with open(os.path.join(args.out_dir, 'distress_audio_model.json'), 'w') as fh:
        json.dump(card, fh, indent=2)
    print('wrote', tflite_path, flush=True)


if __name__ == '__main__':
    main()
