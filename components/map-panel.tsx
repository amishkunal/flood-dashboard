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
  const markersRef = useRef<any[]>([])
  const [mapLoaded, setMapLoaded] = useState(false)
  const [mapError, setMapError] = useState<string | null>(null)

  useEffect(() => {
    if (!mapContainer.current || map.current) return

    const mapboxToken = process.env.NEXT_PUBLIC_MAPBOX_TOKEN
    if (!mapboxToken) {
      console.warn("NEXT_PUBLIC_MAPBOX_TOKEN not found. Map will use default style (may have watermarks).")
      // Continue anyway - Mapbox will show a watermark but map will work
    }

    // Dynamically import mapbox-gl to avoid SSR issues
    const loadMapbox = async () => {
      try {
        const mapboxgl = await import("mapbox-gl")

        // Set access token if provided
        if (mapboxToken) {
          mapboxgl.default.accessToken = mapboxToken
        }

        // Set access token if provided (required for Mapbox)
        if (mapboxToken) {
          mapboxgl.default.accessToken = mapboxToken
        }
        
        // Create map - Mapbox requires a token, but we'll try anyway
        // If no token, it will show an error which we handle
        try {
          map.current = new mapboxgl.default.Map({
            container: mapContainer.current!,
            style: mapboxToken ? "mapbox://styles/mapbox/light-v11" : "mapbox://styles/mapbox/streets-v12",
            center: [-95.7129, 37.0902], // Center of US
            zoom: 3,
          })
        } catch (error) {
          console.error("Failed to create map:", error)
          setMapError("Map initialization failed. Please check Mapbox token.")
          return
        }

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
    if (!map.current || !mapLoaded) return
    
    if (!data || data.length === 0) {
      console.log("MapPanel: No data to display")
      return
    }

    console.log(`MapPanel: Rendering ${data.length} facilities`)

    const loadMapboxForMarkers = async () => {
      try {
        const mapboxgl = await import("mapbox-gl")

        // Clear existing markers from our ref
        markersRef.current.forEach((marker) => marker.remove())
        markersRef.current = []

        // Also clear any orphaned markers
        const existingMarkers = document.querySelectorAll(".mapboxgl-marker")
        existingMarkers.forEach((marker) => marker.remove())

        // Add markers for each facility
        let validCount = 0
        data.forEach((facility) => {
          // Check for coordinates in both formats (lat/lng or latitude/longitude)
          const lat = facility.latitude || facility.lat
          const lng = facility.longitude || facility.lng
          
          if (!lat || !lng) {
            console.warn(`Facility ${facility.id} missing coordinates`, facility)
            return
          }
          
          validCount++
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

          const marker = new mapboxgl.default.Marker(el)
            .setLngLat([lng, lat])
            .setPopup(
              new mapboxgl.default.Popup({ offset: 25 }).setHTML(`
                <div class="p-2">
                  <h3 class="font-semibold">${facility.name}</h3>
                  <p class="text-sm text-gray-600">Risk Score: ${facility.risk_score?.toFixed(1) || 'N/A'}</p>
                  <p class="text-sm text-gray-600">Level: ${facility.risk_level || 'unknown'}</p>
                </div>
              `),
            )
            .addTo(map.current!)
          
          markersRef.current.push(marker)
        })


        // Fit map to show all facilities
        if (validCount > 0) {
          const bounds = new mapboxgl.default.LngLatBounds()
          data.forEach((facility) => {
            const lat = facility.latitude || facility.lat
            const lng = facility.longitude || facility.lng
            if (lat && lng) {
              bounds.extend([lng, lat])
            }
          })
          if (bounds.isEmpty() === false) {
            map.current.fitBounds(bounds, { padding: 50 })
          }
        }
        
        console.log(`✅ Added ${validCount} markers to map (${data.length} total facilities)`)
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
    <div className="w-full h-full relative" style={{ minHeight: '400px' }}>
      <div 
        ref={mapContainer} 
        className="w-full h-full" 
        style={{ width: '100%', height: '100%', minHeight: '400px', position: 'relative' }}
      />
      {!mapLoaded && !mapError && (
        <div className="absolute inset-0 flex items-center justify-center bg-muted">
          <Skeleton className="w-full h-full" />
        </div>
      )}
    </div>
  )
}
