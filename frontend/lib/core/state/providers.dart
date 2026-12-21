import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/api/api_config.dart';
import 'package:jobeval/core/models/settings.dart';
import 'package:jobeval/core/state/projects_controller.dart';
import 'package:jobeval/core/state/workspace_controller.dart';

final apiConfigProvider = Provider<ApiConfig>((ref) => const ApiConfig());

final apiClientProvider = Provider<ApiClient>((ref) {
  final config = ref.watch(apiConfigProvider);
  return ApiClient(config: config);
});

final socketStatusProvider = Provider<bool>((ref) => false);

final workspaceControllerProvider =
    StateNotifierProvider.autoDispose<WorkspaceController, WorkspaceState>((
      ref,
    ) {
      return WorkspaceController(ref.read(apiClientProvider));
    });

final projectsControllerProvider =
    StateNotifierProvider<ProjectsController, ProjectsState>((ref) {
      return ProjectsController(ref.read(apiClientProvider));
    });

final settingsProvider = FutureProvider<SettingsModel>((ref) async {
  return ref.read(apiClientProvider).getSettings();
});
