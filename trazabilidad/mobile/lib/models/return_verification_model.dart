// CU-041: models for anti-fraud return verification.

String? _str(dynamic v) => v?.toString();

class SoldUnit {
  final int idunidad;
  final String numeroserie;
  final String? imei1;
  final String? imei2;
  final String? eid;
  final String? variante;
  final String? estado;

  SoldUnit({
    required this.idunidad,
    required this.numeroserie,
    this.imei1,
    this.imei2,
    this.eid,
    this.variante,
    this.estado,
  });

  factory SoldUnit.fromJson(Map<String, dynamic> j) => SoldUnit(
        idunidad: j['idunidad'] as int,
        numeroserie: (j['numeroserie'] ?? '').toString(),
        imei1: _str(j['imei1']),
        imei2: _str(j['imei2']),
        eid: _str(j['eid']),
        variante: _str(j['variante']),
        estado: _str(j['estado']),
      );
}

class SaleSearchResult {
  final int idventa;
  final String codigo;
  final String? numerofactura;
  final DateTime? fechaventa;
  final String estado;
  final String? clientenombre;
  final List<SoldUnit> unidades;

  SaleSearchResult({
    required this.idventa,
    required this.codigo,
    this.numerofactura,
    this.fechaventa,
    required this.estado,
    this.clientenombre,
    this.unidades = const [],
  });

  factory SaleSearchResult.fromJson(Map<String, dynamic> j) => SaleSearchResult(
        idventa: j['idventa'] as int,
        codigo: (j['codigo'] ?? '').toString(),
        numerofactura: _str(j['numerofactura']),
        fechaventa: j['fechaventa'] == null
            ? null
            : DateTime.tryParse(j['fechaventa'].toString()),
        estado: (j['estado'] ?? '').toString(),
        clientenombre: _str(j['clientenombre']),
        unidades: ((j['unidades'] as List?) ?? [])
            .map((e) => SoldUnit.fromJson(e as Map<String, dynamic>))
            .toList(),
      );
}

class VerificationResult {
  final int idverificacion;
  final bool coincide;
  final bool puedeContinuar;
  final String detalle;
  final int? idalerta;

  VerificationResult({
    required this.idverificacion,
    required this.coincide,
    required this.puedeContinuar,
    required this.detalle,
    this.idalerta,
  });

  factory VerificationResult.fromJson(Map<String, dynamic> j) =>
      VerificationResult(
        idverificacion: j['idverificacion'] as int,
        coincide: j['coincide'] == true,
        puedeContinuar: j['puede_continuar'] == true,
        detalle: (j['detalle'] ?? '').toString(),
        idalerta: j['idalerta'] as int?,
      );
}

class VerificationHistoryItem {
  final int idverificacion;
  final int idunidad;
  final String numeroserie;
  final String numeroserieingresado;
  final String? imeiingresado;
  final bool coincide;
  final String? detalle;
  final int? idalerta;
  final int? iddevolucion;
  final DateTime? fechaverificacion;

  VerificationHistoryItem({
    required this.idverificacion,
    required this.idunidad,
    required this.numeroserie,
    required this.numeroserieingresado,
    this.imeiingresado,
    required this.coincide,
    this.detalle,
    this.idalerta,
    this.iddevolucion,
    this.fechaverificacion,
  });

  factory VerificationHistoryItem.fromJson(Map<String, dynamic> j) =>
      VerificationHistoryItem(
        idverificacion: j['idverificacion'] as int,
        idunidad: j['idunidad'] as int,
        numeroserie: (j['numeroserie'] ?? '').toString(),
        numeroserieingresado: (j['numeroserieingresado'] ?? '').toString(),
        imeiingresado: _str(j['imeiingresado']),
        coincide: j['coincide'] == true,
        detalle: _str(j['detalle']),
        idalerta: j['idalerta'] as int?,
        iddevolucion: j['iddevolucion'] as int?,
        fechaverificacion: j['fechaverificacion'] == null
            ? null
            : DateTime.tryParse(j['fechaverificacion'].toString()),
      );
}

class ReturnModel {
  final int iddevolucion;
  final int idventa;
  final String motivo;
  final String estado;
  final List<String> series;

  ReturnModel({
    required this.iddevolucion,
    required this.idventa,
    required this.motivo,
    required this.estado,
    this.series = const [],
  });

  factory ReturnModel.fromJson(Map<String, dynamic> j) => ReturnModel(
        iddevolucion: j['iddevolucion'] as int,
        idventa: j['idventa'] as int,
        motivo: (j['motivo'] ?? '').toString(),
        estado: (j['estado'] ?? '').toString(),
        series: ((j['unidades'] as List?) ?? [])
            .map((u) => (u['numeroserie'] ?? '').toString())
            .toList(),
      );
}

/// Backend enum values for the return reason.
const returnReasons = <String, String>{
  'defecto_fabrica': 'Defecto de fábrica',
  'daño_transporte': 'Daño en transporte',
  'producto_incorrecto': 'Producto incorrecto',
  'insatisfaccion_cliente': 'Insatisfacción del cliente',
  'garantia': 'Garantía',
};
