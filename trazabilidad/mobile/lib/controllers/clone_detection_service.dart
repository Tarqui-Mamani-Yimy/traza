import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/api_config.dart';
import '../core/secure_storage.dart';
import '../models/clone_detection_model.dart';

/// CU-040 HTTP client. The http client and token provider are injectable for tests.
class CloneDetectionService {
  final http.Client _client;
  final Future<String?> Function() _tokenProvider;

  CloneDetectionService({http.Client? client, Future<String?> Function()? tokenProvider})
      : _client = client ?? http.Client(),
        _tokenProvider = tokenProvider ?? SecureStorageService.getToken;

  Future<Map<String, String>> _headers() async {
    final token = await _tokenProvider();
    if (token == null) {
      throw Exception('No autenticado. Inicie sesión nuevamente.');
    }
    return {'Content-Type': 'application/json', 'Authorization': 'Bearer $token'};
  }

  String _errorMessage(http.Response r) {
    try {
      final data = jsonDecode(utf8.decode(r.bodyBytes));
      if (data is Map && data['detail'] != null) {
        final d = data['detail'];
        if (d is List) {
          return d.map((e) => e is Map ? (e['msg'] ?? e).toString() : e.toString()).join('; ');
        }
        return d.toString();
      }
    } catch (_) {}
    switch (r.statusCode) {
      case 401:
        return 'Sesión expirada. Inicie sesión nuevamente.';
      case 403:
        return 'No tiene permisos para esta acción.';
      case 404:
        return ApiConfig.wrongServerMessage;
    }
    return 'Error del servidor (${r.statusCode})';
  }

  Future<List<CloneReviewSummary>> fetchReviews({String? estado}) async {
    final params = <String, String>{};
    if (estado != null && estado.isNotEmpty) params['estado'] = estado;
    final uri = Uri.parse(ApiConfig.cloneDetectionReviews)
        .replace(queryParameters: params.isEmpty ? null : params);
    final r = await _client.get(uri, headers: await _headers());
    if (r.statusCode == 200) {
      final list = jsonDecode(utf8.decode(r.bodyBytes)) as List;
      return list.map((e) => CloneReviewSummary.fromJson(Map<String, dynamic>.from(e))).toList();
    }
    throw Exception(_errorMessage(r));
  }

  Future<CloneReviewDetail> fetchDetail(int id) async {
    final r = await _client.get(Uri.parse(ApiConfig.cloneDetectionReview(id)), headers: await _headers());
    if (r.statusCode == 200) {
      return CloneReviewDetail.fromJson(jsonDecode(utf8.decode(r.bodyBytes)));
    }
    throw Exception(_errorMessage(r));
  }

  Future<CloneScanResult> scan() async {
    final r = await _client.post(Uri.parse(ApiConfig.cloneDetectionScan), headers: await _headers());
    if (r.statusCode == 200) {
      return CloneScanResult.fromJson(jsonDecode(utf8.decode(r.bodyBytes)));
    }
    throw Exception(_errorMessage(r));
  }

  Future<CloneReviewSummary> resolve(int id, String resultado, String observacion) async {
    final r = await _client.patch(
      Uri.parse(ApiConfig.cloneDetectionReview(id)),
      headers: await _headers(),
      body: jsonEncode({'resultado': resultado, 'observacion': observacion}),
    );
    if (r.statusCode == 200) {
      return CloneReviewSummary.fromJson(jsonDecode(utf8.decode(r.bodyBytes)));
    }
    throw Exception(_errorMessage(r));
  }
}
