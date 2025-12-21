"use client"

import { useState } from "react"
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels"
import { TopBar } from "../components/top-bar"
import { MapPanel } from "../components/map-panel"
import { RiskTable } from "../components/risk-table"
import { AnalyticsCards } from "../components/analytics-cards"
import { useFacilities, useRiskSummary } from "../hooks/useApi"
import { useRegion } from "../hooks/useRegion"
import { useLocalStorage } from "../hooks/useLocalStorage"
import type { Facility } from "../types"

export default function Dashboard() {
  const { selectedRegion } = useRegion()
  // Convert "all" or null to undefined so API returns all regions
  const regionParam = selectedRegion === "all" || selectedRegion === null ? undefined : selectedRegion
  const {
    data: facilities,
    isLoading: facilitiesLoading,
    error: facilitiesError,
  } = useFacilities(regionParam)
  const {
    data: riskSummary,
    isLoading: summaryLoading,
    error: summaryError,
  } = useRiskSummary(regionParam)

  const [selectedFacility, setSelectedFacility] = useState<Facility | null>(null)
  const [panelSizes, setPanelSizes] = useLocalStorage("dashboard-panel-sizes", [60, 40])
  const defaultSizes = [60, 40] // Fallback for SSR

  const handleFacilityClick = (facility: Facility) => {
    setSelectedFacility(facility)
    // Navigate to facility detail page
    window.location.href = `/facilities/${facility.id}`
  }

  const handlePanelResize = (sizes: number[]) => {
    setPanelSizes(sizes)
  }

  // Show error state if critical data fails to load
  if (facilitiesError || summaryError) {
    return (
      <div className="h-screen flex flex-col">
        <TopBar />
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center space-y-4">
            <h2 className="text-xl font-semibold">Unable to load dashboard data</h2>
            <p className="text-muted-foreground">
              {facilitiesError?.message || summaryError?.message || "Please check your connection and try again."}
            </p>
            <button
              onClick={() => window.location.reload()}
              className="px-4 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="h-screen flex flex-col">
      <TopBar />

      <div className="flex-1 overflow-hidden">
        <PanelGroup direction="horizontal" onLayout={handlePanelResize}>
          <Panel defaultSize={defaultSizes[0]} minSize={40}>
            <MapPanel data={facilities} isLoading={facilitiesLoading} onFacilityClick={handleFacilityClick} />
          </Panel>

          <PanelResizeHandle className="w-2 bg-border hover:bg-border/80 transition-colors" />

          <Panel defaultSize={defaultSizes[1]} minSize={30}>
            <div className="h-full flex flex-col p-4 space-y-6 overflow-auto">
              <AnalyticsCards data={riskSummary} isLoading={summaryLoading} />

              <RiskTable data={facilities} isLoading={facilitiesLoading} onFacilityClick={handleFacilityClick} />
            </div>
          </Panel>
        </PanelGroup>
      </div>
    </div>
  )
}
