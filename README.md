# Edge Guard — Intelligent Tourist Safety and Emergency Response

This repository contains the integrated research implementation for:

- FastAPI backend with MongoDB and Redis
- React + TypeScript admin dashboard
- Flutter Android mobile application
- Edge audio model asset (`distress_audio_model.tflite`)
- MongoDB-backed experiment recording and execution
- Internet / SMS / mesh communication paths
- JWT authentication + RBAC
- 15 research experiments without blockchain

## Run with Docker

1. Copy `.env.example` to `.env`.
2. Set strong values for `MONGO_ROOT_PASSWORD`, `JWT_SECRET_KEY`, and `MESH_GATEWAY_SHARED_SECRET` in `.env`.
3. Start:

```bash
docker compose up --build
```

Backend Swagger: http://localhost:8000/docs
Backend health: http://localhost:8000/health/live
Admin dashboard: http://localhost:5173

## Seed admin

```bash
docker compose exec backend python scripts/seed_admin.py
```

Set these variables before seeding:

```text
SEED_ADMIN_EMAIL
SEED_ADMIN_PASSWORD
SEED_ADMIN_NAME
```

## Important

The experiment runners never fabricate metrics. When required MongoDB records are missing, an experiment run is marked `not_ready` instead of producing a fake result.

The mobile TFLite loader is implemented, but the exact preprocessing/input tensor must match the trained model. Configure `mobile/lib/features/edge_ai/model_config.dart` to the model's actual input shape/sample rate/labels before treating mobile inference as a paper result.

No blockchain component is included.
