import 'dart:async';
import 'package:flutter/foundation.dart' show debugPrint, kIsWeb;
import 'package:http/http.dart' as http;
import 'secure_storage.dart';

class ApiConfig {
  /// Presets recomendados según el tipo de conexión:
  static const String cloudAws = 'https://d1h2syuzohtixp.cloudfront.net/api/v1';
  static const String cloudRailway = 'https://grupo5si2-production-380b.up.railway.app/api/v1';
  static const String usbLocalhost = 'http://127.0.0.1:8000/api/v1';
  static const String wifiLanHost = 'http://192.168.1.2:8000/api/v1';
  static const String emulatorHost = 'http://10.0.2.2:8000/api/v1';

  /// Shown when the configured host answers 404 without the API's JSON `detail`
  /// (e.g. the retired Railway app): the endpoint does not exist on that server.
  static const String wrongServerMessage =
      'El servidor configurado no tiene esta función. En el login toca el ícono de servidor y elige "AWS (CloudFront)".';

  /// cloudRailway is retired (its app answers 404 to everything): it is no longer auto-selected.
  static const List<String> candidateHosts = [
    cloudAws,
    usbLocalhost,
    wifiLanHost,
    emulatorHost,
  ];

  static String _activeBaseUrl = _defaultBaseUrl;
  static bool _initialized = false;

  static String get _defaultBaseUrl {
    if (kIsWeb) return usbLocalhost;
    // Default to the AWS deployment; local hosts stay selectable from the login screen.
    return cloudAws;
  }

  static String get baseUrl => _activeBaseUrl;

  /// Inicializa la configuración cargando la URL guardada o auto-detectando
  static Future<void> initialize() async {
    if (_initialized) return;
    _initialized = true;

    try {
      final saved = await SecureStorageService.getServerUrl();
      if (saved != null && saved.trim().isNotEmpty) {
        final normalized = _normalizeUrl(saved);
        // Keep the saved host only if it is a live API; a retired or unreachable
        // host (e.g. the old Railway app) falls back to auto-detection (AWS first).
        if (normalized != cloudRailway && await testConnection(normalized)) {
          _activeBaseUrl = normalized;
          debugPrint('[ApiConfig] Usando URL guardada: $_activeBaseUrl');
          return;
        }
        debugPrint('[ApiConfig] URL guardada no disponible ($normalized), auto-detectando');
      }

      // Auto-detección rápida inicial
      final working = await autoDetectWorkingUrl();
      if (working != null) {
        _activeBaseUrl = working;
        await SecureStorageService.saveServerUrl(working);
        debugPrint('[ApiConfig] Auto-detectado host activo: $_activeBaseUrl');
      }
    } catch (e) {
      debugPrint('[ApiConfig] Error al inicializar: $e');
    }
  }

  /// Establece manualmente una nueva URL base y la persiste
  static Future<void> setBaseUrl(String url) async {
    _activeBaseUrl = _normalizeUrl(url);
    await SecureStorageService.saveServerUrl(_activeBaseUrl);
    debugPrint('[ApiConfig] Nueva URL base fijada: $_activeBaseUrl');
  }

  /// Normaliza la URL agregando http:// y /api/v1 si corresponde
  static String _normalizeUrl(String url) {
    var clean = url.trim();
    if (!clean.startsWith('http://') && !clean.startsWith('https://')) {
      clean = 'http://$clean';
    }
    while (clean.endsWith('/')) {
      clean = clean.substring(0, clean.length - 1);
    }
    if (!clean.endsWith('/api/v1')) {
      clean = '$clean/api/v1';
    }
    return clean;
  }

  /// Prueba si un host responde HTTP (el endpoint /auth/me responde 401 si está vivo)
  /// A live API answers /auth/me with 401 (no token) or 200; any other status
  /// (e.g. a platform 404 page) means the host does not serve this API.
  static Future<bool> testConnection(String url, {Duration timeout = const Duration(seconds: 6)}) async {
    final normalized = _normalizeUrl(url);
    try {
      final uri = Uri.parse('$normalized/auth/me');
      final resp = await http.get(uri).timeout(timeout);
      return resp.statusCode == 401 || resp.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  /// Escanea candidatos en paralelo y retorna el primero que responda
  static Future<String?> autoDetectWorkingUrl() async {
    final listToTest = <String>[
      _activeBaseUrl,
      ...candidateHosts.where((h) => h != _activeBaseUrl),
    ];

    for (final candidate in listToTest) {
      final isAlive = await testConnection(candidate);
      if (isAlive) {
        return candidate;
      }
    }
    return null;
  }

  // Rutas de la API
  static String get login => '$baseUrl/auth/login';
  static String get refresh => '$baseUrl/auth/refresh';
  static String get logout => '$baseUrl/auth/logout';
  static String get me => '$baseUrl/auth/me';
  static String get forgotPassword => '$baseUrl/auth/forgot-password';
  static String get resetPassword => '$baseUrl/auth/reset-password';
  static String get notifications => '$baseUrl/notifications';
  static String get bitacora => '$baseUrl/bitacora';
  static String get qrUnits => '$baseUrl/qr/units';
  static String get qrGenerate => '$baseUrl/qr/generate';
  static String get qrBase => '$baseUrl/qr';
  static String traceByUuid(String uuidpublico) => '$baseUrl/trace/$uuidpublico';
  static String certificateByUuid(String uuidpublico) => '$baseUrl/certificates/public/$uuidpublico';
  static String get alerts => '$baseUrl/alerts';
  static String get alertSummary => '$baseUrl/alerts/summary';
  static String alertEstado(int idalerta) => '$baseUrl/alerts/$idalerta/estado';
  static String get reportSuspicion => '$baseUrl/reports/suspicion';
  static String get reportsAnalytics => '$baseUrl/reports/analytics';
  static String get shipments => '$baseUrl/shipments';
  static String get purchases => '$baseUrl/purchases';
  static String get consumerHistory => '$baseUrl/consumer/history';
  static String get billingNotifications => '$baseUrl/billing/notifications';
  static String get actors => '$baseUrl/actors';
  static String get tenantCatalog => '$baseUrl/tenant-catalog';
  static String get aiVoiceReport => '$baseUrl/ai/voice-report';
  static String get pricingRecommendations => '$baseUrl/tenant-catalog/recommendations';
  // CU-040: clone detection
  static String get cloneDetectionScan => '$baseUrl/clone-detection/scan';
  static String get cloneDetectionReviews => '$baseUrl/clone-detection/reviews';
  static String cloneDetectionReview(int idrevision) => '$baseUrl/clone-detection/reviews/$idrevision';
  static String cloneDetectionUnitCheck(int idunidad) => '$baseUrl/clone-detection/units/$idunidad/check';
  // CU-041: return anti-fraud verification (+ CU-029 returns)
  static String get returnVerification => '$baseUrl/return-verification';
  static String get returnVerificationSales => '$baseUrl/return-verification/sales';
  static String returnVerificationHistory(int idventa) => '$baseUrl/return-verification/sales/$idventa/verifications';
  static String get returns => '$baseUrl/returns';
  static String returnEstado(int iddevolucion) => '$baseUrl/returns/$iddevolucion/estado';
  static String aiReportExport(String reportId, String format) => '$baseUrl/ai/reports/$reportId/export?format=$format';
}

