import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'package:jobeval/app/app.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();

  // Catch uncaught Flutter errors and display them instead of a red screen.
  FlutterError.onError = (FlutterErrorDetails details) {
    debugPrint('Flutter error: ${details.exception}');
    debugPrint(details.stack.toString());
    if (kReleaseMode) {
      debugPrint('Uncaught Flutter error: ${details.exception}');
    }
  };

  // Catch async errors not handled by a try/catch.
  PlatformDispatcher.instance.onError = (Object error, StackTrace stack) {
    debugPrint('Uncaught async error: $error');
    debugPrint(stack.toString());
    return true;
  };

  runApp(const App());
}
