import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:trazabilidad_mobile/core/api_config.dart';
import 'package:trazabilidad_mobile/controllers/return_verification_controller.dart';
import 'package:trazabilidad_mobile/controllers/return_verification_service.dart';
import 'package:trazabilidad_mobile/models/return_verification_model.dart';

const _sale = {
  'idventa': 7,
  'codigo': 'V-000007',
  'numerofactura': 'F-100',
  'fechaventa': '2026-12-01T10:00:00',
  'estado': 'completada',
  'total': '1000.00',
  'clientenombre': 'Ana',
  'unidades': [
    {
      'idunidad': 3,
      'numeroserie': 'SER3',
      'imei1': '111',
      'imei2': null,
      'eid': null,
      'uuidpublico': 'u',
      'variante': '256GB',
      'estado': 'vendida'
    }
  ],
};

http.Response _json(Object body, [int code = 200]) => http.Response(
    jsonEncode(body), code,
    headers: {'content-type': 'application/json; charset=utf-8'});

ReturnVerificationController _make(MockClientHandler h) =>
    ReturnVerificationController(
      service: ReturnVerificationService(
        client: MockClient(h),
        tokenProvider: () async => 'tok',
      ),
    );

Future<ReturnVerificationController> _withUnit(MockClientHandler h) async {
  final c = _make(h);
  await c.search('V-000007');
  c.selectUnit(c.sale!.unidades.first);
  return c;
}

void main() {
  test('model parses sale, units and verification result', () {
    final s = SaleSearchResult.fromJson(Map<String, dynamic>.from(_sale));
    expect(s.codigo, 'V-000007');
    expect(s.unidades.single.imei1, '111');
    final v = VerificationResult.fromJson({
      'idverificacion': 1,
      'coincide': false,
      'puede_continuar': false,
      'detalle': 'x',
      'idalerta': 9
    });
    expect(v.coincide, false);
    expect(v.idalerta, 9);
  });

  test('search success loads sale and history (newest first)', () async {
    final c = _make((r) async {
      if (r.url.path.endsWith('/verifications')) {
        return _json([
          {
            'idverificacion': 1, 'idventa': 7, 'idunidad': 3,
            'numeroserie': 'SER3', 'numeroserieingresado': 'A',
            'coincide': true, 'fechaverificacion': '2026-12-01T10:00:00'
          },
          {
            'idverificacion': 2, 'idventa': 7, 'idunidad': 3,
            'numeroserie': 'SER3', 'numeroserieingresado': 'B',
            'coincide': false, 'fechaverificacion': '2026-12-02T10:00:00'
          },
        ]);
      }
      expect(r.url.queryParameters['q'], 'V-000007');
      expect(r.headers['Authorization'], 'Bearer tok');
      return _json(_sale);
    });
    await c.search('V-000007');
    expect(c.sale!.idventa, 7);
    expect(c.history.first.idverificacion, 2);
    expect(c.errorMessage, isNull);
  });

  test('search 404 exposes detail message', () async {
    final c = _make((r) async => _json({'detail': 'Venta no encontrada'}, 404));
    await c.search('X');
    expect(c.sale, isNull);
    expect(c.errorMessage, 'Venta no encontrada');
  });

  test('verify match vs mismatch', () async {
    var match = true;
    final c = await _withUnit((r) async {
      if (r.method == 'POST') {
        return _json({
          'idverificacion': 5,
          'coincide': match,
          'puede_continuar': match,
          'detalle': match ? 'ok' : 'No coinciden',
          'idalerta': match ? null : 12,
        }, 201);
      }
      return r.url.path.endsWith('/verifications') ? _json([]) : _json(_sale);
    });
    await c.verify(numeroserie: 'SER3', imei: '111');
    expect(c.verification!.coincide, true);
    match = false;
    await c.verify(numeroserie: 'BAD');
    expect(c.verification!.coincide, false);
    expect(c.verification!.idalerta, 12);
  });

  test('approve 409 exposes blocked message', () async {
    final c = await _withUnit((r) async {
      if (r.method == 'POST' && r.url.path.endsWith('/returns')) {
        return _json({
          'iddevolucion': 4, 'idventa': 7, 'motivo': 'garantia',
          'estado': 'solicitada', 'unidades': []
        }, 201);
      }
      if (r.method == 'PATCH') {
        return _json({'detail': 'Aprobación bloqueada: falta verificación'}, 409);
      }
      return r.url.path.endsWith('/verifications') ? _json([]) : _json(_sale);
    });
    await c.createReturn(motivo: 'garantia');
    expect(c.createdReturn!.iddevolucion, 4);
    await c.approveReturn();
    expect(c.blockedMessage, startsWith('Aprobación bloqueada'));
    expect(c.successMessage, isNull);
  });

  test('approve success', () async {
    final c = await _withUnit((r) async {
      if (r.method == 'POST' && r.url.path.endsWith('/returns')) {
        return _json({
          'iddevolucion': 4, 'idventa': 7, 'motivo': 'garantia',
          'estado': 'solicitada', 'unidades': []
        }, 201);
      }
      if (r.method == 'PATCH') {
        return _json({
          'iddevolucion': 4, 'idventa': 7, 'motivo': 'garantia',
          'estado': 'aprobada', 'unidades': []
        });
      }
      return r.url.path.endsWith('/verifications') ? _json([]) : _json(_sale);
    });
    await c.createReturn(motivo: 'garantia');
    await c.approveReturn();
    expect(c.createdReturn!.estado, 'aprobada');
    expect(c.successMessage, isNotNull);
  });

  test('404 without API detail (wrong server) explains how to switch to AWS', () async {
    final c = _make((req) async => http.Response(jsonEncode({'status': 'error', 'code': 404, 'message': 'Application not found'}), 404));
    await c.search('F-DEMO-0001');
    expect(c.errorMessage, ApiConfig.wrongServerMessage);
  });
}
