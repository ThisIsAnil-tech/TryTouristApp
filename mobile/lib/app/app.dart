import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'theme.dart';
import '../features/auth/login_page.dart';
import '../features/home/home_page.dart';
import '../features/emergency/sos_page.dart';
import '../features/history/history_page.dart';
import '../features/settings/settings_page.dart';
import '../features/experiments/experiments_page.dart';
import '../features/profile/emergency_profile_page.dart';
import '../features/field_tools/field_tools_page.dart';

class EdgeGuardApp extends StatelessWidget {
  const EdgeGuardApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp.router(title:'Edge Guard',theme:buildTheme(),routerConfig:GoRouter(routes:[
    GoRoute(path:'/login',builder:(_,__)=>const LoginPage()),
    GoRoute(path:'/',builder:(_,__)=>const HomePage()),
    GoRoute(path:'/sos',builder:(_,__)=>const SosPage()),
    GoRoute(path:'/history',builder:(_,__)=>const HistoryPage()),
    GoRoute(path:'/settings',builder:(_,__)=>const SettingsPage()),
    GoRoute(path:'/experiments',builder:(_,__)=>const ExperimentsPage()),
    GoRoute(path:'/profile',builder:(_,__)=>const EmergencyProfilePage()),
    GoRoute(path:'/field-tools',builder:(_,__)=>const FieldToolsPage()),
  ]));
}
