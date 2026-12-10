import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:trazabilidad_mobile/core/api_config.dart';
import 'package:trazabilidad_mobile/controllers/clone_detection_controller.dart';
import 'package:trazabilidad_mobile/controllers/clone_detection_service.dart';
import 'package:trazabilidad_mobile/models/clone_detection_model.dart';

Map<String, dynamic> _summary({String estado = 'pendiente'}) => {
      'idrevision': 7,
      'idunidad': 3,
      'numeroserie': 'SER123',
      'tipoidentificador': 'imei1',
      'valoridentificador': '3567',
      'coincidencias_misma_empresa': 1,
      'coincidencias_otras_empresas': 2,
      'registros_blockchain': 0,
      'idalerta': 9,
      'estado': estado,
      'fechadeteccion': '2026-12-01T10:00:00',
      'fecharesolucion': null,
    };

CloneDetectionController _ctrl(MockClient c) => CloneDetectionController(
    service: CloneDetectionService(client: c, tokenProvider: () async => 'tok'));

http.Response _json(Object body, [int code = 200]) => http.Response(
    jsonEncode(body), code, headers: {'content-type': 'application/json; charset=utf-8'});

void main() {
  test('model parses list item and detail with empty blockchain / null eid', () {
    final s = CloneReviewSummary.fromJson(_summary());
    expect(s.pendiente, isTrue);
    expect(s.coincidenciasOtrasEmpresas, 2);
    final d = CloneReviewDetail.fromJson({
      'idrevision': 7,
      'estado': 'pendiente',
      'tipoidentificador': 'imei1',
      'valoridentificador': '3567',
      'fechadeteccion': '2026-12-01T10:00:00',
      'alerta': {'idalerta': 9, 'gravedad': 'alta', 'descripcion': 'x', 'estado': 'pendiente'},
      'unidad': {'idunidad': 3, 'numeroserie': 'SER123', 'eid': null, 'idvariante': 1},
      'coincidencias_misma_empresa': [
        {'idunidad': 4, 'numeroserie': 'SER9', 'estado': 'disponible'}
      ],
      'coincidencias_otras_empresas': 2,
      'registros_blockchain': [],
    });
    expect(d.unidad.eid, isNull);
    expect(d.registrosBlockchain, isEmpty);
    expect(d.coincidenciasMismaEmpresa.single.numeroserie, 'SER9');
    expect(d.alerta!.gravedad, 'alta');
  });

  test('controller loads reviews with estado filter in query', () async {
    Uri? seen;
    final c = _ctrl(MockClient((req) async {
      seen = req.url;
      expect(req.headers['Authorization'], 'Bearer tok');
      return _json([_summary()]);
    }));
    await c.load(estado: 'pendiente');
    expect(seen!.queryParameters['estado'], 'pendiente');
    expect(c.reviews.length, 1);
    await c.load(estado: null);
    expect(seen!.queryParameters.containsKey('estado'), isFalse);
  });

  test('scan returns message and reloads', () async {
    var gets = 0;
    final c = _ctrl(MockClient((req) async {
      if (req.method == 'POST') return _json({'unidades_analizadas': 10, 'revisiones_creadas': 2});
      gets++;
      return _json([]);
    }));
    final msg = await c.scan();
    expect(msg, 'Inventario analizado: 10 unidades, 2 revisiones nuevas');
    expect(gets, 1);
  });

  test('resolve success sends body and returns null', () async {
    Map<String, dynamic>? body;
    final c = _ctrl(MockClient((req) async {
      if (req.method == 'PATCH') {
        body = jsonDecode(req.body);
        return _json(_summary(estado: 'descartado'));
      }
      return _json([]);
    }));
    final err = await c.resolve(7, 'descartado', 'revisado ok');
    expect(err, isNull);
    expect(body, {'resultado': 'descartado', 'observacion': 'revisado ok'});
  });

  test('observation shorter than 3 chars is rejected without HTTP call', () async {
    var calls = 0;
    final c = _ctrl(MockClient((req) async {
      calls++;
      return _json({});
    }));
    final err = await c.resolve(7, 'descartado', ' a ');
    expect(err, isNotNull);
    expect(calls, 0);
  });

  test('409 surfaces backend detail', () async {
    final c = _ctrl(MockClient((req) async =>
        _json({'detail': 'La revisión ya fue resuelta (descartado).'}, 409)));
    final err = await c.resolve(7, 'descartado', 'abc');
    expect(err, 'La revisión ya fue resuelta (descartado).');
  });

  test('404 without API detail (wrong server) explains how to switch to AWS', () async {
    final c = _ctrl(MockClient((req) async => http.Response(jsonEncode({'status': 'error', 'code': 404, 'message': 'Application not found'}), 404)));
    await c.load(estado: 'descartado');
    expect(c.errorMessage, ApiConfig.wrongServerMessage);
  });
}
