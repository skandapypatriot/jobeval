import 'package:flutter/material.dart';
import 'package:jobeval/core/models/cad.dart';
import 'package:jobeval/core/models/drawing.dart';

class DataPane extends StatelessWidget {
  final DrawingDoc? drawing;
  final CadDoc? cad;
  final ComparisonDoc? comparison;
  const DataPane({super.key, this.drawing, this.cad, this.comparison});

  @override
  Widget build(BuildContext context) {
    const tabs = ['Dimensions', 'Title Block'];
    return DefaultTabController(
      length: tabs.length,
      child: Column(
        children: [
          TabBar(
            tabs: tabs.map((t) => Tab(text: t)).toList(),
            isScrollable: true,
          ),
          Expanded(child: TabBarView(children: [_dimsTable(), _titleBlock()])),
        ],
      ),
    );
  }

  Widget _dimsTable() {
    final dims =
        drawing?.pages.expand((p) => p.dimensions).toList() ?? const [];
    return ListView.builder(
      itemCount: dims.length,
      itemBuilder: (_, i) => ListTile(
        title: Text(dims[i].rawText, style: const TextStyle(fontSize: 12)),
        subtitle: Text(
          '${dims[i].kind} ${dims[i].unit} · ${dims[i].sources.join(',')} · conf ${(dims[i].confidence * 100).toInt}%',
          style: const TextStyle(fontSize: 11, color: Color(0xFF4A5568)),
        ),
      ),
    );
  }

  Widget _titleBlock() {
    if (drawing == null) {
      return const Center(child: Text('No title block data'));
    }
    final tb = drawing!.titleBlock;
    return ListView(
      children: [
        _row('Part number', tb.partNumber ?? '—'),
        _row('Revision', tb.revision ?? '—'),
        _row('Material', tb.material ?? '—'),
        _row('Finish', tb.finish ?? '—'),
        _row('Scale', tb.scale ?? '—'),
        _row('Sheet', tb.sheet ?? '—'),
        _row('Title', tb.title ?? '—'),
        _row('Company', tb.company ?? '—'),
      ],
    );
  }

  Widget _row(String k, String v) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
    child: Row(
      children: [
        SizedBox(
          width: 120,
          child: Text(
            k,
            style: const TextStyle(fontSize: 12, color: Color(0xFF4A5568)),
          ),
        ),
        Expanded(
          child: Text(
            v,
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
          ),
        ),
      ],
    ),
  );
}
