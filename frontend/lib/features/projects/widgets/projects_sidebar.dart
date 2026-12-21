import 'package:flutter/material.dart';
import 'package:jobeval/core/models/workspace.dart';
import 'package:jobeval/theme/workspace_tokens.dart';

class ProjectsSidebar extends StatefulWidget {
  final List<ProjectListItem> projects;
  final String? selectedProjectId;
  final bool loading;
  final bool forceCollapsed;
  final VoidCallback onNewProject;
  final ValueChanged<String> onSelect;

  const ProjectsSidebar({
    super.key,
    required this.projects,
    required this.selectedProjectId,
    required this.loading,
    this.forceCollapsed = false,
    required this.onNewProject,
    required this.onSelect,
  });

  @override
  State<ProjectsSidebar> createState() => _ProjectsSidebarState();
}

class _ProjectsSidebarState extends State<ProjectsSidebar> {
  bool _expanded = true;
  String _query = '';

  bool get _isExpanded => _expanded && !widget.forceCollapsed;

  List<ProjectListItem> get _filteredProjects {
    final query = _query.trim().toLowerCase();
    if (query.isEmpty) return widget.projects;
    return widget.projects
        .where((project) {
          return project.name.toLowerCase().contains(query) ||
              (project.partNumber?.toLowerCase().contains(query) ?? false) ||
              project.assetNames.any(
                (name) => name.toLowerCase().contains(query),
              );
        })
        .toList(growable: false);
  }

  @override
  Widget build(BuildContext context) {
    final expanded = _isExpanded;
    return AnimatedContainer(
      duration: const Duration(milliseconds: 220),
      curve: Curves.easeOutCubic,
      width: expanded ? 252 : 68,
      decoration: const BoxDecoration(
        color: WorkspaceColors.sidebar,
        border: Border(right: BorderSide(color: WorkspaceColors.sidebarBorder)),
        boxShadow: [
          BoxShadow(
            color: Color(0x140D1825),
            blurRadius: 18,
            offset: Offset(3, 0),
          ),
        ],
      ),
      child: ClipRect(child: expanded ? _expandedRail() : _collapsedRail()),
    );
  }

  Widget _expandedRail() {
    final projects = _filteredProjects;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(13, 13, 8, 12),
          child: Row(
            children: [
              Container(
                width: 32,
                height: 32,
                decoration: BoxDecoration(
                  color: WorkspaceColors.blue,
                  borderRadius: BorderRadius.circular(9),
                ),
                child: const Icon(
                  Icons.view_in_ar_rounded,
                  color: Colors.white,
                  size: 19,
                ),
              ),
              const SizedBox(width: 9),
              const Expanded(
                child: Text(
                  'JobEval',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.3,
                  ),
                ),
              ),
              IconButton(
                key: const Key('collapse-project-rail'),
                tooltip: 'Collapse quote sidebar',
                onPressed: () => setState(() => _expanded = false),
                visualDensity: VisualDensity.compact,
                icon: const Icon(
                  Icons.keyboard_double_arrow_left_rounded,
                  color: Color(0xFFB4C0CD),
                  size: 19,
                ),
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(11, 0, 11, 17),
          child: SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              key: const Key('new-quote-button'),
              onPressed: widget.onNewProject,
              icon: const Icon(Icons.add_rounded, size: 18),
              label: const Text('New Quote'),
              style: FilledButton.styleFrom(
                backgroundColor: WorkspaceColors.blue,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(vertical: 12),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(9),
                ),
                textStyle: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
        ),
        const Padding(
          padding: EdgeInsets.fromLTRB(13, 0, 13, 8),
          child: Text(
            'QUOTES BY PART NUMBER',
            style: TextStyle(
              color: Color(0xFF9BAABC),
              fontSize: 9,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.8,
            ),
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(10, 0, 10, 10),
          child: SizedBox(
            height: 36,
            child: TextField(
              key: const Key('quote-search-field'),
              onChanged: (value) => setState(() => _query = value),
              style: const TextStyle(color: Colors.white, fontSize: 11),
              cursorColor: const Color(0xFF8CB8F7),
              decoration: InputDecoration(
                hintText: 'Search quotes',
                hintStyle: const TextStyle(
                  color: Color(0xFF9BAABC),
                  fontSize: 11,
                ),
                prefixIcon: const Icon(
                  Icons.search_rounded,
                  color: Color(0xFFA8B5C4),
                  size: 17,
                ),
                prefixIconConstraints: const BoxConstraints(
                  minWidth: 34,
                  minHeight: 34,
                ),
                contentPadding: const EdgeInsets.symmetric(vertical: 8),
                filled: true,
                fillColor: WorkspaceColors.sidebarRaised,
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(8),
                  borderSide: const BorderSide(
                    color: WorkspaceColors.sidebarBorder,
                  ),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(8),
                  borderSide: const BorderSide(color: Color(0xFF78A9F2)),
                ),
              ),
            ),
          ),
        ),
        Expanded(
          child: widget.loading && widget.projects.isEmpty
              ? const Center(
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Color(0xFF9BBDF2),
                  ),
                )
              : projects.isEmpty
              ? _EmptyProjects(searching: _query.isNotEmpty)
              : ListView.builder(
                  key: const Key('quote-list'),
                  padding: const EdgeInsets.fromLTRB(8, 0, 8, 12),
                  itemCount: projects.length,
                  itemBuilder: (context, index) => _ProjectCard(
                    project: projects[index],
                    selected: projects[index].id == widget.selectedProjectId,
                    onTap: () => widget.onSelect(projects[index].id),
                  ),
                ),
        ),
        Container(
          height: 34,
          padding: const EdgeInsets.symmetric(horizontal: 13),
          alignment: Alignment.centerLeft,
          decoration: const BoxDecoration(
            border: Border(
              top: BorderSide(color: WorkspaceColors.sidebarBorder),
            ),
          ),
          child: const Text(
            '3-AXIS CNC ESTIMATING  ·  INR',
            style: TextStyle(
              color: Color(0xFF8A9AAF),
              fontSize: 8,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.45,
            ),
          ),
        ),
      ],
    );
  }

  Widget _collapsedRail() {
    return Column(
      children: [
        const SizedBox(height: 13),
        Container(
          width: 34,
          height: 34,
          decoration: BoxDecoration(
            color: WorkspaceColors.blue,
            borderRadius: BorderRadius.circular(9),
          ),
          child: const Icon(
            Icons.view_in_ar_rounded,
            color: Colors.white,
            size: 20,
          ),
        ),
        const SizedBox(height: 14),
        IconButton(
          key: const Key('new-quote-button-collapsed'),
          tooltip: 'New quote',
          onPressed: widget.onNewProject,
          icon: const Icon(Icons.add_rounded),
          color: Colors.white,
          style: IconButton.styleFrom(backgroundColor: WorkspaceColors.blue),
        ),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            itemCount: widget.projects.length,
            itemBuilder: (context, index) {
              final project = widget.projects[index];
              return Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Tooltip(
                  message: project.partNumber ?? project.name,
                  child: Material(
                    color: project.id == widget.selectedProjectId
                        ? const Color(0xFF294C78)
                        : Colors.transparent,
                    borderRadius: BorderRadius.circular(9),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(9),
                      onTap: () => widget.onSelect(project.id),
                      child: SizedBox(
                        height: 42,
                        child: Icon(
                          _thumbnailIcon(project),
                          size: 19,
                          color: const Color(0xFFCAD5E2),
                        ),
                      ),
                    ),
                  ),
                ),
              );
            },
          ),
        ),
        IconButton(
          key: const Key('expand-project-rail'),
          tooltip: 'Expand quote sidebar',
          onPressed: () => setState(() => _expanded = true),
          icon: const Icon(
            Icons.keyboard_double_arrow_right_rounded,
            color: Color(0xFFB4C0CD),
          ),
        ),
        const SizedBox(height: 7),
      ],
    );
  }
}

class _ProjectCard extends StatelessWidget {
  final ProjectListItem project;
  final bool selected;
  final VoidCallback onTap;

  const _ProjectCard({
    required this.project,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final partNumber = project.partNumber?.trim().isNotEmpty == true
        ? project.partNumber!
        : project.name;
    final subtitle = [
      if (project.poSuffix != null) 'PO …${project.poSuffix}',
      if (project.quantity != null) 'Qty ${project.quantity}',
    ].join('  ·  ');

    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Material(
        color: selected ? const Color(0xFF203A59) : Colors.transparent,
        borderRadius: BorderRadius.circular(9),
        child: InkWell(
          key: Key('project-${project.id}'),
          borderRadius: BorderRadius.circular(9),
          onTap: onTap,
          child: Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(9),
              border: Border.all(
                color: selected
                    ? const Color(0xFF6D9FE4)
                    : WorkspaceColors.sidebarBorder,
                width: selected ? 1.25 : 1,
              ),
            ),
            child: Row(
              children: [
                Container(
                  width: 40,
                  height: 40,
                  decoration: BoxDecoration(
                    color: const Color(0xFFE9EFF6),
                    borderRadius: BorderRadius.circular(7),
                  ),
                  child: Icon(
                    _thumbnailIcon(project),
                    color: const Color(0xFF65778D),
                    size: 22,
                  ),
                ),
                const SizedBox(width: 9),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(
                        partNumber,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          color: selected
                              ? Colors.white
                              : const Color(0xFFE0E7EF),
                          fontSize: 10,
                          height: 1.2,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      if (subtitle.isNotEmpty) ...[
                        const SizedBox(height: 4),
                        Text(
                          subtitle,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Color(0xFF9BAABC),
                            fontSize: 8,
                          ),
                        ),
                      ],
                      const SizedBox(height: 5),
                      _StatusPill(status: project.status, selected: selected),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _StatusPill extends StatelessWidget {
  final String status;
  final bool selected;

  const _StatusPill({required this.status, required this.selected});

  @override
  Widget build(BuildContext context) {
    final normalized = status.toLowerCase();
    final isReady = normalized == 'ready' || normalized == 'completed';
    final isActive = selected && isReady;
    final color = isReady
        ? const Color(0xFF78D8AE)
        : normalized == 'failed'
        ? const Color(0xFFFF9A9F)
        : const Color(0xFFFFD37B);
    final label = isActive ? 'Active' : _statusLabel(normalized);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(WorkspaceRadius.pill),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 8,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _EmptyProjects extends StatelessWidget {
  final bool searching;

  const _EmptyProjects({required this.searching});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Text(
          searching
              ? 'No matching quotes.'
              : 'No quotes yet.\nCreate one to begin.',
          textAlign: TextAlign.center,
          style: const TextStyle(
            color: Color(0xFFA6B3C2),
            fontSize: 10,
            height: 1.45,
          ),
        ),
      ),
    );
  }
}

IconData _thumbnailIcon(ProjectListItem project) {
  final names = project.assetNames.map((name) => name.toLowerCase()).join(' ');
  if (names.contains('.step') ||
      names.contains('.stp') ||
      names.contains('.stl')) {
    return Icons.view_in_ar_rounded;
  }
  if (names.contains('.pdf') || names.contains('.dxf')) {
    return Icons.precision_manufacturing_outlined;
  }
  return Icons.widgets_outlined;
}

String _statusLabel(String status) {
  switch (status) {
    case 'running':
    case 'processing':
      return 'Processing';
    case 'partial':
      return 'Review';
    case 'failed':
      return 'Failed';
    case 'ready':
    case 'completed':
      return 'Ready';
    default:
      return status.isEmpty
          ? 'Draft'
          : status[0].toUpperCase() + status.substring(1);
  }
}
