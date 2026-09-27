# Edge Guard — RUN GUIDE

This file explains how to run the complete Edge Guard project:

* FastAPI backend
* MongoDB
* Redis
* React admin dashboard
* Flutter Android application
* Swagger API documentation
* Admin account creation
* Android emulator testing
* Physical Android phone testing
* Debug APK
* Release APK
* Split APKs
* Android App Bundle (AAB)
* Research experiment execution
* Basic troubleshooting

---

# 1. PROJECT STRUCTURE

Run all commands from the project root:

```text
TryTouristApp/
├── backend/
├── frontend/
├── mobile/
├── docs/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

# 2. REQUIRED SOFTWARE

Install these before starting.

## Required

```text
Docker Desktop
Git
Flutter SDK
Android Studio
Android SDK
Java/JDK compatible with your Flutter/Android toolchain
```

For Flutter development verify:

```bash
flutter doctor
```

Fix all Android-related problems shown by `flutter doctor`.

Verify Docker:

```bash
docker --version
docker compose version
```

---

# 3. WINDOWS POWERHELL NOTES

The commands below work from PowerShell.

Go to the project:

```powershell
cd path\to\TryTouristApp
```

Example:

```powershell
cd C:\Projects\TryTouristApp
```

---

# 4. CREATE THE ENVIRONMENT FILE

The repository intentionally does not contain a real `.env`.

Copy:

```text
.env.example
```

to:

```text
.env
```

PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

---

# 5. EDIT `.env`

Open:

```text
.env
```

At minimum change:

```env
MONGO_ROOT_PASSWORD=REPLACE_WITH_A_RANDOM_PASSWORD

JWT_SECRET_KEY=CHANGE_THIS_TO_A_LONG_RANDOM_SECRET

MESH_GATEWAY_SHARED_SECRET=CHANGE_THIS_TO_ANOTHER_LONG_RANDOM_SECRET

SEED_ADMIN_EMAIL=admin@example.com
SEED_ADMIN_PASSWORD=REPLACE_WITH_STRONG_ADMIN_PASSWORD
SEED_ADMIN_NAME=System Administrator
```

Example:

```env
MONGO_ROOT_USERNAME=appadmin
MONGO_ROOT_PASSWORD=Use-A-Long-Random-Password-Here

JWT_SECRET_KEY=Use-A-Very-Long-Random-JWT-Secret-Here

MESH_GATEWAY_SHARED_SECRET=Use-Another-Long-Random-Mesh-Secret

SEED_ADMIN_EMAIL=admin@example.com
SEED_ADMIN_PASSWORD=Use-A-Strong-Admin-Password
SEED_ADMIN_NAME=System Administrator
```

Do NOT commit `.env`.

The repository contains `.gitignore` for this purpose.

---

# 6. OPTIONAL EXTERNAL API KEYS

The backend supports:

```text
OpenWeather
NewsAPI
Twilio
```

These are optional for initial startup.

In `.env`:

```env
OPENWEATHER_API_KEY=
NEWS_API_KEY=

TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
```

You can initially leave them empty.

The application can still be started for backend/admin development.

For actual communication/environment experiments, configure the required service credentials.

---

# 7. START COMPLETE DOCKER STACK

From:

```text
TryTouristApp/
```

run:

```powershell
docker compose up --build
```

This starts:

```text
MongoDB
Redis
FastAPI backend
React admin dashboard
```

Expected services:

```text
mongodb
redis
backend
frontend
```

Keep this terminal running.

---

# 8. RUN IN BACKGROUND

Instead of keeping logs attached:

```powershell
docker compose up --build -d
```

Check containers:

```powershell
docker compose ps
```

Expected:

```text
mongodb
redis
backend
frontend
```

View logs:

```powershell
docker compose logs -f
```

Backend only:

```powershell
docker compose logs -f backend
```

Frontend only:

```powershell
docker compose logs -f frontend
```

MongoDB:

```powershell
docker compose logs -f mongodb
```

Redis:

```powershell
docker compose logs -f redis
```

---

# 9. BACKEND SWAGGER

Open:

```text
http://localhost:8000/docs
```

Alternative:

```text
http://localhost:8000/redoc
```

OpenAPI JSON:

```text
http://localhost:8000/openapi.json
```

The Swagger page is the main place to manually test backend APIs.

---

# 10. BACKEND HEALTH CHECKS

Live health:

```text
http://localhost:8000/health/live
```

Expected:

```json
{
  "status": "ok"
}
```

Readiness:

```text
http://localhost:8000/health/ready
```

This should report MongoDB and Redis connectivity.

Example structure:

```json
{
  "status": "ready",
  "mongodb": true,
  "redis": true
}
```

If status is:

```text
degraded
```

check Docker logs.

---

# 11. BACKEND ROOT CHECK

Open:

```text
http://localhost:8000/
```

Expected response contains:

```json
{
  "name": "...",
  "docs": "/docs",
  "blockchain": false
}
```

Blockchain is intentionally disabled/removed from this project.

---

# 12. CREATE THE ADMIN ACCOUNT

The backend includes:

```text
backend/scripts/seed_admin.py
```

After Docker services are running:

```powershell
docker compose exec backend python scripts/seed_admin.py
```

Expected:

```text
Admin seed complete
```

The email/password used are the values from:

```env
SEED_ADMIN_EMAIL
SEED_ADMIN_PASSWORD
```

---

# 13. OPEN ADMIN DASHBOARD

Open:

```text
http://localhost:5173
```

Login with:

```text
SEED_ADMIN_EMAIL
SEED_ADMIN_PASSWORD
```

Example:

```text
Email:
admin@example.com

Password:
<your .env password>
```

---

# 14. ADMIN DASHBOARD ROUTES

The React application contains the main admin areas:

```text
/
 /login
 /dashboard
 /tourists
 /sos
 /communications
 /experiments
 /settings
```

The dashboard must obtain operational data from backend APIs.

Do not manually type research numbers into the frontend.

---

# 15. DATABASE

MongoDB is exposed locally on:

```text
mongodb://localhost:27017
```

Redis:

```text
redis://localhost:6379
```

The backend inside Docker connects to the Docker services using:

```text
mongodb
redis
```

Do not change the Docker-internal hostnames to `localhost`.

---

# 16. RESET THE DATABASE COMPLETELY

WARNING:

This deletes the Docker MongoDB and Redis volumes.

Use only when you intentionally want a fresh development environment.

```powershell
docker compose down -v
```

Then:

```powershell
docker compose up --build
```

After startup, recreate the admin:

```powershell
docker compose exec backend python scripts/seed_admin.py
```

---

# 17. STOP SERVICES

Stop containers:

```powershell
docker compose down
```

Stop and remove persistent volumes:

```powershell
docker compose down -v
```

Do NOT use `-v` casually because it removes MongoDB/Redis development data.

---

# 18. FLUTTER SETUP

Open another terminal.

Go to:

```powershell
cd mobile
```

Verify Flutter:

```powershell
flutter doctor
```

Install dependencies:

```powershell
flutter pub get
```

Check dependencies:

```powershell
flutter pub deps
```

---

# 19. CHECK FLUTTER CODE

Run:

```powershell
flutter analyze
```

Fix all errors before treating the mobile application as a research-ready build.

---

# 20. RUN FLUTTER TESTS

```powershell
flutter test
```

For verbose output:

```powershell
flutter test -r expanded
```

---

# 21. ANDROID EMULATOR

Start an Android emulator from Android Studio.

Check the device:

```powershell
flutter devices
```

Example:

```text
sdk gphone64 x86_64
```

---

# 22. ANDROID EMULATOR API ADDRESS

The mobile application currently defaults to:

```text
http://10.0.2.2:8000/api/v1
```

This is intentional.

For the standard Android emulator:

```text
10.0.2.2
```

points to the host computer.

Therefore you normally do NOT need to modify the source code for emulator testing.

Run:

```powershell
flutter run
```

---

# 23. RUN MOBILE APP ON EMULATOR

From:

```text
TryTouristApp/mobile
```

run:

```powershell
flutter run
```

Or specify the device:

```powershell
flutter devices
flutter run -d <DEVICE_ID>
```

---

# 24. PHYSICAL ANDROID PHONE

For a real phone, `10.0.2.2` is NOT the correct address.

Your phone must be able to reach the computer running Docker.

First find your computer's LAN IP.

Windows:

```powershell
ipconfig
```

Look for the active adapter's IPv4 address.

Example:

```text
192.168.1.25
```

Your phone and computer should normally be on the same LAN/Wi-Fi network.

The backend is published by Docker on:

```text
8000
```

Therefore the phone should use:

```text
http://192.168.1.25:8000/api/v1
```

Replace:

```text
192.168.1.25
```

with your real LAN IP.

---

# 25. RUN MOBILE APP WITH PHYSICAL PHONE API URL

Do NOT hardcode the LAN IP into the Dart source.

Use:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.1.25:8000/api/v1
```

Replace the IP.

Example:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.1.25:8000/api/v1
```

---

# 26. ANDROID PHONE USB DEBUGGING

On the Android phone:

```text
Developer Options
    ↓
USB debugging
    ↓
ON
```

Connect USB.

Then:

```powershell
flutter devices
```

The phone should appear.

Then:

```powershell
flutter run -d <PHONE_DEVICE_ID> --dart-define=API_BASE_URL=http://YOUR-PC-IP:8000/api/v1
```

---

# 27. WINDOWS FIREWALL

If the physical phone cannot connect to:

```text
YOUR-PC-IP:8000
```

check Windows Firewall.

The backend is exposed through Docker on port:

```text
8000
```

You need inbound LAN access to that port for physical-device testing.

Do not expose the development backend directly to the public Internet.

---

# 28. TEST THE BACKEND FROM PHONE NETWORK

From a browser on the phone, test:

```text
http://YOUR-PC-IP:8000/health/live
```

Example:

```text
http://192.168.1.25:8000/health/live
```

If this does not open:

```text
Flutter cannot reach the backend
```

Fix network/firewall first.

---

# 29. BUILD DEBUG APK

From:

```powershell
cd mobile
```

run:

```powershell
flutter build apk --debug
```

APK location:

```text
mobile/build/app/outputs/flutter-apk/app-debug.apk
```

You can copy this APK to an Android device for testing.

---

# 30. BUILD RELEASE APK

For a normal release APK:

```powershell
flutter build apk --release
```

APK:

```text
mobile/build/app/outputs/flutter-apk/app-release.apk
```

IMPORTANT:

The default API configuration is designed around:

```text
10.0.2.2
```

for emulator use.

For a physical phone build, pass the real backend URL:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=http://YOUR-PC-IP:8000/api/v1
```

Example:

```powershell
flutter build apk --release --dart-define=API_BASE_URL=http://192.168.1.25:8000/api/v1
```

---

# 31. BUILD SPLIT APKs

To create architecture-specific APK files:

```powershell
flutter build apk --release --split-per-abi
```

Outputs are normally under:

```text
mobile/build/app/outputs/flutter-apk/
```

Common outputs include:

```text
app-arm64-v8a-release.apk
app-armeabi-v7a-release.apk
app-x86_64-release.apk
```

For most modern physical Android phones, the ARM64 build is usually the relevant one.

---

# 32. BUILD ANDROID APP BUNDLE

For Play Store submission:

```powershell
flutter build appbundle --release
```

Output:

```text
mobile/build/app/outputs/bundle/release/app-release.aab
```

AAB is the preferred Google Play distribution format.

---

# 33. BUILD RELEASE AAB FOR PHYSICAL/BACKEND TESTING

Use:

```powershell
flutter build appbundle --release --dart-define=API_BASE_URL=http://YOUR-BACKEND-HOST:8000/api/v1
```

For a publicly deployed HTTPS backend:

```powershell
flutter build appbundle --release --dart-define=API_BASE_URL=https://your-domain.example.com/api/v1
```

Do not place secret API keys inside Flutter.

---

# 34. INSTALL APK WITH ADB

Check device:

```powershell
adb devices
```

Install debug APK:

```powershell
adb install -r build/app/outputs/flutter-apk/app-debug.apk
```

From the mobile directory:

```powershell
adb install -r .\build\app\outputs\flutter-apk\app-debug.apk
```

Install release:

```powershell
adb install -r .\build\app\outputs\flutter-apk\app-release.apk
```

---

# 35. VIEW ANDROID LOGS

Use:

```powershell
adb logcat
```

Flutter filtered logs:

```powershell
flutter logs
```

When debugging authentication, GPS, audio or TFLite problems, keep logs open.

---

# 36. MOBILE LOGIN

The backend admin login is separate from the mobile login.

The mobile application uses:

```text
POST /api/v1/auth/login
```

Use a user account created through:

```text
POST /api/v1/auth/signup
```

Swagger:

```text
http://localhost:8000/docs
```

Open:

```text
Authentication
    ↓
POST /auth/signup
```

Create a normal user.

Then use those credentials in the mobile application.

---

# 37. ADMIN VS TOURIST USERS

Do not use the admin account for normal tourist testing.

Recommended:

```text
Admin:
admin@example.com

Tourist:
tourist1@example.com

Tourist:
tourist2@example.com
```

Keep roles separate.

The backend must determine permissions from the authenticated server-side user record.

---

# 38. REGISTER THE MOBILE DEVICE

After mobile authentication, the application can register its device through:

```text
POST /api/v1/devices/register
```

The application derives a hashed device identifier rather than sending a raw platform identifier as the application identity.

---

# 39. TEST GPS

Grant Android permissions:

```text
Location
```

and start monitoring from the mobile application.

The mobile application sends location information to:

```text
POST /api/v1/locations/ingest
```

Do not treat a few manually generated GPS points as a research experiment.

For Experiment 2, collect a controlled dataset with:

```text
timestamp
latitude
longitude
accuracy
speed
heading
ground-truth state
```

---

# 40. TEST SOS

The mobile application uses the SOS API.

Test first in development.

A test SOS should create:

```text
SOS event
communication attempts
timestamps
status
risk information
location
```

Then inspect the admin dashboard.

---

# 41. TEST SWAGGER AUTHENTICATED ENDPOINTS

Open:

```text
http://localhost:8000/docs
```

Authenticate using:

```text
POST /auth/login
```

Copy:

```text
access_token
```

Then use Swagger's authorization mechanism.

Enter:

```text
Bearer YOUR_ACCESS_TOKEN
```

Test protected endpoints.

---

# 42. TEST ADMIN ENDPOINTS

Admin-only endpoints require an authenticated administrator.

Use:

```text
admin@example.com
```

or your configured administrator.

Do NOT trust the frontend to decide whether someone is an admin.

The backend performs authorization.

---

# 43. EXPERIMENT CATALOG

Experiment list:

```text
GET /api/v1/experiments/catalog
```

Swagger:

```text
http://localhost:8000/docs
```

This should expose the 15 experiments:

```text
1  Distress sound detection
2  GPS anomaly detection
3  Environmental risk score
4  Emergency decision engine
5  Internet alerts
6  SMS alert
7  Mesh communication
8  Secure authentication
9  Mobile app performance
10 Edge AI
11 Battery analysis
12 End-to-end emergency response
13 Field test
14 Scalability
15 Overall system
```

---

# 44. RUN AN EXPERIMENT

Admin endpoint:

```text
POST /api/v1/experiments/admin/{experiment_no}/run
```

Example:

```text
POST /api/v1/experiments/admin/1/run
```

Optional query parameters:

```text
model_version
dataset_version
```

Example:

```text
POST /api/v1/experiments/admin/1/run?model_version=v1.0&dataset_version=v1
```

---

# 45. IMPORTANT EXPERIMENT RULE

The experiment system must NOT generate fake metrics.

If required records are missing:

```text
status = not_ready
```

is expected.

Do NOT publish such a run as a research result.

A valid completed experiment should have:

```text
real measurements
dataset/version information
configuration
metrics
baseline comparison
timestamps
run ID
stored MongoDB records
```

---

# 46. VIEW EXPERIMENT RUNS

Admin endpoint:

```text
GET /api/v1/experiments/admin/runs
```

This returns the MongoDB-backed experiment run records.

---

# 47. EXPERIMENT DASHBOARD DATA

For a specific experiment:

```text
GET /api/v1/experiments/admin/dashboard/{experiment_no}
```

Example:

```text
GET /api/v1/experiments/admin/dashboard/1
```

This returns information such as:

```text
latest_run
record_count
```

The React dashboard consumes these backend results.

---

# 48. EXPERIMENT 1 — AUDIO

Experiment 1 requires actual records containing information such as:

```text
ground_truth
prediction
confidence
latency
model version
dataset version
```

Use your trained model and real dataset.

Do not use fabricated fallback arrays.

---

# 49. EXPERIMENT 2 — GPS

Collect real route telemetry.

Required conceptually:

```text
planned route
actual route
anomaly ground truth
detected anomaly
timestamps
```

Calculate:

```text
detection accuracy
false alarm rate
```

and compare with the fixed-threshold baseline.

---

# 50. EXPERIMENT 3 — ENVIRONMENTAL RISK

Collect:

```text
weather
news signal
historical incidents
risk score
ground truth
```

The risk engine must persist the calculation inputs/results.

Metrics:

```text
MAE
RMSE
classification accuracy
```

---

# 51. EXPERIMENT 4 — DECISION ENGINE

Test combinations such as:

```text
audio only
GPS only
audio + GPS
high risk
medium risk
low risk
manual SOS
```

Persist each decision.

Calculate:

```text
precision
recall
false positives
false negatives
```

---

# 52. EXPERIMENT 5 — INTERNET ALERTS

Measure:

```text
attempt timestamp
sent timestamp
delivery timestamp if available
success/failure
latency
```

Do not manually type delivery times.

---

# 53. EXPERIMENT 6 — SMS

Requires configured Twilio credentials.

Configure:

```env
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
```

Use the SMS service.

Record:

```text
message SID
attempt timestamp
provider response
status callback
delivery status
latency
```

---

# 54. TWILIO WEBHOOK

Expose:

```text
POST /api/v1/webhooks/twilio/status
```

For real external Twilio callbacks, your development backend must be reachable by Twilio.

Do not use:

```text
localhost
```

for a public Twilio webhook.

Use a secure HTTPS tunnel or deployed HTTPS backend for real webhook tests.

---

# 55. EXPERIMENT 7 — MESH

Use:

```text
POST /api/v1/mesh/relay
```

with the configured mesh gateway authentication.

Record:

```text
message ID
hop count
latency
relay node
gateway
delivery status
```

Mesh results must be stored in MongoDB.

---

# 56. EXPERIMENT 8 — SECURE AUTHENTICATION

Blockchain is NOT used.

The experiment evaluates:

```text
JWT authentication
password hashing
RBAC
server-side authorization
session/refresh handling
```

Measure:

```text
authentication latency
authorized request success
unauthorized request rejection
```

---

# 57. EXPERIMENT 9 — MOBILE PERFORMANCE

Measure on a real Android device:

```text
FPS
memory
CPU if available
battery
screen/workload
```

Do not report desktop/emulator numbers as device results without clearly labelling them.

---

# 58. EXPERIMENT 10 — EDGE AI

Before using results in the paper, verify:

```text
model input shape
audio sample rate
preprocessing
labels
output tensor
```

These are configured in:

```text
mobile/lib/features/edge_ai/model_config.dart
```

Current values are placeholders intended to be matched to your trained model.

Do not publish measurements until the model preprocessing is confirmed.

---

# 59. EXPERIMENT 11 — BATTERY

Run the monitoring workload for a controlled duration.

Record:

```text
battery before
battery after
duration
monitoring state
device model
screen state
network state
```

Calculate:

```text
battery drain per hour
```

---

# 60. EXPERIMENT 12 — END-TO-END

Track:

```text
detection
↓
decision
↓
SOS creation
↓
communication attempt
↓
backend receipt
↓
contact notification
↓
delivery confirmation
```

Store timestamps for every stage.

Then calculate:

```text
Total response time =
final delivery timestamp - detection timestamp
```

---

# 61. EXPERIMENT 13 — FIELD TEST

Use real controlled participants/test sessions.

Record:

```text
scenario
participant/session
success/failure
response time
satisfaction
observations
```

Do not store unnecessary personal information.

Use anonymous experiment/session identifiers where possible.

---

# 62. EXPERIMENT 14 — SCALABILITY

Use controlled load testing.

Measure:

```text
request latency
throughput
error rate
concurrent users
```

Run against the backend in a controlled environment.

Do not confuse:

```text
requests per second
```

with:

```text
unique tourists
```

---

# 63. EXPERIMENT 15 — OVERALL

Aggregate valid experiment results.

Do not average unrelated metrics directly.

Store:

```text
accuracy-related metrics
latency metrics
reliability metrics
communication delivery metrics
edge-AI metrics
```

with their definitions.

---

# 64. MONGODB DATA IS THE SOURCE OF TRUTH

The admin dashboard must use:

```text
FastAPI
    ↓
MongoDB
```

for operational and experiment information.

Do not hardcode:

```text
tourist count
SOS count
gateway count
health status
experiment metrics
delivery percentages
risk values
```

inside React.

---

# 65. CHECK DOCKER STATUS

```powershell
docker compose ps
```

All required services should be running.

---

# 66. CHECK BACKEND LOGS

```powershell
docker compose logs -f backend
```

---

# 67. CHECK FRONTEND LOGS

```powershell
docker compose logs -f frontend
```

---

# 68. CHECK MONGODB LOGS

```powershell
docker compose logs -f mongodb
```

---

# 69. CHECK REDIS LOGS

```powershell
docker compose logs -f redis
```

---

# 70. REBUILD ONLY BACKEND

```powershell
docker compose build backend
docker compose up -d backend
```

---

# 71. REBUILD ONLY FRONTEND

```powershell
docker compose build frontend
docker compose up -d frontend
```

---

# 72. FULL CLEAN REBUILD

WARNING: this does not necessarily delete volumes.

```powershell
docker compose down
docker compose build --no-cache
docker compose up -d
```

For a completely clean database:

```powershell
docker compose down -v
docker compose build --no-cache
docker compose up -d
```

Then:

```powershell
docker compose exec backend python scripts/seed_admin.py
```

---

# 73. RUN BACKEND TESTS

From project root:

```powershell
docker compose exec backend pytest -q
```

For verbose output:

```powershell
docker compose exec backend pytest -vv
```

---

# 74. TEST BACKEND PYTHON SYNTAX LOCALLY

Inside backend:

```powershell
python -m compileall app experiments scripts
```

---

# 75. CHECK FLUTTER ANALYSIS

From:

```text
mobile/
```

run:

```powershell
flutter analyze
```

---

# 76. CHECK FLUTTER TESTS

```powershell
flutter test
```

---

# 77. DEBUG MOBILE APPLICATION

```powershell
flutter run -v
```

For a specific device:

```powershell
flutter devices
flutter run -d <DEVICE_ID>
```

---

# 78. RELEASE APK WORKFLOW

Recommended order:

```text
1. Start Docker
2. Verify backend
3. Verify Swagger
4. Seed admin
5. Verify admin dashboard
6. Create tourist account
7. Connect Android device
8. Verify API connectivity
9. flutter analyze
10. flutter test
11. Test login
12. Test GPS
13. Test SOS
14. Test communication
15. Only then build release APK
```

Command:

```powershell
cd mobile
flutter build apk --release --dart-define=API_BASE_URL=http://YOUR-PC-IP:8000/api/v1
```

---

# 79. RELEASE APK LOCATION

```text
mobile/build/app/outputs/flutter-apk/app-release.apk
```

---

# 80. SPLIT APK LOCATION

```text
mobile/build/app/outputs/flutter-apk/
```

---

# 81. AAB LOCATION

```text
mobile/build/app/outputs/bundle/release/app-release.aab
```

---

# 82. NEVER PUT THESE INTO FLUTTER

Never put:

```text
MongoDB password
JWT secret
Twilio auth token
OpenWeather API secret
NewsAPI secret
Mesh gateway secret
backend administrator password
```

into:

```text
Dart source
assets
APK resources
frontend source
Git
```

These belong to the backend environment or secure server configuration.

---

# 83. MODEL FILE

The trained model is located at:

```text
mobile/assets/models/distress_audio_model.tflite
```

Verify that it is included in the Flutter asset list:

```yaml
flutter:
  assets:
    - assets/models/
```

---

# 84. MODEL CONFIGURATION

Before treating Edge AI results as research measurements, verify:

```text
mobile/lib/features/edge_ai/model_config.dart
```

against the actual trained model.

Verify:

```text
input tensor shape
input datatype
sample rate
audio duration
preprocessing
output tensor
labels
normalization
```

Do NOT assume the current example values are correct for your trained model.

---

# 85. DEVELOPMENT URLS

Backend:

```text
http://localhost:8000
```

Swagger:

```text
http://localhost:8000/docs
```

ReDoc:

```text
http://localhost:8000/redoc
```

Live health:

```text
http://localhost:8000/health/live
```

Readiness:

```text
http://localhost:8000/health/ready
```

Admin:

```text
http://localhost:5173
```

MongoDB:

```text
localhost:27017
```

Redis:

```text
localhost:6379
```

---

# 86. MOBILE API URLS

## Android Emulator

```text
http://10.0.2.2:8000/api/v1
```

## Physical Android device

```text
http://YOUR-PC-LAN-IP:8000/api/v1
```

## Deployed HTTPS backend

```text
https://YOUR-DOMAIN/api/v1
```

Use HTTPS for real external deployments.

---

# 87. COMPLETE FIRST-TIME STARTUP

From project root:

```powershell
Copy-Item .env.example .env
```

Edit `.env`.

Then:

```powershell
docker compose up --build -d
```

Check:

```powershell
docker compose ps
```

Check:

```text
http://localhost:8000/health/live
```

Then:

```powershell
docker compose exec backend python scripts/seed_admin.py
```

Open:

```text
http://localhost:8000/docs
```

Then:

```text
http://localhost:5173
```

---

# 88. COMPLETE FLUTTER FIRST-TIME SETUP

```powershell
cd mobile
flutter doctor
flutter pub get
flutter analyze
flutter test
flutter devices
flutter run
```

For a physical phone:

```powershell
flutter run --dart-define=API_BASE_URL=http://YOUR-PC-IP:8000/api/v1
```

---

# 89. COMPLETE RELEASE BUILD

```powershell
cd mobile

flutter clean

flutter pub get

flutter analyze

flutter test

flutter build apk --release --dart-define=API_BASE_URL=http://YOUR-PC-IP:8000/api/v1
```

APK:

```text
build/app/outputs/flutter-apk/app-release.apk
```

---

# 90. COMPLETE PLAY STORE BUILD

```powershell
cd mobile

flutter clean

flutter pub get

flutter analyze

flutter test

flutter build appbundle --release --dart-define=API_BASE_URL=https://YOUR-BACKEND-DOMAIN/api/v1
```

AAB:

```text
build/app/outputs/bundle/release/app-release.aab
```

---

# 91. TROUBLESHOOTING

## Docker says port 8000 is already in use

Find the process using port 8000 and stop it, or change the Docker port mapping.

Current mapping:

```yaml
8000:8000
```

---

## Docker says port 5173 is already in use

Current mapping:

```yaml
5173:5173
```

Stop the conflicting process or change the host-side port.

---

## Backend says MongoDB connection failed

Check:

```powershell
docker compose ps
docker compose logs mongodb
docker compose logs backend
```

Then:

```text
http://localhost:8000/health/ready
```

---

## Backend says Redis unavailable

Check:

```powershell
docker compose logs redis
```

and:

```powershell
docker compose ps
```

---

## Admin page cannot call backend

Verify:

```text
http://localhost:8000/health/live
```

Then check browser developer tools.

Check:

```text
CORS_ALLOWED_ORIGINS
```

in `.env`.

---

## Android emulator cannot call backend

Use:

```text
10.0.2.2
```

not:

```text
localhost
```

Example:

```text
http://10.0.2.2:8000/api/v1
```

---

## Physical phone cannot call backend

Use the computer's LAN IP:

```text
http://192.168.x.x:8000/api/v1
```

Check:

```text
same Wi-Fi/LAN
Windows firewall
Docker port 8000
http://PC-IP:8000/health/live
```

from the phone browser.

---

## Flutter build fails after dependency changes

Run:

```powershell
flutter clean
flutter pub get
flutter analyze
```

Then rebuild.

---

## TFLite inference fails

Check:

```text
model input shape
datatype
audio preprocessing
sample rate
labels
output tensor
```

against:

```text
mobile/lib/features/edge_ai/model_config.dart
```

The model must be validated before research measurements.

---

## SMS does not work

Verify:

```env
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
```

Also verify that the configured Twilio account/number is allowed to send to the test recipient.

For delivery callbacks, the backend webhook must be reachable by Twilio.

---

# 92. RESEARCH SAFETY RULE

Never use:

```text
not_ready
mock
placeholder
demo
synthetic
```

results as real paper measurements unless the methodology explicitly defines the data as synthetic/simulated.

The experiment system is designed so missing required data should prevent a valid completed result.

---

# 93. RESEARCH DATA BACKUP

Before deleting Docker volumes or rebuilding a development database, export/backup your MongoDB experiment data.

Do not run:

```powershell
docker compose down -v
```

after collecting paper measurements unless the data has been backed up.

---

# 94. RECOMMENDED TEST ORDER

Use this exact sequence:

```text
1. MongoDB
2. Redis
3. FastAPI startup
4. /health/live
5. /health/ready
6. Swagger
7. Admin seed
8. Admin login
9. Tourist signup
10. Tourist login
11. Device registration
12. GPS ingestion
13. Risk calculation
14. SOS creation
15. Internet communication
16. SMS
17. Mesh
18. Admin monitoring
19. Experiment records
20. Experiment runs
21. Flutter instrumentation
22. Edge AI validation
23. Full Android testing
24. Research experiments
25. Paper result collection
```

---

# 95. FINAL CHECK BEFORE PAPER RESULTS

Do not start collecting final paper numbers until all of these are true:

```text
[ ] Docker services run
[ ] MongoDB connected
[ ] Redis connected
[ ] Swagger works
[ ] Admin authentication works
[ ] Tourist authentication works
[ ] Server-side authorization works
[ ] Device registration works
[ ] GPS ingestion works
[ ] GPS anomaly detection validated
[ ] Risk engine validated
[ ] Decision engine validated
[ ] Internet alerts tested
[ ] SMS tested
[ ] Mesh tested
[ ] TFLite input/preprocessing verified
[ ] Mobile inference tested
[ ] Mobile telemetry works
[ ] Admin dashboard receives real MongoDB values
[ ] Experiment records are real
[ ] No experiment uses fake fallback metrics
[ ] Experiment runs are reproducible
[ ] Research datasets are versioned
[ ] Results are backed up
```

---

# 96. QUICK COMMAND REFERENCE

## Start everything

```powershell
docker compose up --build -d
```

## Check containers

```powershell
docker compose ps
```

## Logs

```powershell
docker compose logs -f
```

## Seed admin

```powershell
docker compose exec backend python scripts/seed_admin.py
```

## Swagger

```text
http://localhost:8000/docs
```

## Admin

```text
http://localhost:5173
```

## Flutter

```powershell
cd mobile
flutter pub get
flutter analyze
flutter test
flutter run
```

## Debug APK

```powershell
flutter build apk --debug
```

## Release APK

```powershell
flutter build apk --release
```

## Split APKs

```powershell
flutter build apk --release --split-per-abi
```

## AAB

```powershell
flutter build appbundle --release
```

## Stop

```powershell
docker compose down
```

## Full reset

```powershell
docker compose down -v
```

---

# 97. IMPORTANT

For development, the recommended architecture is:

```text
Android Emulator
      │
      │ http://10.0.2.2:8000
      ▼
Host Computer
      │
      ▼
Docker
 ┌───────────────┐
 │ FastAPI        │
 │ MongoDB        │
 │ Redis          │
 │ React Admin    │
 └───────────────┘
```

For a physical Android phone:

```text
Android Phone
      │
      │ Wi-Fi/LAN
      ▼
Host Computer
      │
      ▼
Docker
 ┌───────────────┐
 │ FastAPI        │
 │ MongoDB        │
 │ Redis          │
 └───────────────┘
```

For production/research deployment:

```text
Flutter Android
      │
      │ HTTPS
      ▼
Secure FastAPI deployment
      │
 ┌────┴─────────┐
 ▼              ▼
MongoDB        Redis
      │
      ▼
External integrations
OpenWeather / NewsAPI / Twilio
```

Blockchain is intentionally not part of this system.
