import 'package:edge_guard_mobile/app/app.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('app renders the safety monitor home screen', (tester) async {
    await tester.pumpWidget(const EdgeGuardApp());
    expect(find.text('Safety monitor'), findsOneWidget);
  });
}
