import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../core/network/api_client.dart';
import 'telemetry_service.dart';

class ExperimentsPage extends StatefulWidget {
  const ExperimentsPage({super.key});

  @override
  State<ExperimentsPage> createState() => _ExperimentsPageState();
}

class _ExperimentsPageState extends State<ExperimentsPage>
    with SingleTickerProviderStateMixin {
  final ApiClient _api = ApiClient(const FlutterSecureStorage());
  final TextEditingController _searchController = TextEditingController();
  late final TabController _tabs;
  List<Map<String, dynamic>> _catalog = [];
  List<Map<String, dynamic>> _runs = [];
  bool _loading = true;
  bool _isAdmin = false;
  int? _runningExperiment;
  String? _error;
  Map<String, dynamic>? _runResult;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 2, vsync: this);
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final userResponse = await _api.dio.get('/auth/me');
      final user = Map<String, dynamic>.from(userResponse.data as Map);
      final isAdmin = user['role'] == 'admin';
      final catalogResponse = await _api.dio.get(
        isAdmin ? '/experiments/admin/catalog' : '/experiments/catalog',
      );
      final catalog = (catalogResponse.data as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      var runs = <Map<String, dynamic>>[];
      if (isAdmin) {
        final runsResponse = await _api.dio.get('/experiments/admin/runs');
        runs = (runsResponse.data as List)
            .map((item) => Map<String, dynamic>.from(item as Map))
            .toList();
      }
      if (!mounted) return;
      setState(() {
        _isAdmin = isAdmin;
        _catalog = catalog;
        _runs = runs;
        _loading = false;
      });
    } on DioException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = _errorMessage(error);
        _loading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _error = 'Could not read the experiment catalog: $error';
        _loading = false;
      });
    }
  }

  String _errorMessage(DioException error) {
    final responseData = error.response?.data;
    if (responseData is Map && responseData['detail'] != null) {
      return responseData['detail'].toString();
    }
    if (error.response?.statusCode == 401) {
      return 'Your session has expired. Sign in again to open the research console.';
    }
    return error.message ?? 'The research service could not be reached.';
  }

  Future<Map<String, String?>?> _askForVersions() async {
    final modelController = TextEditingController();
    final datasetController = TextEditingController();
    final versions = await showDialog<Map<String, String?>>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Run experiment'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text(
              'Add version labels to make this run reproducible. Leave either blank if it does not apply.',
            ),
            const SizedBox(height: 16),
            TextField(
              controller: modelController,
              decoration: const InputDecoration(labelText: 'Model version'),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: datasetController,
              decoration: const InputDecoration(labelText: 'Dataset version'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, {
              'model_version': modelController.text.trim(),
              'dataset_version': datasetController.text.trim(),
            }),
            child: const Text('Start run'),
          ),
        ],
      ),
    );
    modelController.dispose();
    datasetController.dispose();
    return versions;
  }

  Future<void> _runExperiment(Map<String, dynamic> experiment) async {
    final versions = await _askForVersions();
    if (versions == null || !mounted) return;
    final number = experiment['experiment_no'] as int;
    setState(() => _runningExperiment = number);
    try {
      final response = await _api.dio.post(
        '/experiments/admin/$number/run',
        queryParameters: {
          if (versions['model_version']!.isNotEmpty)
            'model_version': versions['model_version'],
          if (versions['dataset_version']!.isNotEmpty)
            'dataset_version': versions['dataset_version'],
        },
      );
      if (!mounted) return;
      setState(() {
        _runResult = Map<String, dynamic>.from(response.data as Map);
        _runningExperiment = null;
      });
      await _load();
    } on DioException catch (error) {
      if (!mounted) return;
      setState(() => _runningExperiment = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(_errorMessage(error))),
      );
    } catch (error) {
      if (!mounted) return;
      setState(() => _runningExperiment = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Run failed: $error')),
      );
    }
  }

  Future<Map<String, Object?>?> _observationForm(int experimentNo) async {
    final payloadController = TextEditingController();
    final datasetController = TextEditingController();
    final modelController = TextEditingController();
    final example = _examplePayload(experimentNo);
    String? validationError;
    final result = await showDialog<Map<String, Object?>>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, refreshDialog) => AlertDialog(
          title: const Text('Record observation'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Enter measured or labeled data as a JSON object. This template contains field names only; replace null values with real observations.',
                ),
                const SizedBox(height: 14),
                TextField(
                  controller: payloadController,
                  minLines: 5,
                  maxLines: 8,
                  autocorrect: false,
                  decoration: InputDecoration(
                    labelText: 'Observation payload',
                    hintText: example,
                    alignLabelWithHint: true,
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: datasetController,
                  decoration: const InputDecoration(
                    labelText: 'Dataset version (optional)',
                  ),
                ),
                const SizedBox(height: 8),
                TextField(
                  controller: modelController,
                  decoration: const InputDecoration(
                    labelText: 'Model version (optional)',
                  ),
                ),
                if (validationError != null) ...[
                  const SizedBox(height: 10),
                  Text(
                    validationError!,
                    style: TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () {
                try {
                  final decoded = jsonDecode(payloadController.text);
                  if (decoded is! Map<String, dynamic>) {
                    throw const FormatException('Payload must be a JSON object.');
                  }
                  Navigator.pop(dialogContext, {
                    'payload': Map<String, Object?>.from(decoded),
                    'dataset_version': datasetController.text.trim(),
                    'model_version': modelController.text.trim(),
                  });
                } on FormatException catch (error) {
                  refreshDialog(() => validationError = error.message);
                }
              },
              child: const Text('Save observation'),
            ),
          ],
        ),
      ),
    );
    payloadController.dispose();
    datasetController.dispose();
    modelController.dispose();
    return result;
  }

  Future<void> _recordObservation(Map<String, dynamic> experiment) async {
    final observation =
        await _observationForm(experiment['experiment_no'] as int);
    if (observation == null || !mounted) return;
    try {
      await TelemetryService(_api.dio, const FlutterSecureStorage())
          .recordObservation(
        experimentNo: experiment['experiment_no'] as int,
        payload: observation['payload']! as Map<String, Object?>,
        datasetVersion: (observation['dataset_version']! as String).isEmpty
            ? null
            : observation['dataset_version']! as String,
        modelVersion: (observation['model_version']! as String).isEmpty
            ? null
            : observation['model_version']! as String,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Observation saved to the study dataset.')),
      );
      await _load();
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Observation was not saved: $error')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final query = _searchController.text.trim().toLowerCase();
    final filteredCatalog = _catalog.where((item) {
      return query.isEmpty ||
          item['name'].toString().toLowerCase().contains(query) ||
          item['module'].toString().toLowerCase().contains(query) ||
          item['measures'].toString().toLowerCase().contains(query);
    }).toList();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Research experiments'),
        bottom: TabBar(
          controller: _tabs,
          tabs: const [
            Tab(text: 'Catalog'),
            Tab(text: 'Run history'),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Refresh experiments',
            onPressed: _loading ? null : _load,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? _ErrorPanel(message: _error!, onRetry: _load)
              : TabBarView(
                  controller: _tabs,
                  children: [
                    _buildCatalog(filteredCatalog),
                    _buildRunHistory(),
                  ],
                ),
    );
  }

  Widget _buildCatalog(List<Map<String, dynamic>> experiments) {
    final recordCount = _catalog.fold<int>(
      0,
      (sum, item) => sum + ((item['record_count'] as num?)?.toInt() ?? 0),
    );
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 28),
        children: [
          _ResearchSummary(
            experiments: _catalog.length,
            records: _isAdmin ? recordCount : null,
            isAdmin: _isAdmin,
          ),
          if (_runResult != null) ...[
            const SizedBox(height: 14),
            _RunResultCard(
              result: _runResult!,
              onDismiss: () => setState(() => _runResult = null),
            ),
          ],
          const SizedBox(height: 16),
          TextField(
            controller: _searchController,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(
              hintText: 'Search experiments or metrics',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: _searchController.text.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear search',
                      onPressed: () {
                        _searchController.clear();
                        setState(() {});
                      },
                      icon: const Icon(Icons.close),
                    ),
            ),
          ),
          const SizedBox(height: 12),
          if (!_isAdmin)
            const _Notice(
              icon: Icons.lock_outline,
              text: 'Experiment runs and run history require an administrator account. You can still record study observations.',
            ),
          if (experiments.isEmpty)
            const Padding(
              padding: EdgeInsets.all(28),
              child: Center(child: Text('No matching experiments.')),
            ),
          for (final experiment in experiments) ...[
            const SizedBox(height: 10),
            _ExperimentCard(
              experiment: experiment,
              isAdmin: _isAdmin,
              isRunning: _runningExperiment == experiment['experiment_no'],
              onRun: () => _runExperiment(experiment),
              onRecord: () => _recordObservation(experiment),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildRunHistory() {
    if (!_isAdmin) {
      return const _ErrorPanel(
        message: 'Run history is available to administrator accounts.',
      );
    }
    if (_runs.isEmpty) {
      return const _ErrorPanel(message: 'No experiment runs have been recorded yet.');
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _runs.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final run = _runs[index];
          final number = run['experiment_no'];
          final definition = _catalog.where((item) => item['experiment_no'] == number);
          final title = definition.isEmpty
              ? (run['name']?.toString() ?? 'Experiment $number')
              : definition.first['name'].toString();
          return Card(
            child: ExpansionTile(
              leading: _RunStatusIcon(status: run['status']?.toString() ?? ''),
              title: Text(title),
              subtitle: Text(
                '${_dateLabel(run['started_at'])} · ${run['status'] ?? 'unknown'}',
              ),
              childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
              children: [
                _VersionLine(label: 'Run ID', value: run['run_id']?.toString()),
                _VersionLine(label: 'Model', value: run['model_version']?.toString()),
                _VersionLine(label: 'Dataset', value: run['dataset_version']?.toString()),
                _MetricsBlock(
                  title: 'Measured metrics',
                  metrics: _asMap(run['summary_metrics']),
                ),
                _MetricsBlock(
                  title: 'Baseline metrics',
                  metrics: _asMap(run['baseline_metrics']),
                ),
                if (run['notes'] != null)
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Padding(
                      padding: const EdgeInsets.only(top: 10),
                      child: Text('Runner note: ${run['notes']}'),
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _ResearchSummary extends StatelessWidget {
  const _ResearchSummary({
    required this.experiments,
    required this.records,
    required this.isAdmin,
  });

  final int experiments;
  final int? records;
  final bool isAdmin;

  @override
  Widget build(BuildContext context) {
    final color = Theme.of(context).colorScheme.primary;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.science_outlined, color: color),
                const SizedBox(width: 9),
                const Text(
                  'STUDY CONSOLE',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 1.1,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            const Text(
              'Evidence, not estimates.',
              style: TextStyle(fontSize: 21, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 6),
            Text(
              isAdmin
                  ? 'Runs calculate metrics from recorded observations in the research database.'
                  : 'Contribute labeled observations to the research dataset.',
              style: const TextStyle(color: Colors.white70),
            ),
            const SizedBox(height: 16),
            Wrap(
              spacing: 22,
              runSpacing: 8,
              children: [
                _SummaryValue(label: 'EXPERIMENTS', value: '$experiments'),
                if (records != null)
                  _SummaryValue(label: 'OBSERVATIONS', value: '$records'),
                const _SummaryValue(label: 'RUN MODE', value: 'Server-side'),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _SummaryValue extends StatelessWidget {
  const _SummaryValue({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 9, color: Colors.white54),
          ),
          const SizedBox(height: 3),
          Text(value, style: const TextStyle(fontWeight: FontWeight.w700)),
        ],
      );
}

class _ExperimentCard extends StatelessWidget {
  const _ExperimentCard({
    required this.experiment,
    required this.isAdmin,
    required this.isRunning,
    required this.onRun,
    required this.onRecord,
  });

  final Map<String, dynamic> experiment;
  final bool isAdmin;
  final bool isRunning;
  final VoidCallback onRun;
  final VoidCallback onRecord;

  @override
  Widget build(BuildContext context) {
    final number = experiment['experiment_no'] as int;
    final latestRun = _asMap(experiment['latest_run']);
    final recordCount = (experiment['record_count'] as num?)?.toInt();
    final color = Theme.of(context).colorScheme.primary;
    return Card(
      child: ExpansionTile(
        tilePadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
        leading: Container(
          width: 42,
          height: 42,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.13),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Text(
            number.toString().padLeft(2, '0'),
            style: TextStyle(color: color, fontWeight: FontWeight.w800),
          ),
        ),
        title: Text(
          experiment['name']?.toString() ?? 'Experiment $number',
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        subtitle: Text(
          recordCount == null
              ? experiment['module']?.toString() ?? ''
              : '$recordCount observations · ${latestRun['status'] ?? 'not run'}',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        children: [
          _DetailLine(label: 'Module', value: experiment['module']),
          _DetailLine(label: 'Measures', value: experiment['measures']),
          _DetailLine(label: 'Comparison', value: experiment['compare_with']),
          _DetailLine(label: 'Planned output', value: experiment['figure']),
          if (number == 15)
            const _DetailLine(
              label: 'Readiness',
              value: 'Requires completed runs for experiments 01-14',
            ),
          if (latestRun.isNotEmpty) ...[
            const Divider(height: 22),
            _VersionLine(
              label: 'Latest run',
              value:
                  '${latestRun['status'] ?? 'unknown'} · ${_dateLabel(latestRun['started_at'])}',
            ),
            _MetricsBlock(
              title: 'Measured metrics',
              metrics: _asMap(latestRun['summary_metrics']),
            ),
            if (latestRun['notes'] != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Align(
                  alignment: Alignment.centerLeft,
                  child: Text('Runner note: ${latestRun['notes']}'),
                ),
              ),
          ],
          const SizedBox(height: 14),
          Wrap(
            spacing: 10,
            runSpacing: 8,
            children: [
              if (number != 15)
                OutlinedButton.icon(
                  onPressed: onRecord,
                  icon: const Icon(Icons.add_chart_outlined),
                  label: const Text('Record data'),
                ),
              if (isAdmin)
                FilledButton.icon(
                  onPressed: isRunning ? null : onRun,
                  icon: isRunning
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.play_arrow),
                  label: Text(isRunning ? 'Running' : 'Run analysis'),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _RunResultCard extends StatelessWidget {
  const _RunResultCard({required this.result, required this.onDismiss});

  final Map<String, dynamic> result;
  final VoidCallback onDismiss;

  @override
  Widget build(BuildContext context) {
    final status = result['status']?.toString() ?? 'unknown';
    final statusColor = status == 'completed'
        ? Colors.greenAccent
        : Theme.of(context).colorScheme.tertiary;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Run $status',
                    style: TextStyle(
                      fontWeight: FontWeight.w700,
                      color: statusColor,
                    ),
                  ),
                ),
                IconButton(
                  tooltip: 'Dismiss run result',
                  onPressed: onDismiss,
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            if (result['notes'] != null)
              Text('Runner note: ${result['notes']}'),
            _MetricsBlock(
              title: 'Measured metrics',
              metrics: _asMap(result['summary_metrics']),
            ),
            _MetricsBlock(
              title: 'Baseline metrics',
              metrics: _asMap(result['baseline_metrics']),
            ),
          ],
        ),
      ),
    );
  }
}

class _MetricsBlock extends StatelessWidget {
  const _MetricsBlock({required this.title, required this.metrics});

  final String title;
  final Map<String, dynamic> metrics;

  @override
  Widget build(BuildContext context) {
    if (metrics.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 4),
          for (final entry in metrics.entries)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 2),
              child: Row(
                children: [
                  Expanded(child: Text(entry.key)),
                  Text(entry.value.toString()),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class _DetailLine extends StatelessWidget {
  const _DetailLine({required this.label, required this.value});

  final String label;
  final dynamic value;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label.toUpperCase(),
              style: const TextStyle(fontSize: 10, color: Colors.white54),
            ),
            const SizedBox(height: 3),
            Text(value?.toString() ?? 'Not specified'),
          ],
        ),
      );
}

class _VersionLine extends StatelessWidget {
  const _VersionLine({required this.label, required this.value});

  final String label;
  final String? value;

  @override
  Widget build(BuildContext context) {
    if (value == null || value!.isEmpty || value == 'null') {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsets.only(top: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 82,
            child: Text(label, style: const TextStyle(color: Colors.white60)),
          ),
          Expanded(child: Text(value!)),
        ],
      ),
    );
  }
}

class _RunStatusIcon extends StatelessWidget {
  const _RunStatusIcon({required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final (icon, color) = switch (status) {
      'completed' => (Icons.check_circle_outline, Colors.greenAccent),
      'not_ready' => (Icons.hourglass_empty, Colors.amberAccent),
      'running' => (Icons.timelapse, Theme.of(context).colorScheme.primary),
      _ => (Icons.error_outline, Theme.of(context).colorScheme.error),
    };
    return Icon(icon, color: color);
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 18),
              const SizedBox(width: 10),
              Expanded(child: Text(text)),
            ],
          ),
        ),
      );
}

class _ErrorPanel extends StatelessWidget {
  const _ErrorPanel({required this.message, this.onRetry});

  final String message;
  final Future<void> Function()? onRetry;

  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.science_outlined, size: 34),
              const SizedBox(height: 12),
              Text(message, textAlign: TextAlign.center),
              if (onRetry != null) ...[
                const SizedBox(height: 16),
                OutlinedButton.icon(
                  onPressed: onRetry,
                  icon: const Icon(Icons.refresh),
                  label: const Text('Try again'),
                ),
              ],
            ],
          ),
        ),
      );
}

Map<String, dynamic> _asMap(dynamic value) {
  if (value is Map) return Map<String, dynamic>.from(value);
  return <String, dynamic>{};
}

String _dateLabel(dynamic value) {
  if (value == null) return 'Time not recorded';
  final date = DateTime.tryParse(value.toString());
  if (date == null) return value.toString();
  return date.toLocal().toString().substring(0, 16);
}

String _examplePayload(int experimentNo) => switch (experimentNo) {
  1 => '{"y_true":null,"y_pred":null,"baseline_y_pred":null}',
  2 => '{"actual_anomaly":null,"predicted_anomaly":null,"fixed_threshold_anomaly":null}',
  3 => '{"actual_risk":null,"predicted_risk":null,"actual_level":null,"predicted_level":null,"static_rule_risk":null}',
  4 => '{"actual_trigger":null,"predicted_trigger":null,"rule_engine_trigger":null}',
  5 || 6 || 7 => '{"success":null,"delay_ms":null,"baseline_success":null,"baseline_delay_ms":null}',
  8 => '{"response_time_ms":null,"throughput_rps":null,"baseline_response_time_ms":null,"baseline_throughput_rps":null}',
  9 => '{"fps":null,"memory_mb":null,"battery_drain_pct":null}',
  10 => '{"inference_ms":null,"cpu_pct":null,"ram_mb":null}',
  11 => '{"duration_hours":null,"battery_start_pct":null,"battery_end_pct":null}',
  12 => '{"detection_time":null,"delivery_time":null}',
  13 => '{"success":null,"satisfaction":null}',
  14 => '{"latency_ms":null,"throughput_rps":null}',
      _ => '{}',
    };