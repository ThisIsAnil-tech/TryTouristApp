# Intelligent Tourist Safety App (Phase 2)

This is the Flutter Android mobile client for the edge-based tourist safety system.

## Setup & Run Instructions

1. **Install Flutter**: Make sure Flutter is installed and you are on the `stable` channel.
2. **Dependencies**: From the `mobile` directory, run:
   ```bash
   flutter pub get
   ```
3. **Environment Configuration**: You can run the app with injected variables:
   ```bash
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1 --dart-define=ENABLE_DEMO_MODE=true
   ```

## Android Permissions

This app requires specific Android permissions to function. These are handled gracefully in the app using the `permission_handler` package, but ensure your `android/app/src/main/AndroidManifest.xml` (once generated/configured) includes:

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission android:name="android.permission.RECORD_AUDIO" />
<uses-permission android:name="android.permission.BLUETOOTH" />
<uses-permission android:name="android.permission.BLUETOOTH_ADMIN" />
<uses-permission android:name="android.permission.BLUETOOTH_ADVERTISE" />
<uses-permission android:name="android.permission.BLUETOOTH_CONNECT" />
<uses-permission android:name="android.permission.BLUETOOTH_SCAN" />
```

## Features Implemented
- Clean Architecture (Riverpod + GoRouter + Dio).
- Offline Outbox for guaranteed experiment/SOS telemetry delivery.
- GPS Anomaly detection pipeline (Geolocator).
- Mesh Orchestrator Fallback (Internet -> SMS -> Mesh).
- Audio Pipeline Mockup (TFLite integration ready).
- Secure Token Storage (EncryptedSharedPreferences).
