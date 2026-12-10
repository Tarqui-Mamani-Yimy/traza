import 'package:flutter/material.dart';
import '../controllers/return_verification_controller.dart';
import '../models/return_verification_model.dart';
import 'widgets/barcode_scan_sheet.dart';

class ReturnVerificationView extends StatefulWidget {
  final ReturnVerificationController controller;

  const ReturnVerificationView({super.key, required this.controller});

  @override
  State<ReturnVerificationView> createState() => _ReturnVerificationViewState();
}

class _ReturnVerificationViewState extends State<ReturnVerificationView> {
  static const _green = Color(0xFF10B981);
  static const _red = Color(0xFFEF4444);
  static const _card = Color(0xFF1E293B);

  final _queryCtrl = TextEditingController();
  final _serieCtrl = TextEditingController();
  final _imeiCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  String _motivo = returnReasons.keys.first;
  bool _showReturnForm = false;

  ReturnVerificationController get c => widget.controller;

  @override
  void dispose() {
    _queryCtrl.dispose();
    _serieCtrl.dispose();
    _imeiCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _scanInto(TextEditingController target, String title) async {
    final value = await BarcodeScanSheet.show(context, title: title);
    if (value != null && value.isNotEmpty) {
      setState(() => target.text = value);
    }
  }

  InputDecoration _dec(String label, {Widget? suffix}) => InputDecoration(
        labelText: label,
        labelStyle: const TextStyle(color: Colors.white60),
        suffixIcon: suffix,
        filled: true,
        fillColor: const Color(0xFF0F172A),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
      );

  Widget _banner(String text, Color color, {IconData icon = Icons.info}) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(top: 12),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.15),
        border: Border.all(color: color),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: color),
          const SizedBox(width: 8),
          Expanded(child: Text(text, style: TextStyle(color: color))),
        ],
      ),
    );
  }

  Widget _saleCard(SaleSearchResult s) {
    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(14),
      decoration:
          BoxDecoration(color: _card, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Venta ${s.codigo}',
              style: const TextStyle(
                  color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
          const SizedBox(height: 4),
          Text('Factura: ${s.numerofactura ?? '-'}',
              style: const TextStyle(color: Colors.white70)),
          Text(
              'Fecha: ${s.fechaventa?.toLocal().toString().substring(0, 16) ?? '-'}',
              style: const TextStyle(color: Colors.white70)),
          Text('Cliente: ${s.clientenombre ?? '-'}',
              style: const TextStyle(color: Colors.white70)),
          Text('Estado: ${s.estado}',
              style: const TextStyle(color: Colors.white70)),
          const Divider(color: Colors.white24, height: 24),
          const Text('Unidades vendidas (toque para verificar)',
              style: TextStyle(color: Colors.white54, fontSize: 12)),
          ...s.unidades.map(_unitTile),
        ],
      ),
    );
  }

  Widget _unitTile(SoldUnit u) {
    final selected = c.selectedUnit?.idunidad == u.idunidad;
    return InkWell(
      onTap: () {
        c.selectUnit(u);
        _serieCtrl.clear();
        _imeiCtrl.clear();
        _showReturnForm = false;
      },
      child: Container(
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          border: Border.all(
              color: selected ? const Color(0xFF38BDF8) : Colors.white24),
          borderRadius: BorderRadius.circular(10),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Serie: ${u.numeroserie}',
                style: const TextStyle(
                    color: Colors.white, fontWeight: FontWeight.w600)),
            Text('IMEI1: ${u.imei1 ?? '-'}  IMEI2: ${u.imei2 ?? '-'}',
                style: const TextStyle(color: Colors.white70, fontSize: 12)),
            if (u.variante != null)
              Text(u.variante!,
                  style: const TextStyle(color: Colors.white54, fontSize: 12)),
          ],
        ),
      ),
    );
  }

  Widget _verifyForm() {
    final u = c.selectedUnit!;
    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(14),
      decoration:
          BoxDecoration(color: _card, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Verificar dispositivo devuelto (unidad ${u.numeroserie})',
              style: const TextStyle(
                  color: Colors.white, fontWeight: FontWeight.bold)),
          const SizedBox(height: 12),
          TextField(
            controller: _serieCtrl,
            style: const TextStyle(color: Colors.white),
            decoration: _dec('N° de serie',
                suffix: IconButton(
                  icon: const Icon(Icons.camera_alt, color: Color(0xFF38BDF8)),
                  onPressed: () => _scanInto(_serieCtrl, 'Escanear N° de serie'),
                )),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _imeiCtrl,
            style: const TextStyle(color: Colors.white),
            keyboardType: TextInputType.number,
            decoration: _dec('IMEI',
                suffix: IconButton(
                  icon: const Icon(Icons.camera_alt, color: Color(0xFF38BDF8)),
                  onPressed: () => _scanInto(_imeiCtrl, 'Escanear IMEI'),
                )),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton(
              onPressed: c.isLoading
                  ? null
                  : () => c.verify(
                      numeroserie: _serieCtrl.text, imei: _imeiCtrl.text),
              child: const Text('Verificar'),
            ),
          ),
          if (c.verification != null) _verificationCard(c.verification!),
        ],
      ),
    );
  }

  Widget _verificationCard(VerificationResult v) {
    if (!v.coincide) {
      final alerta = v.idalerta != null ? ' (#${v.idalerta})' : '';
      return _banner(
          'No coincide: aprobación bloqueada, alerta generada$alerta\n${v.detalle}',
          _red,
          icon: Icons.gpp_bad);
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _banner('Coincide: puede continuar con la devolución\n${v.detalle}',
            _green,
            icon: Icons.verified),
        const SizedBox(height: 12),
        if (c.createdReturn == null && !_showReturnForm)
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: () => setState(() => _showReturnForm = true),
              child: const Text('Registrar devolución'),
            ),
          ),
        if (c.createdReturn == null && _showReturnForm) _returnForm(),
        if (c.createdReturn != null) _createdReturnCard(c.createdReturn!),
      ],
    );
  }

  Widget _returnForm() {
    return Column(
      children: [
        DropdownButtonFormField<String>(
          initialValue: _motivo,
          dropdownColor: _card,
          style: const TextStyle(color: Colors.white),
          decoration: _dec('Motivo'),
          items: returnReasons.entries
              .map((e) => DropdownMenuItem(value: e.key, child: Text(e.value)))
              .toList(),
          onChanged: (v) => setState(() => _motivo = v ?? _motivo),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _descCtrl,
          maxLines: 2,
          style: const TextStyle(color: Colors.white),
          decoration: _dec('Descripción'),
        ),
        const SizedBox(height: 12),
        SizedBox(
          width: double.infinity,
          child: ElevatedButton(
            onPressed: c.isLoading
                ? null
                : () => c.createReturn(
                    motivo: _motivo, descripcion: _descCtrl.text.trim()),
            child: const Text('Crear devolución'),
          ),
        ),
      ],
    );
  }

  Widget _createdReturnCard(ReturnModel r) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        border: Border.all(color: Colors.white24),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Devolución #${r.iddevolucion} - estado: ${r.estado}',
              style: const TextStyle(
                  color: Colors.white, fontWeight: FontWeight.bold)),
          Text('Motivo: ${returnReasons[r.motivo] ?? r.motivo}',
              style: const TextStyle(color: Colors.white70)),
          if (r.estado == 'solicitada') ...[
            const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: c.isLoading ? null : c.approveReturn,
                child: const Text('Aprobar devolución'),
              ),
            ),
          ],
          if (c.successMessage != null)
            _banner(c.successMessage!, _green, icon: Icons.check_circle),
          if (c.blockedMessage != null)
            _banner(c.blockedMessage!, _red, icon: Icons.block),
        ],
      ),
    );
  }

  Widget _historyList() {
    return Container(
      margin: const EdgeInsets.only(top: 16),
      padding: const EdgeInsets.all(14),
      decoration:
          BoxDecoration(color: _card, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('Historial de verificaciones',
              style:
                  TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          if (c.history.isEmpty)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: Text('Sin verificaciones registradas.',
                  style: TextStyle(color: Colors.white54)),
            ),
          ...c.history.map((h) => ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                leading: Icon(h.coincide ? Icons.check_circle : Icons.cancel,
                    color: h.coincide ? _green : _red),
                title: Text('Serie ingresada: ${h.numeroserieingresado}',
                    style: const TextStyle(color: Colors.white)),
                subtitle: Text(
                    '${h.fechaverificacion?.toLocal().toString().substring(0, 16) ?? ''}'
                    '${h.detalle != null ? '\n${h.detalle}' : ''}',
                    style: const TextStyle(color: Colors.white54)),
              )),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0F172A),
      appBar: AppBar(
        backgroundColor: const Color(0xFF0F172A),
        title: const Text('Verificación de devolución'),
      ),
      body: ListenableBuilder(
        listenable: c,
        builder: (context, _) => SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _queryCtrl,
                      style: const TextStyle(color: Colors.white),
                      textInputAction: TextInputAction.search,
                      onSubmitted: c.search,
                      decoration: _dec('Código de venta o N° de factura'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    onPressed:
                        c.isLoading ? null : () => c.search(_queryCtrl.text),
                    icon: const Icon(Icons.search),
                  ),
                ],
              ),
              if (c.isLoading)
                const Padding(
                  padding: EdgeInsets.only(top: 12),
                  child: LinearProgressIndicator(),
                ),
              if (c.errorMessage != null)
                _banner(c.errorMessage!, _red, icon: Icons.error),
              if (c.sale != null) _saleCard(c.sale!),
              if (c.selectedUnit != null) _verifyForm(),
              if (c.sale != null) _historyList(),
            ],
          ),
        ),
      ),
    );
  }
}
