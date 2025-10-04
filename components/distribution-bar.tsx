import { cn } from "../lib/utils"

interface DistributionBarProps {
  distribution: {
    low: number
    medium: number
    high: number
  }
  className?: string
}

export function DistributionBar({ distribution, className }: DistributionBarProps) {
  const total = distribution.low + distribution.medium + distribution.high

  if (total === 0) {
    return <div className={cn("h-2 bg-muted rounded-full", className)} />
  }

  const lowPercent = (distribution.low / total) * 100
  const mediumPercent = (distribution.medium / total) * 100
  const highPercent = (distribution.high / total) * 100

  return (
    <div className={cn("flex h-2 rounded-full overflow-hidden", className)}>
      {lowPercent > 0 && <div className="bg-green-500" style={{ width: `${lowPercent}%` }} />}
      {mediumPercent > 0 && <div className="bg-orange-500" style={{ width: `${mediumPercent}%` }} />}
      {highPercent > 0 && <div className="bg-red-500" style={{ width: `${highPercent}%` }} />}
    </div>
  )
}
