db = db.getSiblingDB('tourist_safety');

// Create collections
db.createCollection('users');
db.createCollection('emergency_contacts');
db.createCollection('sessions');
db.createCollection('risk_zones');
db.createCollection('risk_observations');
db.createCollection('weather_observations');
db.createCollection('news_observations');
db.createCollection('historical_incidents');
db.createCollection('mobile_devices');
db.createCollection('location_events');
db.createCollection('audio_inference_events');
db.createCollection('sos_events');
db.createCollection('communication_attempts');
db.createCollection('mesh_nodes');
db.createCollection('mesh_routes');
db.createCollection('experiment_runs');
db.createCollection('experiment_records');
db.createCollection('admin_actions');
db.createCollection('api_request_audit');
db.createCollection('system_settings');

// Create indexes
db.users.createIndex({ "email_normalized": 1 }, { unique: true });
db.users.createIndex({ "phone_e164": 1 }, { unique: true, sparse: true });
db.sessions.createIndex({ "expires_at": 1 }, { expireAfterSeconds: 0 });
db.location_events.createIndex({ "user_id": 1, "timestamp": -1 });
db.location_events.createIndex({ "location": "2dsphere" });
db.sos_events.createIndex({ "event_id_public": 1 }, { unique: true });
db.sos_events.createIndex({ "user_id": 1 });
db.sos_events.createIndex({ "status": 1 });
db.experiment_records.createIndex({ "experiment_run_id": 1 });
db.experiment_runs.createIndex({ "experiment_no": 1 });
db.api_request_audit.createIndex({ "created_at": 1 }, { expireAfterSeconds: 2592000 }); // 30 days
db.communication_attempts.createIndex({ "sos_event_id": 1 });
db.communication_attempts.createIndex({ "provider_message_id": 1 }, { sparse: true });
