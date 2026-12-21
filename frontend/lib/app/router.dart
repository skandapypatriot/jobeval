import 'package:go_router/go_router.dart';
import 'package:jobeval/features/workspace/workspace_screen.dart';

final appRouter = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(
      path: '/',
      builder: (context, state) => const WorkspaceScreen(projectId: null),
    ),
    GoRoute(
      path: '/p/:projectId',
      builder: (context, state) => WorkspaceScreen(
        projectId: state.pathParameters['projectId']!,
        runId: state.uri.queryParameters['runId'],
      ),
    ),
    GoRoute(
      path: '/p/:projectId/r/:runId',
      builder: (context, state) => WorkspaceScreen(
        projectId: state.pathParameters['projectId']!,
        runId: state.pathParameters['runId']!,
      ),
    ),
  ],
  errorBuilder: (context, state) => const WorkspaceScreen(projectId: null),
  redirect: (context, state) {
    final matched = state.matchedLocation;
    if (matched.startsWith('/p/')) return null;
    if (matched.startsWith('/projects/') ||
        matched == '/overview' ||
        matched == '/drawings' ||
        matched == '/features' ||
        matched == '/geometry' ||
        matched == '/pricing' ||
        matched == '/manufacturing' ||
        matched == '/report' ||
        matched == '/ocr' ||
        matched == '/cross-validation' ||
        matched == '/chat' ||
        matched == '/settings' ||
        matched == '/files' ||
        matched == '/dashboard') {
      final id = state.uri.queryParameters['projectId'];
      return id != null ? '/p/$id' : '/';
    }
    return null;
  },
);
