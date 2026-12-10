import 'package:flutter/material.dart';
import '../models/clone_detection_model.dart';
import 'clone_detection_service.dart';

class CloneDetectionController extends ChangeNotifier {
  final CloneDetectionService _service;

  CloneDetectionController({CloneDetectionService? service})
      : _service = service ?? CloneDetectionService();

  List<CloneReviewSummary> reviews = [];
  bool isLoading = false;
  bool isBusy = false;
  String? errorMessage;
  /// null = all; otherwise pendiente | clon_confirmado | descartado.
  String? filtroEstado = 'pendiente';

  static String _clean(Object e) => e.toString().replaceAll('Exception: ', '');

  Future<void> load({String? estado, bool keepFilter = false}) async {
    if (!keepFilter) filtroEstado = estado;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      reviews = await _service.fetchReviews(estado: filtroEstado);
    } catch (e) {
      errorMessage = _clean(e);
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  Future<CloneReviewDetail> fetchDetail(int id) => _service.fetchDetail(id);

  /// Returns the SnackBar message, or null on error (see [errorMessage]).
  Future<String?> scan() async {
    isBusy = true;
    errorMessage = null;
    notifyListeners();
    try {
      final result = await _service.scan();
      isBusy = false;
      await load(keepFilter: true);
      return result.message;
    } catch (e) {
      errorMessage = _clean(e);
      isBusy = false;
      notifyListeners();
      return null;
    }
  }

  /// Client-side validation of the observation (min 3 chars).
  static String? validateObservation(String? value) {
    if (value == null || value.trim().length < 3) {
      return 'La observación debe tener al menos 3 caracteres.';
    }
    return null;
  }

  /// Resolves a review. Returns null on success or the error message.
  Future<String?> resolve(int id, String resultado, String observacion) async {
    final invalid = validateObservation(observacion);
    if (invalid != null) return invalid;
    isBusy = true;
    notifyListeners();
    try {
      await _service.resolve(id, resultado, observacion.trim());
      isBusy = false;
      await load(keepFilter: true);
      return null;
    } catch (e) {
      isBusy = false;
      notifyListeners();
      return _clean(e);
    }
  }
}
