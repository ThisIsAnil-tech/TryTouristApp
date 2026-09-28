<div align="center">

# 🛡️ Smart Tourist Safety & Incident Response System

**A connectivity-independent safety platform that detects distress automatically,
delivers SOS alerts through internet, SMS, and offline mesh relay, and restricts
tourist identity access to authorized responders during active emergencies.**

*Project Phase I/II — Department of Artificial Intelligence & Machine Learning*

[![Backend](https://img.shields.io/badge/backend-FastAPI-2F6F6A?style=flat-square)](./backend)
[![Admin](https://img.shields.io/badge/admin-React-2F6F6A?style=flat-square)](./frontend)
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
                     ┌──────▼───┐ ┌────▼────┐
                     │ MongoDB  │ │  Redis  │
                     │ (all app │ │ (rate-  │
                     │  data)   │ │  limit) │
                     └──────────┘ └─────────┘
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
├── frontend/    React admin dashboard — monitoring, analytics, and management
├── mobile/      Flutter Android app — tourist-facing mobile client
├── docs/        API, architecture, security, and experiment documentation
└── docker-compose.yml  Runs MongoDB, Redis, backend, and dashboard
```

See [`docs/experiments.md`](./docs/experiments.md) for the MongoDB experiment-record contract.

---

## 🚀 Quick Start

### Run everything with Docker

Set the required values in your local `.env` before starting. If needed, use
`.env.example` as a template without overwriting an existing `.env`; replace every
`CHANGE_THIS` and `REPLACE_WITH` value with unique credentials. Optional provider
keys for Twilio, OpenWeather, and News API can be added there. Never commit `.env`.

```bash
git clone <repo-url> tourist-safety
cd tourist-safety
docker compose up --build
```

| Service | URL |
|---|---|
| 🔧 Backend API + Swagger Docs | http://localhost:8000/docs |
| 📊 Admin Dashboard | http://localhost:5173 |
The Android app is run separately on a device with Flutter; see [`mobile/run.txt`](./mobile/run.txt).

### Record research results

The experiment runner only calculates metrics from records already stored in
MongoDB; it does not create synthetic results. Submit authenticated observations
to `POST /api/v1/experiments/records`, then run the experiment from the admin
dashboard. Include real predictions and labels from a held-out dataset for
classification experiments. Missing inputs remain `not_ready`.

### Create your first admin account

```bash
docker-compose exec backend python -m scripts.seed_admin
```

---

## 🧩 Core Modules

| Module | Description |
|---|---|
| **Audio Distress Classifier** | MobileNetV2 TFLite model on 64-band log-mel input, classifying background / glass break / screaming on-device every second (`ml/` trains it) |
| **GPS Behavioural Analysis** | On-device abnormal-stoppage detection (works offline); stoppage window shortens in high-risk zones |
| **SOS Decision Pipeline** | Audio or GPS triggers independently; risk-adapted threshold, 2-of-3 window confirmation, 15 s cancel countdown |
| **Multi-Tier Communication** | Internet → phone-sent SMS → Nearby Connections mesh with A* relay selection and a persistent retry store |
| **Blockchain Emergency Identity** | AES-GCM encrypted vault, identity hash on a signed hash-chained ledger, smart contract releases the key only during an active emergency to verified responders, auto-revoke + re-key on closure |
| **Dynamic Risk Engine** | Weather + news + incident history per zone, refreshed every 15 minutes, synced to the phone's local risk cache |

See [docs/patent-implementation.md](docs/patent-implementation.md) for the claim-by-claim mapping and verification.

---

## 🛠️ Tech Stack

<table>
<tr>
<td valign="top" width="33%">

**Backend**
- FastAPI
- MongoDB + Motor
- Redis
- Twilio
- APScheduler

</td>
<td valign="top" width="33%">

**Admin Dashboard**
- React + Vite
- Recharts
- TanStack Query
- lucide-react

</td>
<td valign="top" width="33%">

**Mobile App**
- Flutter
- TensorFlow Lite
- Riverpod + go_router
- Geolocator
- Battery telemetry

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

See [`docs/security.md`](./docs/security.md) for security and configuration details.

---

## 📚 Documentation

- [`docs/api-contract.md`](./docs/api-contract.md) — API contracts
- [`docs/run.md`](./docs/run.md) — Local and Docker setup
- [`docs/security.md`](./docs/security.md) — Security configuration
- [`docs/experiments.md`](./docs/experiments.md) — Research data contract

---

<div align="center">

**Smart Tourist Safety & Incident Response System**
*Department of Artificial Intelligence & Machine Learning*

</div>
