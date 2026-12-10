// CU-040: models for clone detection reviews.

DateTime? _parseDate(dynamic v) => v == null ? null : DateTime.tryParse(v.toString());

class CloneReviewSummary {
  final int idrevision;
  final int idunidad;
  final String? numeroserie;
  final String tipoidentificador;
  final String valoridentificador;
  final int coincidenciasMismaEmpresa;
  final int coincidenciasOtrasEmpresas;
  final int registrosBlockchain;
  final int? idalerta;
  final String estado;
  final DateTime? fechadeteccion;

  CloneReviewSummary({
    required this.idrevision,
    required this.idunidad,
    this.numeroserie,
    required this.tipoidentificador,
    required this.valoridentificador,
    required this.coincidenciasMismaEmpresa,
    required this.coincidenciasOtrasEmpresas,
    required this.registrosBlockchain,
    this.idalerta,
    required this.estado,
    this.fechadeteccion,
  });

  bool get pendiente => estado == 'pendiente';

  factory CloneReviewSummary.fromJson(Map<String, dynamic> json) => CloneReviewSummary(
        idrevision: json['idrevision'] ?? 0,
        idunidad: json['idunidad'] ?? 0,
        numeroserie: json['numeroserie'],
        tipoidentificador: json['tipoidentificador'] ?? '',
        valoridentificador: json['valoridentificador'] ?? '',
        coincidenciasMismaEmpresa: json['coincidencias_misma_empresa'] ?? 0,
        coincidenciasOtrasEmpresas: json['coincidencias_otras_empresas'] ?? 0,
        registrosBlockchain: json['registros_blockchain'] ?? 0,
        idalerta: json['idalerta'],
        estado: json['estado'] ?? 'pendiente',
        fechadeteccion: _parseDate(json['fechadeteccion']),
      );
}

class CloneAlertInfo {
  final int idalerta;
  final String gravedad;
  final String descripcion;
  final String estado;

  CloneAlertInfo({
    required this.idalerta,
    required this.gravedad,
    required this.descripcion,
    required this.estado,
  });

  factory CloneAlertInfo.fromJson(Map<String, dynamic> json) => CloneAlertInfo(
        idalerta: json['idalerta'] ?? 0,
        gravedad: json['gravedad'] ?? '',
        descripcion: json['descripcion'] ?? '',
        estado: json['estado'] ?? '',
      );
}

class CloneUnitInfo {
  final int idunidad;
  final String numeroserie;
  final String? imei1;
  final String? imei2;
  final String? eid;
  final String? estado;
  final String? variante;

  CloneUnitInfo({
    required this.idunidad,
    required this.numeroserie,
    this.imei1,
    this.imei2,
    this.eid,
    this.estado,
    this.variante,
  });

  factory CloneUnitInfo.fromJson(Map<String, dynamic> json) => CloneUnitInfo(
        idunidad: json['idunidad'] ?? 0,
        numeroserie: json['numeroserie'] ?? '',
        imei1: json['imei1'],
        imei2: json['imei2'],
        eid: json['eid'],
        estado: json['estado'],
        variante: json['variante'],
      );
}

class CloneMatchInfo {
  final int idunidad;
  final String numeroserie;
  final String? estado;

  CloneMatchInfo({required this.idunidad, required this.numeroserie, this.estado});

  factory CloneMatchInfo.fromJson(Map<String, dynamic> json) => CloneMatchInfo(
        idunidad: json['idunidad'] ?? 0,
        numeroserie: json['numeroserie'] ?? '',
        estado: json['estado'],
      );
}

class CloneBlockchainRecord {
  final int? idunidad;
  final String? txhash;
  final String payloadhash;
  final String? estado;
  final String? network;
  final DateTime? fechaenvio;

  CloneBlockchainRecord({
    this.idunidad,
    this.txhash,
    required this.payloadhash,
    this.estado,
    this.network,
    this.fechaenvio,
  });

  factory CloneBlockchainRecord.fromJson(Map<String, dynamic> json) => CloneBlockchainRecord(
        idunidad: json['idunidad'],
        txhash: json['txhash'],
        payloadhash: json['payloadhash'] ?? '',
        estado: json['estado'],
        network: json['network'],
        fechaenvio: _parseDate(json['fechaenvio']),
      );
}

class CloneReviewDetail {
  final int idrevision;
  final String estado;
  final String tipoidentificador;
  final String valoridentificador;
  final String? estadoanteriorunidad;
  final String? observacion;
  final DateTime? fechadeteccion;
  final DateTime? fecharesolucion;
  final CloneAlertInfo? alerta;
  final CloneUnitInfo unidad;
  final List<CloneMatchInfo> coincidenciasMismaEmpresa;
  final int coincidenciasOtrasEmpresas;
  final List<CloneBlockchainRecord> registrosBlockchain;

  CloneReviewDetail({
    required this.idrevision,
    required this.estado,
    required this.tipoidentificador,
    required this.valoridentificador,
    this.estadoanteriorunidad,
    this.observacion,
    this.fechadeteccion,
    this.fecharesolucion,
    this.alerta,
    required this.unidad,
    required this.coincidenciasMismaEmpresa,
    required this.coincidenciasOtrasEmpresas,
    required this.registrosBlockchain,
  });

  bool get pendiente => estado == 'pendiente';

  factory CloneReviewDetail.fromJson(Map<String, dynamic> json) => CloneReviewDetail(
        idrevision: json['idrevision'] ?? 0,
        estado: json['estado'] ?? 'pendiente',
        tipoidentificador: json['tipoidentificador'] ?? '',
        valoridentificador: json['valoridentificador'] ?? '',
        estadoanteriorunidad: json['estadoanteriorunidad'],
        observacion: json['observacion'],
        fechadeteccion: _parseDate(json['fechadeteccion']),
        fecharesolucion: _parseDate(json['fecharesolucion']),
        alerta: json['alerta'] == null
            ? null
            : CloneAlertInfo.fromJson(Map<String, dynamic>.from(json['alerta'])),
        unidad: CloneUnitInfo.fromJson(Map<String, dynamic>.from(json['unidad'] ?? {})),
        coincidenciasMismaEmpresa: ((json['coincidencias_misma_empresa'] ?? []) as List)
            .map((e) => CloneMatchInfo.fromJson(Map<String, dynamic>.from(e)))
            .toList(),
        coincidenciasOtrasEmpresas: json['coincidencias_otras_empresas'] ?? 0,
        registrosBlockchain: ((json['registros_blockchain'] ?? []) as List)
            .map((e) => CloneBlockchainRecord.fromJson(Map<String, dynamic>.from(e)))
            .toList(),
      );
}

class CloneScanResult {
  final int unidadesAnalizadas;
  final int revisionesCreadas;

  CloneScanResult({required this.unidadesAnalizadas, required this.revisionesCreadas});

  factory CloneScanResult.fromJson(Map<String, dynamic> json) => CloneScanResult(
        unidadesAnalizadas: json['unidades_analizadas'] ?? 0,
        revisionesCreadas: json['revisiones_creadas'] ?? 0,
      );

  String get message =>
      'Inventario analizado: $unidadesAnalizadas unidades, $revisionesCreadas revisiones nuevas';
}
