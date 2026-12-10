import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/api_config.dart';
import '../core/secure_storage.dart';
import '../models/return_verification_model.dart';

/// CU-041 / CU-029 HTTP client. The http client is injectable for tests.
class ReturnVerificationService {
  final http.Client _client;
  final Future<String?> Function() _tokenProvider;

  ReturnVerificationService({
    http.Client? client,
    Future<String?> Function()? tokenProvider,
  })  : _client = client ?? http.Client(),
        _tokenProvider = tokenProvider ?? SecureStorageService.getToken;

  Future<Map<String, String>> _headers() async {
    final token = await _tokenProvider();
    if (token == null) {
      throw Exception('No autenticado. Inicie sesión nuevamente.');
    }
    return {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer $token',
    };
  }

  static String _errorMessage(http.Response r) {
    try {
      final data = jsonDecode(utf8.decode(r.bodyBytes));
      if (data is Map && data['detail'] != null) {
        final d = data['detail'];
        if (d is List) {
          return d
              .map((e) => e is Map ? (e['msg'] ?? e).toString() : e.toString())
              .join('; ');
        }
        return d.toString();
      }
    } catch (_) {}
    if (r.statusCode == 404) return ApiConfig.wrongServerMessage;
    return 'Error del servidor (${r.statusCode})';
  }

  dynamic _decode(http.Response r, Set<int> ok) {
    if (ok.contains(r.statusCode)) return jsonDecode(utf8.decode(r.bodyBytes));
    throw Exception(_errorMessage(r));
  }

  Future<SaleSearchResult> searchSale(String q) async {
    final uri = Uri.parse(ApiConfig.returnVerificationSales)
        .replace(queryParameters: {'q': q});
    final r = await _client.get(uri, headers: await _headers());
    return SaleSearchResult.fromJson(_decode(r, {200}));
  }

  Future<VerificationResult> verify({
    required int idventa,
    required int idunidad,
    required String numeroserie,
    String? imei,
    int? iddevolucion,
  }) async {
    final r = await _client.post(
      Uri.parse(ApiConfig.returnVerification),
      headers: await _headers(),
      body: jsonEncode({
        'idventa': idventa,
        'idunidad': idunidad,
        'numeroserie': numeroserie,
        if (imei != null && imei.isNotEmpty) 'imei': imei,
        if (iddevolucion != null) 'iddevolucion': iddevolucion,
      }),
    );
    return VerificationResult.fromJson(_decode(r, {200, 201}));
  }

  Future<List<VerificationHistoryItem>> history(int idventa) async {
    final r = await _client.get(
      Uri.parse(ApiConfig.returnVerificationHistory(idventa)),
      headers: await _headers(),
    );
    return (_decode(r, {200}) as List)
        .map((e) => VerificationHistoryItem.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<ReturnModel> createReturn({
    required int idventa,
    required int idunidad,
    required String motivo,
    String? descripcion,
  }) async {
    final r = await _client.post(
      Uri.parse(ApiConfig.returns),
      headers: await _headers(),
      body: jsonEncode({
        'idventa': idventa,
        'motivo': motivo,
        if (descripcion != null && descripcion.isNotEmpty)
          'descripcion': descripcion,
        'idunidades': [idunidad],
      }),
    );
    return ReturnModel.fromJson(_decode(r, {200, 201}));
  }

  Future<ReturnModel> updateReturnEstado(int iddevolucion, String estado) async {
    final r = await _client.patch(
      Uri.parse(ApiConfig.returnEstado(iddevolucion)),
      headers: await _headers(),
      body: jsonEncode({'estado': estado}),
    );
    return ReturnModel.fromJson(_decode(r, {200}));
  }
}
