# Patent claim → implementation map

This maps each element of the complete specification ("Intelligent Edge-Based
Tourist Safety and Emergency Response System…", claims 1–8) to the code that
implements it and how it is verified.

## Claim 1 — system elements

| Ref | Element | Implementation | Verified by |
|---|---|---|---|
| 102–104 | Edge device, microphone, GPS | Flutter Android app (`mobile/`) | Debug APK build |
| 106–107 | Audio preprocessing + mel-spectrogram | `mobile/lib/features/edge_ai/mel_spectrogram.dart`, mirrors `ml/features.py` (16 kHz, 1024 FFT, hop 256, 64 HTK mels, 128 frames ≈ 2.1 s) | `mobile/test/patent_logic_test.dart` (Dart vs Python parity fixture) |
| 108 | Edge AI Classification Engine | `edge_ai/tflite_service.dart`, `edge_ai/audio_monitor.dart`; model trained by `ml/train_distress_model.py` | Held-out test metrics in `mobile/assets/models/distress_audio_model.json` |
| 109 | GPS Behavioral Analysis (abnormal stoppage) | On-device: `monitoring/gps_behavior.dart`; server-side history: `backend/app/services/gps_anomaly_service.py` | Flutter tests |
| 110 | Shared SOS Decision Pipeline | `emergency/sos_decision_pipeline.dart` (device), `backend/app/services/decision_engine.py` (server re-check) | Flutter + backend tests |
| 117, 118–121 | Risk Assessment Engine, weather, news, history, Risk Score DB | `backend/app/services/risk_service.py`, periodic refresh `backend/app/workers/risk_refresher.py`, `risk_snapshots` collection | `backend/tests/test_patent_flows.py` |
| 105 | Local Risk Cache | `mobile/lib/features/risk/local_risk_cache.dart` (`GET /risk/current`, persisted) | — |
| 406 | Adaptive Threshold Controller | `backend/app/services/threshold_controller.py` = `mobile/lib/features/risk/adaptive_threshold.dart` | Both test suites |
| 111 | Communication Controller | `mobile/lib/features/communication/communication_controller.dart` | — (device test required) |
| 122–125 | Blockchain identity layer | `backend/app/blockchain/` (ledger, contract), `backend/app/services/identity_service.py` | `backend/tests/test_patent_flows.py` |

## Claims 2 & 8 — independent, automatic invocation
Audio (`onAudioConfidence`) and GPS (`onGpsAnomaly`) each call the pipeline
on their own. Audio needs 2 of the last 3 one-second windows at or above the
adaptive threshold. Automatic alerts start a 15 s cancel countdown (in-app
banner) and then dispatch with no user action. A second signal during the
countdown marks the event `combined`. After dispatch there is a 10 min
cooldown, and the server de-duplicates automatic events while one is active.

## Claim 3 — threshold vs. risk
`threshold = 0.75 − 0.40 × risk/100` (0.75 at risk 0, 0.35 at risk 100; 0.65 when
no risk is known). The phone computes this from its cached zone risk, so it
also adapts offline. The GPS stoppage window shrinks with risk too
(20 min → 8 min).

## Claim 4 — Internet → SMS → Mesh
1. **Internet (112):** `POST /sos`. Tokens are refreshed automatically.
2. **SMS (113):** only when internet fails and a SIM is registered on a network
   (`MainActivity.kt`). The phone itself texts (a) a signed `EG1` packet to the
   Twilio number, which reaches `POST /webhooks/twilio/inbound`, and (b) a
   plain-language alert to cached emergency contacts. Success is taken from
   Android's sent-status broadcast.
3. **Mesh (114):** Google Nearby Connections (Bluetooth/BLE/Wi-Fi, P2P_CLUSTER).
   Every monitoring phone is a relay.

The backend then notifies contacts (webhook, then Twilio SMS).

## Claim 5 — A* relay selection and retry store
Nodes beacon `h` = estimated hops to a gateway (0 when the node has internet or
cellular). A packet that has travelled `g` hops goes to the neighbour
minimising `f = (g+1) + h`, excluding nodes already on its path
(`mesh/mesh_routing.dart`). If no neighbour is reachable, relays hold the packet
and flush it when a peer connects. The originator keeps it in a persistent
retry store (`communication/retry_store.dart`) and retries every 60 s and on
connectivity change until the server confirms it. Packets are signed end to
end with a per-device HMAC key issued at registration
(`backend/app/services/packet_service.py`), so relays cannot forge or alter
them. The server de-duplicates by event id across all channels.

## Claims 6 & 7 — identity hash, smart contract, key release/revocation
- Personal and medical data are AES-256-GCM encrypted with a per-tourist data
  key and stored in `identity_vault`, separate from the ledger. The data key is
  wrapped with `IDENTITY_MASTER_KEY`.
- `SHA-256(user, version, nonce, ciphertext)` is recorded on the ledger
  (`IDENTITY_REGISTERED`).
- The ledger (`ledger_blocks`) is append-only, hash-linked and Ed25519-signed.
  `GET /ledger/verify` re-checks every link and signature, and
  `GET /ledger/public-key` publishes the verification key.
- The smart contract (`blockchain/contract.py`) evaluates every rule from ledger
  transactions only. A grant requires an `EMERGENCY_OPENED` event with no
  `EMERGENCY_CLOSED` event, a `RESPONDER_VERIFIED` requester, and a registered
  identity hash.
- Release (`GET /identity/grants/{id}/release`) re-verifies ciphertext
  integrity against the on-chain hash, then returns the data key. The
  responder console decrypts it in the browser with WebCrypto.
- Closing the emergency (admin resolve or tourist cancel) writes
  `ACCESS_REVOKED` for every grant and re-encrypts the record under a fresh key,
  so a key released earlier no longer opens it. Grants also expire
  (`EMERGENCY_ACCESS_TTL_MINUTES`).

**Scope note:** this is a permissioned, single-authority ledger run by the
backend, not a public blockchain. It gives tamper evidence and a verifiable
audit trail. Anchoring the head hash to a public chain (e.g. an Ethereum L2)
would add decentralised trust; that needs a network, contract address and
funded signing key, which are not configured.

## Distress model (held-out test set, ml/train_distress_model.py)
The previously bundled `distress_audio_model.tflite` returned about
[0.28, 0.003, 0.72] for every input (checked with the official LiteRT
runtime), so it could not detect anything. It was replaced by a MobileNetV2
(alpha 0.35, ImageNet-initialised) model trained on `dataset/` with a per-file
70/15/15 split.

| Level | Accuracy | Screaming recall / precision | Glass-break recall / precision | Background recall |
|---|---|---|---|---|
| 2.1 s window (argmax) | 0.879 | 0.58 / 0.75 | 1.00 / 0.16 (9 windows) | 0.94 |
| Clip (any distress window) | 0.821 | 0.90 / 0.62 | 1.00 / 0.16 (6 clips) | 0.80 |

Distress-confidence thresholds, per window: at 0.65 (the default), recall is
0.56 and the background false-positive rate is 4.3%. At 0.35 (highest risk),
recall is 0.64 and false positives are 6.9%. The phone also requires 2 of 3
consecutive windows. Glass break is under-represented (40 source clips), and
more labelled data is the main lever for accuracy.

## What still needs real-world validation
- **Audio model accuracy in the field:** the test metrics are from held-out
  dataset clips, not phone microphones outdoors. The glass-break class has
  only 40 source clips.
- **Mesh:** needs at least 2–3 Android phones. Nearby Connections range is
  roughly 30–100 m per hop.
- **SMS tier:** needs a SIM. Delivery into the backend needs the Twilio
  number's inbound webhook set to
  `https://<backend>/api/v1/webhooks/twilio/inbound`.
- **Background operation:** the foreground service keeps monitoring alive, but
  aggressive OEM battery managers may still need the app exempted.
