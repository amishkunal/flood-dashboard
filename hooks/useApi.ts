import useSWR from "swr"
import type { Facility, RiskSummary, FloodFrequency, Forecast, ExportResponse, ExportRequest, Report } from "../types"

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
const IS_DEV = process.env.NEXT_PUBLIC_DEV === "1"

const fetcher = async (url: string) => {
  if (IS_DEV) {
    // In dev mode, fetch from mock files
    const mockPath = url.replace("/api", "/mocks").replace(/\?.*$/, "") + ".json"
    const response = await fetch(mockPath)
    if (!response.ok) {
      throw new Error(`Failed to fetch mock data from ${mockPath}`)
    }
    return response.json()
  }

  const response = await fetch(`${API_BASE_URL}${url}`, {
    headers: {
      "x-api-key": process.env.NEXT_PUBLIC_API_KEY || "dev-key"
    }
  })
  if (!response.ok) {
    throw new Error(`API request failed: ${response.status} ${response.statusText}`)
  }
  const data = await response.json()
  
  // Extract the facilities array from the API response
  if (url.includes('/facilities')) {
    const facilities = data.facilities || data
    // Transform API response to match frontend expectations
    if (Array.isArray(facilities)) {
      return facilities.map(facility => ({
        ...facility,
        latitude: facility.lat,
        longitude: facility.lng,
        address: `${facility.name}, ${facility.country}`
      }))
    }
    return facilities
  }
  
  // Extract the summary object from the API response
  if (url.includes('/risk-summary')) {
    const summary = data.summary || data
    // Transform API response to match frontend expectations
    return {
      total_facilities: summary.facility_count,
      coverage_percentage: summary.coverage_pct,
      rmse: summary.metrics?.forecast_rmse || 0.15,
      mae: summary.metrics?.forecast_mae || 0.11,
      avg_runtime_ms: summary.metrics?.avg_runtime_ms || 680,
      risk_distribution: summary.distribution || { low: 0, medium: 0, high: 0 }
    }
  }
  
  // Extract the series array from flood-frequency response
  if (url.includes('/flood-frequency')) {
    const series = data.series || []
    // Transform API response to match frontend expectations
    return {
      facility_id: url.match(/facility_id=([^&]+)/)?.[1] || '',
      data: series.map((item: any) => ({
        date: item.date,
        frequency: item.count
      }))
    }
  }
  
  // Extract the forecast array from forecast response
  if (url.includes('/forecast')) {
    const forecast = data.forecast || []
    // Transform API response to match frontend expectations
    // Scale likelihood (0-1) to risk score (0-10) to match the chart's Y-axis
    return {
      facility_id: url.match(/facility_id=([^&]+)/)?.[1] || '',
      data: forecast.map((item: any) => {
        const riskScore = item.likelihood * 10 // Scale 0-1 to 0-10
        return {
          date: item.date,
          predicted_risk: riskScore,
          confidence_interval: {
            lower: Math.max(0, (item.likelihood - 0.1) * 10),
            upper: Math.min(10, (item.likelihood + 0.1) * 10)
          }
        }
      })
    }
  }
  
  return data
}

// SWR configuration with error retry and revalidation settings
const swrConfig = {
  errorRetryCount: 3,
  errorRetryInterval: 1000,
  revalidateOnFocus: false,
  revalidateOnReconnect: true,
  dedupingInterval: 5000,
}

export function useFacilities(region?: string) {
  // Pass "all" explicitly when no region is selected to show all facilities
  const url = region ? `/facilities?region=${region}` : "/facilities?region=all"
  return useSWR<Facility[]>(url, fetcher, {
    ...swrConfig,
    onError: (error) => {
      console.error("Failed to fetch facilities:", error)
    },
  })
}

export function useRiskSummary(region?: string) {
  // Pass "all" explicitly when no region is selected to show all regions summary
  const url = region ? `/risk-summary?region=${region}` : "/risk-summary?region=all"
  return useSWR<RiskSummary>(url, fetcher, {
    ...swrConfig,
    onError: (error) => {
      console.error("Failed to fetch risk summary:", error)
    },
  })
}

export function useFloodFrequency(facilityId: string) {
  return useSWR<FloodFrequency>(facilityId ? `/flood-frequency?facility_id=${facilityId}` : null, fetcher, {
    ...swrConfig,
    onError: (error) => {
      console.error("Failed to fetch flood frequency:", error)
    },
  })
}

export function useForecast(facilityId: string) {
  return useSWR<Forecast>(facilityId ? `/forecast?facility_id=${facilityId}` : null, fetcher, {
    ...swrConfig,
    onError: (error) => {
      console.error("Failed to fetch forecast:", error)
    },
  })
}

export function useReports() {
  const url = "/reports"
  return useSWR<Report[]>(url, fetcher, {
    ...swrConfig,
    refreshInterval: 10000, // Refresh every 10 seconds to check for processing reports
    onError: (error) => {
      console.error("Failed to fetch reports:", error)
    },
  })
}

export async function exportData(request: ExportRequest): Promise<ExportResponse> {
  const url = IS_DEV ? "/mocks/export.json" : `${API_BASE_URL}/export`

  if (IS_DEV) {
    // Simulate API delay in dev mode
    await new Promise((resolve) => setTimeout(resolve, 1000))

    // Return mock response for dev mode
    return {
      url: "/mocks/sample-export.csv",
      created_at: new Date().toISOString(),
      format: request.format,
      region: request.region,
    }
  }

  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": process.env.NEXT_PUBLIC_API_KEY || "dev-key"
    },
    body: JSON.stringify(request),
  })

  if (!response.ok) {
    const errorText = await response.text()
    throw new Error(`Export failed: ${response.status} ${errorText}`)
  }

  return response.json()
}
