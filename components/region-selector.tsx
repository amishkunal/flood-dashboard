"use client"

import { Check, ChevronDown, Globe } from "lucide-react"
import { Button } from "./ui/button"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "./ui/dropdown-menu"
import { useRegion } from "../hooks/useRegion"

export function RegionSelector() {
  const { selectedRegion, regions, setSelectedRegion } = useRegion()

  const currentRegion = regions.find((r) => r.slug === selectedRegion) || regions[0]

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" className="gap-2 bg-transparent">
          <Globe className="h-4 w-4" />
          {currentRegion.name}
          <ChevronDown className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        {regions.map((region) => (
          <DropdownMenuItem
            key={region.slug}
            onClick={() => setSelectedRegion(region.slug === "all" ? null : region.slug)}
            className="flex items-center justify-between"
          >
            {region.name}
            {selectedRegion === region.slug && <Check className="h-4 w-4" />}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
