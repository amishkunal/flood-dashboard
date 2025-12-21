import { create } from "zustand"
import { persist } from "zustand/middleware"
import type { Region } from "../types"

interface RegionState {
  selectedRegion: string | null
  regions: Region[]
  setSelectedRegion: (region: string | null) => void
  setRegions: (regions: Region[]) => void
}

export const useRegion = create<RegionState>()(
  persist(
    (set) => ({
      selectedRegion: null,
      regions: [
        { slug: "all", name: "All Regions" },
        { slug: "houston", name: "Houston, TX" },
        { slug: "miami", name: "Miami, FL" },
        { slug: "gujarat", name: "Gujarat, India" },
        { slug: "north-america", name: "North America" },
        { slug: "europe", name: "Europe" },
        { slug: "asia-pacific", name: "Asia Pacific" },
      ],
      setSelectedRegion: (region) => set({ selectedRegion: region }),
      setRegions: (regions) => set({ regions }),
    }),
    {
      name: "region-storage",
    },
  ),
)
