<div align="center">

# 🛡️ Smart Tourist Safety & Incident Response System

**A connectivity-independent safety platform that detects distress automatically,
delivers SOS alerts through internet, SMS, and offline mesh relay, and restricts
tourist identity access to authorized responders during active emergencies.**

*Project Phase I/II — Department of Artificial Intelligence & Machine Learning*

[![Backend](https://img.shields.io/badge/backend-FastAPI-2F6F6A?style=flat-square)](./backend)
[![Admin](https://img.shields.io/badge/admin-React-2F6F6A?style=flat-square)](./admin)
[![Mobile](https://img.shields.io/badge/mobile-Flutter-2F6F6A?style=flat-square)](./mobile)
[![Database](https://img.shields.io/badge/database-MongoDB-2F6F6A?style=flat-square)](#)
[![License](https://img.shields.io/badge/license-Academic-6B6F6D?style=flat-square)](#)

</div>

---

## 📖 Overview

Tourist safety in remote areas fails on three fronts: existing apps depend entirely
on internet connectivity, require the victim to consciously trigger an alert, and
store personal data on centralized servers with no user control.

This system solves all three by combining:

- 🎙️ **On-device AI** that listens for distress sounds without any server round-trip
- 📍 **GPS anomaly detection** that flags unusual immobility in high-risk zones
- 📡 **Three-tier communication fallback** — Internet → SMS → Peer-to-peer Mesh Relay
- 🔒 **Emergency identity access** — role-checked access during active emergencies with backend audit logs
- 🌦️ **Dynamic risk scoring** — weather and news-driven zone risk that adapts detection sensitivity in real time

---

## 🏗️ System Architecture

```
                         ┌─────────────────────────┐
                         │   Flutter Mobile App    │
                         │     Flutter Android     │
                         │                         │
                         │  Audio AI • GPS Monitor │
                         │  SOS Pipeline • Mesh    │
                         └────────────┬────────────┘
                                      │
                    Internet ─────────┼───────── SMS ─────────── Mesh Relay
                                      │
                         ┌────────────▼─────────────┐
                         │     FastAPI Backend      │
                         │                          │
                         │  Auth • SOS • Identity   │
                         │  Zones • Risk Engine     │
                         └──┬──────────┬──────────┬─┘
                            │          │          │
                     ┌──────▼───┐ ┌────▼────┐ ┌───▼──────┐
                     │ MongoDB  │ │  Redis  │ │  Mega.nz │
                     │  (data)  │ │ (rate-  │ │  (files/ │
                     │          │ │  limit) │ │  backups)│
                     └──────────┘ └─────────┘ └──────────┘
                            │
                         ┌──▼───────────────────────┐
                         │   React Admin Dashboard  │
                         │                          │
                         │  Live SOS • Analytics    │
                         │  Zones • Responders      │
                         └──────────────────────────┘
```

---

## 📦 Repository Structure

```
tourist-safety/
├── backend/     FastAPI + MongoDB + Redis — REST API, SOS pipeline, risk engine
├── admin/       React admin dashboard — live monitoring, analytics, management
├── mobile/      Flutter Android app — tourist-facing mobile client
└── docker-compose.yaml  Runs MongoDB, Redis, backend, and admin dashboard
```

Each folder has its own `README.md` and `run.txt` with component-specific setup details.
See [`EXPERIMENTS.md`](./EXPERIMENTS.md) for the 15 supplied research experiments,
their current implementation status, and the evidence required before reporting results.

---

## 🚀 Quick Start

### Run everything with Docker

```bash
git clone <repo-url> tourist-safety
cd tourist-safety
docker-compose up --build
```

| Service | URL |
|---|---|
| 🔧 Backend API + Swagger Docs | http://localhost:8000/docs |
| 📊 Admin Dashboard | http://localhost:5173 |
The Android app is run separately on a device with Flutter; see [`mobile/run.txt`](./mobile/run.txt).

### Train the on-device audio model and record Experiment 1

After starting the Docker services and providing the labeled dataset, run:

```bash
docker compose --profile research run --build --rm experiment-runner
```

This performs a grouped train/validation/test split, exports the TFLite model
to `mobile/assets/models/distress_audio_model.tflite`, and submits the measured
holdout metrics and confusion matrix to the Research Experiments dashboard.
The run is marked partial until the YAMNet comparison is performed. Results and
the training report are stored under `research/results/`.

### Create your first admin account

```bash
docker-compose exec backend python -m scripts.seed_admin
```

---

## 🧩 Core Modules

| Module | Description |
|---|---|
| **Audio Distress Classifier** | TensorFlow Lite model detecting screams and glass-break sounds entirely on-device |
| **GPS Anomaly Detector** | Haversine-based stillness detection with counter debouncing, adaptive to zone risk |
| **Multi-Tier SOS Pipeline** | Internet → SMS → Mesh, automatic fallback with no manual switching |
| **Emergency Identity Access** | Role-checked access during a verified active SOS, with access audit logs |
| **Dynamic Risk Engine** | Weather + news-driven scoring, recalculated every 15 minutes per zone |

---

## 🛠️ Tech Stack

<table>
<tr>
<td valign="top" width="33%">

**Backend**
- FastAPI
- MongoDB + Motor
- Redis
- Mega.nz
- Twilio
- APScheduler

</td>
<td valign="top" width="33%">

**Admin Dashboard**
- React + Vite
- Recharts
- React-Leaflet
- Axios

</td>
<td valign="top" width="33%">

**Mobile App**
- Flutter
- TensorFlow Lite
- Provider + go_router
- Nearby Connections
- Google Maps

</td>
</tr>
</table>

---

## 🔐 Security

This project follows a five-pass security review across every layer:

1. Secret leak prevention — no hardcoded credentials, `.env`-only secrets
2. Personal data flow audit — PII redaction in logs, hashed passwords, field-filtered API responses
3. Pre-deploy production checks — rate limiting, security headers, CORS restrictions
4. Deep auth/authorization audit — IDOR checks, role-gated endpoints, ownership verification
5. Attacker's-perspective review — token blacklisting, no default admin accounts, gated Swagger docs in production

See [`backend/README.md`](./backend/README.md) for details.

---

## 📚 Documentation

- [`backend/README.md`](./backend/README.md) — API setup, endpoints, environment variables
- [`admin/README.md`](./admin/README.md) — Dashboard setup and feature guide
- [`mobile/README.md`](./mobile/README.md) — Mobile app setup, permissions, build instructions

---

<div align="center">

**Smart Tourist Safety & Incident Response System**
*Department of Artificial Intelligence & Machine Learning*

</div>
