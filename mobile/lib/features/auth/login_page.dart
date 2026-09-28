import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:go_router/go_router.dart';

import '../../core/config/api_config.dart';
import 'auth_service.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key});

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final TextEditingController emailController = TextEditingController();
  final TextEditingController passwordController = TextEditingController();
  bool loading = false;
  String? error;
  late final AuthService service;

  @override
  void initState() {
    super.initState();
    service = AuthService(const FlutterSecureStorage());
  }

  @override
  void dispose() {
    emailController.dispose();
    passwordController.dispose();
    super.dispose();
  }

  String loginError(Object exception) {
    if (exception is! DioException) return 'Login failed. Please try again.';

    final status = exception.response?.statusCode;
    if (status == 401) {
      return 'Email or password is incorrect.';
    }
    if (status == 429) {
      return 'Too many attempts. Wait a minute, then try again.';
    }
    if (status != null) {
      return 'The server returned an error ($status). Please try again later.';
    }

    return switch (exception.type) {
      DioExceptionType.connectionTimeout ||
      DioExceptionType.sendTimeout ||
      DioExceptionType.receiveTimeout =>
        'Connection timed out. Check your internet and try again.',
      DioExceptionType.badCertificate =>
        'Secure connection failed. Check your device date and network.',
      DioExceptionType.connectionError =>
        'Cannot reach the safety server. Check your internet connection and try again.',
      _ =>
        'Request failed before the server responded. Check your internet connection and try again.',
    };
  }

  Future<void> editServer() async {
    final controller = TextEditingController(text: ApiConfig.baseUrl);
    String? status;
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setDialog) => AlertDialog(
          title: const Text('Server'),
          content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            TextField(
              controller: controller,
              autocorrect: false,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(labelText: 'Backend URL', hintText: 'https://xyz.trycloudflare.com or 192.168.1.23:8000'),
            ),
            if (status != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(status!)),
          ]),
          actions: [
            TextButton(
              onPressed: () async {
                final url = ApiConfig.normalize(controller.text);
                setDialog(() => status = 'Testing $url ...');
                try {
                  await Dio(BaseOptions(connectTimeout: const Duration(seconds: 6), receiveTimeout: const Duration(seconds: 6))).get('$url/health/live');
                  setDialog(() => status = 'Connected');
                } catch (e) {
                  setDialog(() => status = 'Not reachable: ${e is DioException ? e.type.name : e}');
                }
              },
              child: const Text('Test'),
            ),
            TextButton(onPressed: () => Navigator.pop(dialogContext), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                await ApiConfig.save(controller.text);
                if (dialogContext.mounted) Navigator.pop(dialogContext);
              },
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    controller.dispose();
    if (mounted) setState(() {});
  }

  Future<void> submit() async {
    FocusScope.of(context).unfocus();
    setState(() {
      loading = true;
      error = null;
    });
    try {
      await service.login(emailController.text.trim(), passwordController.text);
      if (mounted) context.go('/');
    } catch (exception) {
      if (mounted) setState(() => error = loginError(exception));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.shield_outlined,
                        size: 64, color: Colors.teal),
                    const SizedBox(height: 12),
                    const Text(
                      'EDGE GUARD',
                      style:
                          TextStyle(fontSize: 28, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 24),
                    TextField(
                      controller: emailController,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autocorrect: false,
                      decoration: const InputDecoration(labelText: 'Email'),
                    ),
                    TextField(
                      controller: passwordController,
                      obscureText: true,
                      textInputAction: TextInputAction.done,
                      onSubmitted: (_) => loading ? null : submit(),
                      decoration: const InputDecoration(labelText: 'Password'),
                    ),
                    if (error != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: Colors.red),
                        ),
                      ),
                    const SizedBox(height: 20),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton(
                        onPressed: loading ? null : submit,
                        child: Text(loading ? 'Signing in...' : 'Sign in'),
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextButton.icon(
                      onPressed: loading ? null : editServer,
                      icon: const Icon(Icons.dns_outlined, size: 18),
                      label: Text('Server: ${ApiConfig.baseUrl}', overflow: TextOverflow.ellipsis),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
