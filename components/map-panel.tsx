"use client"

import { useEffect, useRef, useState } from "react"
import { Skeleton } from "./ui/skeleton"
import { AlertTriangle } from "lucide-react"
import type { Facility } from "../types"

interface MapPanelProps {
  data?: Facility[]
  isLoading?: boolean
  onFacilityClick?: (facility: Facility) => void
}

export function MapPanel({ data, isLoading, onFacilityClick }: MapPanelProps) {
  const mapContainer = useRef<HTMLDivElement>(null)
  const map = useRef<any>(null)
  const [mapLoaded, setMapLoaded] = useState(false)
  const [mapError, setMapError] = useState<string | null>(null)

  useEffect(() => {
    if (!mapContainer.current || map.current) return

    const mapboxToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN
    if (!mapboxToken) {
      setMapError("NEXT_PUBLIC_MAPBOX_TOKEN not found. Map will not load.")
      return
    }

    // Dynamically import mapbox-gl to avoid SSR issues
    const loadMapbox = async () => {
      try {
        const mapboxgl = await import("mapbox-gl")

        // Set access token
        mapboxgl.default.accessToken = mapboxToken

        map.current = new mapboxgl.default.Map({
          container: mapContainer.current!,
          style: "mapbox://styles/mapbox/light-v11",
          center: [-95.7129, 37.0902], // Center of US
          zoom: 3,
        })

        map.current.on("load", () => {
          setMapLoaded(true)
        })

        map.current.on("error", (e: any) => {
          console.error("Mapbox error:", e)
          setMapError("Failed to load map. Please check your Mapbox token.")
        })
      } catch (error) {
        console.error("Failed to load mapbox-gl:", error)
        setMapError("Failed to load map library.")
      }
    }

    loadMapbox()

    return () => {
      if (map.current) {
        map.current.remove()
        map.current = null
      }
    }
  }, [])

  useEffect(() => {
    if (!map.current || !mapLoaded || !data) return

    const loadMapboxForMarkers = async () => {
      try {
        const mapboxgl = await import("mapbox-gl")

        // Clear existing markers
        const existingMarkers = document.querySelectorAll(".mapboxgl-marker")
        existingMarkers.forEach((marker) => marker.remove())

        // Add markers for each facility
        data.forEach((facility) => {
          const el = document.createElement("div")
          el.className = "facility-marker"
          el.style.width = "12px"
          el.style.height = "12px"
          el.style.borderRadius = "50%"
          el.style.cursor = "pointer"
          el.style.border = "2px solid white"
          el.style.boxShadow = "0 2px 4px rgba(0,0,0,0.3)"

          // Color based on risk level
          switch (facility.risk_level) {
            case "high":
              el.style.backgroundColor = "#ef4444"
              break
            case "medium":
              el.style.backgroundColor = "#f97316"
              break
            case "low":
              el.style.backgroundColor = "#22c55e"
              break
            default:
              el.style.backgroundColor = "#6b7280"
          }

          el.addEventListener("click", () => {
            onFacilityClick?.(facility)
          })

          new mapboxgl.default.Marker(el)
            .setLngLat([facility.longitude, facility.latitude])
            .setPopup(
              new mapboxgl.default.Popup({ offset: 25 }).setHTML(`
                <div class="p-2">
                  <h3 class="font-semibold">${facility.name}</h3>
                  <p class="text-sm text-gray-600">Risk Score: ${facility.risk_score.toFixed(1)}</p>
                  <p class="text-sm text-gray-600">Level: ${facility.risk_level}</p>
                </div>
              `),
            )
            .addTo(map.current!)
        })

        // Fit map to show all facilities
        if (data.length > 0) {
          const bounds = new mapboxgl.default.LngLatBounds()
          data.forEach((facility) => {
            bounds.extend([facility.longitude, facility.latitude])
          })
          map.current.fitBounds(bounds, { padding: 50 })
        }
      } catch (error) {
        console.error("Failed to add markers:", error)
      }
    }

    loadMapboxForMarkers()
  }, [data, mapLoaded, onFacilityClick])

  if (isLoading) {
    return <Skeleton className="w-full h-full" />
  }

  if (mapError) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-muted">
        <div className="text-center space-y-2">
          <AlertTriangle className="h-8 w-8 text-muted-foreground mx-auto" />
          <p className="text-muted-foreground">Map unavailable</p>
          <p className="text-sm text-muted-foreground">{mapError}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="w-full h-full relative">
      <div ref={mapContainer} className="w-full h-full" />
      {!mapLoaded && (
        <div className="absolute inset-0 flex items-center justify-center bg-muted">
          <Skeleton className="w-full h-full" />
        </div>
      )}
    </div>
  )
}
