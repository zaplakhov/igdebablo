export interface KPIThresholds {
  id: number;
  user_id: number;
  margin_warn: number;
  margin_critical: number;
  drr_warn: number;
  drr_critical: number;
  returns_warn: number;
  returns_critical: number;
  logistics_warn: number;
  logistics_critical: number;
}

export type KPIThresholdsUpdate = Omit<KPIThresholds, 'id' | 'user_id'>;
