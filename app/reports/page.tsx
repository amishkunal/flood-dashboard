"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { ArrowLeft, RefreshCw } from "lucide-react"
import { Button } from "../../components/ui/button"
import { ReportsTable } from "../../components/reports-table"
import { CreateReportDialog } from "../../components/create-report-dialog"
import { useReports } from "../../hooks/useApi"

export default function ReportsPage() {
  const router = useRouter()
  const { data: reports, isLoading, mutate } = useReports()
  const [isRefreshing, setIsRefreshing] = useState(false)

  const handleRefresh = async () => {
    setIsRefreshing(true)
    await mutate()
    setIsRefreshing(false)
  }

  const handleReportCreated = () => {
    // Refresh the reports list when a new report is created
    mutate()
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
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                onClick={handleRefresh}
                disabled={isRefreshing}
                className="gap-2 bg-transparent"
              >
                <RefreshCw className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`} />
                Refresh
              </Button>
              <CreateReportDialog onReportCreated={handleReportCreated} />
            </div>
          </div>

          <div>
            <h1 className="text-3xl font-bold mb-2">Reports</h1>
            <p className="text-muted-foreground">
              Generate and download comprehensive reports of your supply chain risk data.
            </p>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-7xl mx-auto p-6">
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold">Report History</h2>
              <p className="text-sm text-muted-foreground">
                {reports?.length ? `${reports.length} reports generated` : "No reports yet"}
              </p>
            </div>
          </div>

          <ReportsTable data={reports} isLoading={isLoading} />
        </div>
      </div>
    </div>
  )
}
