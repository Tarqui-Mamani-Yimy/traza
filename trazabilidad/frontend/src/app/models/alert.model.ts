// Modelos de alertas e incidencias (CU-024)

// Etiquetas legibles de los tipos de alerta (incluye CU-040 clonación y CU-041 fraude en devolución).
export const TIPO_ALERTA_LABELS: Record<string, string> = {
  temperatura: 'Temperatura',
  humedad: 'Humedad',
  vibracion: 'Vibración',
  retraso_aduanero: 'Retraso Aduanero',
  fraude_autenticidad: 'Fraude de Autenticidad',
  inconsistencia_cadena: 'Inconsistencia de Cadena',
  clonacion_dispositivo: 'Posible clonación',
  fraude_devolucion: 'Fraude en devolución',
  incidencia_operativa: 'Incidencia Operativa'
};

export interface Alerta {
  idalerta: number;
  idtenant: number;
  idunidad?: number | null;
  idevento?: number | null;
  tipoalerta: string;
  descripcion: string;
  gravedad: string;
  fechadeteccion: string;
  fecharesolucion?: string | null;
  estado: string;
  idusuarioresolutor?: number | null;
  numeroserie?: string | null;
  uuidpublico?: string | null;
  usuarioresolutor_nombre?: string | null;
}

export interface AlertaListResponse {
  total: number;
  items: Alerta[];
}

export interface AlertaSummary {
  total: number;
  pendientes: number;
  en_proceso: number;
  resueltas: number;
  criticas: number;
  por_estado: Record<string, number>;
  por_gravedad: Record<string, number>;
  por_tipo: Record<string, number>;
}

export interface CreateAlertaRequest {
  tipoalerta: string;
  descripcion: string;
  gravedad: string;
  idunidad?: number;
  idevento?: number;
}

export interface UpdateAlertaEstadoRequest {
  estado: string;
  comentario?: string;
}
