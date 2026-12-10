import 'package:flutter/material.dart';
import '../controllers/clone_detection_controller.dart';
import '../models/clone_detection_model.dart';
import 'clone_detection_view.dart' show cloneEstadoColor, cloneEstadoLabel, cloneFormatDate;

class CloneReviewDetailView extends StatefulWidget {
  final CloneDetectionController controller;
  final int idrevision;
  final bool canManage;

  const CloneReviewDetailView({
    super.key,
    required this.controller,
    required this.idrevision,
    required this.canManage,
  });

  @override
  State<CloneReviewDetailView> createState() => _CloneReviewDetailViewState();
}

class _CloneReviewDetailViewState extends State<CloneReviewDetailView> {
  CloneReviewDetail? _detail;
  String? _error;
  bool _loading = true;
  bool _saving = false;
  String _resultado = 'clon_confirmado';
  final _obsCtrl = TextEditingController();
  final _formKey = GlobalKey<FormState>();
  String? _submitError;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _obsCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final d = await widget.controller.fetchDetail(widget.idrevision);
      if (!mounted) return;
      setState(() => _detail = d);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString().replaceAll('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _submitError = null;
    });
    final err = await widget.controller.resolve(widget.idrevision, _resultado, _obsCtrl.text);
    if (!mounted) return;
    setState(() => _saving = false);
    if (err == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Revisión resuelta correctamente.')),
      );
      Navigator.of(context).pop(true);
    } else {
      setState(() => _submitError = err);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0F172A),
      appBar: AppBar(
        backgroundColor: const Color(0xFF1E293B),
        title: Text('Revisión #${widget.idrevision}',
            style: const TextStyle(fontSize: 18, color: Colors.white)),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
                      const SizedBox(height: 12),
                      ElevatedButton(onPressed: _load, child: const Text('Reintentar')),
                    ]),
                  ),
                )
              : _content(_detail!),
    );
  }

  Widget _section(String title, List<Widget> children) => Card(
        color: const Color(0xFF1E293B),
        margin: const EdgeInsets.only(bottom: 12),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 15)),
            const SizedBox(height: 8),
            ...children,
          ]),
        ),
      );

  Widget _kv(String k, String? v) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          SizedBox(width: 90, child: Text(k, style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13))),
          // Expanded + softWrap so long identifiers wrap instead of overflowing.
          Expanded(
            child: Text((v == null || v.isEmpty) ? '—' : v,
                softWrap: true, style: const TextStyle(color: Colors.white, fontSize: 13)),
          ),
        ]),
      );

  String _short(String? h) {
    if (h == null || h.isEmpty) return '—';
    return h.length <= 18 ? h : '${h.substring(0, 10)}…${h.substring(h.length - 6)}';
  }

  Widget _content(CloneReviewDetail d) {
    final color = cloneEstadoColor(d.estado);
    return ListView(padding: const EdgeInsets.all(12), children: [
      _section('Alerta', [
        _kv('Estado', cloneEstadoLabel(d.estado)),
        _kv('Gravedad', d.alerta?.gravedad),
        _kv('Estado alerta', d.alerta?.estado),
        _kv('Descripción', d.alerta?.descripcion),
        _kv('Detectado', cloneFormatDate(d.fechadeteccion)),
        if (d.fecharesolucion != null) _kv('Resuelto', cloneFormatDate(d.fecharesolucion)),
        if (d.observacion != null) _kv('Observación', d.observacion),
        Container(
          margin: const EdgeInsets.only(top: 6),
          height: 3,
          decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(2)),
        ),
      ]),
      _section('Unidad sospechosa', [
        _kv('Serie', d.unidad.numeroserie),
        _kv('IMEI 1', d.unidad.imei1),
        _kv('IMEI 2', d.unidad.imei2),
        _kv('EID', d.unidad.eid),
        _kv('Variante', d.unidad.variante),
        _kv('Estado', d.unidad.estado),
        _kv('Duplicado', '${d.tipoidentificador.toUpperCase()}: ${d.valoridentificador}'),
      ]),
      _section('Coincidencias en su empresa (${d.coincidenciasMismaEmpresa.length})', [
        if (d.coincidenciasMismaEmpresa.isEmpty)
          const Text('Sin coincidencias.', style: TextStyle(color: Color(0xFF94A3B8))),
        ...d.coincidenciasMismaEmpresa
            .map((m) => _kv('#${m.idunidad}', '${m.numeroserie} (${m.estado ?? '—'})')),
      ]),
      _section('Coincidencias en otras empresas', [
        Text('${d.coincidenciasOtrasEmpresas}',
            style: const TextStyle(color: Color(0xFFF59E0B), fontSize: 22, fontWeight: FontWeight.bold)),
        const SizedBox(height: 4),
        const Text(
          'Por privacidad solo se informa la cantidad, no los datos de otras empresas.',
          style: TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
        ),
      ]),
      _section('Registros en blockchain (${d.registrosBlockchain.length})', [
        if (d.registrosBlockchain.isEmpty)
          const Text('Sin registros notarizados.', style: TextStyle(color: Color(0xFF94A3B8))),
        ...d.registrosBlockchain.map((b) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                _kv('Tx', _short(b.txhash)),
                _kv('Estado', b.estado),
                _kv('Red', b.network),
                _kv('Fecha', cloneFormatDate(b.fechaenvio)),
              ]),
            )),
      ]),
      if (widget.canManage && d.pendiente) _form(),
    ]);
  }

  Widget _form() => _section('Registrar resultado de la revisión', [
        Form(
          key: _formKey,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            DropdownButtonFormField<String>(
              initialValue: _resultado,
              isExpanded: true,
              dropdownColor: const Color(0xFF1E293B),
              style: const TextStyle(color: Colors.white),
              decoration: const InputDecoration(labelText: 'Resultado'),
              items: const [
                DropdownMenuItem(
                    value: 'clon_confirmado', child: Text('Clon confirmado → unidad retirada')),
                DropdownMenuItem(
                    value: 'descartado', child: Text('Descartado → unidad vuelve a su estado')),
              ],
              onChanged: (v) => setState(() => _resultado = v ?? _resultado),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _obsCtrl,
              maxLines: 3,
              maxLength: 1000,
              style: const TextStyle(color: Colors.white),
              decoration: const InputDecoration(labelText: 'Observación (mínimo 3 caracteres)'),
              validator: CloneDetectionController.validateObservation,
            ),
            if (_submitError != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Text(_submitError!, style: const TextStyle(color: Color(0xFFEF4444))),
              ),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: _saving ? null : _submit,
                child: _saving
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Text('Guardar resultado'),
              ),
            ),
          ]),
        ),
      ]);
}
