import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'
import type { DashboardDeltaMeaning } from '@/types/api-contract'

interface DeltaBadgeProps {
  meaning: DashboardDeltaMeaning
  children: ReactNode
}

export function DeltaBadge({ meaning, children }: DeltaBadgeProps) {
  return (
    <span
      className={cn(
        'text-sm font-semibold',
        meaning === 'improved' && 'text-emerald-600',
        meaning === 'worsened' && 'text-rose-600',
        meaning === 'neutral' && 'text-muted-foreground'
      )}
    >
      {children}
    </span>
  )
}
