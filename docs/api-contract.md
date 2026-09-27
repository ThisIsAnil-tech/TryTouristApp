# API contract

Prefix: `/api/v1`. Swagger is available at `/docs`.

Authentication: `Authorization: Bearer <access_token>`. Admin routes validate `role=admin` server-side.

Important routes:

- `POST /auth/signup`
- `POST /auth/login`
- `POST /auth/refresh`
- `POST /auth/logout`
- `GET /auth/me`
- `POST /devices/register`
- `POST /locations/ingest`
- `POST /risk/calculate`
- `POST /sos`
- `GET /sos/mine`
- `POST /experiments/records`
- `POST /experiments/admin/{experiment_no}/run`
- `GET /admin/dashboard`
- `GET /communications/admin`
- `POST /communications/admin/{event_id_public}/retry`
- `POST /sos/admin/{event_id_public}/resolve`
