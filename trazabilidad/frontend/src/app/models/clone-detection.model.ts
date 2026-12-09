// Modelos de detección de clonación de dispositivos (CU-040)

export interface CloneScanResponse {
  unidades_analizadas: number;
  revisiones_creadas: number;
}

export interface CloneReview {
  idrevision: number;
  idunidad: number;
  numeroserie?: string | null;
  tipoidentificador: string;
  valoridentificador: string;
  coincidencias_misma_empresa: number;
  coincidencias_otras_empresas: number;
  registros_blockchain: number;
  idalerta?: number | null;
  estado: string;
  fechadeteccion: string;
  fecharesolucion?: string | null;
}

export interface CloneReviewAlert {
  idalerta: number;
  gravedad: string;
  descripcion: string;
  estado: string;
}

export interface CloneReviewUnit {
  idunidad: number;
  numeroserie: string;
  imei1?: string | null;
  imei2?: string | null;
  eid?: string | null;
  estado?: string | null;
  idvariante: number;
  variante?: string | null;
}

export interface CloneMatch {
  idunidad: number;
  numeroserie: string;
  estado?: string | null;
}

export interface CloneBlockchainRecord {
  idunidad?: number | null;
  txhash?: string | null;
  payloadhash: string;
  estado?: string | null;
  network?: string | null;
  fechaenvio?: string | null;
}

export interface CloneReviewDetail {
  idrevision: number;
  estado: string;
  tipoidentificador: string;
  valoridentificador: string;
  estadoanteriorunidad?: string | null;
  observacion?: string | null;
  idusuarioresolutor?: number | null;
  fechadeteccion: string;
  fecharesolucion?: string | null;
  alerta?: CloneReviewAlert | null;
  unidad: CloneReviewUnit;
  coincidencias_misma_empresa: CloneMatch[];
  coincidencias_otras_empresas: number;
  registros_blockchain: CloneBlockchainRecord[];
}

export interface ResolveCloneReviewRequest {
  resultado: 'clon_confirmado' | 'descartado';
  observacion: string;
}
