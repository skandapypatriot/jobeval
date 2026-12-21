import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jobeval/core/api/api_client.dart';
import 'package:jobeval/core/models/workspace.dart';

class ProjectsState {
  final bool loading;
  final List<ProjectListItem> items;
  final String? error;

  ProjectsState({this.loading = false, this.items = const [], this.error});

  ProjectsState copyWith({
    bool? loading,
    List<ProjectListItem>? items,
    String? error,
    bool clearError = false,
  }) {
    return ProjectsState(
      loading: loading ?? this.loading,
      items: items ?? this.items,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

class ProjectsController extends StateNotifier<ProjectsState> {
  final ApiClient _api;
  ProjectsController(this._api) : super(ProjectsState());

  Future<void> refresh() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final list = await _api.listProjects();
      state = ProjectsState(loading: false, items: list.items);
    } catch (e) {
      state = state.copyWith(loading: false, error: e.toString());
    }
  }
}
