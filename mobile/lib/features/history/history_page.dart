import 'package:flutter/material.dart';

class HistoryPage extends StatelessWidget {
  const HistoryPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Emergency History')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: const [
          Card(
            child: ListTile(
              leading: Icon(Icons.info_outline),
              title: Text('No local history yet'),
              subtitle: Text(
                'Completed SOS records will be synced from MongoDB through the backend.',
              ),
            ),
          ),
        ],
      ),
    );
  }
}
