"use client"

import { useEffect, useRef, useState } from "react"
import { Card, CardContent } from "./ui/card"
import { Skeleton } from "./ui/skeleton"
import type { Facility } from "../types"

interface FacilityMiniMapProps {
  facility: Facility
}

export function FacilityMiniMap({ facility }: FacilityMiniMapProps) {
  const mapContainer = useRef<HTMLDivElement>(null)
  const map = useRef<any>(null)
  const [mapLoaded, setMapLoaded] = useState(false)

  useEffect(() => {
    if (!mapContainer.current || map.current) return

    const mapboxToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN
    if (!mapboxToken) {
      console.warn("NEXT_PUBLIC_MAPBOX_TOKEN not found. Mini map will not load.")
      return
    }

    // Dynamically import mapbox-gl to avoid SSR issues
    const loadMapbox = async () => {
      try {
        const mapboxgl = await import("mapbox-gl")

        mapboxgl.default.accessToken = mapboxToken

        map.current = new mapboxgl.default.Map({
          container: mapContainer.current!,
          style: "mapbox://styles/mapbox/light-v11",
          center: [facility.longitude, facility.latitude],
          zoom: 12,
          interactive: false, // Disable interactions for mini map
        })

        map.current.on("load", () => {
          setMapLoaded(true)

          // Add marker for the facility
          const el = document.createElement("div")
          el.style.width = "16px"
          el.style.height = "16px"
          el.style.borderRadius = "50%"
          el.style.border = "3px solid white"
          el.style.boxShadow = "0 2px 8px rgba(0,0,0,0.3)"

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

          new mapboxgl.default.Marker(el).setLngLat([facility.longitude, facility.latitude]).addTo(map.current!)
        })
      } catch (error) {
        console.error("Failed to load mapbox for mini map:", error)
      }
    }

    loadMapbox()

    return () => {
      if (map.current) {
        map.current.remove()
        map.current = null
      }
    }
  }, [facility])

  if (!process.env.NEXT_PUBLIC_MAPBOX_TOKEN) {
    return (
      <Card>
        <CardContent className="p-4">
          <div className="h-32 flex items-center justify-center bg-muted rounded">
            <div className="text-center">
              <p className="text-sm text-muted-foreground">Mini map unavailable</p>
              <p className="text-xs text-muted-foreground">MAPBOX_TOKEN not configured</p>
            </div>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardContent className="p-4">
        <div className="relative h-32 rounded overflow-hidden">
          <div ref={mapContainer} className="w-full h-full" />
          {!mapLoaded && (
            <div className="absolute inset-0">
              <Skeleton className="w-full h-full" />
            </div>
          )}
        </div>
        <div className="mt-2 text-xs text-muted-foreground">
          <p>{facility.address}</p>
          <p>
            {facility.latitude.toFixed(4)}, {facility.longitude.toFixed(4)}
          </p>
        </div>
      </CardContent>
    </Card>
  )
}
