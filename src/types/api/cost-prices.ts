export interface CostPriceRow {
  sku: string;
  cost_price: number;
}

export interface CostPriceUploadResponse {
  message: string;
  records_imported: number;
}

export interface CostPriceLastUploadResponse {
  has_data: boolean;
  last_upload: string | null;
}

export interface CostPriceRecalculateResponse {
  message: string;
  updated_count: number;
  updated_sales: number;
}
