"use client"

import { useState } from "react"
import { Plus, FileText, FileSpreadsheet } from "lucide-react"
import { Button } from "./ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "./ui/dialog"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select"
import { Label } from "./ui/label"
import { RadioGroup, RadioGroupItem } from "./ui/radio-group"
import { useToast } from "../hooks/use-toast"
import { useRegion } from "../hooks/useRegion"
import { exportData } from "../hooks/useApi"
import type { ExportRequest } from "../types"

interface CreateReportDialogProps {
  onReportCreated?: () => void
}

export function CreateReportDialog({ onReportCreated }: CreateReportDialogProps) {
  const [open, setOpen] = useState(false)
  const [format, setFormat] = useState<"csv" | "pdf">("csv")
  const [selectedRegion, setSelectedRegion] = useState<string>("all")
  const [isCreating, setIsCreating] = useState(false)

  const { regions } = useRegion()
  const { toast } = useToast()

  const handleCreateReport = async () => {
    setIsCreating(true)

    try {
      const request: ExportRequest = {
        format,
        region: selectedRegion === "all" ? undefined : selectedRegion,
      }

      const response = await exportData(request)

      toast({
        title: "Report created successfully",
        description: `Your ${format.toUpperCase()} report is being generated and will be available shortly.`,
      })

      setOpen(false)
      onReportCreated?.()

      // Reset form
      setFormat("csv")
      setSelectedRegion("all")
    } catch (error) {
      toast({
        title: "Failed to create report",
        description: "Unable to generate report. Please try again.",
        variant: "destructive",
      })
    } finally {
      setIsCreating(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="gap-2">
          <Plus className="h-4 w-4" />
          Create Report
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Create New Report</DialogTitle>
          <DialogDescription>Generate a comprehensive report of your supply chain risk data.</DialogDescription>
        </DialogHeader>

        <div className="space-y-6 py-4">
          <div className="space-y-3">
            <Label>Report Format</Label>
            <RadioGroup value={format} onValueChange={(value) => setFormat(value as "csv" | "pdf")}>
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="csv" id="csv" />
                <Label htmlFor="csv" className="flex items-center gap-2 cursor-pointer">
                  <FileSpreadsheet className="h-4 w-4" />
                  CSV - Raw data for analysis
                </Label>
              </div>
              <div className="flex items-center space-x-2">
                <RadioGroupItem value="pdf" id="pdf" />
                <Label htmlFor="pdf" className="flex items-center gap-2 cursor-pointer">
                  <FileText className="h-4 w-4" />
                  PDF - Formatted report with charts
                </Label>
              </div>
            </RadioGroup>
          </div>

          <div className="space-y-3">
            <Label htmlFor="region">Region</Label>
            <Select value={selectedRegion} onValueChange={setSelectedRegion}>
              <SelectTrigger>
                <SelectValue placeholder="Select a region" />
              </SelectTrigger>
              <SelectContent>
                {regions.map((region) => (
                  <SelectItem key={region.slug} value={region.slug}>
                    {region.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)} disabled={isCreating}>
            Cancel
          </Button>
          <Button onClick={handleCreateReport} disabled={isCreating}>
            {isCreating ? "Creating..." : "Create Report"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
