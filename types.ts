export interface Facility {
  id: string
  name: string
  latitude: number
  longitude: number
  risk_score: number
  risk_level: "low" | "medium" | "high"
  region: string
  last_updated: string
  address?: string
}

export interface RiskSummary {
  total_facilities: number
  coverage_percentage: number
  rmse: number
  mae: number
  avg_runtime_ms: number
  risk_distribution: {
    low: number
    medium: number
    high: number
  }
}

export interface FloodFrequency {
  facility_id: string
  data: Array<{
    date: string
    frequency: number
  }>
}

export interface Forecast {
  facility_id: string
  data: Array<{
    date: string
    predicted_risk: number
    confidence_interval: {
      lower: number
      upper: number
    }
  }>
}

export interface ExportRequest {
  format: "csv" | "pdf"
  region?: string
}

export interface ExportResponse {
  url: string
  created_at: string
  format: string
  region?: string
}

export interface Region {
  slug: string
  name: string
  bounds?: {
    north: number
    south: number
    east: number
    west: number
  }
}

export interface Report {
  id: string
  url: string | null
  created_at: string
  format: "csv" | "pdf"
  region: string | null
  file_size: string | null
  status: "completed" | "processing" | "failed"
}
