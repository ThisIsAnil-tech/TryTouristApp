import 'package:dio/dio.dart';
import 'package:flutter/material.dart';

import '../monitoring/monitoring_controller.dart';

/// Emergency identity (encrypted server-side, hash recorded on the ledger) and
/// emergency contacts (also cached on the phone for offline SMS alerts).
class EmergencyProfilePage extends StatefulWidget {
  const EmergencyProfilePage({super.key});
  @override
  State<EmergencyProfilePage> createState() => _EmergencyProfilePageState();
}

class _EmergencyProfilePageState extends State<EmergencyProfilePage> {
  static const _fields = {
    'full_name': 'Full name',
    'date_of_birth': 'Date of birth (YYYY-MM-DD)',
    'nationality': 'Nationality',
    'passport_or_id_number': 'Passport / ID number',
    'blood_group': 'Blood group',
    'allergies': 'Allergies',
    'medical_conditions': 'Medical conditions',
    'medications': 'Medications',
    'emergency_notes': 'Notes for responders',
  };
  final _api = MonitoringController.instance.api;
  final Map<String, TextEditingController> _c = {for (final k in _fields.keys) k: TextEditingController()};
  final _contactName = TextEditingController(), _contactPhone = TextEditingController(), _contactRel = TextEditingController();
  List<Map<String, dynamic>> contacts = [];
  String? identityHash;
  bool? onChain;
  int? version;
  bool loading = true, saving = false;
  String message = '';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final r = await _api.dio.get('/identity/me');
      final record = Map<String, dynamic>.from(r.data['record'] as Map);
      for (final e in _c.entries) {
        e.value.text = (record[e.key] as String?) ?? '';
      }
      identityHash = r.data['identity_hash'] as String?;
      onChain = r.data['on_chain'] as bool?;
      version = r.data['version'] as int?;
    } on DioException catch (e) {
      if (e.response?.statusCode != 404) message = 'Could not load profile: ${e.message}';
    }
    try {
      contacts = List<Map<String, dynamic>>.from((await _api.dio.get('/users/me/contacts')).data as List);
    } catch (_) {}
    if (mounted) setState(() => loading = false);
  }

  Future<void> _save() async {
    if (_c['full_name']!.text.trim().length < 2) {
      setState(() => message = 'Full name is required');
      return;
    }
    setState(() => saving = true);
    try {
      final data = {for (final e in _c.entries) if (e.value.text.trim().isNotEmpty) e.key: e.value.text.trim()};
      final r = await _api.dio.put('/identity/me', data: data);
      identityHash = r.data['identity_hash'] as String?;
      version = r.data['version'] as int?;
      onChain = true;
      message = 'Saved. Encrypted record v$version; hash recorded in ledger block ${r.data['block_index']}.';
    } on DioException catch (e) {
      message = 'Save failed: ${e.response?.data ?? e.message}';
    }
    if (mounted) setState(() => saving = false);
  }

  Future<void> _addContact() async {
    try {
      await _api.dio.post('/users/me/contacts', data: {'name': _contactName.text.trim(), 'phone': _contactPhone.text.trim(), 'relationship': _contactRel.text.trim()});
      _contactName.clear();
      _contactPhone.clear();
      _contactRel.clear();
      contacts = List<Map<String, dynamic>>.from((await _api.dio.get('/users/me/contacts')).data as List);
      await MonitoringController.instance.comms.refreshContactsCache();
      setState(() => message = 'Contact added');
    } on DioException catch (e) {
      setState(() => message = 'Could not add contact: ${e.response?.data ?? e.message}');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Emergency profile')),
      body: loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(padding: const EdgeInsets.all(18), children: [
              const Text(
                'Encrypted with AES-256-GCM before storage. Only a hash is written to the ledger. Verified responders can decrypt it only during your active emergency; access is revoked and the record re-keyed when the emergency closes.',
                style: TextStyle(fontSize: 12, color: Colors.white60),
              ),
              if (identityHash != null)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Text('Identity hash v$version: ${identityHash!.substring(0, 16)}… ${onChain == true ? '(verified on ledger)' : '(NOT on ledger)'}',
                      style: const TextStyle(fontSize: 12)),
                ),
              const SizedBox(height: 12),
              for (final e in _fields.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: TextField(controller: _c[e.key], decoration: InputDecoration(labelText: e.value), maxLines: e.key.contains('notes') || e.key.contains('conditions') ? 3 : 1),
                ),
              FilledButton(onPressed: saving ? null : _save, child: Text(saving ? 'Saving…' : 'Save emergency identity')),
              const SizedBox(height: 28),
              const Text('Emergency contacts', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
              const Text('They receive SMS alerts, including directly from your phone when there is no internet.', style: TextStyle(fontSize: 12, color: Colors.white60)),
              for (final c in contacts) ListTile(leading: const Icon(Icons.person_outline), title: Text('${c['name']}'), subtitle: Text('${c['phone']} · ${c['relationship']}')),
              TextField(controller: _contactName, decoration: const InputDecoration(labelText: 'Name')),
              TextField(controller: _contactPhone, decoration: const InputDecoration(labelText: 'Phone (+country code)'), keyboardType: TextInputType.phone),
              TextField(controller: _contactRel, decoration: const InputDecoration(labelText: 'Relationship')),
              const SizedBox(height: 8),
              OutlinedButton(onPressed: _addContact, child: const Text('Add contact')),
              if (message.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 16), child: Text(message)),
            ]),
    );
  }
}
