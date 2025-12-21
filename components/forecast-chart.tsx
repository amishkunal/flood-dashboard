import { AreaChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts"
import { Card, CardContent, CardHeader, CardTitle } from "./ui/card"
import { Skeleton } from "./ui/skeleton"
import { TrendingUp } from "lucide-react"
import type { Forecast } from "../types"

interface ForecastChartProps {
  data?: Forecast
  isLoading?: boolean
}

export function ForecastChart({ data, isLoading }: ForecastChartProps) {
  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <Skeleton className="h-6 w-48" />
        </CardHeader>
        <CardContent>
          <Skeleton className="h-64 w-full" />
        </CardContent>
      </Card>
    )
  }

  if (!data || !data.data.length) {
    return (
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-base font-semibold">Risk Forecast</CardTitle>
          <TrendingUp className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="h-64 flex items-center justify-center text-muted-foreground">No forecast data available</div>
        </CardContent>
      </Card>
    )
  }

  const chartData = data.data.map((item) => {
    // Parse date - handle both YYYY-MM-DD and YYYY-MM formats
    const dateStr = item.date.includes('-') ? item.date : item.date + "-01"
    const date = new Date(dateStr)
    return {
      ...item,
      month: date.toLocaleDateString("en-US", {
        month: "short",
        year: "2-digit",
      }),
    }
  })

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-base font-semibold">Risk Forecast</CardTitle>
        <TrendingUp className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={300}>
          <AreaChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
            <XAxis dataKey="month" className="text-xs fill-muted-foreground" tick={{ fontSize: 12 }} />
            <YAxis className="text-xs fill-muted-foreground" tick={{ fontSize: 12 }} domain={[0, 10]} />
            <Tooltip
              contentStyle={{
                backgroundColor: "hsl(var(--card))",
                border: "1px solid hsl(var(--border))",
                borderRadius: "6px",
              }}
              formatter={(value: number, name: string) => {
                if (name === "predicted_risk") return [`${value.toFixed(1)}`, "Predicted Risk"]
                if (name === "confidence_interval.lower") return [`${value.toFixed(1)}`, "Lower Bound"]
                if (name === "confidence_interval.upper") return [`${value.toFixed(1)}`, "Upper Bound"]
                return [value, name]
              }}
              labelStyle={{ color: "hsl(var(--foreground))" }}
            />

            {/* Confidence interval area */}
            <Area
              type="monotone"
              dataKey="confidence_interval.upper"
              stroke="none"
              fill="hsl(var(--chart-1))"
              fillOpacity={0.1}
            />
            <Area
              type="monotone"
              dataKey="confidence_interval.lower"
              stroke="none"
              fill="hsl(var(--background))"
              fillOpacity={1}
            />

            {/* Main prediction line */}
            <Line
              type="monotone"
              dataKey="predicted_risk"
              stroke="hsl(var(--chart-1))"
              strokeWidth={3}
              dot={{ fill: "hsl(var(--chart-1))", strokeWidth: 2, r: 4 }}
              activeDot={{ r: 6, stroke: "hsl(var(--chart-1))", strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>

        <div className="mt-4 text-xs text-muted-foreground">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <div className="w-3 h-0.5 bg-chart-1" />
              <span>Predicted Risk</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-3 h-2 bg-chart-1 opacity-20" />
              <span>Confidence Interval</span>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
