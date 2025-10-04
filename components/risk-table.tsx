"use client"

import { useState } from "react"
import { ArrowUpDown, ArrowUp, ArrowDown, Filter } from "lucide-react"
import { Button } from "./ui/button"
import { Badge } from "./ui/badge"
import { Skeleton } from "./ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./ui/table"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "./ui/dropdown-menu"
import { formatDistanceToNow } from "date-fns"
import type { Facility } from "../types"

interface RiskTableProps {
  data?: Facility[]
  isLoading?: boolean
  onFacilityClick?: (facility: Facility) => void
}

type SortField = "risk_score" | "last_updated" | "name"
type SortDirection = "asc" | "desc"
type RiskFilter = "all" | "low" | "medium" | "high"

export function RiskTable({ data, isLoading, onFacilityClick }: RiskTableProps) {
  const [sortField, setSortField] = useState<SortField>("risk_score")
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc")
  const [riskFilter, setRiskFilter] = useState<RiskFilter>("all")

  const handleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDirection(sortDirection === "asc" ? "desc" : "asc")
    } else {
      setSortField(field)
      setSortDirection("desc")
    }
  }

  const getSortIcon = (field: SortField) => {
    if (sortField !== field) return <ArrowUpDown className="h-4 w-4" />
    return sortDirection === "asc" ? <ArrowUp className="h-4 w-4" /> : <ArrowDown className="h-4 w-4" />
  }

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

  const filteredAndSortedData = data
    ?.filter((facility) => riskFilter === "all" || facility.risk_level === riskFilter)
    ?.sort((a, b) => {
      let aValue: any = a[sortField]
      let bValue: any = b[sortField]

      if (sortField === "last_updated") {
        aValue = new Date(aValue).getTime()
        bValue = new Date(bValue).getTime()
      }

      if (sortDirection === "asc") {
        return aValue > bValue ? 1 : -1
      } else {
        return aValue < bValue ? 1 : -1
      }
    })

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <Skeleton className="h-8 w-32" />
          <Skeleton className="h-8 w-24" />
        </div>
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Risk Assessment</h3>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" size="sm">
              <Filter className="h-4 w-4 mr-2" />
              {riskFilter === "all" ? "All Risks" : `${riskFilter} Risk`}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => setRiskFilter("all")}>All Risks</DropdownMenuItem>
            <DropdownMenuItem onClick={() => setRiskFilter("high")}>High Risk</DropdownMenuItem>
            <DropdownMenuItem onClick={() => setRiskFilter("medium")}>Medium Risk</DropdownMenuItem>
            <DropdownMenuItem onClick={() => setRiskFilter("low")}>Low Risk</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      <div className="border rounded-lg">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleSort("name")}
                  className="h-auto p-0 font-semibold"
                >
                  Facility
                  {getSortIcon("name")}
                </Button>
              </TableHead>
              <TableHead>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleSort("risk_score")}
                  className="h-auto p-0 font-semibold"
                >
                  Risk Score
                  {getSortIcon("risk_score")}
                </Button>
              </TableHead>
              <TableHead>Risk Level</TableHead>
              <TableHead>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleSort("last_updated")}
                  className="h-auto p-0 font-semibold"
                >
                  Updated
                  {getSortIcon("last_updated")}
                </Button>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filteredAndSortedData?.length === 0 ? (
              <TableRow>
                <TableCell colSpan={4} className="text-center py-8 text-muted-foreground">
                  No facilities found matching the current filters
                </TableCell>
              </TableRow>
            ) : (
              filteredAndSortedData?.map((facility) => (
                <TableRow
                  key={facility.id}
                  className="cursor-pointer hover:bg-muted/50"
                  onClick={() => onFacilityClick?.(facility)}
                >
                  <TableCell>
                    <div>
                      <div className="font-medium">{facility.name}</div>
                      <div className="text-sm text-muted-foreground">{facility.address}</div>
                    </div>
                  </TableCell>
                  <TableCell>
                    <span className="font-mono">{facility.risk_score.toFixed(1)}</span>
                  </TableCell>
                  <TableCell>
                    <Badge variant={getRiskBadgeVariant(facility.risk_level)}>{facility.risk_level}</Badge>
                  </TableCell>
                  <TableCell className="text-sm text-muted-foreground">
                    {formatDistanceToNow(new Date(facility.last_updated), { addSuffix: true })}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  )
}
