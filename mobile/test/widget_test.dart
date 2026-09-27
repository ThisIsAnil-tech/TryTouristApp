import 'package:flutter_test/flutter_test.dart';
import 'package:edge_guard_mobile/app/app.dart';
void main(){testWidgets('app renders', (tester) async {await tester.pumpWidget(const EdgeGuardApp());expect(find.text('EDGE GUARD'), findsOneWidget);});}
