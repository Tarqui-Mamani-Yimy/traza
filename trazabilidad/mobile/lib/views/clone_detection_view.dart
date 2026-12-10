import 'package:flutter/material.dart';
import '../controllers/clone_detection_controller.dart';
import '../models/clone_detection_model.dart';
import 'clone_review_detail_view.dart';

/// Shared helpers for the CU-040 screens.
Color cloneEstadoColor(String estado) {
  switch (estado) {
    case 'clon_confirmado':
      return const Color(0xFFEF4444);
    case 'descartado':
      return const Color(0xFF10B981);
    default:
      return const Color(0xFFF59E0B);
  }
}

String cloneEstadoLabel(String estado) {
  switch (estado) {
    case 'clon_confirmado':
      return 'Clon confirmado';
    case 'descartado':
      return 'Descartado';
    case 'pendiente':
      return 'Pendiente';
  }
  return estado.replaceAll('_', ' ');
}

String cloneFormatDate(DateTime? dt) {
  if (dt == null) return '—';
  final l = dt.toLocal();
  String two(int n) => n.toString().padLeft(2, '0');
  return '${two(l.day)}/${two(l.month)}/${l.year} ${two(l.hour)}:${two(l.minute)}';
}

class CloneDetectionView extends StatefulWidget {
  final CloneDetectionController controller;
  final bool canManage;

  const CloneDetectionView({super.key, required this.controller, required this.canManage});

  @override
  State<CloneDetectionView> createState() => _CloneDetectionViewState();
}

class _CloneDetectionViewState extends State<CloneDetectionView> {
  static const _filtros = <String, String>{
    'pendiente': 'Pendiente',
    'clon_confirmado': 'Clon confirmado',
    'descartado': 'Descartado',
    'todas': 'Todas',
  };

  @override
  void initState() {
    super.initState();
    widget.controller.load(estado: 'pendiente');
  }

  Future<void> _scan() async {
    final msg = await widget.controller.scan();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(msg ?? widget.controller.errorMessage ?? 'Error al analizar')),
    );
  }

  Future<void> _open(CloneReviewSummary r) async {
    await Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => CloneReviewDetailView(
        controller: widget.controller,
        idrevision: r.idrevision,
        canManage: widget.canManage,
      ),
    ));
    if (mounted) widget.controller.load(keepFilter: true);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0F172A),
      appBar: AppBar(
        backgroundColor: const Color(0xFF1E293B),
        title: const Row(children: [
          Icon(Icons.copy_all, color: Color(0xFFF59E0B)),
          SizedBox(width: 8),
          Flexible(
            child: Text('Detección de clonación',
                overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 18, color: Colors.white)),
          ),
        ]),
        actions: [
          if (widget.canManage)
            ListenableBuilder(
              listenable: widget.controller,
              builder: (context, _) => IconButton(
                tooltip: 'Escanear inventario',
                onPressed: widget.controller.isBusy ? null : _scan,
                icon: const Icon(Icons.radar, color: Colors.white),
              ),
            ),
        ],
      ),
      body: ListenableBuilder(
        listenable: widget.controller,
        builder: (context, _) {
          final ctrl = widget.controller;
          return Column(children: [
            _filters(ctrl),
            if (widget.canManage) _scanButton(ctrl),
            Expanded(child: _body(ctrl)),
          ]);
        },
      ),
    );
  }

  Widget _scanButton(CloneDetectionController ctrl) => Padding(
        padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
        child: SizedBox(
          width: double.infinity,
          child: OutlinedButton.icon(
            onPressed: ctrl.isBusy ? null : _scan,
            icon: ctrl.isBusy
                ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.radar),
            label: const Text('Escanear inventario'),
          ),
        ),
      );

  Widget _filters(CloneDetectionController ctrl) {
    final current = ctrl.filtroEstado ?? 'todas';
    return Container(
      color: const Color(0xFF1E293B),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: _filtros.entries.map((e) {
            final sel = current == e.key;
            return Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4),
              child: ChoiceChip(
                label: Text(e.value),
                selected: sel,
                selectedColor: const Color(0xFF0284C7),
                backgroundColor: const Color(0xFF0F172A),
                labelStyle: TextStyle(color: sel ? Colors.white : const Color(0xFF94A3B8)),
                onSelected: (_) => ctrl.load(estado: e.key == 'todas' ? null : e.key),
              ),
            );
          }).toList(),
        ),
      ),
    );
  }

  Widget _body(CloneDetectionController ctrl) {
    if (ctrl.isLoading && ctrl.reviews.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (ctrl.errorMessage != null && ctrl.reviews.isEmpty) {
      return ListView(children: [
        const SizedBox(height: 80),
        const Icon(Icons.error_outline, color: Color(0xFFEF4444), size: 48),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Text(ctrl.errorMessage!,
              textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
        ),
        Center(
          child: ElevatedButton(
            onPressed: () => ctrl.load(keepFilter: true),
            child: const Text('Reintentar'),
          ),
        ),
      ]);
    }
    return RefreshIndicator(
      onRefresh: () => ctrl.load(keepFilter: true),
      child: ctrl.reviews.isEmpty
          ? ListView(children: const [
              SizedBox(height: 80),
              Icon(Icons.verified_user, color: Color(0xFF10B981), size: 48),
              Padding(
                padding: EdgeInsets.all(16),
                child: Text('No hay revisiones para este filtro.',
                    textAlign: TextAlign.center, style: TextStyle(color: Colors.white70)),
              ),
            ])
          : ListView.builder(
              padding: const EdgeInsets.all(12),
              itemCount: ctrl.reviews.length,
              itemBuilder: (_, i) => _card(ctrl.reviews[i]),
            ),
    );
  }

  Widget _chip(String text, Color color, {IconData? icon}) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.15),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: color.withValues(alpha: 0.5)),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (icon != null) ...[Icon(icon, size: 12, color: color), const SizedBox(width: 4)],
          Text(text, style: TextStyle(color: color, fontSize: 11, fontWeight: FontWeight.w600)),
        ]),
      );

  Widget _card(CloneReviewSummary r) {
    final color = cloneEstadoColor(r.estado);
    return Card(
      color: const Color(0xFF1E293B),
      margin: const EdgeInsets.only(bottom: 10),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => _open(r),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(
                child: Text(r.numeroserie ?? 'Unidad ${r.idunidad}',
                    style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 15)),
              ),
              _chip(cloneEstadoLabel(r.estado), color),
            ]),
            const SizedBox(height: 6),
            Text('${r.tipoidentificador.toUpperCase()}: ${r.valoridentificador}',
                style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13)),
            const SizedBox(height: 8),
            Wrap(spacing: 6, runSpacing: 6, children: [
              _chip('Misma empresa: ${r.coincidenciasMismaEmpresa}', const Color(0xFF38BDF8)),
              _chip('Otras empresas: ${r.coincidenciasOtrasEmpresas}', const Color(0xFFF59E0B)),
              _chip('Blockchain: ${r.registrosBlockchain}', const Color(0xFFA78BFA), icon: Icons.link),
            ]),
            const SizedBox(height: 6),
            Text('Detectado: ${cloneFormatDate(r.fechadeteccion)}',
                style: const TextStyle(color: Color(0xFF64748B), fontSize: 12)),
          ]),
        ),
      ),
    );
  }
}
