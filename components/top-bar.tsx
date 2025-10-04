import { Building2, Settings, FileText } from "lucide-react"
import { Button } from "./ui/button"
import { RegionSelector } from "./region-selector"
import Link from "next/link"

export function TopBar() {
  return (
    <div className="flex items-center justify-between p-4 border-b bg-background">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <Building2 className="h-6 w-6 text-blue-600" />
          <h1 className="text-xl font-semibold">Flooded Supply Chain Risk Detector</h1>
        </div>
      </div>

      <div className="flex items-center gap-4">
        <RegionSelector />
        <Button variant="outline" size="sm" asChild>
          <Link href="/reports" className="gap-2">
            <FileText className="h-4 w-4" />
            Reports
          </Link>
        </Button>
        <Button variant="outline" size="sm">
          <Settings className="h-4 w-4" />
        </Button>
      </div>
    </div>
  )
}
