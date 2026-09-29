# Human intervention guide: Edge Guard paper experiments

This document answers the reviewer's two lists. For every item it says:

- **what is already done** (code written, run, results in the repo), and
- **what only you can do**, with a step-by-step protocol and the exact commands.

The code is the source of truth. The paper should match it: MongoDB + FastAPI, risk score 0–100, news weight 0.35.

Legend: ✅ done by Claude · 🧑 needs you (phones, SIM, people, decisions) · ⚠️ result the paper must report honestly.

---

## 0. Status at a glance

| # | Item | Status | Your effort |
|---|------|--------|-------------|
| A1 | Real-phone edge benchmark | ✅ in-app benchmark + quantised models built · 🧑 run on 2 phones | ½ day |
| A2 | Battery test | ✅ in-app battery logger (slope, charging check) · 🧑 3 phones × 3 modes × 3–6 h | 3–5 days (runs overnight) |
| A3 | False alarms / hour, real outdoor audio | ✅ evaluator + dataset proxy result · 🧑 record 14–21 h of audio | 3–4 days |
| A4 | Audio evaluation fixes | ✅ leakage fixed, ROC/PR, SNR, 2 baselines · 🧑 decide on glass-break | 1 decision |
| A5 | Decision-engine ablation | ✅ thresholds / 2-of-3 / adaptive; GPS ablation · 🧑 fused (needs paired field data) | part of A6/B4 |
| A6 | Real GPS test | ✅ fair baseline + real-track replay tool · 🧑 record 10+ walks | 2–3 days |
| A7 | Real mesh test | ✅ hop timing, ping RTT, A*/random/flood switch, forward counting · 🧑 4–6 phones | 1–2 days |
| A8 | Real SMS test | ✅ timed SMS with carrier delivery report, size sweep · 🧑 SIM + gateway number | ½ day |
| A9 | Tier fallback timing | ✅ per-stage timeline in the dispatcher · 🧑 network scenarios | ½ day |
| A10 | On-phone end-to-end | ✅ test-SOS per tier + join script · 🧑 run per tier | ½ day |
| B1 | Risk score validation | ✅ severe-weather replay, weight sensitivity, incident import · 🧑 expert ratings or incident CSV | 1–2 days |
| B2 | Mass-incident burst | ✅ **done; found and fixed 2 bugs** | none |
| B3 | Privacy check (raw audio never leaves) | 🧑 PCAPdroid capture | 1 h |
| B4 | Field trial | 🧑 ethics approval, volunteers | weeks (approval) |
| C | SUS survey, multi-worker scaling | 🧑 optional | 1–2 days |

---

## 1. What I changed in the code, and why

| Change | Files | Why |
|---|---|---|
| **Train/val/test split grouped by source recording** | `ml/train_distress_model.py` | ⚠️ The old per-file split leaked: 30 of the 620 test clips were ESC-50 "takes" (`-A`, `-B`, …) of the same Freesound recordings used in training. The grouped split has 0 shared sources (`backend/experiment_results/paper/leakage_audit.json`). |
| Training recipe flags + validation-based selection; **the shipped model has been replaced** | `ml/train_distress_model.py`, `mobile/assets/models/distress_audio_model.{tflite,json}` | On the clean split the old recipe overfits after epoch 1 (test acc 0.78). The new recipe reaches 0.868. The old model is kept in `ml/.cache/model_perfile_split_2026-09-28.*`. See §R1. |
| Paper audio evaluation | `ml/paper_audio_eval.py` (new) | ROC/PR, SNR robustness, energy + small-CNN baselines, decision ablation, false alarms per hour, quantisation. |
| **SOS rate limit per tourist, not per IP** | `backend/app/core/rate_limit.py`, `api/routers/sos.py` | ⚠️ **Bug.** With the per-IP limit (10/min), only 10 of 60 tourists behind one carrier-NAT address got an emergency; the other 50 got HTTP 429. Indian mobile carriers use CGNAT, so this would happen in a real mass incident. |
| **Ledger append: serialised + backoff retry** | `backend/app/blockchain/ledger.py` | ⚠️ **Bug.** Under 60 simultaneous SOS requests the ledger ran out of retries (8) and those SOS requests failed with HTTP 500. Now 100/100 succeed and the chain verifies. |
| `SOS_LEDGER_MODE=inline\|deferred` | `backend/app/core/config.py`, `services/sos_service.py`, `.env.example` | `deferred` writes the audit block right after the response, so it is off the alert latency path. The patent function (responder access tied to the ledger) is unchanged. |
| History component ignores cancelled/rejected SOS; imported incidents count | `backend/app/services/risk_service.py`, `core/database.py`, `scripts/seed_incident_history.py` (new) | Experiment runs and false alarms were inflating history. B1 needs public incident data seeded. |
| Burst test | `backend/scripts/burst_sos.py` (new) + 3 tests in `backend/tests/test_patent_flows.py` | B2 |
| Risk validation | `backend/scripts/risk_validation.py` (new) | B1 |
| Phone ↔ server join | `backend/scripts/join_field_log.py` (new) | A7–A10 end-to-end numbers |
| Fair GPS baseline + no-risk ablation | `mobile/tool/experiment_simulations.dart` | ⚠️ The old baseline needed two consecutive received fixes 5 min apart, which the 5 m distance filter never produces under 5 m GPS noise, so its 0 recall was an artifact. |
| Real-track GPS replay | `mobile/tool/gps_track_eval.dart` (new) | A6 |
| **Field experiment tools screen** (Home → "Field experiment tools") | `mobile/lib/features/field_tools/*` (new), `communication_controller.dart`, `mesh_service.dart`, `monitoring_controller.dart`, `telephony_channel.dart`, `MainActivity.kt`, `app.dart`, `home_page.dart` | A1, A2, A7–A10 on real phones. Everything goes to an offline field log that you upload or export. |

Tests: backend 13/13 pass (in Docker against a throwaway Mongo); Flutter 15/15 pass; `flutter analyze` finds no new issues.

---

## R. Results already produced (paste-ready)

All files are under `backend/experiment_results/paper/`.

### R1. Audio model on the leak-free split (A4)

The shipped model (`mobile/assets/models/distress_audio_model.tflite`) was retrained on the grouped split. It was chosen on **validation** loss only; the test set was not used to choose it.

| Recipe | Best val loss | Val acc | Test window acc | Test clip acc |
|---|---|---|---|---|
| Old recipe (2 background windows/clip, up to 20 augmented copies, lr 5e-4), grouped split | 0.600 (epoch 1, then overfits) | 0.81 | 0.782 | 0.663 |
| **Shipped:** 6 background windows/clip, <= 4 copies, SpecAugment, lr 2e-4 | **0.395** | **0.884** | **0.868** | **0.857** |
| (for reference) old paper number, leaky per-file split | - | - | 0.879 | 0.821 |

The command to reproduce the shipped model:

```
python ml/train_distress_model.py --bg-windows 6 --max-copies 4 --specaug --lr 2e-4
```

Per class on the test set:

| Class | Window P / R / F1 | Clip P / R / F1 |
|---|---|---|
| background | 0.882 / 0.965 / 0.922 | 0.936 / 0.876 / 0.905 |
| screaming | 0.764 / 0.444 / 0.561 | 0.671 / 0.775 / 0.719 |
| glass_break | 0.607 / 1.000 / 0.756 (n = 17 windows) | 0.353 / 1.000 / 0.522 (**n = 6 clips**) |

**ROC / PR: distress (scream or glass) vs background, 806 vs 3,406 test windows** (`roc_pr.json`, `figures/roc_pr.png`):

| Detector | ROC AUC | Average precision | Recall @ 5 % FPR | Recall @ 1 % FPR | FPR @ 80 % recall |
|---|---|---|---|---|---|
| **MobileNetV2 a0.35 (shipped)** | **0.856** | **0.669** | **0.498** | **0.261** | 0.272 |
| Small CNN from scratch (3 conv blocks, same features) | 0.842 | 0.611 | 0.437 | 0.197 | 0.258 |
| Energy threshold (max frame energy) | 0.674 | 0.350 | 0.163 | 0.086 | 0.580 |

**Noise robustness** (`snr_robustness.json`, `figures/snr_robustness.png`). Every test window, distress and background alike, is mixed with a different background window at the given SNR:

| Added noise SNR | clean | 20 dB | 10 dB | 5 dB | 0 dB | -5 dB |
|---|---|---|---|---|---|---|
| MobileNetV2 AUC | 0.856 | 0.850 | 0.830 | 0.805 | 0.773 | 0.723 |
| Small CNN AUC | 0.842 | 0.835 | 0.812 | 0.789 | 0.758 | 0.722 |
| Energy AUC | 0.674 | 0.674 | 0.675 | 0.675 | 0.679 | 0.679 |
| MobileNetV2 window recall @ 0.65 (background FPR) | 0.373 (1.9 %) | 0.294 (1.3 %) | 0.241 (1.6 %) | 0.206 (1.8 %) | 0.164 (1.4 %) | 0.139 (2.4 %) |

⚠️ How to report this honestly:

- The learned model clearly beats a loudness detector (AUC +0.18). It only modestly beats a 20x smaller CNN (+0.014 AUC, +0.06 AP). Say that transfer learning helps a little and that the small CNN is a credible cheaper alternative.
- **Window-level scream recall is low (0.44 at argmax)**, because the distress windows are weakly labelled: a "loud" window of a scream clip may contain no scream. Use clip-level and per-hour metrics (R2, R3) as the headline.
- Performance degrades gracefully with noise, down to AUC 0.72 at -5 dB.
- A first version of this test added noise only to the distress windows. That made the energy baseline look better as noise increased (pure loudness). It is fixed; don't use that figure.

### R2. Decision engine ablation (A5, audio part)

Each of the 620 test clips is streamed exactly as on the phone (2.1 s window, 1 s step) and flagged if the rule fires at least once (`decision_ablation.json`):

| Rule | Recall (135 distress clips) | Precision | F1 | False-alarm rate (485 background clips) |
|---|---|---|---|---|
| single window >= 0.35 | 0.830 | 0.552 | 0.663 | 18.8 % |
| single window >= 0.55 | 0.741 | 0.641 | 0.687 | 11.6 % |
| **single window >= 0.65** (old "fixed 0.65 rule") | 0.704 | 0.720 | **0.712** | 7.6 % |
| single window >= 0.75 | 0.652 | 0.752 | 0.698 | 6.0 % |
| 2-of-3, fixed 0.35 | 0.667 | 0.750 | 0.706 | 6.2 % |
| 2-of-3, fixed 0.55 | 0.570 | 0.802 | 0.667 | 3.9 % |
| 2-of-3, fixed 0.65 | 0.504 | 0.819 | 0.624 | 3.1 % |
| 2-of-3, fixed 0.75 | 0.452 | 0.836 | 0.587 | 2.5 % |
| 2-of-3 adaptive, risk 0 -> 0.75 | 0.452 | 0.836 | 0.587 | 2.5 % |
| 2-of-3 adaptive, risk 50 -> 0.55 | 0.570 | 0.802 | 0.667 | 3.9 % |
| 2-of-3 adaptive, risk 100 -> 0.35 | 0.667 | 0.750 | 0.706 | 6.2 % |

⚠️ How to report this honestly:

- **2-of-3 confirmation** cuts clip false alarms by about 2-3x at every threshold (for example 7.6 % -> 3.1 % at 0.65) but costs recall (0.70 -> 0.50). On F1 it does not beat the single-window rule. Its value is fewer false alarms, which matters most per hour (R3).
- **Adaptive threshold:** at any fixed risk level it *is* a fixed threshold, so on a dataset without risk information it cannot win. Present it as a way to move along this trade-off curve by zone risk. Show its benefit only with data where incidents concentrate in high-risk zones (field or incident data), or state it as a design rationale.
- Glass-break fires on 6/6 clips under every rule. With n = 6 this means nothing; see A4.

### R3. False alarms per hour: dataset proxy (A3)

Background clips of the test split streamed like the phone, with 2-of-3 and the 15 s countdown merging raises (`false_alarms_proxy.json`, events in `false_alarms_proxy_events.csv`). This is **only 57 minutes of short web clips**; it is not the real outdoor measurement (A3).

| Source | Audio | Prompts/h @ 0.75 (risk 0) | @ 0.65 (no risk info) | @ 0.55 (risk 50) | @ 0.35 (risk 100) |
|---|---|---|---|---|---|
| AudioSet/YouTube background, 399 clips | 52.2 min | 11.5 (95 % CI 5.5-21.1) | 16.1 (8.8-27.0) | 17.2 (9.6-28.4) | 39.1 (27.1-54.6) |
| ESC-50 background, 86 clips | 4.4 min | 0 (0-50) | 13.7 (0.3-76) | 13.7 (0.3-76) | 13.7 (0.3-76) |

⚠️ **This is the most important result for the paper, and it is not good.**

- On mixed web background audio the detector would raise a cancel prompt about **11-17 times per hour** at normal thresholds, and about 39 per hour in the highest-risk zones.
- The 10-minute cooldown caps *dispatched* false SOS at 6 per hour if the user ignores prompts, but prompts are what users see.
- AudioSet "non-scream" audio contains shouting, cheering and children, so it is harder than a quiet trail. Real outdoor audio (A3) may be better or worse; measure it before claiming anything.
- If A3 confirms rates like these, options before submission:
  - raise the threshold or require 3 of 3 windows (re-run the ablation);
  - add the A3 recordings from *other* days and places as hard negatives in training, and evaluate on held-out days;
  - report the result as a limitation.

  Do not tune on the same recordings you report.

### R4. Quantisation (A1, desktop part)

Post-training quantisation of the shipped model, evaluated on the same test windows (`quantization.json`). Latency here is the **desktop** CPU, one TFLite invoke, 4 threads; phone numbers come from the in-app benchmark (A1).

| Variant | Size | Window accuracy | Macro F1 | Distress AUC | Desktop invoke (mean / p95) |
|---|---|---|---|---|---|
| float32 (shipped) | 1,591 KB | 0.868 | 0.746 | 0.856 | 0.70 / 0.87 ms |
| float16 | 856 KB | 0.869 | 0.737 | 0.857 | 0.72 / 0.94 ms |
| int8 dynamic-range | 558 KB | 0.868 | 0.734 | 0.855 | 1.46 / 1.78 ms |
| int8 full-integer (float I/O) | 631 KB | 0.864 | 0.708 | 0.847 | 0.67 / 0.82 ms |

**Takeaway:** float16 halves the size with no accuracy loss. Full int8 costs about 0.01 AUC and 0.04 macro F1, mostly on the tiny glass-break class. Whether int8 is *faster on phones* depends on the SoC; that is what A1 measures.

The variant files are in `ml/.cache/variants/`.

### R5. GPS simulation with a fair baseline (A5/A6)

Source: `backend/experiment_results/measurements/exp02.json`; 600 simulated 2-hour tracks; ground truth = unplanned stop of at least 25 min.

| Detector | Precision | Recall | F1 | False-alarm rate |
|---|---|---|---|---|
| Device analyzer (travel gating + risk-adapted 8–20 min) | 0.472 | 1.000 | 0.642 | 0.279 |
| Ablation: same analyzer, no risk adaptation (fixed 20 min) | 0.635 | 1.000 | 0.777 | 0.144 |
| **Fair baseline**: fixed 20 min stop timer, no travel gating | 0.388 | 1.000 | 0.559 | 0.394 |
| Old baseline (consecutive-fix rule, artifact) | 0 | 0.000 | 0 | 0.000 |

⚠️ How to report this honestly:

- Travel gating is what beats the baseline: it removes all 120 "stationary all day" false alarms.
- Risk adaptation **lowers** F1 in this simulation. It shortens the allowed stop to as little as 8 min in high-risk zones, which flags meal and photo breaks (29/120 short breaks and 105/120 long breaks flagged, against 0 and 69 without adaptation).
- The simulation has no link between risk and where incidents happen, so adaptation can only add false alarms here. Its benefit (earlier detection where incidents are likelier) needs the real-track test (A6) to show. Say this rather than claiming adaptation helps.

### R6. Mass-incident burst (B2)

Source: `burst_sos.json`. Real app in-process, one worker, local MongoDB 7, 3 repeats. Two scenarios: N distinct tourists sending simultaneously, and one tourist flooding N requests.

| Scenario | Ledger | N | Accepted | p50 latency | p95 latency |
|---|---|---|---|---|---|
| Distinct tourists | inline | 50 | 50/50 | 1.33–1.47 s | 1.50–1.73 s |
| Distinct tourists | inline | 100 | 100/100 | 2.18–2.70 s | 2.41–3.05 s |
| Distinct tourists | deferred | 50 | 50/50 | 1.16–1.41 s | 1.29–1.56 s |
| Distinct tourists | deferred | 100 | 100/100 | 1.96–2.07 s | 2.32–2.46 s |
| One tourist flooding | either | 50 / 100 | 10 accepted, rest HTTP 429 | – | – |

The ledger verified as valid after 1,021 blocks. Before the two fixes, 60 simultaneous tourists produced 10 accepted and 50 × HTTP 429 (per-IP limit), and after raising that, HTTP 500 errors (ledger contention).

On a 429 the app does **not** give up: it falls through to the SMS tier (`communication_controller.dart`, code 429 is treated as "unreachable").

### R7. Risk score validation (B1)

Source: `risk_validation.json`.

- **Severe-weather replay** uses ERA5 hourly reanalysis (Open-Meteo archive) pushed through the real `weather_score`. **8 of 10** documented events scored above the same place 30 days earlier:
  - Cyclones: Fani 70 vs 0, Amphan 70 vs 0, Tauktae 70 vs 0, Michaung 55 vs 15, Biparjoy 50 vs 0.
  - Floods: Kerala 35 vs 15, Kedarnath 15 vs 0, Manali 15 vs 0.
  - Misses (tied): Mumbai 2005 and the Wayanad 2024 landslides. Their hourly rain peaked under 10 mm/h even though daily totals were 46–108 mm.
  - ⚠️ Limitation to state: the weather score uses only 1-hour rain, wind and visibility. It misses long-duration rain, which triggers most floods and landslides. The obvious improvement is a 24 h accumulation term; say it is future work, or add it and re-run.
- **Weight sensitivity** covers 22 cases (12 live cities + 10 events). Across 1,000 Dirichlet draws around (0.25, 0.40, 0.35), the median Spearman correlation to the default ranking is 0.975 (5th percentile 0.93), and 12.1 % of cases change level. One-at-a-time ±0.10 changes 1–4 of 22 levels.
- ⚠️ In Exp 3, all 12 live cities had weather = 0 because it was calm, not because of a bug, and history = 0 because nothing had been seeded. Only the news term varied.

---

## 2. Answers to the questions in your second list

### 2.1 Source of truth

Yes, the code is the source of truth. The paper should state:

- **Stack:** FastAPI (Python 3.12) + MongoDB (Atlas in the measured runs) + Redis (rate limiting); React admin dashboard; Flutter Android app.
- **Risk score, 0–100.** A weighted mean of the components that are available: history 0.25, weather 0.40, news 0.35. The weights are renormalised when weather or news is unavailable.
- **Levels:** low < 33.3 ≤ medium < 66.7 ≤ high.
- **Adaptive audio threshold** = 0.75 − 0.40 × score / 100 (0.75 at risk 0, 0.35 at risk 100). The default is 0.65 when no risk is known.

### 2.2 The "ledger block" in POST /sos

It was inside the Exp 5 and Exp 12 latency (`sos_service.py` wrote an `EMERGENCY_OPENED` block before answering).

My recommendation is to describe it in the paper as a **"tamper-evident audit log (hash-chained, Ed25519-signed, single authority)"**, not a blockchain. It is not distributed and has no consensus. Then either:

- **(a)** keep the numbers and say they include one audit-log write, or
- **(b)** 🧑 re-run Exp 5 and Exp 12 with the write off the critical path:

```bash
# .env
SOS_LEDGER_MODE=deferred
docker compose up -d backend          # restart so the setting is read
docker exec trytouristapp-backend-1 python -m scripts.run_experiments collect
docker exec trytouristapp-backend-1 python -m scripts.run_experiments figures
# (python ml/plot_experiments.py regenerates the PNGs if you use them)
```

The burst test suggests (b) saves roughly 10–20 % at load. On a single request against Atlas, it saves about one Atlas round trip, around 100–300 ms.

`run_experiments.py collect` writes to the database in `.env` (your Atlas DB) and cancels its events afterwards. That is why I did not run it for you.

### 2.3 Model details

**Dataset** (derived from the files in `dataset/`; 🧑 confirm where you downloaded the YouTube part):

| Class | Files | Where the files come from | Licence to cite |
|---|---|---|---|
| glass_break | 40 × 5 s | **ESC-50**, class 39 "glass_breaking": all 40 clips, 37 distinct Freesound recordings | ESC-50 is CC BY-NC 3.0; cite Piczak, "ESC: Dataset for Environmental Sound Classification", ACM MM 2015 |
| screaming | 861 × ≈10 s | YouTube clips named `<YouTube-id>_out.wav`, i.e. AudioSet-style 10 s segments | AudioSet labels CC BY 4.0 (Gemmeke et al., ICASSP 2017). The audio belongs to its YouTube uploaders: say "obtained from YouTube via AudioSet segment IDs for research use" and do not redistribute the WAVs. The `_out.wav` naming matches the Kaggle "Human Screaming Detection" dataset; 🧑 check and cite the exact source and its licence. |
| background | 3,231 | 2,631 YouTube/AudioSet-style 10 s clips + 600 ESC-50 clips, 40 from each of 15 classes: dog, rooster, rain, sea waves, crackling fire, chirping birds, wind, thunderstorm, crying baby, sneezing, coughing, footsteps, clock tick, helicopter, chainsaw | as above |

**How the background class was built:** every clip not labelled scream or glass. That is the non-scream half of the YouTube set plus the 15 ESC-50 classes above, chosen as outdoor/tourist-relevant sounds. Crying baby and coughing are deliberately hard negatives.

**Training** (`ml/train_distress_model.py`; the exact config is written into `mobile/assets/models/distress_audio_model.json` → `training`):

- **Input:** 16 kHz mono; window 33,536 samples (2.096 s); log-mel 64 × 128 (n_fft 1024, hop 256, periodic Hann, HTK mel 20–8000 Hz, 10·log10(max(power, 1e-10))); normalisation inside the model.
- **Model:** MobileNetV2 α = 0.35, ImageNet-initialised, BatchNorm frozen in inference mode, dropout 0.3, softmax over 3 classes.
- **Optimiser:** Adam; batch 64; early stopping on val loss (patience 6, best weights restored); ReduceLROnPlateau ×0.5 (patience 3); inverse-frequency class weights; max 30 epochs; seed 7.
- **Augmentation** (training set only; noise taken only from training background): gain −12…+6 dB; with probability 0.6, background mixed in at 0–20 dB SNR; time shift ±8 hops; distress windows oversampled; optional SpecAugment masks.
- **Weak labels:** clips are 10 s but the scream is shorter, so distress clips keep only windows with RMS ≥ 0.5 × the clip's loudest window.
- **Split:** stratified 70/15/15, **grouped by source recording**, seed 7.
- ⚠️ The weak labels favour the energy baseline in window-level scores; see R1.
- **Shipped recipe:** `--bg-windows 6 --max-copies 4 --specaug --lr 2e-4`, validation-selected (best epoch restored by early stopping).

### 2.4 App details

- **Framework:** Flutter 3.47.5 (Dart ≥ 3.3), Android only. Kotlin method channel for SMS and cellular state.
- **Android:** minSdk 24 (Android 7.0), compileSdk 37; target = Flutter default.
- **Key packages:** tflite_flutter 0.12.1, record 7.1.1 (PCM16, AGC/echo cancel/noise suppression **off**), geolocator 14.1 (high accuracy, 5 m distance filter), nearby_connections 4.3 (P2P_CLUSTER), flutter_foreground_task 11.
- **Audio window and overlap:** a 2.096 s window, classified every 1.000 s, so consecutive windows overlap by 1.096 s (52.3 %). Training windows use a 50 % hop (1.048 s).
- **Decision:** at least 2 of the last 3 windows ≥ the adaptive threshold → 15 s cancel countdown → automatic dispatch → 10 min cooldown for automatic alerts. Manual SOS has no countdown or cooldown.
- **GPS:** 30 m stop radius; requires 150 m of travel first; allowed stop time 20 min at risk 0, falling linearly to 8 min at risk 100; checked on every fix and every 30 s.
- **Tiers:** internet (connect timeout 8 s, send 8 s, receive 12 s) → SMS (signed EG1 packet to the gateway number + plain text to contacts) → mesh; a retry store retries every 60 s and on connectivity change.
- **Phone models:** 🧑 fill in from your test phones. The field log records manufacturer, model, Android version and SoC automatically.

### 2.5 Risk engine formulas (exact)

- **weather** (OpenWeather current):
  - wind ≥ 15 m/s: +35; ≥ 10 m/s: +20
  - rain (last 1 h) ≥ 10 mm: +35; ≥ 2 mm: +15
  - visibility < 1 km: +25; < 3 km: +10
  - cap 100
- **news** (NewsAPI `everything`, query `(<place>) AND (accident OR crime OR emergency OR warning OR flood OR storm)`): 15 × the number of articles whose title or description contains accident | crime | danger | storm | flood | fire | emergency | warning; cap 100.
- **history:** 10 × (non-cancelled, non-rejected SOS events + imported incidents) in the same geocell (lat/lon rounded to 0.01°, ≈ 1.1 km); cap 100.
- **score** = Σ wᵢ·cᵢ / Σ wᵢ over the available components; cached 15 min per geocell; background refresh every 15 min for active zones.

### 2.6 Conference, page limit, deadline, author order

🧑 Only you can answer this. Send the reviewer the venue name, page limit (including or excluding references), submission deadline and the agreed author order.

### 2.7 Patent status

🧑 My project notes say the specification is dated 27 Aug 2026 (Indian patent specification, 8 claims). I don't know whether it has been **filed** or its application number.

- Get the application number from the filing receipt (Indian Patent Office, Form 1 acknowledgement) or from your institution's IPR cell.
- Write "patent pending (Indian application no. …)" only after filing. If only a provisional specification was filed, write "provisional patent application filed".
- Ask your institution before publishing. Publishing first can matter for novelty in some jurisdictions. India gives a 12-month grace period only in narrow cases.

---

## 3. Protocols for what you need to do

### One-time setup

1. **Build a release APK.** Debug builds run Dart in JIT mode and make the log-mel step several times slower, so benchmark numbers would be wrong.
   ```bash
   cd mobile
   flutter build apk --release        # build/app/outputs/flutter-apk/app-release.apk
   adb install -r build/app/outputs/flutter-apk/app-release.apk
   ```
   A ready-built APK is at `dist/EdgeGuard-release.apk`. Set the backend address on each phone at login → **Server** → Test → Save; phones must reach your backend (public URL or same Wi-Fi). See `mobile_installation.md` §1.
2. On every phone: sign in, start monitoring once while online. This registers the device and provisions the mesh key and SMS gateway number. Then set **Settings → Apps → Edge Guard → Battery → Unrestricted**, otherwise Android kills the logger.
3. **Clock offset** (for end-to-end times across phone and server): enable automatic network time. Before and after each session, open time.is in the phone browser, note the offset it shows, and pass it as `--offset-ms "MODEL=+offset"` to `join_field_log.py`.
4. After each session: Field tools → **Upload**, or **Copy JSON** and save to a file (it is your backup).

### A1 · Real-phone edge benchmark

1. Make the quantised variants on the PC:
   ```bash
   set EXTRA_DLL_DIR=C:\Program Files\RStudio\resources\app\bin
   python ml/paper_audio_eval.py quant            # writes ml/.cache/variants/*.tflite + quantization.json
   adb shell mkdir -p /sdcard/Android/data/com.example.mobile/files/models
   adb push ml/.cache/variants/. /sdcard/Android/data/com.example.mobile/files/models/
   ```
2. Phones: one **mid-range** (e.g. Snapdragon 7-series / Dimensity 7000, 6–8 GB) and one **budget** (e.g. Helio G / Unisoc, 3–4 GB).
3. For each phone: charge to at least 50 %, unplug, airplane mode, let it cool 5 min, app in the foreground. Field tools → **A1** → for each model (bundled, float16, int8_dynamic, int8_full) × threads 1 and 4: **Run 300 windows**, 3 repetitions.
4. Steady-state cost during real monitoring (CPU/RAM of the whole app, not only inference): start monitoring, screen off, 10 min, then
   ```bash
   adb shell top -b -n 60 -d 5 -p $(adb shell pidof com.example.mobile) > top_phoneA.txt
   adb shell dumpsys meminfo com.example.mobile > meminfo_phoneA.txt
   ```
5. **Report** per phone and variant: model size (KB), mel ms and model ms (mean/p95), total ms, CPU % of one core, RSS peak MB, and duty cycle (total ms / 1000 ms step). Take accuracy per variant from `quantization.json` (same TFLite kernels on the desktop). Say that the phone XNNPACK delegate may differ numerically at the 1e-6 level.

### A2 · Battery (replaces the unusable 3-sample data)

- **Design:** 3 phones × 3 modes (**idle**, **audio**, **audio_gps**; add **full** = + mesh if you have time) × one run of 3–6 h each. Randomise the mode order per phone. One run per night is easiest.
- **Per run:**
  1. Charge to 100 % and **unplug**. A sample taken while charging marks the run invalid; that is exactly what caused the old negative drain.
  2. Same state every run: brightness fixed, screen **off** during the run, Wi-Fi off, mobile data on, Bluetooth on only for *full*, same room temperature (note it).
  3. Field tools → **A2** → choose the mode → **Start**. Put the phone down. After 3–6 h → **Stop and save**.
- **Optional cross-check:** `adb shell dumpsys batterystats --reset` before, and `adb bugreport` after, into Battery Historian.
- **Report:** drain in %/h as the least-squares slope (the app computes `drain_pct_per_hour_slope`), mean ± SD across phones. Also the incremental cost of each feature = mode − idle, and the projected hours from 100 % to 20 %. Drop runs with `valid: false`.

### A3 · False alarms per hour on real outdoor audio (the metric reviewers weigh most)

1. **Record** 2–3 h each of **forest, trail, market, traffic, wind, water (river/waterfall/sea), crowd**: 14–21 h in total, across at least 3 different days and places per environment if possible.
   - Recorder: use one of the test phones and a recorder app that can capture **unprocessed** audio (Android "UNPROCESSED" or "VOICE_RECOGNITION" source, WAV/FLAC, ≥ 16 kHz, AGC off), e.g. RecForge II or ASR. The app itself listens with AGC and noise suppression off, so a processed recording would not be representative.
   - Carry the phone as a tourist would: half the time in a pocket or bag, half in hand. Note which.
   - ⚠️ Ethics: recordings of public places capture bystanders' voices. Ask your guide whether this needs approval, keep the files encrypted, never publish them, and delete them after analysis. The paper only needs counts.
2. **Convert and arrange:**
   ```bash
   ffmpeg -i market_01.m4a -ac 1 -ar 16000 -c:a pcm_s16le field_audio/market/market_01.wav
   # field_audio/{forest,trail,market,traffic,wind,water,crowd}/*.wav
   ```
3. **Run:**
   ```bash
   python ml/paper_audio_eval.py false-alarms --audio-dir field_audio
   # -> false_alarms_field.json + false_alarms_field_events.csv
   ```
4. **Listen to every event** in the CSV (±5 s around `time_s`). Label each as:
   - (a) real scream or glass: a correct detection, not a false alarm;
   - (b) scream-like but harmless (children playing, a fairground): count it, but report it separately;
   - (c) false (horn, bird, brakes, …).
5. **Report** per environment: false prompts per hour at thresholds 0.75 / 0.65 / 0.55 / 0.35 (risk 0 / none / 50 / 100) with the 95 % Poisson CI, and what caused the false alarms. A user who ignores prompts gets at most 6 false dispatches per hour because of the 10 min cooldown. Compare with the dataset proxy in §R3 and say it is only a proxy.

### A4 · Audio evaluation: the part you decide

The ROC/PR curves, SNR test, energy-threshold and small-CNN baselines, and the leakage fix are done (§R1). **Glass-break** has only 40 clips (ESC-50) and 6 in the test set. Choose one:

- **Option 1 (recommended; no work):** remove glass-break from the claims. Report it as "exploratory, n = 6 test clips" or not at all, and claim scream detection only. The app can keep the class.
- **Option 2:** add data. FSD50K classes "Glass" and "Shatter" (per-clip CC0 / CC BY / CC BY-NC; keep the licence list) and AudioSet "Shatter" (/m/07rn7sz) and "Glass" (/m/039jq). Aim for ≥ 150 clips from ≥ 100 distinct recordings. Then:
  ```bash
  # put WAVs in dataset/glass_break/ (keep original IDs in the file names so grouping works)
  python ml/train_distress_model.py <chosen flags, see §R1>
  python ml/export_fixtures.py && (cd mobile && flutter test)
  python ml/paper_audio_eval.py all
  ```
  If the new files are not ESC-50 or YouTube-ID named, extend `source_id()` in `ml/train_distress_model.py` so takes from one recording stay together.

### A5 · Ablation: the fused part

Audio-only ablations are done (§R2) and GPS ablations are done in simulation (§R5). **Fused (audio + GPS) needs paired data**, meaning the same scenario seen by both sensors. Collect it during A6 or B4 as 4 staged scenario types, 5 to 10 of each:

| Scenario | Audio | GPS | Should alarm? |
|---|---|---|---|
| Scream while walking | scream played from a pocket speaker, or acted | moving | yes |
| Collapse | silence / ambient | unplanned stop ≥ 25 min | yes |
| Scream then collapse | both | both | yes |
| Normal café stop | ambient | planned stop 15–25 min | no |

Keep the app monitoring during the walk. The field log records every prompt, so you can score audio-only, GPS-only and OR-fused from the same runs. For the paper: recall and false prompts per hour of each.

### A6 · Real GPS test

1. **Tracks:** 2–3 phones carried together (different GPS chips), **10+ walks** of 45–90 min across street, park, forest trail (tree cover) and old-town lanes (urban canyon). Record with **GPSLogger** (open source) at a 5 s interval, **no distance filter**, GPX output. The app applies its own 5 m filter during replay.
2. **Stops on every walk,** timed with the phone clock and written down immediately:
   - 1–2 **planned** stops: photo 2–5 min, café 15–25 min;
   - 1 **unplanned** "incapacitated" stop of 25–40 min: sit still, phone in pocket, after at least 150 m of walking.
3. **Labels file** `field_gps/labels.csv`:
   ```
   file,start,end,kind
   walk01_phoneA.gpx,2026-10-05T10:42:00+05:30,2026-10-05T11:10:00+05:30,unplanned
   walk01_phoneA.gpx,2026-10-05T11:30:00+05:30,2026-10-05T11:52:00+05:30,planned
   ```
4. **Run** at three risk levels:
   ```bash
   cd mobile
   dart run tool/gps_track_eval.dart ../field_gps/tracks ../field_gps/labels.csv --risk 0   --out ../backend/experiment_results/paper/gps_real_r0.json
   dart run tool/gps_track_eval.dart ../field_gps/tracks ../field_gps/labels.csv --risk 50  --out ../backend/experiment_results/paper/gps_real_r50.json
   dart run tool/gps_track_eval.dart ../field_gps/tracks ../field_gps/labels.csv --risk 100 --out ../backend/experiment_results/paper/gps_real_r100.json
   ```
5. **Report:** recall on unplanned stops, detection delay, planned stops flagged, and false alarms per hour for the device analyzer, the no-risk ablation and the fixed 20 min baseline.

### A7 · Real mesh test (replaces the modelled 350 ms/hop)

**Phones:** 4–6 Android phones with Google Play services, each signed in and provisioned once (setup step 2). Use release builds.

1. **Radio range (2 phones, open ground, then forest):** Field tools → **A7** → **Start mesh** on both. Walk apart in 10 m steps; at each step run **Ping neighbours ×20** and **Ping with 400 B** (≈ packet size). Record the distance where loss exceeds 50 % or the connection drops.
2. **Hop tests (line):**
   - The **gateway** phone has mobile data on. **Relay** and **origin** phones are in airplane mode with **Bluetooth on and Wi-Fi on but not connected** ("forget" saved networks).
   - Space the phones at about 70 % of the measured range so each hears only its neighbours. Check with the neighbour list on each phone; adjust spacing or put walls in between until the chain is right.
   - For 1, 2 and 3 hops: on the origin, **A9/A10 → tier "mesh" → Send test SOS**, 20 times, 20 s apart.
   - Run **Ping neighbours ×20** on every link.
   - The gateway logs a `mesh_trace` per delivered packet (the time each packet spends on each phone, gateway upload time). Every phone logs `mesh_forward` (number of transmissions).
3. **Routing comparison** (a line cannot show a difference, so use a branch):
   ```
   dead-end B2 — B1 — ORIGIN — A1 — GATEWAY
   ```
   For each routing mode (**astar / random / flood**; set it on **every** phone), send 20 test SOS. Compare delivery ratio, delay and total transmissions per delivered SOS. A* should avoid the dead end, random should sometimes enter it (the packet is then held), and flood should deliver with the most transmissions.
4. **Retry buffer:** put the gateway in airplane mode, send 5 test SOS from the origin (they are held and queued), wait 2 min, restore the gateway's data, and note the restore time. Report the time to server delivery.
5. **Collect** from all phones: Upload, then
   ```bash
   docker exec trytouristapp-backend-1 python scripts/join_field_log.py --from-db --offset-ms "MODEL_A=+120" "MODEL_B=-340"
   ```
6. **Report:**
   - per-hop delay = (e2e − gateway upload) / hops, cross-checked against median link RTT / 2 + the time spent on each relay phone;
   - delivery % per hop count and per routing mode;
   - radio range (open and forest);
   - retry-buffer delivery time.
7. **Cleanup:** cancel the test emergencies on the dashboard afterwards (SOS Events → resolve).

### A8 · Real SMS test

**Gateway:** Twilio's trial blocks the inbound webhook and has no Indian numbers. So the SMS tier uses **one of your phones as the SMS gateway**:
- Set `SMS_GATEWAY_NUMBER` in `.env` to that phone's number.
- On that phone: Field tools → SMS gateway → on.

The flow: the tourist phone sends a normal domestic SMS to the gateway phone; the gateway phone posts it to `/webhooks/sms-gateway`; the server records the emergency with `delivered_via = sms`. The gateway also logs when each SMS arrived (`sms_gateway_rx`). In the paper, describe it as "an Android SMS gateway node". This is also how a real deployment would work in India (a GSM modem or phone at the control room).

1. The phone has a real SIM, **mobile data off, Wi-Fi off** (not airplane mode).
2. Field tools → **A8** → leave the destination blank (gateway) → Repeats 10 → **Send signed packets**. Do this at 3 times of day, with 2 carriers if possible (Jio, Airtel, Vi).
3. **Size limit:** **Size sweep** sends 70, 160, 161, 306, 307, 459 and 612 characters. For each, check whether it arrived whole in the Twilio console (Messages → segments), and note the part count the phone reports. ⚠️ A signed EG1 packet is about 237 characters, so it is always **2 SMS segments**. If a carrier drops or does not rejoin a segment, the packet fails signature checks. Report this.
4. `join_field_log.py` gives, per SMS: radio-sent time, carrier delivery-report time, and phone → server end-to-end time (clock-offset corrected).

### A9 · Tier fallback timing

Field tools → **A9/A10** → tier **auto** → **Send test SOS**, 10 times per scenario:

| Scenario | How to create it | Expected path |
|---|---|---|
| Normal | 4G or good Wi-Fi | internet |
| Wi-Fi with no internet | connect to a laptop hotspot whose uplink is unplugged | internet times out, then SMS |
| Throttled | laptop hotspot + Clumsy (Windows) or `tc netem` (Linux): 50 kbit/s, 800 ms delay, 10 % loss | internet (slow) or timeout |
| Data off, SIM on | disable mobile data | SMS |
| Airplane + Bluetooth | airplane mode, Bluetooth on, a mesh neighbour nearby | mesh |
| Nothing | airplane mode, no neighbours | queued (retry store) |

The timeline (`internet_start`, `internet_end`, `sms_start`, …, in ms) is in the field log. **Report** the time until each tier handed off. Expect the "Wi-Fi with no internet" case to be the worst: the internet tier can wait up to 8 s (connect) + 12 s (receive) before SMS starts. That delay adds directly to a real emergency. If it is large, the fix is to start SMS in parallel after about 3 s; say so in the paper as the design implication.

### A10 · On-phone end-to-end

1. **Per tier** (tier internet, sms, mesh-1-hop): 20 test SOS each; `join_field_log.py` gives phone → server-confirmed time.
2. **True sound-to-server:**
   - Play a test scream from a laptop speaker 1 m from the phone while monitoring is running.
   - Log the playback start time on the laptop, for example in PowerShell: `Get-Date -Format o; ffplay -autoexit -nodisp scream01.wav`.
   - The server event `created_at` minus the playback time gives the end-to-end time. Laptop and server are both NTP-synced, so no phone clock is involved.
   - Report it with and without the 15 s cancel countdown (subtract 15 s; the countdown is a design choice, not latency).
   - 10 trials per tier, with a 10 min cooldown between automatic alerts, or stop/start monitoring to reset it.

### B1 · Risk score: what you add

Pick at least one form of ground truth:

- **Expert ratings (most feasible):**
  1. Choose 15–20 places, a mix of the 12 cities and specific spots (ghats, beaches, trails).
  2. 3–5 raters (tourism police, experienced guides, local faculty) rate each place independently as low, medium or high for a given date.
  3. Compute inter-rater agreement (Fleiss' κ) and the score's agreement with the median rating (weighted κ, Spearman).
- **Public incident data:** a CSV `source_id,lat,lon,date,type,source`. Candidates:
  - state or MoRTH accident black-spot lists with coordinates (data.gov.in);
  - drowning or rescue logs from coastal police or lifeguards;
  - geocoded news incidents that you verify by hand.

  Import it and re-run Exp 3:
  ```bash
  docker exec trytouristapp-backend-1 python scripts/seed_incident_history.py incidents.csv --dry-run
  docker exec trytouristapp-backend-1 python scripts/seed_incident_history.py incidents.csv
  ```
  Then use a time split: seed incidents before a date and test whether high scores predict incidents after it.
- The replay and sensitivity parts are done: `docker exec trytouristapp-backend-1 python scripts/risk_validation.py`.

### B2 · Burst: done

Re-run any time:

```bash
docker exec -e BURST_MONGODB_URI=mongodb://eg-test-mongo:27017 trytouristapp-backend-1 python scripts/burst_sos.py --sizes 50 100 --repeats 3
```

The test uses a throwaway database and never touches Atlas.

### B3 · Privacy check: raw audio never leaves the phone

1. Install **PCAPdroid** (no root needed). Target app: Edge Guard. Capture while monitoring for 30 min, including one test SOS. Export the PCAP.
2. Open it in Wireshark → Statistics → Conversations / Endpoints. Report:
   - every destination (your backend, Google Nearby / Play services);
   - total bytes uploaded.

   Raw 16 kHz 16-bit audio is 32 KB/s, about 57.6 MB per 30 min. If the upload over 30 min is a few hundred KB, raw audio cannot be leaving.
3. Add the code argument: `AudioMonitor` passes audio only to the local model (`audio_monitor.dart`). The only audio-derived value sent is the confidence and label in the SOS payload.

### B4 · Small field trial (needs approval)

- **Before anything:** ask your guide about the institutional ethics committee (IEC/IRB). You need:
  - a consent form covering microphone monitoring (no audio stored or sent), GPS logging, and staged events;
  - a data-retention plan.
- **Design:** 5–10 volunteers, 1–2 h each on a trail, app in *full* monitoring. Each person does 2–3 staged events from the A5 table at times only the researcher knows. The researcher logs the true times.
- **Measure:** detection rate and delay per event type, false prompts per hour, how often and how fast volunteers cancelled false prompts, battery used, and a SUS survey afterwards.
- If you can't run it, write the paper as a **prototype evaluation**. State clearly that there was no user trial and that GPS/mesh numbers come from staged tests by the authors.

### C · Optional

- **SUS:** the standard 10 items, 5-point scale. Score = 2.5 × [Σ(odd items − 1) + Σ(5 − even items)]; 68 is average. Add 3 questions on the cancel countdown: was 15 s enough, did you notice it, was it annoying. Use 10–15 users.
- **Multi-worker scaling:** change the compose command to `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4` (without `--reload`) and re-run Exp 14 and the burst test. The ledger lock is per process, and the unique index plus backoff retry handles collisions across workers. The rate limiter lives in Redis, so it is shared across workers.

---

## 4. What to write in the paper's limitations (honest version)

- The audio model is trained on web audio (YouTube/AudioSet, ESC-50). Real-phone false alarm rates come only from our own recordings (A3).
- Glass-break is not claimed, if you choose option 1 in A4.
- GPS and decision thresholds were not tuned on real incident data. Risk adaptation helps only if incidents concentrate in high-risk zones, which we could not verify.
- The risk score has no ground-truth labels; we show it reacts to documented hazards and is stable to its weights.
- Mesh results come from a small staged deployment, not a crowd.
- The audit log is single-authority and tamper-evident, not a decentralised blockchain.
