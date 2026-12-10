import 'package:flutter/material.dart';
import '../models/return_verification_model.dart';
import 'return_verification_service.dart';

class ReturnVerificationController extends ChangeNotifier {
  final ReturnVerificationService _service;

  ReturnVerificationController({ReturnVerificationService? service})
      : _service = service ?? ReturnVerificationService();

  SaleSearchResult? sale;
  SoldUnit? selectedUnit;
  VerificationResult? verification;
  ReturnModel? createdReturn;
  List<VerificationHistoryItem> history = [];

  bool isLoading = false;
  String? errorMessage; // generic errors
  String? blockedMessage; // 409 from approval (anti-fraud block)
  String? successMessage;

  static String _clean(Object e) => e.toString().replaceAll('Exception: ', '');

  void _reset({bool keepSale = false}) {
    if (!keepSale) {
      sale = null;
      history = [];
    }
    selectedUnit = null;
    verification = null;
    createdReturn = null;
    errorMessage = null;
    blockedMessage = null;
    successMessage = null;
  }

  Future<void> search(String q) async {
    final query = q.trim();
    if (query.isEmpty) return;
    _reset();
    isLoading = true;
    notifyListeners();
    try {
      sale = await _service.searchSale(query);
      await _loadHistory();
    } catch (e) {
      errorMessage = _clean(e);
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  Future<void> _loadHistory() async {
    final s = sale;
    if (s == null) return;
    try {
      final items = await _service.history(s.idventa);
      items.sort((a, b) => (b.fechaverificacion ?? DateTime(0))
          .compareTo(a.fechaverificacion ?? DateTime(0)));
      history = items;
    } catch (_) {
      history = [];
    }
  }

  void selectUnit(SoldUnit unit) {
    selectedUnit = unit;
    verification = null;
    createdReturn = null;
    errorMessage = null;
    blockedMessage = null;
    successMessage = null;
    notifyListeners();
  }

  Future<void> verify({required String numeroserie, String? imei}) async {
    final s = sale;
    final u = selectedUnit;
    if (s == null || u == null) return;
    if (numeroserie.trim().isEmpty) {
      errorMessage = 'Ingrese el número de serie.';
      notifyListeners();
      return;
    }
    isLoading = true;
    errorMessage = null;
    blockedMessage = null;
    verification = null;
    createdReturn = null;
    notifyListeners();
    try {
      verification = await _service.verify(
        idventa: s.idventa,
        idunidad: u.idunidad,
        numeroserie: numeroserie.trim(),
        imei: imei?.trim(),
      );
      await _loadHistory();
    } catch (e) {
      errorMessage = _clean(e);
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  Future<void> createReturn({required String motivo, String? descripcion}) async {
    final s = sale;
    final u = selectedUnit;
    if (s == null || u == null) return;
    isLoading = true;
    errorMessage = null;
    blockedMessage = null;
    notifyListeners();
    try {
      createdReturn = await _service.createReturn(
        idventa: s.idventa,
        idunidad: u.idunidad,
        motivo: motivo,
        descripcion: descripcion,
      );
    } catch (e) {
      errorMessage = _clean(e);
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  Future<void> approveReturn() async {
    final r = createdReturn;
    if (r == null) return;
    isLoading = true;
    errorMessage = null;
    blockedMessage = null;
    successMessage = null;
    notifyListeners();
    try {
      createdReturn = await _service.updateReturnEstado(r.iddevolucion, 'aprobada');
      successMessage = 'Devolución #${r.iddevolucion} aprobada correctamente.';
    } catch (e) {
      final msg = _clean(e);
      if (msg.contains('Aprobación bloqueada')) {
        blockedMessage = msg;
      } else {
        errorMessage = msg;
      }
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }
}
