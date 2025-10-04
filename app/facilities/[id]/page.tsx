"use client"

import { useParams, useRouter } from "next/navigation"
import { ArrowLeft, MapPin } from "lucide-react"
import { Button } from "../../../components/ui/button"
import { Badge } from "../../../components/ui/badge"
import { Skeleton } from "../../../components/ui/skeleton"
import { FacilityMiniMap } from "../../../components/facility-mini-map"
import { FrequencyChart } from "../../../components/frequency-chart"
import { ForecastChart } from "../../../components/forecast-chart"
import { ExportButtons } from "../../../components/export-buttons"
import { useFacilities, useFloodFrequency, useForecast } from "../../../hooks/useApi"
import { formatDistanceToNow } from "date-fns"

export default function FacilityDetailPage() {
  const params = useParams()
  const router = useRouter()
  const facilityId = params.id as string

  const { data: facilities, isLoading: facilitiesLoading } = useFacilities()
  const { data: frequencyData, isLoading: frequencyLoading } = useFloodFrequency(facilityId)
  const { data: forecastData, isLoading: forecastLoading } = useForecast(facilityId)

  const facility = facilities?.find((f) => f.id === facilityId)

  const getRiskBadgeVariant = (level: string) => {
    switch (level) {
      case "high":
        return "destructive"
      case "medium":
        return "default"
      case "low":
        return "secondary"
      default:
        return "outline"
    }
  }

  if (facilitiesLoading) {
    return (
      <div className="min-h-screen bg-background">
        <div className="border-b p-4">
          <div className="max-w-7xl mx-auto">
            <Skeleton className="h-8 w-64 mb-4" />
            <div className="flex items-center gap-4">
              <Skeleton className="h-6 w-48" />
              <Skeleton className="h-6 w-20" />
            </div>
          </div>
        </div>
        <div className="max-w-7xl mx-auto p-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Skeleton className="h-48" />
            <div className="lg:col-span-2 space-y-6">
              <Skeleton className="h-80" />
              <Skeleton className="h-80" />
            </div>
          </div>
        </div>
      </div>
    )
  }

  if (!facility) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-semibold mb-2">Facility Not Found</h1>
          <p className="text-muted-foreground mb-4">The facility with ID "{facilityId}" could not be found.</p>
          <Button onClick={() => router.push("/")}>
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Dashboard
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <div className="border-b bg-card">
        <div className="max-w-7xl mx-auto p-6">
          <div className="flex items-center justify-between mb-4">
            <Button variant="ghost" onClick={() => router.push("/")} className="gap-2">
              <ArrowLeft className="h-4 w-4" />
              Back to Dashboard
            </Button>
            <ExportButtons facilityId={facilityId} region={facility.region} />
          </div>

          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-3xl font-bold mb-2">{facility.name}</h1>
              <div className="flex items-center gap-4 text-muted-foreground">
                <div className="flex items-center gap-1">
                  <MapPin className="h-4 w-4" />
                  <span>{facility.address}</span>
                </div>
                <span>•</span>
                <span>Updated {formatDistanceToNow(new Date(facility.last_updated), { addSuffix: true })}</span>
              </div>
            </div>

            <div className="flex items-center gap-4">
              <div className="text-right">
                <div className="text-2xl font-bold">{facility.risk_score.toFixed(1)}</div>
                <div className="text-sm text-muted-foreground">Risk Score</div>
              </div>
              <Badge variant={getRiskBadgeVariant(facility.risk_level)} className="text-sm px-3 py-1">
                {facility.risk_level} Risk
              </Badge>
            </div>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto p-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - Mini Map */}
          <div className="space-y-6">
            <div>
              <h2 className="text-lg font-semibold mb-4">Location</h2>
              <FacilityMiniMap facility={facility} />
            </div>
          </div>

          {/* Right Column - Charts */}
          <div className="lg:col-span-2 space-y-6">
            <FrequencyChart data={frequencyData} isLoading={frequencyLoading} />

            <ForecastChart data={forecastData} isLoading={forecastLoading} />
          </div>
        </div>
      </div>
    </div>
  )
}
