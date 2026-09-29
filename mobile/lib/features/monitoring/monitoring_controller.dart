import 'dart:async';

import 'package:battery_plus/battery_plus.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:geolocator/geolocator.dart';

import '../../core/network/api_client.dart';
import '../communication/communication_controller.dart';
import '../communication/emergency_packet.dart';
import '../communication/sms_gateway.dart';
import '../devices/device_service.dart';
import '../edge_ai/audio_monitor.dart';
import '../edge_ai/tflite_service.dart';
import '../emergency/sos_decision_pipeline.dart';
import '../experiments/telemetry_service.dart';
import '../field_tools/field_log.dart';
import '../risk/local_risk_cache.dart';
import 'foreground_monitor.dart';
import 'gps_behavior.dart';

/// Wires the patent's on-device loop together:
/// microphone -> log-mel -> Edge AI ─┐
///                                   ├─> SOS Decision Pipeline -> Communication Controller
/// GPS -> behavioural analysis ──────┘          ^ adaptive threshold from the Local Risk Cache
class MonitoringController {
  MonitoringController._();
  static final MonitoringController instance = MonitoringController._();

  final storage = const FlutterSecureStorage();
  late final ApiClient api = ApiClient(storage);
  final TfliteService tflite = TfliteService();
  late final AudioMonitor audio = AudioMonitor(tflite);
  final GpsBehaviorAnalyzer gps = GpsBehaviorAnalyzer();
  late final LocalRiskCache risk = LocalRiskCache(api);
  late final CommunicationController comms = CommunicationController(api, storage: storage);
  late final SosDecisionPipeline pipeline = SosDecisionPipeline(buildPayload: _buildPayload, dispatch: comms.dispatch, threshold: () => risk.threshold);
  final Battery battery = Battery();
  late final TelemetryService telemetry = TelemetryService(api.dio, storage);

  StreamSubscription<Position>? positionSub;
  Timer? _stoppageTimer;
  Position? lastPosition;
  DateTime? monitoringStartedAt;
  int? monitoringBatteryStartPct;
  String? monitoringDeviceIdHash;
  String locationStatus = 'Waiting';
  String audioStatus = 'Model not loaded';
  String? lastLabel;
  bool active = false;
  // Battery experiment modes (Field tools): switch sensors off to isolate their cost. Normal use keeps both on.
  bool gpsEnabled = true;
  bool meshEnabled = true;
  bool _initialised = false;
  final List<String> log = [];
  void Function()? onLocationUpdated;
  void Function()? onChanged;

  void _notify() {
    onChanged?.call();
    onLocationUpdated?.call();
  }

  void _log(String message) {
    log.insert(0, '${DateTime.now().toIso8601String().substring(11, 19)}  $message');
    if (log.length > 50) log.removeLast();
    _notify();
  }

  Future<void> initialize() async {
    if (_initialised) return;
    _initialised = true;
    try {
      await tflite.load();
      audioStatus = 'Model loaded';
    } catch (e) {
      audioStatus = 'Model unavailable';
      _log('Audio model failed to load: $e');
    }
    await risk.load();
    pipeline.onChanged = _notify;
    comms.onLog = _log;
    comms.mesh.onChanged = _notify;
    comms.mesh.onTrace = (r) => FieldLog.add(7, 'mesh_trace', r);
    await SmsGateway.instance.attach(api);
    comms.mesh.onForward = (r) => FieldLog.add(7, 'mesh_forward', r);
    audio.onPrediction = (p) {
      lastLabel = p.topLabel;
      audioStatus = 'Listening · ${p.topLabel} ${(p.probabilities[p.topIndex] * 100).toStringAsFixed(0)}%';
      pipeline.onAudioConfidence(p.distressConfidence, p.distressLabel);
    };
    audio.onError = (e) => _log('Audio error: $e');
    _notify();
  }

  /// Device registration also provisions the offline credentials (signing key, SMS gateway).
  Future<String> _ensureDevice() async {
    try {
      return await DeviceService(api: api, storage: storage).registerCurrentDevice();
    } catch (e) {
      final cached = await storage.read(key: 'device_id_hash');
      if (cached != null && await storage.read(key: 'mesh_key') != null) return cached; // offline: reuse last registration
      rethrow;
    }
  }

  Future<void> start() async {
    if (active) return;
    await initialize();
    final permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
      throw StateError('Location permission required');
    }
    final deviceId = await _ensureDevice();
    monitoringBatteryStartPct = await battery.batteryLevel;
    monitoringStartedAt = DateTime.now().toUtc();
    monitoringDeviceIdHash = deviceId;
    await ForegroundMonitor.start();
    gps.reset();
    if (gpsEnabled) {
      positionSub = Geolocator.getPositionStream(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, distanceFilter: 5),
      ).listen(_onPosition, onError: (Object e) => _log('GPS error: $e'));
      // The stream is silent while the tourist is stationary, so stoppage is also checked on a timer.
      _stoppageTimer = Timer.periodic(const Duration(seconds: 30), (_) => _checkStoppage());
    }
    if (tflite.interpreter != null) {
      try {
        await audio.start();
        audioStatus = 'Listening';
      } catch (e) {
        audioStatus = 'Microphone unavailable';
        _log('Audio monitoring not started: $e');
      }
    }
    await comms.start(withMesh: meshEnabled);
    active = true;
    _log('Monitoring started');
  }

  Future<void> _onPosition(Position p) async {
    lastPosition = p;
    locationStatus = '${p.latitude.toStringAsFixed(5)}, ${p.longitude.toStringAsFixed(5)}';
    final reason = gps.addFix(p.latitude, p.longitude, DateTime.now(), riskScore: risk.usableScore);
    if (reason != null) _raiseGps(reason);
    if (risk.needsRefresh(p.latitude, p.longitude)) {
      if (await risk.refresh(p.latitude, p.longitude)) _log('Zone risk ${risk.current!.level} (${risk.current!.score.toStringAsFixed(0)}), threshold ${risk.threshold}');
    }
    _notify();
    final deviceId = monitoringDeviceIdHash;
    if (deviceId == null) return;
    try {
      await api.dio.post('/locations/ingest', data: {
        'device_id_hash': deviceId,
        'lat': p.latitude,
        'lon': p.longitude,
        'accuracy_m': p.accuracy,
        'speed_mps': p.speed < 0 ? null : p.speed,
        'heading_deg': p.heading < 0 ? null : p.heading,
        'recorded_at': DateTime.now().toUtc().toIso8601String(),
      });
    } catch (_) {} // offline: on-device analysis above still runs
  }

  void _checkStoppage() {
    final reason = gps.evaluate(DateTime.now(), riskScore: risk.usableScore);
    if (reason != null) _raiseGps(reason);
  }

  void _raiseGps(String reason) {
    _log('GPS anomaly: $reason');
    pipeline.onGpsAnomaly(reason);
  }

  Future<Position?> _currentPosition() async {
    try {
      return await Geolocator.getCurrentPosition(locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 8)));
    } catch (_) {
      return lastPosition ?? await Geolocator.getLastKnownPosition();
    }
  }

  Future<EmergencyPayload> _buildPayload({required String trigger, double? confidence, String? label, bool gpsAnomaly = false, String? gpsReason}) async {
    final p = (trigger == 'manual' || lastPosition == null) ? await _currentPosition() : lastPosition;
    if (p == null) throw StateError('No location fix available');
    final deviceId = monitoringDeviceIdHash ?? await storage.read(key: 'device_id_hash') ?? await _ensureDevice();
    final userId = await storage.read(key: 'user_id');
    if (userId == null) throw StateError('Start monitoring once while online to provision this device');
    final payload = EmergencyPayload(
      clientEventId: EmergencyPayload.newEventId(), userId: userId, deviceIdHash: deviceId, trigger: trigger,
      lat: p.latitude, lon: p.longitude, createdAt: DateTime.now().toUtc(), confidence: confidence, gpsAnomaly: gpsAnomaly,
      gpsReason: gpsReason, label: label, localRiskScore: risk.usableScore,
    );
    _log('SOS ${payload.clientEventId.substring(0, 8)} ($trigger) dispatching');
    return payload;
  }

  /// Field experiments A9/A10: a real SOS marked as a test, optionally forced onto one tier; emergency
  /// contacts are NOT messaged. The per-stage timeline is stored in the field log.
  Future<DispatchResult> testSos({String? onlyTier}) async {
    await initialize();
    if (await storage.read(key: 'user_id') == null) await _ensureDevice();
    final payload = await _buildPayload(trigger: 'manual');
    final startedAt = DateTime.now().toUtc();
    final result = await comms.dispatch(payload, onlyTier: onlyTier, notifyContacts: false);
    await FieldLog.add(12, 'sos_tier_timing', {
      'only_tier': onlyTier ?? 'auto (internet -> sms -> mesh)',
      'client_event_id': payload.clientEventId,
      'phone_start_utc': startedAt.toIso8601String(),
      'result_tier': result.tier,
      'delivered': result.delivered,
      'event_id': result.eventId,
      'timeline': comms.lastTimeline,
    });
    _log('TEST ${result.describe()}');
    return result;
  }

  /// Builds a signed EG1 packet for a test SOS (SMS timing experiment A8).
  Future<(EmergencyPayload, String?)> testPacket() async {
    await initialize();
    if (await storage.read(key: 'user_id') == null) await _ensureDevice();
    final payload = await _buildPayload(trigger: 'manual');
    return (payload, await comms.packetFor(payload));
  }

  Future<DispatchResult> manualSos() async {
    await initialize();
    if (await storage.read(key: 'user_id') == null) await _ensureDevice();
    final result = await pipeline.manual();
    _log(result.describe());
    return result;
  }

  Future<void> stop() async {
    await positionSub?.cancel();
    positionSub = null;
    _stoppageTimer?.cancel();
    pipeline.cancelPending();
    await audio.stop();
    await comms.stop();
    await ForegroundMonitor.stop();
    active = false;
    audioStatus = tflite.interpreter != null ? 'Paused' : audioStatus;
    _log('Monitoring stopped');
    final startedAt = monitoringStartedAt;
    final startPct = monitoringBatteryStartPct;
    final deviceId = monitoringDeviceIdHash;
    monitoringStartedAt = null;
    monitoringBatteryStartPct = null;
    if (startedAt == null || startPct == null || deviceId == null) return;
    final elapsed = DateTime.now().toUtc().difference(startedAt).inMilliseconds;
    if (elapsed <= 0) return;
    try {
      await telemetry.recordBatterySession(
        batteryStartPct: startPct,
        batteryEndPct: await battery.batteryLevel,
        durationHours: elapsed / 3600000,
        deviceIdHash: deviceId,
      );
    } catch (_) {
      // Monitoring has stopped; a telemetry upload failure must not keep GPS active.
    }
  }
}
